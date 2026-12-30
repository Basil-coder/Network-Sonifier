"""Command-line entry point and cooperative sampler shutdown."""
import argparse
import json
import math
import sys
import threading
import webbrowser
from pathlib import Path

from .core import Detector
from .server import create_server
from .sources import DemoSource, LiveSource, ReplaySource
from .state import Session


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Listen to local network telemetry.")
    parser.add_argument("--mode", choices=("demo", "live", "replay"), default="demo")
    parser.add_argument("--interface", help="Live interface name (default: all)")
    parser.add_argument("--list-interfaces", action="store_true")
    parser.add_argument("--replay", type=Path, help="CSV file exported by Network Sonifier")
    parser.add_argument("--interval", type=float, default=1.0, help="Polling interval in seconds")
    parser.add_argument("--pps-limit", type=float, default=2000)
    parser.add_argument("--drop-limit", type=int, default=1)
    parser.add_argument("--history", type=int, default=300, help="Maximum samples in memory")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--headless", action="store_true", help="Print one JSON object per sample")
    parser.add_argument("--samples", type=int, help="Stop sampling after N samples")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--event-log", type=Path, help="Append events to local JSONL file")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)
    if (not math.isfinite(args.interval) or not .2 <= args.interval <= 60
            or not math.isfinite(args.pps_limit) or args.pps_limit <= 0
            or args.drop_limit < 1 or not 1 <= args.history <= 3600
            or not 0 <= args.port <= 65535 or (args.samples is not None and args.samples < 1)):
        parser.error("Invalid interval, threshold, history, port, or sample count")
    if (args.mode == "replay") != bool(args.replay):
        parser.error("Replay requires both --mode replay and --replay PATH")
    if args.interface and args.mode != "live":
        parser.error("--interface requires --mode live")
    return args


def sample_loop(source, session, args, stop):
    count = 0
    try:
        while not stop.wait(args.interval):
            try:
                sample = source.next_sample(args.interval)
            except StopIteration:
                break
            packet, events = session.ingest(sample)
            count += 1
            if args.headless:
                print(json.dumps({**packet, "events": [e.__dict__ for e in events]}, allow_nan=False), flush=True)
            if args.samples is not None and count >= args.samples:
                break
        session.finish()
    except Exception as exc:
        session.finish(str(exc))
        print(f"Sampling error: {exc}", file=sys.stderr)
    finally:
        if hasattr(source, "close"):
            source.close()


def main(argv=None):
    args = parse_args(argv)
    if args.list_interfaces:
        import psutil
        for name in sorted(psutil.net_io_counters(pernic=True)):
            print(name)
        return 0
    log = source = server = worker = None
    stop = threading.Event()
    try:
        if args.mode == "demo":
            source = DemoSource(args.seed)
        elif args.mode == "live":
            source = LiveSource(args.interface)
        else:
            source = ReplaySource(args.replay)
        if args.event_log:
            args.event_log.parent.mkdir(parents=True, exist_ok=True)
            log = args.event_log.open("a", encoding="utf-8")
        session = Session(args.mode, args.interface or ("all interfaces" if args.mode == "live" else args.mode),
                          Detector(pps_limit=args.pps_limit, drop_limit=args.drop_limit), args.history, log)
        if not args.headless:
            server = create_server(session, args.port)
        worker = threading.Thread(target=sample_loop, args=(source, session, args, stop), daemon=True)
        worker.start()
        if args.headless:
            while worker.is_alive():
                worker.join(.25)
            return int(session.status == "error")
        url = f"http://127.0.0.1:{server.server_address[1]}"
        print(f"Network Sonifier: {url} (Ctrl+C to stop)", flush=True)
        if not args.no_browser:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        server.serve_forever(poll_interval=.25)
        return 0
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, ImportError) as exc:
        print(f"Network Sonifier: {exc}", file=sys.stderr)
        return 1
    finally:
        stop.set()
        if worker is not None:
            worker.join()
        elif source is not None and hasattr(source, "close"):
            source.close()
        if server is not None:
            server.server_close()
        if log is not None:
            log.close()
