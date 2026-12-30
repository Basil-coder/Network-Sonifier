# Local verification — v1.0.0

Verification performed in the development environment (Linux, Python 3.12, Chromium 143).

| Check | Result |
|---|---|
| Python unittest suite | 20 passed |
| Demo headless CLI | Passed (2 samples) |
| Live headless CLI | Passed (2 samples on development host) |
| CSV replay CLI | Passed (2 samples from bundled synthetic dataset) |
| Package wheel build and installation | Passed |
| Browser JavaScript syntax | Passed |
| Dashboard initial load and polling | Passed |
| Audio enable/mute controls | Passed (Web Audio initialized; physical speakers not tested) |
| Event filter | Passed |
| CSV browser download | Passed |
| Mobile-width layout (390px) | Passed, no horizontal page overflow |
| Browser console/page errors | None observed in final smoke test |

Reproduce Python and syntax checks:

```bash
python -m pip install .
python -m unittest discover -s tests -v
node --check src/network_sonifier/web/app.js
```

The GitHub Actions workflow defines additional Windows/macOS/Linux checks. Those remote jobs have not been executed yet. Live behavior on a different network and OS, and audible playback through physical speakers, should be verified after installation.
