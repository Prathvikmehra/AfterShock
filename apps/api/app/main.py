"""Minimal FastAPI entrypoint for AFTERSHOCK."""

from fastapi import FastAPI

app = FastAPI(
    title="AFTERSHOCK API",
    version="0.1.0",
    description="Evidence-backed change-impact analysis API.",
)


@app.get("/health")
def health() -> dict[str, str]:
    """Report that the API process is serving requests."""
    return {"status": "ok"}
