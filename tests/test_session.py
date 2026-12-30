import csv
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from network_sonifier.core import Detector
from network_sonifier.server import create_server
from network_sonifier.sources import CSV_FIELDS, DemoSource, LiveSource, ReplaySource
from network_sonifier.state import Session


class SessionTests(unittest.TestCase):
    def test_demo_scenarios(self):
        session = Session("demo", "demo", Detector(), history=5)
        source = DemoSource()
        for _ in range(60):
            session.ingest(source.next_sample(1))
        data = session.snapshot()
        self.assertEqual(len(data["history"]), 5)
        self.assertEqual(data["sequence"], 60)
        self.assertEqual({e["code"] for e in data["events"]},
                         {"traffic_limit", "traffic_spike", "interface_errors", "packet_drops"})

    def test_seeded_demo(self):
        a, b = DemoSource(7), DemoSource(7)
        for _ in range(60):
            self.assertEqual(a.next_sample(1).pps, b.next_sample(1).pps)

    def test_event_log(self):
        log = io.StringIO()
        source = DemoSource()
        session = Session("demo", "demo", Detector(), log=log)
        for _ in range(20):
            session.ingest(source.next_sample(1))
        entries = [json.loads(line) for line in log.getvalue().splitlines()]
        self.assertTrue(entries)
        self.assertEqual(entries[0]["mode"], "demo")

    def test_csv_round_trip(self):
        session = Session("demo", "demo", Detector())
        first = DemoSource().next_sample(1)
        session.ingest(first)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.csv"
            path.write_text(session.export_csv(), encoding="utf-8")
            replay = ReplaySource(path)
            try:
                self.assertEqual(replay.next_sample(1), first)
                with self.assertRaises(StopIteration):
                    replay.next_sample(1)
            finally:
                replay.close()

    def test_replay_rejects_invalid_header(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.csv"
            path.write_text("bad,header\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                ReplaySource(path)

    def test_replay_rejects_invalid_values(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.csv"
            with path.open("w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(CSV_FIELDS)
                writer.writerow(["2026-01-01T00:00:00+00:00", "nan", 1, 1, 1, 0, 0, 1, False])
            replay = ReplaySource(path)
            try:
                with self.assertRaises(ValueError):
                    replay.next_sample(1)
            finally:
                replay.close()

    def test_live_source_missing_interface(self):
        with self.assertRaises(ValueError):
            LiveSource("__network_sonifier_missing_interface__")

    def test_http_dashboard_and_security(self):
        session = Session("demo", "demo", Detector())
        session.ingest(DemoSource().next_sample(1))
        server = create_server(session, 0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with urlopen(base + "/api/state", timeout=3) as result:
                self.assertEqual(json.load(result)["sequence"], 1)
                self.assertEqual(result.headers["Cache-Control"], "no-store")
            with urlopen(base + "/", timeout=3) as result:
                self.assertIn(b"NETWORK", result.read())
                self.assertIn("frame-ancestors 'none'", result.headers["Content-Security-Policy"])
            with urlopen(base + "/app.js", timeout=3) as result:
                self.assertIn(b"AudioContext", result.read())
            with urlopen(base + "/api/export.csv", timeout=3) as result:
                self.assertTrue(result.headers["Content-Disposition"].startswith("attachment"))
                self.assertIn(b"rx_pps", result.read())
            with self.assertRaises(HTTPError) as raised:
                urlopen(Request(base + "/api/state", headers={"Host":"evil.example"}), timeout=3)
            self.assertEqual(raised.exception.code, 403)
            with self.assertRaises(HTTPError) as raised:
                urlopen(base + "/../pyproject.toml", timeout=3)
            self.assertEqual(raised.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    unittest.main()
