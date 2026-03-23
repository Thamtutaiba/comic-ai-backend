# Memory check bypass patch
def patch_memory_check():
    from app.ai.model_manager import ModelManager
    
    original_check = ModelManager._check_memory_requirements
    
    def bypassed_check(self, model_info):
        if (self._backend_config and 
            self._backend_config.backend_type.value == "cuda"):
            self.logger.info("🚀 GPU memory check bypassed")
            return True
        return original_check(self, model_info)
    
    ModelManager._check_memory_requirements = bypassed_check

patch_memory_check()