"""Shared setup. No test may reach the network or read the developer's .env."""

import base64
import io
from pathlib import Path

import pytest
import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def sealed(monkeypatch):
    """Clear the Atlas settings and make any real HTTP call fail the test."""
    for name in ("ATLAS_ENABLED", "ATLAS_API_KEY", "ATLAS_JOB_TIMEOUT"):
        monkeypatch.delenv(name, raising=False)

    def refuse(*args, **kwargs):
        raise AssertionError(f"a test tried a real HTTP call: {args[1:]}")

    monkeypatch.setattr(requests.Session, "request", refuse)


def png_url(color=(200, 120, 40), size=(24, 16)) -> str:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def open_url(data_url: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1])))


@pytest.fixture(params=["server.py", "api/process.py"])
def api(request):
    """The same endpoint in its two homes: Flask on a laptop, FastAPI on Vercel.

    Returns call(body), which posts to /api/process, or gets it if body is None.
    The answer is (status, json)."""
    if request.param == "server.py":
        import server

        client = server.app.test_client()

        def call(body=None):
            r = client.get("/api/process") if body is None else client.post("/api/process", json=body)
            return r.status_code, r.get_json()
    else:
        from fastapi.testclient import TestClient

        from api.process import app

        client = TestClient(app)

        def call(body=None):
            r = client.get("/api/process") if body is None else client.post("/api/process", json=body)
            return r.status_code, r.json()

    call.home = request.param
    return call
