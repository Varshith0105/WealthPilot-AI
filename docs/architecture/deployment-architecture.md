# Deployment Architecture

![WealthPilot AI Deployment Architecture](diagrams/deployment-architecture.png)

[Open Editable Draw.io Diagram](diagrams/deployment-architecture.drawio) | [View Scalable SVG](diagrams/deployment-architecture.svg)

---

## Containerized Topology (`docker-compose.yml`)

| Service | Image / Build | Port Mapping | Health Check | Persistence |
|---|---|---|---|---|
| `postgres` | `postgres:16-alpine` | `5432:5432` | `pg_isready -U wealthpilot` | `pgdata:/var/lib/postgresql/data` |
| `backend` | `Dockerfile` (`python:3.12-slim`) | `8000:8000` | `curl -f http://localhost:8000/api/health` | Connects to `postgres:5432` |
| `frontend` | `frontend/Dockerfile` (Nginx) | `3000:80` | Depends on `backend` healthy | Static Vite bundle + `/api` proxy |

---

## Local Development Topology

- **Backend**: `.\.venv\Scripts\uvicorn.exe wealthpilot.main:app --reload --port 8000` using SQLite WAL (`sqlite:///./data/wealthpilot.db`).
- **Frontend**: `cd frontend && npm.cmd run dev` (Vite dev server on `http://localhost:5173`, proxying `/api/*` to `http://127.0.0.1:8000`).

> **Note**: Docker Compose configuration (`docker-compose.yml`, `Dockerfile`, `frontend/Dockerfile`) was inspected, while container runtime execution was not verified in this host environment because the Docker Desktop daemon was not running.
