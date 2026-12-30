"""Bounded thread-safe storage shared by sampler and HTTP dashboard."""
import csv
import io
import json
from collections import deque
from dataclasses import asdict
from threading import Lock

from .core import map_to_sound
from .sources import CSV_FIELDS


class Session:
    def __init__(self, mode, interface, detector, history=300, log=None):
        if history < 1:
            raise ValueError("History must be positive")
        self.mode, self.interface, self.detector = mode, interface, detector
        self.history, self.events = deque(maxlen=history), deque(maxlen=100)
        self.sequence = 0
        self.event_count = 0
        self.log = log
        self.status = "starting"
        self.error = None
        self.lock = Lock()

    def ingest(self, sample):
        with self.lock:
            events, baseline = self.detector.check(sample)
            self.sequence += 1
            packet = {
                **sample.to_dict(), "sequence": self.sequence, "baseline_threshold": baseline,
                "baseline_ready": baseline is not None,
                "sound": asdict(map_to_sound(sample.pps, sample.errors, bool(self.detector.active_codes))),
                "active_codes": sorted(self.detector.active_codes),
            }
            self.history.append(packet)
            for event in events:
                self.event_count += 1
                entry = {**asdict(event), "id": self.event_count, "sequence": self.sequence, "mode": self.mode}
                self.events.append(entry)
                if self.log is not None:
                    self.log.write(json.dumps(entry, allow_nan=False) + "\n")
                    self.log.flush()
            self.status = "running"
            return packet, events

    def finish(self, error=None):
        with self.lock:
            self.status = "error" if error else "finished"
            self.error = error

    def snapshot(self):
        with self.lock:
            return {
                "mode": self.mode, "interface": self.interface, "status": self.status,
                "error": self.error, "sequence": self.sequence, "event_count": self.event_count,
                "pps_limit": self.detector.pps_limit, "warmup": self.detector.warmup,
                "latest": self.history[-1] if self.history else None,
                "history": list(self.history), "events": list(reversed(self.events)),
            }

    def export_csv(self):
        with self.lock:
            rows = list(self.history)
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        return buffer.getvalue()
