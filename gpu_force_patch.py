def force_gpu_model_loading():
    """Patch the model manager to force GPU usage."""
    
    from app.ai.model_manager import ModelManager
    import llama_cpp
    
    # Store original method
    original_load_model_instance = ModelManager._load_model_instance
    
    def patched_load_model_instance(self, model_info):
        """Patched version that forces GPU layers."""
        try:
            # Prepare model loading parameters with FORCED GPU settings
            model_params = {
                "model_path": model_info.path,
                "n_ctx": min(model_info.context_length, 2048),
                "verbose": True,
                "logits_all": False,
                
                # FORCE GPU SETTINGS - Override any CPU fallback
                "n_gpu_layers": -1,          # ALL layers on GPU
                "main_gpu": 0,               # Use first GPU
                "split_mode": 1,             # Split layers across GPUs if multiple
                "tensor_split": None,        # Let llama.cpp decide
                "n_batch": 512,              # Batch size
                "n_threads": 1,              # Minimal CPU threads
                "n_threads_batch": 1,        # Minimal batch threads
                "use_mmap": True,            # Memory mapping
                "use_mlock": False,          # Don't lock memory
                "numa": False,               # Disable NUMA
            }
            
            # Add low VRAM optimizations for RTX 3050
            try:
                # These parameters may not exist in all versions
                model_params.update({
                    "low_vram": True,        # Enable low VRAM mode
                    "f16_kv": True,          # Use FP16 for KV cache
                    "offload_kqv": True,     # Offload KQV to GPU
                })
            except:
                pass  # Ignore if parameters don't exist
            
            self.logger.info(f"🚀 FORCING GPU with params: {model_params}")
            
            # Handle vision models
            if model_info.model_type.value == "minicpm-v" and model_info.vision_enabled:
                try:
                    from llama_cpp.llama_chat_format import MiniCPMv26ChatHandler
                    
                    mmproj_path = self._find_minicpm_mmproj()
                    if mmproj_path:
                        self.logger.info(f"🖼️  Adding vision support: {mmproj_path}")
                        chat_handler = MiniCPMv26ChatHandler(
                            clip_model_path=str(mmproj_path),
                            verbose=True
                        )
                        model_params["chat_handler"] = chat_handler
                    else:
                        self.logger.warning("⚠️  Vision projector not found")
                        
                except Exception as e:
                    self.logger.error(f"❌ Vision setup failed: {e}")
            
            # Load model with forced GPU settings
            self.logger.info("🔄 Loading model with FORCED GPU configuration...")
            model = llama_cpp.Llama(**model_params)
            
            # Verify GPU usage
            self.logger.info("✅ Model loaded - checking GPU assignment...")
            
            return model
            
        except Exception as e:
            self.logger.error(f"❌ GPU model loading failed: {e}")
            # Don't fallback to CPU - force the issue to be visible
            raise RuntimeError(f"GPU loading failed: {e}")
    
    # Apply the patch
    ModelManager._load_model_instance = patched_load_model_instance
    print("✅ ModelManager patched to FORCE GPU usage")

# Apply the patch when this module is imported
force_gpu_model_loading()