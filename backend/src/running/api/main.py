from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]


app = FastAPI(title="running")


@app.get("/health")
def get_health() -> HealthResponse:
    return HealthResponse(status="ok")