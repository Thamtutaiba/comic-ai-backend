#!/usr/bin/env python3
"""
CUDA FIX GUIDE - Theo hướng dẫn ChatGPT
Vấn đề: CUDA 13.1 + VS Insiders không tương thích
Giải pháp: CUDA 12.5 + VS Build Tools 2022
"""

print("🔧 HƯỚNG DẪN FIX CUDA CHO llama-cpp-python")
print("=" * 60)
print()

print("📋 TÌNH TRẠNG HIỆN TẠI:")
print("✅ Python 3.12.9 (đúng)")
print("✅ CUDA 13.1 (có nhưng không tương thích)")
print("❌ llama-cpp-python CPU-only (cần CUDA)")
print("❌ Visual Studio Insiders (cần Build Tools 2022)")
print()

print("🎯 CẦN LÀM:")
print("1. Tải CUDA 12.5 (song song với 13.1 - không sao)")
print("2. Cài Visual Studio Build Tools 2022")
print("3. Cài llama-cpp-python với CUDA 12.5")
print()

print("📥 DOWNLOAD LINKS:")
print("CUDA 12.5:")
print("https://developer.nvidia.com/cuda-12-5-0-download-archive")
print("Chọn: Windows > x86_64 > exe (network)")
print()

print("Visual Studio Build Tools 2022:")
print("https://visualstudio.microsoft.com/downloads/#build-tools-for-visual-studio-2022")
print("Chọn workload: 'C++ build tools'")
print()

print("🔄 SAU KHI CÀI XONG:")
print("1. Restart PowerShell")
print("2. Activate venv312")
print("3. Chạy lệnh:")
print("   pip uninstall llama-cpp-python -y")
print("   $env:CMAKE_ARGS='-DGGML_CUDA=on'")
print("   pip install llama-cpp-python --force-reinstall --no-cache-dir")
print()

print("⚡ KẾT QUẢ MONG ĐỢI:")
print("- CUDA available: True")
print("- GPU support: True")
print("- BakLLaVA chạy trên GPU (nhanh 5-10x)")
print()

print("💡 LƯU Ý:")
print("- CUDA 12.5 và 13.1 có thể cùng tồn tại")
print("- Chỉ cần PATH trỏ đúng CUDA 12.5 khi build")
print("- VS Build Tools 2022 ổn định hơn Insiders")