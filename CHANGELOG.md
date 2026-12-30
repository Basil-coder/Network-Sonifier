# Changelog

## 1.0.0 — 2026-12-30

Initial portfolio release.

- Live network interface statistics, synthetic demo mode, CSV telemetry replay and headless JSON output.
- Original packet-rate sonification, user-controlled volume, and audible alerts.
- Configurable absolute-rate and error/drop detection, adaptive median/MAD baseline, and per-rule cooldown.
- Loopback-only web dashboard with live charts, recent events, filtering and CSV export.
- Optional JSONL event log, bounded retention, and counter reset handling.
- Windows, macOS and Linux CI matrix; 20 unit and integration tests passing locally.
- Synthetic sample dataset, architecture documentation, privacy guidance and dashboard screenshot.

Detection rules are monitoring heuristics, not proof of a cyberattack. See [known limitations](docs/SECURITY_AND_LIMITATIONS.md).
