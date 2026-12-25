# Quantum Grain

Quantum Grain stores blocks of a photo as the amplitudes of quantum states, measures them a limited number of times, and rebuilds the picture from the counts: too few measurements show up as grain.

![The bench: the original photo on the left, the version rebuilt from 1,000 shots per block on the right](docs/bench.jpg)

Live: https://2026-09-26-quantum-grain.vercel.app

## Run it

Python 3.12:

```
pip install -r requirements.txt
python server.py
```

Then open http://localhost:5057.

## How it works

1. The server splits each colour channel into blocks of 4×4, 8×8 or 16×16 pixels.
2. The pixel values of a block, divided by their norm, become amplitudes. 64 pixels need 6 qubits.
3. Each measurement (a "shot") returns one pixel position, with probability equal to its amplitude squared.
4. The pixel comes back as `norm × sqrt(count / shots)`.

Four times the shots halves the error.

The encoding follows QPAM, the scheme in Moth's [quantum-audio](https://github.com/moth-quantum/quantum-audio) package.

## What is simulated, what is real

**`simulator`** (default) uses no quantum hardware. It makes one random draw per block from the squared amplitudes. For an ideal circuit that only prepares a state and measures it, that is the exact distribution. It does not build a circuit. It does not model state preparation, gate errors, decoherence or readout errors.

**`atlas`** sends the whole photo to `tessa-image-v1`, an engine on Moth's Atlas API that can run on IBM hardware. It uses Moth's own encoding, not the steps above. It is off by default. To use it, set `ATLAS_ENABLED=1` and `ATLAS_API_KEY` (see `.env.example`).

Every rebuilt picture and quality number in this repo comes from the simulator.

## Design decisions

| Decision | Reason | File |
|---|---|---|
| Draw from the distribution, no Qiskit | Same statistics for this circuit, far fewer dependencies | `quantum_pipeline.py` |
| Atlas is off unless the server turns it on | Each run spends quota, and the app has no login | `atlas_backend.py` |
| One time limit for a whole Atlas call | Vercel stops the function at 60 s; the user must still get the job id | `api/process.py` |
| Hero frames come from the pipeline | The page shows its own output, not a filter | `tools/build_assets.py` |

## Known limits

- Photos are scaled down to 256 px on the longest side (96 px for Atlas).
- Each block's norm is kept as an ordinary number, outside the quantum state.
- White comes back slightly dark (about 252 of 255 at 20,000 shots, 8×8), because values above full brightness are cut.
- On Vercel, an Atlas job longer than 45 s returns its job id, not a picture.
- There is no rate limit.

## Tests

```
pip install -r requirements-dev.txt
pytest
```

They cover the pipeline with a fixed seed, the API input checks, and the Atlas code against a fake service. They never call the real one.

## Credits and licence

Built for [Moth Hack 2026](https://luma.com/wmrrdpcj). Claude Code wrote most of the code, directed by Maxence Laisne.

Code: [MIT](LICENSE). Fonts: SIL Open Font License 1.1, texts in `assets/fonts`.
