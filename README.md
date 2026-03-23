# PC Backend AI System

GPU-accelerated AI processing backend for ComicReaderApp.

## Setup

1. Create virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Run the server:
```bash
python -m app.main
```

## Configuration

The server can be configured via environment variables or config file:
- `PORT`: Server port (default: 8888)
- `HOST`: Server host (default: 0.0.0.0)
- `LOG_LEVEL`: Logging level (default: INFO)

## API Endpoints

- `GET /health`: Health check endpoint
- `GET /api/status`: Backend status and capabilities