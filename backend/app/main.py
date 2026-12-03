"""FastAPI application entry point."""

from fastapi import FastAPI

from app.modules.health import router as health_router

app = FastAPI(title="IndustrialOS AI", version="0.1.0")
app.include_router(health_router)


@app.get("/", tags=["project"])
def project_info() -> dict[str, str]:
    """Identify the IndustrialOS AI project."""

    return {
        "project": "IndustrialOS AI",
        "description": "AI-powered industrial operations and sustainability platform",
    }
