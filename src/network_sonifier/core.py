"""Pure telemetry, sound mapping and explainable anomaly detection."""
from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass
from math import isfinite
from statistics import median


@dataclass(frozen=True)
class Counters:
    packets_recv: int
    packets_sent: int
    bytes_recv: int
    bytes_sent: int
    errors: int = 0
    drops: int = 0

    def delta(self, previous: Counters, elapsed: float, timestamp: str) -> Sample:
        if not isfinite(elapsed) or elapsed <= 0:
            raise ValueError("Elapsed time must be finite and positive")
        # Resetting an interface must never create a negative or false spike.
        current, old = asdict(self), asdict(previous)
        reset = any(current[k] < old[k] for k in current)
        d = {k: 0 if reset else current[k] - old[k] for k in current}
        return Sample(timestamp, d["packets_recv"] / elapsed,
                      d["packets_sent"] / elapsed, d["bytes_recv"] * 8 / elapsed,
                      d["bytes_sent"] * 8 / elapsed, d["errors"], d["drops"],
                      elapsed, reset)


@dataclass(frozen=True)
class Sample:
    timestamp: str
    rx_pps: float
    tx_pps: float
    rx_bps: float
    tx_bps: float
    errors: int = 0
    drops: int = 0
    interval: float = 1.0
    reset: bool = False

    def __post_init__(self):
        values = (self.rx_pps, self.tx_pps, self.rx_bps, self.tx_bps,
                  self.errors, self.drops, self.interval)
        if any(not isfinite(v) or v < 0 for v in values) or self.interval <= 0:
            raise ValueError("Metrics must be finite, nonnegative, and interval positive")

    @property
    def pps(self) -> float:
        return self.rx_pps + self.tx_pps

    def to_dict(self) -> dict:
        return {**asdict(self), "pps": self.pps, "bps": self.rx_bps + self.tx_bps}


@dataclass(frozen=True)
class Sound:
    frequency: float
    intensity: float
    alert: bool


def map_to_sound(packets_per_sec: float, errors: int, alert: bool = False) -> Sound:
    """Map packet rate to 200–400 Hz and a normalized intensity (not speaker gain)."""
    if not isfinite(packets_per_sec) or packets_per_sec < 0 or errors < 0:
        raise ValueError("Invalid sound input")
    rate = min(packets_per_sec, 2000)
    return Sound(200 + rate / 10, rate / 2000, bool(errors or alert))


@dataclass(frozen=True)
class Event:
    timestamp: str
    code: str
    severity: str
    message: str
    observed: float
    threshold: float


class Detector:
    """Static limits plus a rolling median/MAD baseline; not an intrusion detector."""

    def __init__(self, pps_limit=2000.0, drop_limit=1, window=60, warmup=12,
                 sensitivity=6.0, cooldown=10.0):
        if (not all(isfinite(v) for v in (pps_limit, drop_limit, sensitivity, cooldown))
                or pps_limit <= 0 or drop_limit < 1 or not 2 <= warmup <= window
                or sensitivity <= 0 or cooldown < 0):
            raise ValueError("Invalid detector configuration")
        self.pps_limit, self.drop_limit = pps_limit, drop_limit
        self.warmup, self.sensitivity, self.cooldown = warmup, sensitivity, cooldown
        self.baseline = deque(maxlen=window)
        self.last_alert: dict[str, float] = {}
        self.active_codes: set[str] = set()
        self.clock = 0.0

    def check(self, sample: Sample) -> tuple[list[Event], float | None]:
        self.clock += sample.interval
        if sample.reset:
            self.baseline.clear()
            self.last_alert.clear()
            self.active_codes.clear()
            return [], None

        threshold = None
        if len(self.baseline) >= self.warmup:
            center = median(self.baseline)
            mad = median(abs(x - center) for x in self.baseline)
            threshold = center + max(100.0, self.sensitivity * 1.4826 * mad, center * .5)

        triggered = []
        if sample.pps >= self.pps_limit:
            triggered.append(("traffic_limit", "warning", "Packet rate exceeds configured limit", sample.pps, self.pps_limit))
        if threshold is not None and sample.pps > threshold:
            triggered.append(("traffic_spike", "warning", "Packet rate exceeds rolling baseline", sample.pps, threshold))
        if sample.errors:
            triggered.append(("interface_errors", "warning", "Interface reported errors", float(sample.errors), 1.0))
        if sample.drops >= self.drop_limit:
            triggered.append(("packet_drops", "warning", "Interface reported dropped packets", float(sample.drops), float(self.drop_limit)))

        active = {entry[0] for entry in triggered}
        events = []
        for code, severity, message, value, limit in triggered:
            if code not in self.active_codes or self.clock - self.last_alert.get(code, -float("inf")) >= self.cooldown:
                events.append(Event(sample.timestamp, code, severity, message, value, limit))
                self.last_alert[code] = self.clock
        self.active_codes = active
        # Exclude known anomalous traffic so a short burst does not inflate the baseline.
        if not active.intersection({"traffic_spike", "traffic_limit"}):
            self.baseline.append(sample.pps)
        return events, threshold
