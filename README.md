# IndustrialOS AI

IndustrialOS AI is an AI-powered platform for industrial operations and sustainability. It is designed to help industrial organizations improve operational visibility, decision-making, and environmental performance.

## Initial Industry

The initial industry focus is **E-Mobility**, including the operational and sustainability needs of electric mobility manufacturers and their supply chains.

## Future Expansion

The platform is intended to expand into additional industrial sectors over time. Its modular design will let the product add industry-specific capabilities while reusing shared platform services.

## Planned Technology Stack

The planned stack includes Python for backend and AI services, FastAPI for the API, PostgreSQL for persistent data, and a modern JavaScript/TypeScript frontend. Specific frameworks and infrastructure choices will be confirmed as the product architecture evolves.

## Architecture

The initial system is planned as a **modular monolith**: a single deployable application organized into clear modules with defined responsibilities and boundaries. The backend application, AI engine, and sustainability engine are separated at the project level to support focused development while keeping early deployment and operations straightforward. Tenant-aware data and service boundaries will be considered from the start to support future multi-tenant SaaS development.

## Backend Foundation

The initial backend uses FastAPI and Uvicorn, with SQLAlchemy 2.x and psycopg 3 for PostgreSQL access. Pydantic Settings reads application configuration from environment variables. API modules, core configuration, database infrastructure, and tests are kept in separate areas of `backend/app` and `backend/tests`.

### Environment Configuration

Copy the example configuration before starting the services:

```bash
cp .env.example .env
```

The example values are for local development only. Replace the database password and `API_SECRET_KEY` with secure values before production use. The `.env` file is ignored by Git.

Database settings are supplied as separate `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` values. SQLAlchemy builds the connection URL from these fields with `URL.create()`, so passwords do not need to be manually URL-escaped. Local development uses `localhost`; Docker Compose sets the backend host to `db` and its port to `5432`.

### Start with Docker Compose

Docker Compose starts the backend and PostgreSQL. The database uses a persistent named volume, and the backend waits until PostgreSQL passes its healthcheck.

```bash
docker compose up --build
```

Open the API at <http://localhost:8000/>. Interactive API documentation is available at <http://localhost:8000/docs>.

To stop the services while retaining database data:

```bash
docker compose down
```

To follow service logs:

```bash
docker compose logs -f
```

### Run the Backend Locally

Create a Python virtual environment, install the pinned backend dependencies, and start Uvicorn:

```bash
python -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
```

With PostgreSQL available at the host and port configured in `.env`, load the environment and start the API:

```bash
source backend/.venv/bin/activate
set -a
source .env
set +a
cd backend
uvicorn app.main:app --reload --host "$API_HOST" --port "$API_PORT"
```

### API Endpoints

- `GET /` identifies the project.
- `GET /health` reports application status.
- `GET /health/db` checks PostgreSQL connectivity and returns HTTP 503 when the database is unavailable.

### Run Tests

Install the backend dependencies as shown above, then run the test suite from the repository root:

```bash
PYTHONPATH=backend backend/.venv/bin/python -m pytest backend/tests
```

The database health endpoint tests use a dependency override, so tests do not require a running PostgreSQL instance.
