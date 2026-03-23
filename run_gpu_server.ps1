$env:CUDA_PATH = "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v13.1"
Write-Host "✅ Fixed CUDA_PATH to point to v13.1"
python -m app.server
