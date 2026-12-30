import unittest
from network_sonifier.cli import parse_args

class CLITests(unittest.TestCase):
    def test_demo_defaults(self):
        self.assertEqual(parse_args([]).mode, "demo")

    def test_invalid_options(self):
        for args in (["--interval", "nan"], ["--mode", "replay"], ["--interface", "eth0"], ["--samples", "0"]):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                parse_args(args)
