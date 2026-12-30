"""Privacy-preserving sources: OS aggregate counters, simulation, or CSV replay."""
from __future__ import annotations

import csv
import math
import random
import time
from datetime import datetime, timezone
from pathlib import Path

from .core import Counters, Sample

CSV_FIELDS = ("timestamp", "rx_pps", "tx_pps", "rx_bps", "tx_bps", "errors", "drops", "interval", "reset")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class LiveSource:
    def __init__(self, interface: str | None = None):
        import psutil
        self.psutil = psutil
        self.interface = interface
        self.previous = self._read()
        self.last_time = time.monotonic()

    def _read(self) -> Counters:
        if self.interface:
            interfaces = self.psutil.net_io_counters(pernic=True, nowrap=False)
            if self.interface not in interfaces:
                raise ValueError(f"Network interface unavailable: {self.interface}")
            raw = interfaces[self.interface]
        else:
            raw = self.psutil.net_io_counters(nowrap=False)
        if raw is None:
            raise ValueError("No network counters available")
        return Counters(raw.packets_recv, raw.packets_sent, raw.bytes_recv, raw.bytes_sent,
                        raw.errin + raw.errout, raw.dropin + raw.dropout)

    def next_sample(self, interval: float) -> Sample:
        current, now = self._read(), time.monotonic()
        sample = current.delta(self.previous, now - self.last_time, utc_now())
        self.previous, self.last_time = current, now
        return sample


class DemoSource:
    """Reproducible normal traffic, burst, error and drop scenarios."""
    def __init__(self, seed=42):
        self.rng = random.Random(seed)
        self.tick = 0

    def next_sample(self, interval: float) -> Sample:
        phase = self.tick % 60
        t = self.tick
        self.tick += 1
        total = max(10, 150 + 35 * math.sin(t / 3) + self.rng.uniform(-25, 25))
        errors = drops = 0
        if 18 <= phase < 24:
            total += 2100 + 350 * math.sin((phase - 18) / 6 * math.pi)
        elif 35 <= phase < 39:
            errors, drops = 2, 6
        elif 45 <= phase < 50:
            total += 550
        rx, tx = total * .72, total * .28
        return Sample(utc_now(), rx, tx, rx * 8 * 820, tx * 8 * 420, errors, drops, interval)


class ReplaySource:
    """Replay this project's exported CSV; never opens packet payloads."""
    def __init__(self, path: Path):
        self.file = path.open(newline="", encoding="utf-8-sig")
        self.rows = csv.DictReader(self.file)
        if not set(CSV_FIELDS).issubset(self.rows.fieldnames or []):
            self.file.close()
            raise ValueError("Replay CSV is missing required telemetry columns")

    def next_sample(self, interval: float) -> Sample:
        row = next(self.rows)
        try:
            stamp = row["timestamp"]
            parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                raise ValueError("Timestamp must include timezone")
            if row["reset"].lower() not in {"true", "false", "0", "1"}:
                raise ValueError("Invalid reset field")
            return Sample(stamp, *[float(row[k]) for k in CSV_FIELDS[1:5]],
                          int(row["errors"]), int(row["drops"]), float(row["interval"]),
                          row["reset"].lower() in {"true", "1"})
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError(f"Invalid CSV row at line {self.rows.line_num}: {exc}") from exc

    def close(self):
        self.file.close()
