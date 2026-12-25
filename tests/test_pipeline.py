"""The simulator engine: encode, sample, decode. Every test uses a fixed seed."""

import numpy as np
import pytest
from conftest import ROOT
from PIL import Image

from quantum_pipeline import process_image, run_simulator

SEED = 20260926


def run(img, block=8, shots=20000):
    rng = np.random.default_rng(SEED)
    return process_image(img, block, shots, lambda amp, s: run_simulator(amp, s, rng=rng), "simulator")


def flat(value, block=8):
    """Pixels that come back from an image of one colour."""
    color = value if isinstance(value, tuple) else (value,) * 3
    return np.asarray(run(Image.new("RGB", (64, 64), color), block).image).astype(float)


@pytest.mark.parametrize("block", [4, 8, 16])
def test_black_stays_black(block):
    assert flat(0, block).max() == 0


def test_an_empty_colour_channel_stays_empty():
    out = flat((255, 0, 0))
    assert out[:, :, 1:].max() == 0
    assert out[:, :, 0].mean() > 245


def test_near_black_stays_near_black():
    out = flat(3)
    assert 1 < out.mean() < 4
    assert out.max() <= 6


def test_mid_grey_keeps_its_level():
    out = flat(128)
    assert out.mean() == pytest.approx(128, abs=1.5)
    assert out.std() > 0  # still an estimate from shots, not a copy


def test_white_is_close_to_white():
    out = flat(255)
    assert out.mean() > 248
    assert out.min() > 200


def test_four_times_the_shots_halves_the_error():
    """Half the error is 6 dB. That is the 1/sqrt(shots) law the page describes."""
    sample = Image.open(ROOT / "sample.png")
    db = [run(sample, shots=s).psnr_db for s in (1000, 4000, 16000)]
    assert db[0] < db[1] < db[2]
    assert np.diff(db) == pytest.approx([6, 6], abs=0.5)


@pytest.mark.parametrize("block, qubits", [(4, 4), (8, 6), (16, 8)])
def test_block_sizes(block, qubits):
    img = Image.open(ROOT / "sample.png").crop((0, 0, 50, 35))  # not a multiple of any block size
    result = run(img, block, shots=2000)
    assert result.qubits_per_block == qubits
    assert result.image.size == (50, 35)
    assert result.blocks_processed == result.blocks_total == 3 * -(-50 // block) * -(-35 // block)


def test_bigger_blocks_are_noisier_at_the_same_shots():
    sample = Image.open(ROOT / "sample.png")
    db = [run(sample, block, shots=2000).psnr_db for block in (4, 8, 16)]
    assert db[0] > db[1] > db[2]
