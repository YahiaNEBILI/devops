import asyncio
import logging
import os
import time

import httpx
from prometheus_client import Gauge

logger = logging.getLogger("api")

SERVICE_UP = Gauge("service_up", "1 if the monitored service is up", ["service"])
SERVICE_LATENCY = Gauge(
    "service_latency_seconds", "Latency of the last check in seconds", ["service"]
)


def parse_targets(raw: str) -> dict[str, str]:
    """Parse 'name=url,name2=url2' into a dict."""
    targets = {}
    for item in raw.split(","):
        item = item.strip()
        if "=" not in item:
            continue
        name, url = item.split("=", 1)
        targets[name.strip()] = url.strip()
    return targets


TARGETS = parse_targets(
    os.getenv("SERVICE_TARGETS", "api=http://127.0.0.1:8000/api/health")
)
INTERVAL = float(os.getenv("CHECK_INTERVAL_SECONDS", "15"))
TIMEOUT = 3.0

state: dict[str, dict] = {}


async def check_once(client: httpx.AsyncClient, name: str, url: str) -> None:
    start = time.perf_counter()
    try:
        response = await client.get(url, timeout=TIMEOUT)
        up = response.status_code < 400
        detail = f"HTTP {response.status_code}"
    except httpx.HTTPError as exc:
        up = False
        detail = type(exc).__name__
    latency = time.perf_counter() - start

    previous = state.get(name)
    if previous is not None and previous["up"] != up:
        logger.warning(
            "service status changed",
            extra={"fields": {"service": name, "up": up, "detail": detail}},
        )

    SERVICE_UP.labels(name).set(1 if up else 0)
    SERVICE_LATENCY.labels(name).set(latency)
    state[name] = {
        "name": name,
        "url": url,
        "up": up,
        "latency_ms": round(latency * 1000, 1),
        "detail": detail,
        "checked_at": time.time(),
    }


async def run_checks() -> None:
    await asyncio.sleep(3)
    async with httpx.AsyncClient() as client:
        while True:
            await asyncio.gather(
                *(check_once(client, n, u) for n, u in TARGETS.items())
            )
            await asyncio.sleep(INTERVAL)