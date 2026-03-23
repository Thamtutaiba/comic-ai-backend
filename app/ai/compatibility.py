"""Model compatibility validation module."""

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List, Dict, Any
import json

logger = logging.getLogger(__name__)


@dataclass
class CompatibilityResult:
    """Result of model compatibility validation."""
    is_compatible: bool
    error_message: Optional[str] = None
    warnings: List[str] = None
    model_family: Optional[str] = None
    detected_quantization: Optional[str] = None
    has_projector: bool = False
    tokenizer_compatible: bool = True
    embedding_dim_valid: bool = True
    
    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []


class ModelCompatibilityValidator:
    """Validates AI model compatibility and format."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Known model families and their characteristics
        self.known_families = {
            "llama": {
                "file_extensions": [".gguf", ".bin"],
                "expected_vocab_sizes": [32000, 32768, 128256],
                "embedding_dims": [4096, 5120, 8192],
                "supports_vision": False,
            },
            "llava": {
                "file_extensions": [".gguf", ".bin"],
                "expected_vocab_sizes": [32000, 32768, 128256],
                "embedding_dims": [4096, 5120, 8192],
                "supports_vision": True,
                "requires_projector": True,
            },
            "minicpm-v": {
                "file_extensions": [".gguf", ".bin"],
                "expected_vocab_sizes": [32000, 32768, 128256, 122753],
                "embedding_dims": [2304, 4096, 5120, 8192],
                "supports_vision": True,
                "requires_projector": False,  # MiniCPM-V has built-in vision
            },
            "clip": {
                "file_extensions": [".gguf", ".bin", ".safetensors"],
                "embedding_dims": [512, 768, 1024],
                "supports_vision": True,
            }
        }
        
        # Known quantization formats
        self.quantization_formats = {
            "Q4_K_M": {"bits": 4, "description": "4-bit mixed quantization"},
            "Q5_K_M": {"bits": 5, "description": "5-bit mixed quantization"},
            "Q8_0": {"bits": 8, "description": "8-bit quantization"},
            "F16": {"bits": 16, "description": "16-bit float"},
            "F32": {"bits": 32, "description": "32-bit float"},
        }
        
    def validate_model(self, model_info) -> CompatibilityResult:
        """Validate model compatibility comprehensively."""
        from .model_manager import ModelInfo, ModelType
        
        result = CompatibilityResult(is_compatible=True)
        
        try:
            # Step 1: Verify model file exists and is accessible
            if not self._check_file_exists(model_info.path):
                result.is_compatible = False
                result.error_message = f"Model file not found: {model_info.path}"
                return result
                
            # Step 2: Verify model family compatibility
            family_check = self._check_model_family(model_info)
            if not family_check["valid"]:
                result.is_compatible = False
                result.error_message = family_check["error"]
                return result
            else:
                result.model_family = family_check["family"]
                result.warnings.extend(family_check.get("warnings", []))
                
            # Step 3: Validate projector format for LLaVA
            if model_info.model_type == ModelType.LLAVA and model_info.vision_enabled:
                projector_check = self._validate_projector_format(model_info)
                if not projector_check["valid"]:
                    result.is_compatible = False
                    result.error_message = projector_check["error"]
                    return result
                else:
                    result.has_projector = True
                    result.warnings.extend(projector_check.get("warnings", []))
                    
            # Step 4: Check tokenizer and embedding dimensions
            tokenizer_check = self._check_tokenizer_compatibility(model_info)
            result.tokenizer_compatible = tokenizer_check["valid"]
            if not tokenizer_check["valid"]:
                result.warnings.append(f"Tokenizer issue: {tokenizer_check['warning']}")
                
            embedding_check = self._check_embedding_dimensions(model_info)
            result.embedding_dim_valid = embedding_check["valid"]
            if not embedding_check["valid"]:
                result.warnings.append(f"Embedding dimension issue: {embedding_check['warning']}")
                
            # Step 5: Validate quantization format
            quant_check = self._validate_quantization(model_info.quantization)
            if not quant_check["valid"]:
                result.warnings.append(f"Unknown quantization format: {model_info.quantization}")
            else:
                result.detected_quantization = model_info.quantization
                
            # Step 6: Perform basic file format validation
            format_check = self._validate_file_format(model_info.path)
            if not format_check["valid"]:
                result.warnings.append(f"File format issue: {format_check['warning']}")
                
            self.logger.info(f"Model compatibility check completed: {result.is_compatible}")
            if result.warnings:
                self.logger.warning(f"Compatibility warnings: {result.warnings}")
                
            return result
            
        except Exception as e:
            self.logger.error(f"Model compatibility validation failed: {e}")
            result.is_compatible = False
            result.error_message = f"Validation error: {str(e)}"
            return result
            
    def _check_file_exists(self, file_path: str) -> bool:
        """Check if model file exists and is readable."""
        try:
            path = Path(file_path)
            if not path.exists():
                return False
            if not path.is_file():
                return False
            if not os.access(path, os.R_OK):
                return False
            if path.stat().st_size == 0:
                return False
            return True
        except Exception as e:
            self.logger.warning(f"File existence check failed: {e}")
            return False
            
    def _check_model_family(self, model_info) -> Dict[str, Any]:
        """Check if model belongs to a known family."""
        from .model_manager import ModelType
        
        try:
            model_path = Path(model_info.path)
            file_extension = model_path.suffix.lower()
            
            # Map model type to family
            type_to_family = {
                ModelType.LLAMA: "llama",
                ModelType.LLAVA: "llava", 
                ModelType.MINICPM_V: "minicpm-v",
                ModelType.CLIP: "clip",
            }
            
            expected_family = type_to_family.get(model_info.model_type)
            if not expected_family:
                return {
                    "valid": False,
                    "error": f"Unknown model type: {model_info.model_type}"
                }
                
            family_info = self.known_families.get(expected_family)
            if not family_info:
                return {
                    "valid": False,
                    "error": f"Unsupported model family: {expected_family}"
                }
                
            # Check file extension
            if file_extension not in family_info["file_extensions"]:
                return {
                    "valid": False,
                    "error": f"Unsupported file extension {file_extension} for {expected_family} models"
                }
                
            # Check vision support requirements
            if model_info.vision_enabled and not family_info.get("supports_vision", False):
                return {
                    "valid": False,
                    "error": f"Model family {expected_family} does not support vision"
                }
                
            warnings = []
            
            # Check if projector is required but missing
            if (family_info.get("requires_projector", False) and 
                model_info.vision_enabled and 
                not model_info.projector_path):
                warnings.append(f"Vision enabled but no projector path provided for {expected_family}")
                
            return {
                "valid": True,
                "family": expected_family,
                "warnings": warnings,
            }
            
        except Exception as e:
            return {
                "valid": False,
                "error": f"Model family check failed: {str(e)}"
            }
            
    def _validate_projector_format(self, model_info) -> Dict[str, Any]:
        """Validate projector format for LLaVA models."""
        try:
            if not model_info.projector_path:
                return {
                    "valid": False,
                    "error": "LLaVA model requires projector path for vision support"
                }
                
            projector_path = Path(model_info.projector_path)
            
            # Check if projector file exists
            if not projector_path.exists():
                return {
                    "valid": False,
                    "error": f"Projector file not found: {model_info.projector_path}"
                }
                
            # Check projector file extension
            valid_extensions = [".gguf", ".bin", ".safetensors"]
            if projector_path.suffix.lower() not in valid_extensions:
                return {
                    "valid": False,
                    "error": f"Invalid projector file extension: {projector_path.suffix}"
                }
                
            # Basic file size check (projectors are typically smaller than main models)
            file_size_mb = projector_path.stat().st_size / (1024 * 1024)
            if file_size_mb > 2048:  # 2GB seems too large for a projector
                return {
                    "valid": True,
                    "warnings": [f"Projector file seems large ({file_size_mb:.1f}MB)"]
                }
                
            return {"valid": True}
            
        except Exception as e:
            return {
                "valid": False,
                "error": f"Projector validation failed: {str(e)}"
            }
            
    def _check_tokenizer_compatibility(self, model_info) -> Dict[str, Any]:
        """Check tokenizer compatibility."""
        try:
            # If tokenizer path is provided, check it exists
            if model_info.tokenizer_path:
                tokenizer_path = Path(model_info.tokenizer_path)
                if not tokenizer_path.exists():
                    return {
                        "valid": False,
                        "warning": f"Tokenizer file not found: {model_info.tokenizer_path}"
                    }
                    
            # Check vocab size if provided
            if model_info.vocab_size:
                from .model_manager import ModelType
                
                type_to_family = {
                    ModelType.LLAMA: "llama",
                    ModelType.LLAVA: "llava",
                    ModelType.MINICPM_V: "minicpm-v",
                    ModelType.CLIP: "clip",
                }
                
                family = type_to_family.get(model_info.model_type)
                if family and family in self.known_families:
                    expected_sizes = self.known_families[family].get("expected_vocab_sizes", [])
                    if expected_sizes and model_info.vocab_size not in expected_sizes:
                        return {
                            "valid": True,  # Warning, not error
                            "warning": f"Unusual vocab size {model_info.vocab_size}, expected one of {expected_sizes}"
                        }
                        
            return {"valid": True}
            
        except Exception as e:
            return {
                "valid": False,
                "warning": f"Tokenizer check failed: {str(e)}"
            }
            
    def _check_embedding_dimensions(self, model_info) -> Dict[str, Any]:
        """Check embedding dimensions."""
        try:
            if not model_info.embedding_dim:
                return {"valid": True}  # No dimension specified, assume OK
                
            from .model_manager import ModelType
            
            type_to_family = {
                ModelType.LLAMA: "llama",
                ModelType.LLAVA: "llava",
                ModelType.MINICPM_V: "minicpm-v",
                ModelType.CLIP: "clip",
            }
            
            family = type_to_family.get(model_info.model_type)
            if family and family in self.known_families:
                expected_dims = self.known_families[family].get("embedding_dims", [])
                if expected_dims and model_info.embedding_dim not in expected_dims:
                    return {
                        "valid": True,  # Warning, not error
                        "warning": f"Unusual embedding dimension {model_info.embedding_dim}, expected one of {expected_dims}"
                    }
                    
            return {"valid": True}
            
        except Exception as e:
            return {
                "valid": False,
                "warning": f"Embedding dimension check failed: {str(e)}"
            }
            
    def _validate_quantization(self, quantization: str) -> Dict[str, Any]:
        """Validate quantization format."""
        try:
            if quantization in self.quantization_formats:
                return {
                    "valid": True,
                    "info": self.quantization_formats[quantization]
                }
            else:
                return {
                    "valid": False,
                    "warning": f"Unknown quantization format: {quantization}"
                }
                
        except Exception as e:
            return {
                "valid": False,
                "warning": f"Quantization validation failed: {str(e)}"
            }
            
    def _validate_file_format(self, file_path: str) -> Dict[str, Any]:
        """Perform basic file format validation."""
        try:
            path = Path(file_path)
            
            # Check file size is reasonable
            file_size_mb = path.stat().st_size / (1024 * 1024)
            
            if file_size_mb < 100:  # Less than 100MB seems too small for a language model
                return {
                    "valid": True,
                    "warning": f"Model file seems small ({file_size_mb:.1f}MB)"
                }
                
            if file_size_mb > 50000:  # More than 50GB seems too large
                return {
                    "valid": True,
                    "warning": f"Model file seems very large ({file_size_mb:.1f}MB)"
                }
                
            # Try to read first few bytes to check if it's a valid file
            try:
                with open(path, 'rb') as f:
                    header = f.read(16)
                    if len(header) < 16:
                        return {
                            "valid": True,
                            "warning": "Model file seems truncated"
                        }
                        
                    # Check for common model file signatures
                    if path.suffix.lower() == '.gguf':
                        # GGUF files should start with "GGUF"
                        if not header.startswith(b'GGUF'):
                            return {
                                "valid": True,
                                "warning": "GGUF file doesn't have expected header"
                            }
                            
            except Exception as e:
                return {
                    "valid": True,
                    "warning": f"Could not read file header: {str(e)}"
                }
                
            return {"valid": True}
            
        except Exception as e:
            return {
                "valid": False,
                "warning": f"File format validation failed: {str(e)}"
            }
            
    def get_model_info_from_file(self, file_path: str) -> Optional[Dict[str, Any]]:
        """Extract model information from file (if possible)."""
        try:
            path = Path(file_path)
            
            info = {
                "file_path": str(path),
                "file_size_mb": path.stat().st_size / (1024 * 1024),
                "file_extension": path.suffix.lower(),
            }
            
            # Try to extract more info based on file type
            if path.suffix.lower() == '.gguf':
                # For GGUF files, we could potentially read metadata
                # This would require implementing GGUF format parsing
                info["format"] = "GGUF"
                
            elif path.suffix.lower() in ['.bin', '.safetensors']:
                info["format"] = path.suffix.lower()[1:]  # Remove the dot
                
            # Try to infer model type from filename
            filename_lower = path.name.lower()
            if 'llava' in filename_lower:
                info["likely_type"] = "llava"
            elif 'clip' in filename_lower:
                info["likely_type"] = "clip"
            elif any(term in filename_lower for term in ['llama', 'alpaca', 'vicuna']):
                info["likely_type"] = "llama"
                
            # Try to infer quantization from filename
            for quant in self.quantization_formats:
                if quant.lower() in filename_lower:
                    info["likely_quantization"] = quant
                    break
                    
            return info
            
        except Exception as e:
            self.logger.warning(f"Could not extract model info from file: {e}")
            return None