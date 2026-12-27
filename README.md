# Tomato Live
A real-time food ordering and delivery backend built with FastAPI, PostgreSQL, Redis, and SQLAlchemy.
## Features
- User registration and login
- Order creation and retrieval
- Order status updates
- Rider location updates
- Rider delivery offers and acceptance
- Dispatch worker for delivery assignment
- Order tracking
- ETA support
- Payment webhook signature verification
- Evaluation actor creation
## Technology Stack
- Python
- FastAPI
- PostgreSQL
- Redis
- SQLAlchemy
- Alembic
- Pytest
- Docker Compose
## Setup
1. Install Python and Docker Desktop.
2. Install dependencies:
   pip install -r requirements.txt
3. Create your local environment file:
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   Configure valid secrets in .env. Do not commit this file.
4. Start PostgreSQL and Redis:
   docker compose up -d
5. Apply database migrations:
   alembic upgrade head
6. Start the API:
   uvicorn app.main:app --reload
7. Start the dispatch worker in another terminal:
   python -m app.worker
## API Documentation
When the API is running, visit:
http://127.0.0.1:8000/docs
## Health Check
http://127.0.0.1:8000/health
## Run Tests
pytest -q
## Security
- Keep .env private.
- Use strong, unique secrets.
- Never commit passwords, tokens, or API keys.
- Use a separate test database for automated tests.

