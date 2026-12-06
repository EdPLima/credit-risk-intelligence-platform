from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(
    title="Credit Risk Intelligence API",
    version="0.1.0",
)
# Publica métricas HTTP para o Prometheus coletar em /metrics.
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    """Retorna o estado básico da API para health checks."""
    return {"status": "ok"}
