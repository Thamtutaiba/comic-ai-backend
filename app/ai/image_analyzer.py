"""Comic image analysis with LLaVA integration."""

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Dict, Any, Union
import base64
import io
from PIL import Image
import json

from app.schemas import Character, Scene, ComicAnalysis, ContentRating, AnalysisDepth
from .model_manager import ModelManager, ModelInfo, ModelType

logger = logging.getLogger(__name__)


def load_folder_metadata(folder_path: Union[str, Path]) -> Optional[Dict[str, Any]]:
    """
    Load metadata.json from a comic folder if it exists.
    
    This provides context about the comic including:
    - Title, author, artist
    - Tags, genres, categories
    - Characters and their descriptions
    - Story synopsis
    - Content warnings
    """
    try:
        folder = Path(folder_path)
        
        # Try different possible metadata file names
        metadata_files = [
            folder / "metadata.json",
            folder / "info.json", 
            folder / "comic.json",
            folder / "details.json"
        ]
        
        for metadata_path in metadata_files:
            if metadata_path.exists():
                with open(metadata_path, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)
                    logger.info(f"Loaded metadata from: {metadata_path}")
                    return metadata
                    
        # Also check parent folder for metadata
        parent_metadata = folder.parent / "metadata.json"
        if parent_metadata.exists():
            with open(parent_metadata, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
                logger.info(f"Loaded metadata from parent: {parent_metadata}")
                return metadata
                
        return None
        
    except Exception as e:
        logger.warning(f"Failed to load metadata from {folder_path}: {e}")
        return None


def format_metadata_context(metadata: Dict[str, Any]) -> str:
    """
    Format metadata into a context string for the AI prompt.
    
    This helps the AI understand the comic better by providing:
    - Known character names and descriptions
    - Genre and content tags
    - Story context
    """
    context_parts = []
    
    # Title and basic info
    if metadata.get("title"):
        context_parts.append(f"Title: {metadata['title']}")
    if metadata.get("author"):
        context_parts.append(f"Author: {metadata['author']}")
    if metadata.get("artist"):
        context_parts.append(f"Artist: {metadata['artist']}")
        
    # Tags and genres
    tags = metadata.get("tags", [])
    if isinstance(tags, list) and tags:
        context_parts.append(f"Tags: {', '.join(tags[:20])}")  # Limit to 20 tags
    elif isinstance(tags, str):
        context_parts.append(f"Tags: {tags}")
        
    genres = metadata.get("genres", []) or metadata.get("genre", [])
    if isinstance(genres, list) and genres:
        context_parts.append(f"Genres: {', '.join(genres)}")
    elif isinstance(genres, str):
        context_parts.append(f"Genres: {genres}")
        
    # Categories
    categories = metadata.get("categories", []) or metadata.get("category", [])
    if isinstance(categories, list) and categories:
        context_parts.append(f"Categories: {', '.join(categories)}")
        
    # Characters
    characters = metadata.get("characters", [])
    if isinstance(characters, list) and characters:
        char_info = []
        for char in characters[:10]:  # Limit to 10 characters
            if isinstance(char, dict):
                name = char.get("name", "Unknown")
                desc = char.get("description", "")
                if desc:
                    char_info.append(f"{name} ({desc})")
                else:
                    char_info.append(name)
            elif isinstance(char, str):
                char_info.append(char)
        if char_info:
            context_parts.append(f"Characters: {', '.join(char_info)}")
            
    # Synopsis/Description
    synopsis = metadata.get("synopsis") or metadata.get("description") or metadata.get("summary")
    if synopsis:
        # Truncate long synopsis
        if len(synopsis) > 500:
            synopsis = synopsis[:500] + "..."
        context_parts.append(f"Synopsis: {synopsis}")
        
    # Content rating/warnings
    rating = metadata.get("rating") or metadata.get("content_rating")
    if rating:
        context_parts.append(f"Content Rating: {rating}")
        
    # Parody/Series info
    parody = metadata.get("parody") or metadata.get("series")
    if parody:
        context_parts.append(f"Series/Parody: {parody}")
        
    # Language
    language = metadata.get("language") or metadata.get("lang")
    if language:
        context_parts.append(f"Language: {language}")
    
    if context_parts:
        return "\n".join(context_parts)
    return ""


@dataclass
class ImageAnalysisResult:
    """Result of analyzing a single image."""
    page_number: int
    description: str
    characters: List[str]
    setting: str
    mood: str
    tags: List[str]
    confidence: float
    processing_time_seconds: float


@dataclass
class BatchAnalysisResult:
    """Result of analyzing a batch of images."""
    folder_name: str
    images: List[ImageAnalysisResult]
    characters: List[Character]
    story_summary: str
    content_rating: ContentRating
    tags: List[str]
    total_processing_time_seconds: float


class ImagePreprocessor:
    """Handles image preprocessing for AI analysis."""
    
    def __init__(self, max_size: int = 1024, quality: int = 85):
        self.max_size = max_size
        self.quality = quality
        self.logger = logging.getLogger(__name__)
        
    def preprocess_image(self, image_path: Union[str, Path]) -> Optional[str]:
        """Preprocess image and return base64 encoded data."""
        try:
            # Load image
            with Image.open(image_path) as img:
                # Convert to RGB if necessary
                if img.mode != 'RGB':
                    img = img.convert('RGB')
                    
                # Resize if too large
                if max(img.size) > self.max_size:
                    img.thumbnail((self.max_size, self.max_size), Image.Resampling.LANCZOS)
                    
                # Convert to base64
                buffer = io.BytesIO()
                img.save(buffer, format='JPEG', quality=self.quality, optimize=True)
                img_data = base64.b64encode(buffer.getvalue()).decode('utf-8')
                
                return img_data
                
        except Exception as e:
            self.logger.error(f"Failed to preprocess image {image_path}: {e}")
            return None
            
    def get_image_info(self, image_path: Union[str, Path]) -> Dict[str, Any]:
        """Get basic image information."""
        try:
            with Image.open(image_path) as img:
                return {
                    "width": img.width,
                    "height": img.height,
                    "mode": img.mode,
                    "format": img.format,
                    "size_bytes": Path(image_path).stat().st_size,
                }
        except Exception as e:
            self.logger.error(f"Failed to get image info for {image_path}: {e}")
            return {}


class ComicImageAnalyzer:
    """Analyzes comic images using LLaVA model."""
    
    def __init__(self, model_manager: ModelManager):
        self.model_manager = model_manager
        self.preprocessor = ImagePreprocessor()
        self.logger = logging.getLogger(__name__)
        
        # Current folder metadata (set when analyzing a batch)
        self._current_metadata: Optional[Dict[str, Any]] = None
        self._current_metadata_context: str = ""
        
        # Analysis prompts for different depths
        self.prompts = {
            AnalysisDepth.BASIC: {
                "scene": "Describe what's happening in this comic panel, including any sexual or explicit content.",
                "characters": "List all characters visible, describing their appearance, clothing, and any sexual activities.",
                "setting": "Where does this scene take place?",
            },
            AnalysisDepth.DETAILED: {
                "scene": "Describe this comic panel in explicit detail, including all sexual acts, nudity, body parts, and erotic elements. Don't censor anything.",
                "characters": "Identify and describe all characters in detail: their appearance, expressions, clothing (or lack thereof), sexual positions, and any explicit activities they're engaged in.",
                "setting": "Describe the setting and environment, including any sexual props, furniture, or elements that contribute to the erotic scene.",
                "mood": "What is the sexual mood and atmosphere? Describe the erotic tension, arousal levels, and emotional state of the characters.",
                "tags": "Provide explicit content tags including sexual acts, fetishes, body types, and any NSFW elements. Be specific and uncensored.",
            },
            AnalysisDepth.COMPREHENSIVE: {
                "scene": "Provide a comprehensive and explicit analysis of this comic panel, describing all sexual content, erotic elements, and adult themes without any censorship or restraint.",
                "characters": "Analyze all characters in explicit detail: their sexual roles, physical attributes, arousal states, sexual expressions, body language, and detailed description of any sexual acts they're performing.",
                "setting": "Analyze the erotic setting comprehensively: location, sexual atmosphere, any adult toys or props, and how the environment enhances the sexual narrative.",
                "mood": "Analyze the sexual and emotional atmosphere in detail, including arousal levels, sexual tension, dominance/submission dynamics, and erotic mood.",
                "tags": "Provide comprehensive and explicit content tags covering all sexual acts, fetishes, kinks, body types, sexual positions, and adult content without any censorship.",
                "composition": "Analyze how the visual composition emphasizes sexual elements, erotic focus points, and artistic techniques used to enhance the adult content.",
                "narrative": "How does this panel contribute to the overall sexual narrative and erotic pacing of the story?",
            }
        }
    
    def set_folder_metadata(self, folder_path: Union[str, Path]) -> None:
        """Load and set metadata for the current folder being analyzed."""
        self._current_metadata = load_folder_metadata(folder_path)
        if self._current_metadata:
            self._current_metadata_context = format_metadata_context(self._current_metadata)
            self.logger.info(f"Loaded metadata context ({len(self._current_metadata_context)} chars)")
        else:
            self._current_metadata_context = ""
            self.logger.info("No metadata found for folder")
    
    def _build_analysis_prompt(self, base_prompt: str, include_metadata: bool = True) -> str:
        """Build the full analysis prompt including metadata context."""
        parts = []
        
        # Add metadata context if available
        if include_metadata and self._current_metadata_context:
            parts.append("=== COMIC METADATA (use this context to better understand the content) ===")
            parts.append(self._current_metadata_context)
            parts.append("=== END METADATA ===\n")
        
        # Add the analysis instruction
        parts.append(base_prompt)
        
        # Add instruction to use metadata
        if include_metadata and self._current_metadata_context:
            parts.append("\nUse the metadata above to help identify characters by name and understand the context of the scene.")
        
        return "\n".join(parts)
        
    def analyze_single_image(self, image_path: Union[str, Path], page_number: int, 
                           analysis_depth: AnalysisDepth = AnalysisDepth.DETAILED) -> Optional[ImageAnalysisResult]:
        """Analyze a single comic image."""
        start_time = time.time()
        
        try:
            # Check if model is loaded and supports vision
            if not self.model_manager.is_model_loaded():
                self.logger.error("No model loaded for image analysis")
                return None
                
            model_info = self.model_manager.get_current_model_info()
            if not (model_info and model_info.vision_enabled):
                self.logger.error("Current model does not support vision analysis")
                return None
                
            # Preprocess image
            image_data = self.preprocessor.preprocess_image(image_path)
            if not image_data:
                self.logger.error(f"Failed to preprocess image: {image_path}")
                return None
                
            # Get analysis prompts for the specified depth
            prompts = self.prompts.get(analysis_depth, self.prompts[AnalysisDepth.DETAILED])
            
            # Analyze different aspects of the image
            analysis_results = {}
            
            for aspect, prompt in prompts.items():
                try:
                    # For now, use text generation as placeholder since vision integration needs more work
                    # In a full implementation, this would use the vision model
                    response = self._analyze_image_aspect(image_data, prompt)
                    if response:
                        analysis_results[aspect] = response
                    else:
                        analysis_results[aspect] = f"Unable to analyze {aspect}"
                        
                except Exception as e:
                    self.logger.warning(f"Failed to analyze {aspect}: {e}")
                    analysis_results[aspect] = f"Analysis failed for {aspect}"
                    
            # Extract structured information from analysis results
            result = self._extract_structured_result(analysis_results, page_number)
            result.processing_time_seconds = time.time() - start_time
            
            return result
            
        except Exception as e:
            self.logger.error(f"Image analysis failed for {image_path}: {e}")
            return None
            
    def _analyze_image_aspect(self, image_data: str, prompt: str) -> Optional[str]:
        """Analyze a specific aspect of an image with metadata context."""
        try:
            # Get uncensored system prompt
            from .chat_generator import get_active_system_prompt
            system_prompt = get_active_system_prompt()
            
            # Build full prompt with metadata context
            full_prompt = self._build_analysis_prompt(prompt, include_metadata=True)
            
            # Combine system prompt with analysis prompt
            combined_prompt = f"{system_prompt}\n\n{full_prompt}"
            
            self.logger.info(f"Analyzing image with prompt ({len(combined_prompt)} chars)")
            self.logger.info(f"Image data length: {len(image_data)} chars")
            
            # Use the vision model to analyze the image - MUST pass actual image data
            response = self.model_manager.analyze_image(
                image_data,
                combined_prompt,
                max_tokens=500,  # Increase for more detailed responses
                temperature=0.8  # Increase for more creative/explicit responses
            )
            
            if response:
                self.logger.info(f"Image analysis response received ({len(response)} chars)")
                self.logger.debug(f"Response preview: {response[:200]}...")
                return response.strip()
            else:
                self.logger.warning("No response from image analysis - model may not support vision properly")
                return None
                
        except Exception as e:
            self.logger.error(f"Failed to analyze image aspect: {e}", exc_info=True)
            return None
            
    def _extract_structured_result(self, analysis_results: Dict[str, str], page_number: int) -> ImageAnalysisResult:
        """Extract structured information from analysis results."""
        try:
            # Extract description
            description = analysis_results.get("scene", "No description available")
            
            # Extract characters (parse from text response)
            characters_text = analysis_results.get("characters", "")
            characters = self._extract_characters_from_text(characters_text)
            
            # Extract setting
            setting = analysis_results.get("setting", "Unknown setting")
            
            # Extract mood
            mood = analysis_results.get("mood", "Neutral")
            
            # Extract tags
            tags_text = analysis_results.get("tags", "")
            tags = self._extract_tags_from_text(tags_text)
            
            # Calculate confidence based on response quality
            confidence = self._calculate_confidence(analysis_results)
            
            return ImageAnalysisResult(
                page_number=page_number,
                description=description,
                characters=characters,
                setting=setting,
                mood=mood,
                tags=tags,
                confidence=confidence,
                processing_time_seconds=0.0  # Will be set by caller
            )
            
        except Exception as e:
            self.logger.error(f"Failed to extract structured result: {e}")
            return ImageAnalysisResult(
                page_number=page_number,
                description="Analysis failed",
                characters=[],
                setting="Unknown",
                mood="Unknown",
                tags=[],
                confidence=0.0,
                processing_time_seconds=0.0
            )
            
    def _extract_characters_from_text(self, text: str) -> List[str]:
        """Extract character names from analysis text."""
        try:
            characters = []
            
            # Simple extraction - look for common patterns
            lines = text.split('\n')
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                    
                # Remove common prefixes
                for prefix in ["Character:", "Characters:", "-", "•", "1.", "2.", "3."]:
                    if line.startswith(prefix):
                        line = line[len(prefix):].strip()
                        
                # Split on common separators
                if ',' in line:
                    parts = [p.strip() for p in line.split(',')]
                    characters.extend([p for p in parts if p and len(p) < 50])
                elif line and len(line) < 50:
                    characters.append(line)
                    
            # Clean up and deduplicate
            characters = list(set([c for c in characters if c and len(c.strip()) > 0]))
            return characters[:10]  # Limit to 10 characters
            
        except Exception as e:
            self.logger.warning(f"Failed to extract characters: {e}")
            return []
            
    def _extract_tags_from_text(self, text: str) -> List[str]:
        """Extract tags from analysis text."""
        try:
            tags = []
            
            # Simple extraction - look for common patterns
            lines = text.split('\n')
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                    
                # Remove common prefixes
                for prefix in ["Tag:", "Tags:", "-", "•", "1.", "2.", "3."]:
                    if line.startswith(prefix):
                        line = line[len(prefix):].strip()
                        
                # Split on common separators
                if ',' in line:
                    parts = [p.strip() for p in line.split(',')]
                    tags.extend([p for p in parts if p and len(p) < 30])
                elif line and len(line) < 30:
                    tags.append(line)
                    
            # Clean up and deduplicate
            tags = list(set([t.lower() for t in tags if t and len(t.strip()) > 0]))
            return tags[:20]  # Limit to 20 tags
            
        except Exception as e:
            self.logger.warning(f"Failed to extract tags: {e}")
            return []
            
    def _calculate_confidence(self, analysis_results: Dict[str, str]) -> float:
        """Calculate confidence score based on analysis quality."""
        try:
            total_score = 0.0
            total_weight = 0.0
            
            # Score each aspect
            for aspect, result in analysis_results.items():
                if not result or "failed" in result.lower() or "unable" in result.lower():
                    score = 0.0
                elif len(result.strip()) < 10:
                    score = 0.3
                elif len(result.strip()) < 50:
                    score = 0.6
                else:
                    score = 0.9
                    
                # Weight different aspects
                weight = 1.0
                if aspect in ["scene", "description"]:
                    weight = 2.0
                elif aspect in ["characters", "setting"]:
                    weight = 1.5
                    
                total_score += score * weight
                total_weight += weight
                
            if total_weight > 0:
                return min(total_score / total_weight, 1.0)
            else:
                return 0.0
                
        except Exception as e:
            self.logger.warning(f"Failed to calculate confidence: {e}")
            return 0.5
            
    def analyze_comic_batch(self, image_paths: List[Union[str, Path]], folder_name: str,
                          analysis_depth: AnalysisDepth = AnalysisDepth.DETAILED,
                          folder_path: Optional[Union[str, Path]] = None) -> Optional[BatchAnalysisResult]:
        """Analyze a batch of comic images with metadata context."""
        start_time = time.time()
        
        try:
            self.logger.info(f"Starting batch analysis of {len(image_paths)} images for folder: {folder_name}")
            
            # Load metadata for this folder
            if folder_path:
                self.set_folder_metadata(folder_path)
            elif image_paths:
                # Try to get folder path from first image
                first_image = Path(image_paths[0])
                self.set_folder_metadata(first_image.parent)
            
            # Log metadata status
            if self._current_metadata:
                self.logger.info(f"Using metadata: title={self._current_metadata.get('title', 'N/A')}, "
                               f"tags={len(self._current_metadata.get('tags', []))} tags, "
                               f"characters={len(self._current_metadata.get('characters', []))} characters")
            
            # Analyze individual images
            image_results = []
            for i, image_path in enumerate(image_paths):
                self.logger.info(f"Analyzing image {i+1}/{len(image_paths)}: {Path(image_path).name}")
                
                result = self.analyze_single_image(image_path, i + 1, analysis_depth)
                if result:
                    image_results.append(result)
                else:
                    self.logger.warning(f"Failed to analyze image: {image_path}")
                    
            if not image_results:
                self.logger.error("No images were successfully analyzed")
                return None
                
            # Aggregate results (include metadata in aggregation)
            batch_result = self._aggregate_batch_results(image_results, folder_name)
            batch_result.total_processing_time_seconds = time.time() - start_time
            
            # Enhance with metadata if available
            if self._current_metadata:
                batch_result = self._enhance_with_metadata(batch_result)
            
            self.logger.info(f"Batch analysis completed in {batch_result.total_processing_time_seconds:.2f}s")
            return batch_result
            
        except Exception as e:
            self.logger.error(f"Batch analysis failed: {e}")
            return None
    
    def _enhance_with_metadata(self, batch_result: BatchAnalysisResult) -> BatchAnalysisResult:
        """Enhance batch results with metadata information."""
        if not self._current_metadata:
            return batch_result
            
        try:
            # Add tags from metadata
            metadata_tags = self._current_metadata.get("tags", [])
            if isinstance(metadata_tags, list):
                existing_tags = set(batch_result.tags)
                for tag in metadata_tags:
                    if isinstance(tag, str) and tag.lower() not in existing_tags:
                        batch_result.tags.append(tag)
                        existing_tags.add(tag.lower())
            
            # Add characters from metadata that weren't detected
            metadata_chars = self._current_metadata.get("characters", [])
            if isinstance(metadata_chars, list):
                existing_char_names = {c.name.lower() for c in batch_result.characters}
                for char in metadata_chars:
                    char_name = char.get("name") if isinstance(char, dict) else str(char)
                    if char_name and char_name.lower() not in existing_char_names:
                        # Add character from metadata
                        batch_result.characters.append(Character(
                            name=char_name,
                            appearances=[],  # Not detected in images
                            description=char.get("description", "") if isinstance(char, dict) else "",
                            role="From metadata",
                            confidence=0.5  # Lower confidence since not detected
                        ))
            
            # Update story summary with metadata synopsis if available
            synopsis = self._current_metadata.get("synopsis") or self._current_metadata.get("description")
            if synopsis and len(batch_result.story_summary) < 50:
                batch_result.story_summary = synopsis[:500]
                
            self.logger.info("Enhanced batch results with metadata")
            
        except Exception as e:
            self.logger.warning(f"Failed to enhance with metadata: {e}")
            
        return batch_result
            
    def _aggregate_batch_results(self, image_results: List[ImageAnalysisResult], folder_name: str) -> BatchAnalysisResult:
        """Aggregate individual image results into batch result."""
        try:
            # Collect all characters mentioned across images
            all_character_names = set()
            character_appearances = {}
            
            for result in image_results:
                for char_name in result.characters:
                    all_character_names.add(char_name)
                    if char_name not in character_appearances:
                        character_appearances[char_name] = []
                    character_appearances[char_name].append(result.page_number)
                    
            # Create Character objects
            characters = []
            for char_name in all_character_names:
                appearances = character_appearances[char_name]
                
                # Generate character description based on appearances
                description = f"Character appearing on page(s) {', '.join(map(str, appearances))}"
                
                # Determine role based on frequency of appearance
                if len(appearances) >= len(image_results) * 0.7:
                    role = "Main character"
                elif len(appearances) >= len(image_results) * 0.3:
                    role = "Supporting character"
                else:
                    role = "Minor character"
                    
                # Calculate confidence based on consistency
                confidence = min(len(appearances) / len(image_results), 1.0)
                
                characters.append(Character(
                    name=char_name,
                    appearances=appearances,
                    description=description,
                    role=role,
                    confidence=confidence
                ))
                
            # Generate story summary
            story_summary = self._generate_story_summary(image_results)
            
            # Determine content rating
            content_rating = self._determine_content_rating(image_results)
            
            # Aggregate tags
            all_tags = set()
            for result in image_results:
                all_tags.update(result.tags)
            tags = list(all_tags)
            
            return BatchAnalysisResult(
                folder_name=folder_name,
                images=image_results,
                characters=characters,
                story_summary=story_summary,
                content_rating=content_rating,
                tags=tags,
                total_processing_time_seconds=0.0  # Will be set by caller
            )
            
        except Exception as e:
            self.logger.error(f"Failed to aggregate batch results: {e}")
            return BatchAnalysisResult(
                folder_name=folder_name,
                images=image_results,
                characters=[],
                story_summary="Unable to generate story summary",
                content_rating=ContentRating.GENERAL,
                tags=[],
                total_processing_time_seconds=0.0
            )
            
    def _generate_story_summary(self, image_results: List[ImageAnalysisResult]) -> str:
        """Generate a story summary from image analysis results."""
        try:
            # Collect key information
            descriptions = [result.description for result in image_results if result.description]
            settings = list(set([result.setting for result in image_results if result.setting]))
            moods = list(set([result.mood for result in image_results if result.mood]))
            
            # Generate summary using the language model
            context = f"""
Based on analysis of {len(image_results)} comic panels, generate a brief story summary.

Panel descriptions:
{chr(10).join([f"Panel {i+1}: {desc}" for i, desc in enumerate(descriptions[:5])])}

Settings: {', '.join(settings[:3])}
Moods: {', '.join(moods[:3])}

Generate a 2-3 sentence story summary:
"""
            
            summary = self.model_manager.generate_text(
                context,
                max_tokens=150,
                temperature=0.7,
                stop=["\n\n", "Panel:", "Based on:"]
            )
            
            if summary and len(summary.strip()) > 10:
                return summary.strip()
            else:
                # Fallback summary
                return f"A comic story spanning {len(image_results)} panels, featuring various scenes in {', '.join(settings[:2]) if settings else 'different settings'}."
                
        except Exception as e:
            self.logger.warning(f"Failed to generate story summary: {e}")
            return f"A comic story with {len(image_results)} panels."
            
    def _determine_content_rating(self, image_results: List[ImageAnalysisResult]) -> ContentRating:
        """Determine content rating based on tags and descriptions."""
        try:
            # Collect all tags and descriptions
            all_text = []
            for result in image_results:
                all_text.extend(result.tags)
                all_text.append(result.description.lower())
                
            text_content = ' '.join(all_text).lower()
            
            # Check for adult content indicators
            adult_indicators = ['nsfw', 'adult', 'explicit', 'sexual', 'nude', 'erotic']
            if any(indicator in text_content for indicator in adult_indicators):
                return ContentRating.ADULT
                
            # Check for mature content indicators
            mature_indicators = ['violence', 'blood', 'mature', 'dark', 'intense', 'suggestive']
            if any(indicator in text_content for indicator in mature_indicators):
                return ContentRating.MATURE
                
            # Check for teen content indicators
            teen_indicators = ['teen', 'romance', 'action', 'adventure', 'mild']
            if any(indicator in text_content for indicator in teen_indicators):
                return ContentRating.TEEN
                
            # Default to general
            return ContentRating.GENERAL
            
        except Exception as e:
            self.logger.warning(f"Failed to determine content rating: {e}")
            return ContentRating.GENERAL
            
    def get_supported_formats(self) -> List[str]:
        """Get list of supported image formats."""
        return ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff']
        
    def validate_image_batch(self, image_paths: List[Union[str, Path]]) -> Dict[str, Any]:
        """Validate a batch of images before processing."""
        try:
            valid_images = []
            invalid_images = []
            total_size_mb = 0
            
            supported_formats = self.get_supported_formats()
            
            for image_path in image_paths:
                path = Path(image_path)
                
                # Check if file exists
                if not path.exists():
                    invalid_images.append({"path": str(path), "reason": "File not found"})
                    continue
                    
                # Check file extension
                if path.suffix.lower() not in supported_formats:
                    invalid_images.append({"path": str(path), "reason": f"Unsupported format: {path.suffix}"})
                    continue
                    
                # Check file size
                size_mb = path.stat().st_size / (1024 * 1024)
                if size_mb > 50:  # 50MB limit per image
                    invalid_images.append({"path": str(path), "reason": f"File too large: {size_mb:.1f}MB"})
                    continue
                    
                # Try to open image
                try:
                    with Image.open(path) as img:
                        # Check image dimensions
                        if max(img.size) > 8192:  # 8K limit
                            invalid_images.append({"path": str(path), "reason": f"Image too large: {img.size}"})
                            continue
                            
                    valid_images.append(str(path))
                    total_size_mb += size_mb
                    
                except Exception as e:
                    invalid_images.append({"path": str(path), "reason": f"Cannot open image: {str(e)}"})
                    
            return {
                "valid_images": valid_images,
                "invalid_images": invalid_images,
                "total_valid": len(valid_images),
                "total_invalid": len(invalid_images),
                "total_size_mb": total_size_mb,
                "estimated_processing_time_seconds": len(valid_images) * 2.0,  # 2 seconds per image estimate
            }
            
        except Exception as e:
            self.logger.error(f"Batch validation failed: {e}")
            return {
                "valid_images": [],
                "invalid_images": [{"path": "unknown", "reason": f"Validation error: {str(e)}"}],
                "total_valid": 0,
                "total_invalid": len(image_paths),
                "total_size_mb": 0,
                "estimated_processing_time_seconds": 0,
            }