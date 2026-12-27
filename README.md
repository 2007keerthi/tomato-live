# Tomato Live
A real-time food ordering and delivery backend built with FastAPI, PostgreSQL, Redis, and SQLAlchemy.
## Live Deployment
- API: https://tomato-live-sxmh.onrender.com
- API Documentation: https://tomato-live-sxmh.onrender.com/docs
- Health Check: https://tomato-live-sxmh.onrender.com/health
## Features
- User registration and login
- Order creation and retrieval
- Order status updates
- Rider location updates
- Rider delivery offers and acceptance
- Asynchronous dispatch worker
- Nearby rider search using Redis GEO
- Order tracking using Server-Sent Events (SSE)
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
   Copy-Item .env.example .env
   Configure valid secrets in .env. Never commit this file.
4. Start PostgreSQL and Redis:
   docker compose up -d
5. Apply database migrations:
   alembic upgrade head
6. Start the API:
   uvicorn app.main:app --reload
7. Start the dispatch worker in another terminal:
   python -m app.worker
## Test Logins
No default test credentials are included.
Create test accounts using the registration endpoints:
- POST /api/auth/register
- POST /api/auth/login
Use the returned authentication token for protected endpoints.
## Feature Status
| Feature | Status |
|---|---|
| Authentication | Implemented |
| Order management | Implemented |
| Rider location updates | Implemented |
| Async dispatch worker | Implemented |
| Rider offers and acceptance | Implemented |
| Capacity and duplicate assignment checks | Implemented |
| Live tracking using SSE | Implemented |
| ETA support | Implemented |
| Payment webhook verification | Implemented |
| Automated tests | 53 passed locally |
## AI Usage Log
AI tools used during development:
- ChatGPT: planning, architecture discussions, debugging assistance, documentation, and code explanations.
- Cursor: coding assistance and development workflow.
The project was reviewed and tested by the developer, who is responsible for understanding the submitted implementation.
## API Documentation
When running locally:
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
