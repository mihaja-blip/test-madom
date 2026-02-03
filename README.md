# MaDoM - Malagasy Domain Manager

Production-grade ccTLD Registry System for managing domain names lifecycle.

## Features

- **IAM & Security**: Users, Roles (RBAC), JWT Auth, TOTP 2FA, IP Whitelisting
- **Registrars Management**: CRUD, EPP credentials, Certificates
- **Finance & Billing**: Prepaid model, Balance/Credit, Transactions, Price grids
- **Domain Lifecycle**: Create, Renew, Transfer, Delete, RGP, Status flags
- **Contact Management**: Unique handles, Unicode, Role assignment
- **DNS Infrastructure**: Hosts, Zone generation, DNSSEC
- **Audit & Reporting**: Full audit trail, Financial reports

## Tech Stack

### Backend
- Python 3.12, FastAPI, SQLAlchemy 2.x, PostgreSQL
- Alembic migrations, Redis, Celery

### Frontend
- React 18, TypeScript, Vite, TailwindCSS, shadcn/ui

### DevOps
- Docker, docker-compose, Nginx, Makefile

## Quick Start

```bash
# Clone and setup
git clone <repo>
cd madom

# Copy environment files
cp .env.example .env

# Start with Docker
make up

# Or start development
make dev
```

## Development Setup

### Prerequisites
- Docker & Docker Compose
- Python 3.12+
- Node.js 20+
- PostgreSQL 15+
- Redis 7+

### Backend Development
```bash
cd backend
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

### Frontend Development
```bash
cd frontend
npm install
npm run dev
```

## API Documentation

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- OpenAPI JSON: http://localhost:8000/openapi.json

## Project Structure

```
madom/
├── backend/           # FastAPI application
│   ├── app/
│   │   ├── api/       # API routes
│   │   ├── core/      # Config, security
│   │   ├── db/        # Database session
│   │   ├── models/    # SQLAlchemy models
│   │   ├── schemas/   # Pydantic schemas
│   │   ├── services/  # Business logic
│   │   └── tasks/     # Celery tasks
│   ├── alembic/       # Migrations
│   └── tests/         # Unit tests
├── frontend/          # React application
│   └── src/
│       ├── components/
│       ├── pages/
│       ├── api/
│       └── contexts/
├── docker/            # Docker configs
├── docs/              # Documentation
└── scripts/           # Utility scripts
```

## Environment Variables

See `.env.example` for all configuration options.

## License

Proprietary - All rights reserved
