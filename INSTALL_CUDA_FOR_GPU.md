# Hướng dẫn cài đặt CUDA để sử dụng GPU cho AI

## Vấn đề hiện tại
- GPU: RTX 3050 Laptop (4GB VRAM) ✅ Phát hiện được
- NVIDIA Driver: 591.59 ✅ Đã cài
- CUDA Toolkit 13.1: ✅ ĐÃ CÀI
- llama-cpp-python: ❌ Đang chạy trên CPU

## Nguyên nhân không build được CUDA
- Python 3.13 quá mới - không có pre-built wheel với CUDA
- Visual Studio 2026 Insiders quá mới - CUDA 13.1 chưa có toolset cho nó

## Giải pháp: Cài Python 3.12 và dùng pre-built CUDA wheel

### Bước 1: Tải Python 3.12
1. Truy cập: https://www.python.org/downloads/release/python-3129/
2. Tải "Windows installer (64-bit)"
3. Cài đặt, CHỌN "Add to PATH"

### Bước 2: Tạo virtual environment với Python 3.12
```powershell
cd D:\1\pc-backend
py -3.12 -m venv venv312
.\venv312\Scripts\Activate.ps1
```

### Bước 3: Cài dependencies
```powershell
pip install -r requirements.txt
```

### Bước 4: Cài llama-cpp-python với CUDA
```powershell
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu121
```

### Bước 5: Khởi động backend
```powershell
.\venv312\Scripts\Activate.ps1
python -m app.server
```

## Kiểm tra GPU đang được sử dụng
Khi model load, bạn sẽ thấy log như:
```
offloading 32 layers to GPU
using CUDA for compute
```

Nếu thấy "using CPU" = vẫn chưa đúng.

## Lưu ý cho RTX 3050 (4GB VRAM)
- Có thể chạy model Q4_K_M (khoảng 4GB)
- Vision model có thể bị giới hạn do VRAM
- Nếu gặp lỗi "out of memory", giảm context_length xuống 1024

## Thay thế: Dùng Python 3.11/3.12
Nếu không muốn cài CUDA Toolkit, có thể:
1. Cài Python 3.11 hoặc 3.12
2. Tạo virtual environment mới
3. Dùng pre-built wheel có sẵn CUDA support:
```powershell
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu121
```
