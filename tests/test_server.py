"""The laptop server: what it must not hand out, and when it reads .env."""

import subprocess
import sys

import pytest
from conftest import ROOT


@pytest.fixture
def client():
    import server

    return server.app.test_client()


@pytest.mark.parametrize("path", ["/.env", "/.env.example", "/.git/config", "/%2eenv", "/tests/../.env"])
def test_hidden_files_are_not_served(client, path):
    assert client.get(path).status_code == 404


@pytest.mark.parametrize("path", ["/", "/styles.css", "/js/bench.js"])
def test_the_page_is_served(client, path):
    assert client.get(path).status_code == 200


def test_env_file_can_choose_the_atlas_machine():
    """atlas_backend reads ATLAS_MACHINE when it is imported, so .env must be loaded before that."""
    code = (
        "import os, dotenv\n"
        "dotenv.load_dotenv = lambda *a, **k: os.environ.update(ATLAS_MACHINE='aer')\n"
        "import server, atlas_backend\n"
        "print(atlas_backend.MACHINE)\n"
    )
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == "aer", out.stderr
