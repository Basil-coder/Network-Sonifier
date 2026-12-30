# Contributing

Thank you for helping improve Network Sonifier.

## Development setup

Clone the repository and create a virtual environment. Install the package:
```bash
python -m pip install -e .
python -m unittest discover -s tests -v
node --check src/network_sonifier/web/app.js
```

Use demo mode or the bundled synthetic CSV to reproduce bugs. Do not commit real organizational telemetry, personal information, packet captures, or credentials.

## Pull requests

1. Open an issue describing the problem or proposed change.
2. Create a focused feature branch.
3. Add tests where practical and run the existing suite.
4. Update documentation when behavior or CLI options change.
5. Describe the verification performed and any limitations in your pull request.

Keep the runtime lightweight, preserve the loopback-only deployment model, and distinguish network anomalies from confirmed attacks. Report vulnerabilities using [SECURITY.md](SECURITY.md).
