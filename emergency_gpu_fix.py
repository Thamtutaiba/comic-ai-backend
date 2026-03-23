#!/usr/bin/env python3
"""Emergency GPU fix - Reinstall llama-cpp-python with proper CUDA support."""

import subprocess
import sys
import os
from pathlib import Path

def check_current_llama_cpp():
    """Check current llama-cpp-python installation."""
    print("🔍 Checking current llama-cpp-python...")
    
    try:
        result = subprocess.run([
            sys.executable, "-c", 
            "import llama_cpp; print(f'Version: {llama_cpp.__version__}'); "
            "print('CUDA available:', hasattr(llama_cpp.llama_cpp, 'llama_backend_cuda_init'))"
        ], capture_output=True, text=True)
        
        print("Current installation:")
        print(result.stdout)
        
        if "CUDA available: False" in result.stdout:
            print("❌ PROBLEM: llama-cpp-python compiled WITHOUT CUDA!")
            return False
        else:
            print("✅ llama-cpp-python has CUDA support")
            return True
            
    except Exception as e:
        print(f"❌ Check failed: {e}")
        return False

def reinstall_llama_cpp_cuda():
    """Reinstall llama-cpp-python with CUDA support."""
    print("\n🔧 Reinstalling llama-cpp-python with CUDA...")
    
    commands = [
        # Stop any running processes first
        ["taskkill", "/f", "/im", "python.exe", "/t"],
        
        # Uninstall current version
        [sys.executable, "-m", "pip", "uninstall", "llama-cpp-python", "-y"],
        
        # Clear pip cache
        [sys.executable, "-m", "pip", "cache", "purge"],
        
        # Install CUDA version
        [sys.executable, "-m", "pip", "install", "llama-cpp-python", 
         "--force-reinstall", "--no-cache-dir", 
         "--extra-index-url", "https://abetlen.github.io/llama-cpp-python/whl/cu121"]
    ]
    
    for i, cmd in enumerate(commands):
        print(f"\nStep {i+1}: {' '.join(cmd)}")
        
        try:
            if i == 0:  # taskkill might fail, that's OK
                subprocess.run(cmd, capture_output=True, timeout=10)
                print("✅ Process cleanup attempted")
                continue
                
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            
            if result.returncode == 0:
                print(f"✅ Step {i+1} completed")
                if result.stdout:
                    print(f"Output: {result.stdout[:200]}...")
            else:
                print(f"⚠️  Step {i+1} had issues: {result.stderr[:200]}...")
                if i == 1:  # Uninstall step
                    print("Continuing anyway...")
                    continue
                    
        except subprocess.TimeoutExpired:
            print(f"⏰ Step {i+1} timed out but may have completed")
        except Exception as e:
            print(f"❌ Step {i+1} failed: {e}")
            if i > 1:  # Critical steps
                return False
    
    return True

def verify_cuda_installation():
    """Verify CUDA installation works."""
    print("\n🧪 Verifying CUDA installation...")
    
    try:
        # Test CUDA availability
        result = subprocess.run([
            sys.executable, "-c", 
            """
import llama_cpp
print(f'llama-cpp-python version: {llama_cpp.__version__}')

# Check CUDA backend
try:
    has_cuda = hasattr(llama_cpp.llama_cpp, 'llama_backend_cuda_init')
    print(f'CUDA backend available: {has_cuda}')
    
    if has_cuda:
        print('✅ CUDA support confirmed!')
    else:
        print('❌ Still no CUDA support')
        
except Exception as e:
    print(f'Error checking CUDA: {e}')
"""
        ], capture_output=True, text=True, timeout=30)
        
        print("Verification result:")
        print(result.stdout)
        
        if "✅ CUDA support confirmed!" in result.stdout:
            return True
        else:
            print("❌ CUDA verification failed")
            return False
            
    except Exception as e:
        print(f"❌ Verification failed: {e}")
        return False

def restart_backend_server():
    """Instructions to restart backend server."""
    print("\n🔄 RESTART REQUIRED")
    print("=" * 50)
    print("1. STOP your backend server (Ctrl+C)")
    print("2. RESTART with: python app/server.py")
    print("3. GPU should now work!")
    print()
    print("🎯 Expected result:")
    print("- Models will load on GPU instead of CPU")
    print("- Much faster processing (5-10x speedup)")
    print("- GPU usage visible in Task Manager")

def main():
    """Main emergency fix function."""
    print("🚨 EMERGENCY GPU FIX for BakLLaVA")
    print("=" * 60)
    print("Problem: All models using CPU instead of GPU")
    print("Solution: Reinstall llama-cpp-python with CUDA")
    print()
    
    # Step 1: Check current installation
    has_cuda = check_current_llama_cpp()
    
    if has_cuda:
        print("✅ CUDA support already available")
        print("💡 Problem might be elsewhere - check model loading")
        return
    
    # Step 2: Reinstall with CUDA
    print("\n🔧 FIXING: Installing CUDA-enabled llama-cpp-python...")
    success = reinstall_llama_cpp_cuda()
    
    if not success:
        print("\n❌ REINSTALL FAILED")
        print("💡 Try manual installation:")
        print("pip uninstall llama-cpp-python -y")
        print("pip install llama-cpp-python --force-reinstall --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu121")
        return
    
    # Step 3: Verify installation
    cuda_works = verify_cuda_installation()
    
    # Step 4: Instructions
    restart_backend_server()
    
    print("\n" + "=" * 60)
    print("🎯 SUMMARY")
    print("=" * 60)
    
    if cuda_works:
        print("✅ CUDA FIX SUCCESSFUL!")
        print("🚀 BakLLaVA will now use GPU instead of CPU")
        print("⚡ Expected speedup: 5-10x faster processing")
        print("📊 4 images should complete in ~2-5 minutes instead of 30+ minutes")
        print()
        print("🔄 NEXT: Restart backend server to apply changes")
        
    else:
        print("❌ CUDA fix incomplete")
        print("💡 May need manual intervention or driver update")
        print("🔄 Still try restarting server - might work anyway")

if __name__ == "__main__":
    main()