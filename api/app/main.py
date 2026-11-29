import json
import logging
import os
import socket
import sys
import threading
import time
import asyncio
from contextlib import asynccontextmanager

from . import checker

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

VERSION = os.getenv("APP_VERSION", "dev")
INSTANCE_ID = os.getenv("INSTANCE_ID", socket.gethostname())
STARTED_AT = time.time()


# ---------- Logs JSON structurés ----------
class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "msg": record.getMessage(),
            "instance": INSTANCE_ID,
        }
        payload.update(getattr(record, "fields", {}))
        return json.dumps(payload)


handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonFormatter())
logger = logging.getLogger("api")
logger.setLevel(logging.INFO)
logger.addHandler(handler)
logger.propagate = False

# ---------- Métriques Prometheus ----------
REQUESTS = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "path", "status"]
)
LATENCY = Histogram(
    "http_request_duration_seconds", "HTTP request latency in seconds", ["path"]
)

@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(checker.run_checks())
    yield
    task.cancel()


app = FastAPI(
    title="DevOps Monitoring Platform API", version=VERSION, lifespan=lifespan
)


@app.middleware("http")
async def observability_middleware(request: Request, call_next):
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        duration = time.perf_counter() - start
        REQUESTS.labels(request.method, path, str(status)).inc()
        LATENCY.labels(path).observe(duration)
        if path not in ("/api/health", "/api/metrics"):
            logger.info(
                "request",
                extra={
                    "fields": {
                        "method": request.method,
                        "path": path,
                        "status": status,
                        "duration_ms": round(duration * 1000, 1),
                    }
                },
            )


# ---------- Endpoints ----------
@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/info")
def info():
    return {
        "instance": INSTANCE_ID,
        "version": VERSION,
        "uptime_seconds": round(time.time() - STARTED_AT, 1),
    }


def fib(n: int) -> int:
    return n if n < 2 else fib(n - 1) + fib(n - 2)


@app.get("/api/compute")
def compute(n: int = 27):
    """Charge CPU contrôlée, pour déclencher l'autoscaling."""
    if not 1 <= n <= 32:
        raise HTTPException(status_code=400, detail="n must be between 1 and 32")
    return {"n": n, "result": fib(n), "instance": INSTANCE_ID}


@app.post("/api/crash")
def crash():
    """Plante volontairement le conteneur (démo de résilience)."""
    if os.getenv("ENABLE_CRASH") != "true":
        raise HTTPException(status_code=403, detail="crash endpoint disabled")
    logger.error("crash requested", extra={"fields": {"reason": "manual"}})
    threading.Timer(0.2, lambda: os._exit(1)).start()
    return {"status": "crashing", "instance": INSTANCE_ID}


@app.get("/api/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/api/services")
def services():
    return {"services": list(checker.state.values())}