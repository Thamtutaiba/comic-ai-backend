"""Unit tests for AI model management functionality."""

import pytest
import tempfile
import os
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any

from app.ai.model_manager import ModelManager, ModelInfo, ModelType, ModelStatus
from app.ai.compatibility import ModelCompatibilityValidator, CompatibilityResult
from app.ai.memory_monitor import MemoryMonitor, MemoryInfo
from app.hardware.fallback import BackendConfig, BackendType


class TestModelCompatibilityValidator:
    """Test model compatibility validation."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.validator = ModelCompatibilityValidator()
        
    def test_validate_model_file_not_found(self):
        """Test validation fails when model file doesn't exist."""
        model_info = ModelInfo(
            name="test_model",
            model_type=ModelType.LLAMA,
            path="/nonexistent/model.gguf",
            quantization="Q4_K_M",
            context_length=2048,
        )
        
        result = self.validator.validate_model(model_info)
        
        assert not result.is_compatible
        assert "not found" in result.error_message.lower()
        
    def test_validate_model_with_valid_file(self):
        """Test validation passes with valid model file."""
        # Create temporary model file
        with tempfile.NamedTemporaryFile(suffix=".gguf", delete=False) as tmp_file:
            tmp_file.write(b"GGUF" + b"x" * 1000)  # Mock GGUF header + some data
            tmp_path = tmp_file.name
            
        try:
            model_info = ModelInfo(
                name="test_model",
                model_type=ModelType.LLAMA,
                path=tmp_path,
                quantization="Q4_K_M",
                context_length=2048,
            )
            
            result = self.validator.validate_model(model_info)
            
            assert result.is_compatible
            assert result.model_family == "llama"
            assert result.detected_quantization == "Q4_K_M"
            
        finally:
            os.unlink(tmp_path)
            
    def test_validate_llava_model_without_projector(self):
        """Test LLaVA model validation fails without projector."""
        with tempfile.NamedTemporaryFile(suffix=".gguf", delete=False) as tmp_file:
            tmp_file.write(b"GGUF" + b"x" * 1000)
            tmp_path = tmp_file.name
            
        try:
            model_info = ModelInfo(
                name="test_llava",
                model_type=ModelType.LLAVA,
                path=tmp_path,
                quantization="Q4_K_M",
                context_length=2048,
                vision_enabled=True,
                # projector_path not provided
            )
            
            result = self.validator.validate_model(model_info)
            
            assert not result.is_compatible
            assert "projector" in result.error_message.lower()
            
        finally:
            os.unlink(tmp_path)
            
    def test_validate_llava_model_with_projector(self):
        """Test LLaVA model validation passes with projector."""
        # Create temporary model and projector files
        with tempfile.NamedTemporaryFile(suffix=".gguf", delete=False) as model_file:
            model_file.write(b"GGUF" + b"x" * 1000)
            model_path = model_file.name
            
        with tempfile.NamedTemporaryFile(suffix=".gguf", delete=False) as proj_file:
            proj_file.write(b"GGUF" + b"x" * 500)
            proj_path = proj_file.name
            
        try:
            model_info = ModelInfo(
                name="test_llava",
                model_type=ModelType.LLAVA,
                path=model_path,
                quantization="Q4_K_M",
                context_length=2048,
                vision_enabled=True,
                projector_path=proj_path,
            )
            
            result = self.validator.validate_model(model_info)
            
            assert result.is_compatible
            assert result.model_family == "llava"
            assert result.has_projector
            
        finally:
            os.unlink(model_path)
            os.unlink(proj_path)
            
    def test_validate_quantization_formats(self):
        """Test quantization format validation."""
        valid_formats = ["Q4_K_M", "Q5_K_M", "Q8_0", "F16", "F32"]
        invalid_formats = ["Q3_K", "INVALID", ""]
        
        for fmt in valid_formats:
            result = self.validator._validate_quantization(fmt)
            assert result["valid"], f"Format {fmt} should be valid"
            
        for fmt in invalid_formats:
            result = self.validator._validate_quantization(fmt)
            assert not result["valid"], f"Format {fmt} should be invalid"
            
    def test_get_model_info_from_file(self):
        """Test extracting model info from filename."""
        test_cases = [
            ("llava-7b-q4_k_m.gguf", {"likely_type": "llava", "likely_quantization": "Q4_K_M"}),
            ("llama-13b-q5_k_m.gguf", {"likely_type": "llama", "likely_quantization": "Q5_K_M"}),
            ("clip-vit-large.bin", {"likely_type": "clip"}),
        ]
        
        for filename, expected in test_cases:
            with tempfile.NamedTemporaryFile(suffix=Path(filename).suffix, delete=False) as tmp_file:
                tmp_file.write(b"x" * 1000)
                tmp_path = tmp_file.name
                
            # Rename to test filename
            test_path = Path(tmp_path).parent / filename
            os.rename(tmp_path, test_path)
            
            try:
                info = self.validator.get_model_info_from_file(str(test_path))
                
                assert info is not None
                for key, value in expected.items():
                    assert info.get(key) == value, f"Expected {key}={value}, got {info.get(key)}"
                    
            finally:
                os.unlink(test_path)


class TestMemoryMonitor:
    """Test memory monitoring functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.monitor = MemoryMonitor()
        
    def test_get_memory_info(self):
        """Test getting system memory information."""
        memory_info = self.monitor.get_memory_info()
        
        assert isinstance(memory_info, MemoryInfo)
        assert memory_info.total_mb > 0
        assert memory_info.available_mb >= 0
        assert memory_info.used_mb >= 0
        assert 0 <= memory_info.used_percent <= 100
        
    def test_check_memory_availability_sufficient(self):
        """Test memory availability check with sufficient memory."""
        # Request a small amount of memory (should be available)
        result = self.monitor.check_memory_availability(100)  # 100MB
        
        assert isinstance(result, dict)
        assert "sufficient" in result
        assert "required_mb" in result
        assert result["required_mb"] == 100
        
    def test_check_memory_availability_insufficient(self):
        """Test memory availability check with insufficient memory."""
        # Request an unreasonably large amount of memory
        result = self.monitor.check_memory_availability(1000000)  # 1TB
        
        assert isinstance(result, dict)
        assert "sufficient" in result
        assert not result["sufficient"]
        assert result["recommendation"] == "insufficient_memory"
        
    def test_get_memory_pressure(self):
        """Test memory pressure calculation."""
        pressure = self.monitor.get_memory_pressure()
        
        assert isinstance(pressure, dict)
        assert "system_pressure_level" in pressure
        assert pressure["system_pressure_level"] in ["low", "medium", "high", "critical", "unknown"]
        assert "system_used_percent" in pressure
        
    @patch('torch.cuda.is_available', return_value=True)
    @patch('torch.cuda.device_count', return_value=1)
    @patch('torch.cuda.memory_allocated', return_value=1024*1024*1024)  # 1GB
    @patch('torch.cuda.memory_reserved', return_value=2048*1024*1024)   # 2GB
    @patch('torch.cuda.get_device_properties')
    def test_get_gpu_memory_info_torch(self, mock_props, mock_reserved, mock_allocated, mock_count, mock_available):
        """Test GPU memory info using PyTorch."""
        # Mock device properties
        mock_device_props = Mock()
        mock_device_props.name = "Test GPU"
        mock_device_props.total_memory = 8 * 1024 * 1024 * 1024  # 8GB
        mock_props.return_value = mock_device_props
        
        gpu_info = self.monitor.get_gpu_memory_info(0)
        
        assert gpu_info is not None
        assert gpu_info["device_name"] == "Test GPU"
        assert gpu_info["memory_total_mb"] == 8192
        assert gpu_info["source"] == "torch"
        
    def test_cleanup_gpu_memory_no_torch(self):
        """Test GPU memory cleanup when PyTorch is not available."""
        with patch('torch.cuda.is_available', side_effect=ImportError):
            result = self.monitor.cleanup_gpu_memory()
            assert not result


class TestModelManager:
    """Test AI model manager functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.memory_monitor = Mock(spec=MemoryMonitor)
        self.model_manager = ModelManager(memory_monitor=self.memory_monitor)
        
        # Mock memory info
        self.memory_monitor.get_memory_info.return_value = MemoryInfo(
            total_mb=16384,
            available_mb=8192,
            used_mb=8192,
            used_percent=50.0,
            free_mb=8192,
        )
        
    def test_initial_state(self):
        """Test model manager initial state."""
        assert self.model_manager.get_model_status() == ModelStatus.NOT_LOADED
        assert self.model_manager.get_current_model_info() is None
        assert not self.model_manager.is_model_loaded()
        
    def test_set_backend_config(self):
        """Test setting backend configuration."""
        config = BackendConfig(
            backend_type=BackendType.CUDA,
            device_id=0,
            quantization="Q4_K_M",
            vision_enabled=True,
        )
        
        self.model_manager.set_backend_config(config)
        assert self.model_manager._backend_config == config
        
    def test_memory_requirement_estimation(self):
        """Test model memory requirement estimation."""
        # Test with parameter count
        model_info = ModelInfo(
            name="test_model",
            model_type=ModelType.LLAMA,
            path="/test/model.gguf",
            quantization="Q4_K_M",
            context_length=2048,
            parameter_count=7_000_000_000,  # 7B parameters
        )
        
        estimated_mb = self.model_manager._estimate_model_memory(model_info)
        
        # 7B parameters * 4 bits / 8 bits per byte / 1024^2 bytes per MB * 1.2 overhead
        expected_mb = int((7_000_000_000 * 4) // (8 * 1024 * 1024) * 1.2)
        assert estimated_mb == max(expected_mb, 1024)
        
        # Test without parameter count (should use default)
        model_info.parameter_count = None
        estimated_mb = self.model_manager._estimate_model_memory(model_info)
        assert estimated_mb == 4096  # Default for Q4_K_M
        
    def test_check_memory_requirements_sufficient(self):
        """Test memory requirements check with sufficient memory."""
        model_info = ModelInfo(
            name="test_model",
            model_type=ModelType.LLAMA,
            path="/test/model.gguf",
            quantization="Q4_K_M",
            context_length=2048,
        )
        
        # Mock sufficient memory
        self.memory_monitor.get_memory_info.return_value = MemoryInfo(
            total_mb=16384,
            available_mb=8192,
            used_mb=8192,
            used_percent=50.0,
            free_mb=8192,
        )
        
        result = self.model_manager._check_memory_requirements(model_info)
        assert result is True
        
    def test_check_memory_requirements_insufficient(self):
        """Test memory requirements check with insufficient memory."""
        model_info = ModelInfo(
            name="test_model",
            model_type=ModelType.LLAMA,
            path="/test/model.gguf",
            quantization="Q4_K_M",
            context_length=2048,
        )
        
        # Mock insufficient memory
        self.memory_monitor.get_memory_info.return_value = MemoryInfo(
            total_mb=4096,
            available_mb=1024,  # Less than required
            used_mb=3072,
            used_percent=75.0,
            free_mb=1024,
        )
        
        result = self.model_manager._check_memory_requirements(model_info)
        assert result is False
        
    @patch('llama_cpp.Llama')
    def test_load_model_instance_success(self, mock_llama_class):
        """Test successful model instance loading."""
        # Mock llama_cpp.Llama
        mock_model = Mock()
        mock_llama_class.return_value = mock_model
        
        model_info = ModelInfo(
            name="test_model",
            model_type=ModelType.LLAMA,
            path="/test/model.gguf",
            quantization="Q4_K_M",
            context_length=2048,
        )
        
        # Set CPU backend config
        config = BackendConfig(
            backend_type=BackendType.CPU,
            threads=4,
        )
        self.model_manager.set_backend_config(config)
        
        result = self.model_manager._load_model_instance(model_info)
        
        assert result == mock_model
        mock_llama_class.assert_called_once()
        
        # Check that CPU-specific parameters were set
        call_args = mock_llama_class.call_args[1]
        assert call_args["n_gpu_layers"] == 0
        assert call_args["n_threads"] == 4
        
    @patch('llama_cpp.Llama')
    def test_load_model_instance_cuda_backend(self, mock_llama_class):
        """Test model loading with CUDA backend."""
        mock_model = Mock()
        mock_llama_class.return_value = mock_model
        
        model_info = ModelInfo(
            name="test_model",
            model_type=ModelType.LLAMA,
            path="/test/model.gguf",
            quantization="Q4_K_M",
            context_length=2048,
        )
        
        # Set CUDA backend config
        config = BackendConfig(
            backend_type=BackendType.CUDA,
            device_id=0,
        )
        self.model_manager.set_backend_config(config)
        
        result = self.model_manager._load_model_instance(model_info)
        
        assert result == mock_model
        
        # Check that CUDA-specific parameters were set
        call_args = mock_llama_class.call_args[1]
        assert call_args["n_gpu_layers"] == -1
        assert call_args["main_gpu"] == 0
        
    @patch('llama_cpp.Llama')
    def test_load_llava_model_with_projector(self, mock_llama_class):
        """Test loading LLaVA model with projector."""
        mock_model = Mock()
        mock_llama_class.return_value = mock_model
        
        model_info = ModelInfo(
            name="test_llava",
            model_type=ModelType.LLAVA,
            path="/test/llava.gguf",
            quantization="Q4_K_M",
            context_length=2048,
            vision_enabled=True,
            projector_path="/test/projector.gguf",
        )
        
        result = self.model_manager._load_model_instance(model_info)
        
        assert result == mock_model
        
        # Check that projector path was set
        call_args = mock_llama_class.call_args[1]
        assert call_args["clip_model_path"] == "/test/projector.gguf"
        
    def test_load_model_import_error(self):
        """Test model loading when llama-cpp-python is not available."""
        # Mock the import to raise ImportError
        original_import = __builtins__['__import__']
        
        def mock_import(name, *args, **kwargs):
            if name == 'llama_cpp':
                raise ImportError("No module named 'llama_cpp'")
            return original_import(name, *args, **kwargs)
        
        with patch('builtins.__import__', side_effect=mock_import):
            model_info = ModelInfo(
                name="test_model",
                model_type=ModelType.LLAMA,
                path="/test/model.gguf",
                quantization="Q4_K_M",
                context_length=2048,
            )
            
            result = self.model_manager._load_model_instance(model_info)
            assert result is None
            
    @patch('llama_cpp.Llama')
    def test_perform_smoke_test_success(self, mock_llama_class):
        """Test successful smoke test."""
        mock_model = Mock()
        
        # Mock successful text generation
        mock_model.return_value = {
            "choices": [{"text": " world"}]
        }
        
        model_info = ModelInfo(
            name="test_model",
            model_type=ModelType.LLAMA,
            path="/test/model.gguf",
            quantization="Q4_K_M",
            context_length=2048,
        )
        
        result = self.model_manager._perform_smoke_test(mock_model, model_info)
        
        assert result is True
        mock_model.assert_called_once()
        
    @patch('llama_cpp.Llama')
    def test_perform_smoke_test_failure(self, mock_llama_class):
        """Test smoke test failure."""
        mock_model = Mock()
        
        # Mock failed text generation
        mock_model.return_value = {"choices": []}
        
        model_info = ModelInfo(
            name="test_model",
            model_type=ModelType.LLAMA,
            path="/test/model.gguf",
            quantization="Q4_K_M",
            context_length=2048,
        )
        
        result = self.model_manager._perform_smoke_test(mock_model, model_info)
        
        assert result is False
        
    def test_generate_text_no_model_loaded(self):
        """Test text generation when no model is loaded."""
        result = self.model_manager.generate_text("Hello")
        assert result is None
        
    @patch('llama_cpp.Llama')
    def test_generate_text_success(self, mock_llama_class):
        """Test successful text generation."""
        mock_model = Mock()
        mock_model.return_value = {
            "choices": [{"text": " world!"}]
        }
        
        # Set up loaded model state
        self.model_manager._current_model = mock_model
        self.model_manager._model_status = ModelStatus.LOADED
        
        result = self.model_manager.generate_text("Hello", max_tokens=50)
        
        assert result == " world!"
        mock_model.assert_called_once_with(
            "Hello",
            max_tokens=50,
            echo=False,
        )
        
    def test_analyze_image_no_model_loaded(self):
        """Test image analysis when no model is loaded."""
        result = self.model_manager.analyze_image("image_data")
        assert result is None
        
    def test_analyze_image_no_vision_support(self):
        """Test image analysis when model doesn't support vision."""
        # Set up loaded model without vision
        self.model_manager._current_model = Mock()
        self.model_manager._model_status = ModelStatus.LOADED
        self.model_manager._current_model_info = ModelInfo(
            name="test_model",
            model_type=ModelType.LLAMA,
            path="/test/model.gguf",
            quantization="Q4_K_M",
            context_length=2048,
            vision_enabled=False,
        )
        
        result = self.model_manager.analyze_image("image_data")
        assert result is None
        
    def test_get_memory_usage(self):
        """Test getting memory usage information."""
        # Set up loaded model
        self.model_manager._current_model = Mock()
        self.model_manager._model_status = ModelStatus.LOADED
        self.model_manager._current_model_info = ModelInfo(
            name="test_model",
            model_type=ModelType.LLAMA,
            path="/test/model.gguf",
            quantization="Q4_K_M",
            context_length=2048,
        )
        
        memory_usage = self.model_manager.get_memory_usage()
        
        assert isinstance(memory_usage, dict)
        assert memory_usage["model_loaded"] is True
        assert memory_usage["model_status"] == "loaded"
        assert memory_usage["model_name"] == "test_model"
        assert "system_memory_total_mb" in memory_usage
        
    def test_cleanup(self):
        """Test model manager cleanup."""
        # Set up loaded model
        mock_model = Mock()
        self.model_manager._current_model = mock_model
        self.model_manager._model_status = ModelStatus.LOADED
        
        self.model_manager.cleanup()
        
        assert self.model_manager._current_model is None
        assert self.model_manager._model_status == ModelStatus.NOT_LOADED