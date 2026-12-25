"""The atlas engine, against a fake Atlas. No test calls the real service."""

import io
import json
from types import SimpleNamespace

import pytest
from conftest import ROOT, open_url, png_url
from PIL import Image

import atlas_backend

JOB = "job-123"
RUN = {"image": png_url(), "shots": 100, "engine": "atlas"}


class FakeAtlas:
    """Answers like the Atlas API and keeps its own clock, so nothing sleeps."""

    def __init__(self, job_state):
        self.job_state = job_state
        self.now = 0.0
        self.calls = []  # (path, start, timeout)

    def request(self, method, url, timeout=None, **kwargs):
        path = url.removeprefix(atlas_backend.API_BASE)
        self.calls.append((path, self.now, timeout))
        self.now += 0.5
        png = io.BytesIO()
        Image.new("RGB", (24, 16), (190, 110, 50)).save(png, format="PNG")
        answers = {
            "/assets": {"asset_id": "a1", "upload": {"url": "https://files.test/up"}},
            f"/engines/{atlas_backend.ENGINE_ID}/process": {"job_id": JOB},
            f"/jobs/{JOB}/status": {"status": self.job_state},
            f"/jobs/{JOB}/result": {"outputs": [{"url": "https://files.test/out.png"}]},
        }
        return SimpleNamespace(status_code=200, text="", content=png.getvalue(), json=lambda: answers.get(path, {}))

    def sleep(self, seconds):
        self.now += seconds


@pytest.fixture
def atlas(monkeypatch):
    """atlas("completed") or atlas("queued"): put a fake Atlas in place."""
    def install(job_state="completed"):
        fake = FakeAtlas(job_state)
        monkeypatch.setenv("ATLAS_API_KEY", "test-key")
        monkeypatch.setattr(atlas_backend, "requests", SimpleNamespace(
            RequestException=OSError,
            request=fake.request,
            put=lambda url, **kw: fake.request("PUT", url, **kw),
            get=lambda url, **kw: fake.request("GET", url, **kw),
        ))
        monkeypatch.setattr(atlas_backend, "time", SimpleNamespace(
            time=lambda: fake.now, monotonic=lambda: fake.now, sleep=fake.sleep))
        return fake
    return install


@pytest.mark.parametrize("setting", [None, "", "0", "true"])
def test_atlas_is_off_unless_the_server_opts_in(api, atlas, monkeypatch, setting):
    fake = atlas()
    if setting is not None:
        monkeypatch.setenv("ATLAS_ENABLED", setting)
    status, body = api(RUN)
    assert fake.calls == []  # nothing was sent, so no quota was spent
    assert status == 403
    assert "off on this server" in body["error"]
    assert api() == (200, {"engines": {"simulator": True, "atlas": False}})


def test_atlas_runs_when_the_server_opts_in(api, atlas, monkeypatch):
    atlas()
    monkeypatch.setenv("ATLAS_ENABLED", "1")
    assert api() == (200, {"engines": {"simulator": True, "atlas": True}})
    status, body = api(RUN)
    assert status == 200
    assert body["stats"]["jobId"] == JOB
    assert open_url(body["image"]).size == (24, 16)


def test_a_slow_job_ends_with_its_id(api, atlas, monkeypatch):
    fake = atlas("queued")
    monkeypatch.setenv("ATLAS_ENABLED", "1")
    status, body = api(RUN)
    assert status == 502
    assert JOB in body["error"]
    if api.home == "api/process.py":
        limit = json.loads((ROOT / "vercel.json").read_text())["functions"]["api/process.py"]["maxDuration"]
        assert fake.now < limit - 10
        assert all(start + timeout < limit - 10 for _, start, timeout in fake.calls)
    else:
        assert 280 <= fake.now < 285  # a laptop has no such limit


def test_a_lost_connection_still_names_the_job(api, atlas, monkeypatch):
    fake = atlas("queued")
    monkeypatch.setenv("ATLAS_ENABLED", "1")
    answer = fake.request

    def drop_status(method, url, **kwargs):
        if url.endswith("/status"):
            raise OSError("connection reset")
        return answer(method, url, **kwargs)

    monkeypatch.setattr(atlas_backend.requests, "request", drop_status)
    status, body = api(RUN)
    assert status == 502
    assert JOB in body["error"]
