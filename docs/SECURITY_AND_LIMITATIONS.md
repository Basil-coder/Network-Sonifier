# Security, privacy and operational limitations

## Intended deployment

Network Sonifier is a local, single-user observability utility. Monitor only authorized systems. It does not perform active scanning, transmit probes, intercept credentials, inspect network payloads, or classify traffic as malicious.

## Data handling

- Live mode retrieves aggregate counters using psutil. It does not collect hostnames, remote addresses, packet contents, or credentials.
- Demo mode generates synthetic measurements. The bundled sample CSV contains no real activity.
- Replay mode reads local CSV telemetry only. CSV files are validated on ingestion; timestamp and numerical fields are validated before rendering.
- In-memory history is bounded by the configured history limit. Up to 100 recent alert events are retained. JSONL logging is opt-in and append-only, and may grow indefinitely.
- Telemetry timestamps, interface names and traffic volumes can reveal operational patterns. Review exports and logs before publishing them. Do not commit genuine organization telemetry to a public repository.

## Local server

- Binds only to 127.0.0.1.
- Verifies the HTTP Host header against localhost/127.0.0.1 and the active port.
- Serves only known static assets and read-only JSON/CSV endpoints.
- Disables caching, prohibits framing, restricts scripts and network access with Content Security Policy, and uses DOM text insertion for telemetry values.
- Does not include authentication, TLS, multi-user isolation or rate limiting. Do not reverse-proxy or expose the server to another network without adding appropriate controls.
- Other software running locally may still access the endpoint.

## Detection limitations

Interface errors/drop counts are hardware and OS dependent. Traffic anomalies are not proof of an attack; sustained changes in legitimate workload can leave the baseline stale. Low-volume malicious activity may be invisible to this monitor.

Investigate discrepancies with authorized host logs, SIEM/EDR alerts, interface statistics and established incident-response processes before classifying an incident.

## Audio

Signal intensity is normalized and output gain is intentionally limited. Start with a low system volume and mute when appropriate. The dashboard must be open and audio explicitly enabled; headless operation does not generate sound.

## Reporting a vulnerability

Open a GitHub issue with a minimal, sanitized description for ordinary bugs. For a suspected security vulnerability, prefer a private report to the maintainer through GitHub's private reporting feature if enabled. Do not include actual network telemetry, access tokens, device identifiers, or credentials in public issues.
