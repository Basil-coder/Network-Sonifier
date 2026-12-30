import unittest

from network_sonifier.core import Counters, Detector, Sample, map_to_sound


def sample(pps=100.0, errors=0, drops=0, reset=False):
    return Sample("2026-01-01T12:00:00+00:00", pps, 0, pps * 500, 0,
                  errors, drops, 1.0, reset)


class CoreTests(unittest.TestCase):
    def test_counter_deltas(self):
        old = Counters(100, 100, 1000, 1000, 1, 2)
        new = Counters(160, 120, 1800, 1400, 3, 4)
        s = new.delta(old, 2, "timestamp")
        self.assertEqual((s.rx_pps, s.tx_pps, s.rx_bps, s.tx_bps, s.errors, s.drops),
                         (30, 10, 3200, 1600, 2, 2))

    def test_counter_reset(self):
        s = Counters(1, 2, 3, 4).delta(Counters(10, 20, 30, 40), 1, "timestamp")
        self.assertTrue(s.reset)
        self.assertEqual(s.pps, 0)

    def test_invalid_interval(self):
        with self.assertRaises(ValueError):
            Counters(1, 2, 3, 4).delta(Counters(0, 0, 0, 0), 0, "timestamp")

    def test_sound_mapping(self):
        self.assertEqual(map_to_sound(0, 0).frequency, 200)
        self.assertEqual(map_to_sound(1000, 0).intensity, .5)
        self.assertEqual(map_to_sound(5000, 0).frequency, 400)
        self.assertEqual(map_to_sound(5000, 0).intensity, 1)
        self.assertTrue(map_to_sound(0, 1).alert)

    def test_invalid_metrics(self):
        for value in (float("nan"), float("inf"), -1):
            with self.assertRaises(ValueError):
                sample(value)
            with self.assertRaises(ValueError):
                map_to_sound(value, 0)

    def test_static_detection_and_cooldown(self):
        d = Detector(pps_limit=2000, cooldown=3)
        events, _ = d.check(sample(2500))
        self.assertEqual([e.code for e in events], ["traffic_limit"])
        self.assertEqual(d.check(sample(2500))[0], [])
        self.assertEqual(d.check(sample(2500))[0], [])
        self.assertEqual(len(d.check(sample(2500))[0]), 1)
        d.check(sample())
        self.assertEqual(len(d.check(sample(2500))[0]), 1)

    def test_rolling_baseline(self):
        d = Detector(warmup=3)
        for _ in range(3):
            self.assertEqual(d.check(sample())[0], [])
        events, threshold = d.check(sample(300))
        self.assertEqual(threshold, 200)
        self.assertEqual(events[0].code, "traffic_spike")
        self.assertEqual(list(d.baseline), [100, 100, 100])

    def test_errors_and_drops(self):
        d = Detector()
        events, _ = d.check(sample(errors=1, drops=2))
        self.assertEqual({e.code for e in events}, {"interface_errors", "packet_drops"})

    def test_reset_restarts_baseline(self):
        d = Detector(warmup=2)
        d.check(sample()); d.check(sample())
        d.check(sample(reset=True))
        self.assertEqual(len(d.baseline), 0)

    def test_invalid_detector_configuration(self):
        with self.assertRaises(ValueError):
            Detector(warmup=10, window=3)
