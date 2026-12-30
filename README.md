# Network Sonifier

[![Tests](https://github.com/Basil-coder/Network-Sonifier/actions/workflows/ci.yml/badge.svg)](https://github.com/Basil-coder/Network-Sonifier/actions/workflows/ci.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![License: MIT](https://img.shields.io/badge/License-MIT-22c55e)
![Version 1.0.0](https://img.shields.io/badge/version-1.0.0-14b8a6)


**Hear network activity. See the anomalies.**

A privacy-first, local Python application that converts network telemetry into audible signals and provides a live dashboard for monitoring traffic, bandwidth, interface errors, and drops. Built as a cybersecurity and observability portfolio project by **Basil Jr. Koketso Paynter**.

![Network Sonifier dashboard in simulation mode](docs/dashboard.png)

## What it does

- **Live mode** — monitor aggregate receive/transmit packet rates and bandwidth using OS network counters via psutil. Select one interface or aggregate all interfaces.
- **Demo mode (default)** — seeded, synthetic traffic with normal activity, a traffic burst, interface errors/drops, and a smaller relative spike. No network capture or elevated privileges needed.
- **Replay mode** — play previously exported telemetry CSV files at a configurable speed.
- **Real-time audio** — packet-rate sonification (200–400 Hz), proportional signal intensity, user-controlled volume and distinct double-pulse event alerts.
- **Explainable detection** — configurable absolute packet-rate and drop thresholds, interface errors, and a rolling median/MAD baseline with per-event alert cooldown.
- **Dashboard** — interactive traffic chart, metrics, signal intensity, event filtering, status, and CSV export.
- **Headless monitoring** — machine-readable JSON samples and optional JSONL event logging for analysis or forwarding to a log pipeline.
- **Local by design** — HTTP binds to loopback, no external dependencies in the browser, no credentials, no IP addresses or packet payloads collected.

## Run locally

Requires Python 3.10+ and a modern browser with Web Audio support. The only Python runtime dependency is psutil.

Clone this repository, then run the commands below from its root.

```bash
git clone https://github.com/Basil-coder/Network-Sonifier.git
cd Network-Sonifier
```

### Windows PowerShell

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install .
network-sonifier
```

If PowerShell blocks script activation, use the virtual environment's executable directly:

```powershell
.venv\Scripts\python.exe -m pip install .
.venv\Scripts\python.exe -m network_sonifier
```

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
network-sonifier
```

The dashboard opens at **http://127.0.0.1:8765**. Select **Enable audio** to hear telemetry; browsers require a user gesture before playing audio. Start at low volume. Press Ctrl+C in the terminal to shut down the application.

The first demo burst appears after approximately 19 samples and the error/drop scenario after approximately 36 samples. At the default interval this means about 19 and 36 seconds after startup.

## Use cases

### 1. Observe live network activity

```bash
network-sonifier --list-interfaces
network-sonifier --mode live
network-sonifier --mode live --interface "Ethernet"
```

Use the exact interface name from --list-interfaces; names differ by operating system. To monitor a Wi-Fi interface, select its actual name instead. Normal aggregate counters generally do not require administrator privileges. Use this project only on systems you own or are authorized to monitor.

### 2. Replay a synthetic session

```bash
network-sonifier --mode replay --replay docs/demo_capture.csv --interval 0.5
```

Replay preserves the original recorded sampling intervals for detection but displays one row per configured playback interval. Export your own recent session with **Export telemetry** and replay it the same way. The browser stays available when replay finishes.

### 3. Adjust detection and record events

```bash
network-sonifier --mode live --pps-limit 1200 --drop-limit 3 --event-log logs/events.jsonl
```

### 4. Headless mode and JSON output

```bash
network-sonifier --mode demo --headless --samples 60 --interval 0.2
network-sonifier --mode live --headless --samples 30 --event-log logs/events.jsonl
```

Headless mode samples and writes JSON objects to stdout. It does not play audio; audio playback is handled by the dashboard. Redirect stdout to a file when you need full session telemetry.

## Architecture

```mermaid
flowchart LR
    A[OS interface counters] --> D[Telemetry sampler]
    B[Seeded simulation] --> D
    C[Recorded CSV] --> D
    D --> E[Delta and rate normalization]
    E --> F[Threshold + rolling baseline detector]
    E --> G[Sound mapping]
    F --> H[Bounded session history]
    G --> H
    F --> I[Optional JSONL event log]
    H --> J[Local HTTP JSON API]
    J --> K[Browser dashboard + Web Audio]
    H --> L[CSV export]
```

### Telemetry and sound mapping

Actual elapsed monotonic time is used for live rate calculations:

- **Packets/s** = change in packet counters / elapsed seconds.
- **Bits/s** = 8 × change in byte counters / elapsed seconds.
- Errors and drops are counts observed over the sampling interval, not rates.
- A decreasing counter resets the sample and the adaptive baseline.

Packet rate is clamped to 2,000 pps for sound mapping, without clipping dashboard measurements or anomaly detection.

| Total packet rate | Frequency | Normalized intensity |
|---:|---:|---:|
| 0 pps | 200 Hz | 0% (silent) |
| 500 pps | 250 Hz | 25% |
| 1,000 pps | 300 Hz | 50% |
| 2,000+ pps | 400 Hz | 100% |

Browser oscillator gain is deliberately capped and user-adjustable. A new alert emits two short 680 Hz pulses. These are original non-musical telemetry cues, not audio recordings. There is no automatic playback.

### Detection logic

| Rule | Trigger | Interpretation |
|---|---|---|
| traffic_limit | Total packet rate ≥ configured limit (default 2,000 pps) | Sustained or bursty high activity |
| traffic_spike | Rate above adaptive median/MAD threshold | Unusual traffic relative to recent samples |
| interface_errors | At least one new interface error | Possible network/driver issue |
| packet_drops | Drop count ≥ configured threshold (default 1) | Potential loss or congestion |

The adaptive baseline uses up to 60 accepted samples and requires at least 12. For median m and median absolute deviation MAD:

```text
threshold = m + max(100, 6 × 1.4826 × MAD, 0.5 × m)
```

Traffic samples that trigger traffic anomaly rules do not enter the baseline. Persistent anomalies repeat at most once per rule every 10 recorded seconds; a new condition after recovery can alert immediately.

These thresholds are deliberately configurable/heuristic and are not evidence of malicious traffic. A legitimate download, backup, interface change, or driver issue can produce the same signals. A step change in normal workload may require restarting the baseline or adjusting thresholds. The project does not classify attacks or attribute them to remote hosts.

## CLI settings

| Option | Default | Description |
|---|---|---|
| --mode | demo | demo, live, replay |
| --interface | all | Exact interface name in live mode |
| --list-interfaces | — | List interface names and exit |
| --replay | — | Telemetry CSV path in replay mode |
| --interval | 1 | Sampling/playback delay (0.2–60 seconds) |
| --pps-limit | 2000 | Absolute packet rate threshold |
| --drop-limit | 1 | Drop count threshold |
| --history | 300 | Retained samples (1–3600) |
| --port | 8765 | Local HTTP port (0 selects an available port) |
| --samples | unlimited | Stop sampling after N samples |
| --headless | off | JSON output instead of dashboard |
| --no-browser | off | Do not automatically open browser |
| --event-log | off | Append event records as JSONL |
| --seed | 42 | Deterministic simulation seed |

Run network-sonifier --help for the command-line help.

## Local API

| GET endpoint | Response |
|---|---|
| / | Local dashboard |
| /api/state | Current sample, retained history, rule status and recent events (JSON) |
| /api/export.csv | Retained telemetry (CSV, replay-compatible) |

The web interface is read-only and loopback-only. It is not a hosted multi-user service.

## Repository structure

```text
network-sonifier/
├── .github/workflows/ci.yml
├── docs/
│   ├── dashboard.png
│   ├── demo_capture.csv
│   └── SECURITY_AND_LIMITATIONS.md
├── src/network_sonifier/
│   ├── cli.py
│   ├── core.py           # Metrics, sound mapping, anomaly detector
│   ├── sources.py        # Live, demo and replay
│   ├── state.py          # Thread-safe session and exports
│   ├── server.py         # Loopback-only HTTP server
│   └── web/             # HTML, CSS, browser JS
├── tests/
├── pyproject.toml
├── LICENSE
└── README.md
```

## Tests and quality checks

```bash
python -m pip install .
python -m unittest discover -s tests -v
node --check src/network_sonifier/web/app.js
```

The GitHub Actions workflow runs Python tests and a command-line smoke test on Windows, macOS and Ubuntu under Python 3.10 and 3.12. The JavaScript syntax check uses Node.js. See [local test results](docs/TEST_RESULTS.md) for verified checks and remaining validation. Automated tests cover counter resets, timing normalization, sound boundaries, alert cooldown, baseline behavior, simulation, event logging, CSV replay, server endpoints and host validation.

## Limitations & roadmap

- This version uses OS counters, not deep packet inspection or protocol classification.
- CSV export covers the bounded visible history, not an unlimited recording.
- Event detection is an explainable monitoring aid, not a replacement for SIEM, IDS or NDR.
- Interface counters may include loopback/virtual adapter activity or platform-specific drop semantics. All-interface aggregation can double-count traffic on virtual interfaces.
- The dashboard itself generates a small amount of loopback traffic that may affect aggregate counts.
- Planned enhancements: offline PCAP header-only analytics, configurable adaptive-rule parameters, interface comparison, and SIEM-compatible event schemas. These are not implemented in v1.0.0.

See [Security & limitations](docs/SECURITY_AND_LIMITATIONS.md).

## Contributing and project history

- [Change log](CHANGELOG.md)
- [Contribution guide](CONTRIBUTING.md)
- [Security reporting policy](SECURITY.md)

## License

MIT. See [LICENSE](LICENSE).
