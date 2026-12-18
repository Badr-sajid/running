from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]


app = FastAPI(
    title="running",
    generate_unique_id_function=lambda route: route.name,
)


@app.get("/health")
def get_health() -> HealthResponse:
    return HealthResponse(status="ok")