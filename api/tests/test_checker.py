import asyncio

import httpx

from app import checker


def run_check(handler):
    async def go():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            await checker.check_once(client, "svc", "http://svc")

    asyncio.run(go())


def test_parse_targets():
    raw = "a=http://x, b=http://y"
    assert checker.parse_targets(raw) == {"a": "http://x", "b": "http://y"}


def test_service_up_when_200():
    run_check(lambda request: httpx.Response(200))
    assert checker.state["svc"]["up"] is True


def test_service_down_on_connection_error():
    def handler(request):
        raise httpx.ConnectError("boom")

    run_check(handler)
    assert checker.state["svc"]["up"] is False