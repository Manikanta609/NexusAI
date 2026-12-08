from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Response schema for the API healthcheck endpoint."""

    status: str
    app_name: str
    environment: str
    database: str
