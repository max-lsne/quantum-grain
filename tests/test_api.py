"""What /api/process accepts and refuses, in both servers."""

import pytest
from conftest import open_url, png_url


def test_a_simulator_run(api):
    status, body = api({"image": png_url(size=(24, 16)), "block": 8, "shots": 500, "engine": "simulator"})
    assert status == 200
    assert open_url(body["image"]).size == (24, 16)
    stats = body["stats"]
    assert (stats["engine"], stats["block"], stats["shots"], stats["qubitsPerBlock"]) == ("simulator", 8, 500, 6)
    assert stats["blocksProcessed"] == 3 * 3 * 2


def test_a_large_photo_is_scaled_down(api):
    status, body = api({"image": png_url(size=(1000, 500)), "shots": 100})
    assert status == 200
    assert open_url(body["image"]).size == (256, 128)


@pytest.mark.parametrize("change, message", [
    ({"image": "data:image/png;base64,bm90IGFuIGltYWdl"}, "couldn't read that image"),
    ({"image": None}, "couldn't read that image"),
    ({"block": 5}, "block must be 4, 8, or 16"),
    ({"block": 32}, "block must be 4, 8, or 16"),
    ({"shots": 9}, "shots must be between 10 and 20000"),
    ({"shots": 20001}, "shots must be between 10 and 20000"),
    ({"engine": "magic"}, "unknown engine 'magic'"),
])
def test_bad_input_is_refused(api, change, message):
    status, body = api({"image": png_url(), "block": 8, "shots": 100, **change})
    assert status == 400
    assert message in body["error"]


@pytest.mark.parametrize("shots", [10, 20000])
def test_the_shot_limits_are_allowed(api, shots):
    assert api({"image": png_url(), "shots": shots})[0] == 200
