# WhatsApp AI Bot Backend

Production-ready FastAPI backend for an AI-powered WhatsApp chatbot.

**Phase 1 (current):** Core application skeleton only -- FastAPI setup,
modular architecture, health check, CORS, logging, and centralized
error handling. No database, no AI model, and no WhatsApp Cloud API
integration yet. Those are planned for later phases.

## Tech Stack
- Python 3.12+, FastAPI, Uvicorn, Pydantic / pydantic-settings, python-dotenv, standard library `logging`

## Installation
​```bash
python3.12 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
​```

## Running the Server
​```bash
# Development
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Production
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
​```

- API base: `http://localhost:8000/`
- Health check: `http://localhost:8000/api/v1/health`
- Swagger docs: `http://localhost:8000/docs`