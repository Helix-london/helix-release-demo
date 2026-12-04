"""Exercise the real HTTP handler on an isolated loopback port."""
from contextlib import contextmanager
from http.server import HTTPServer
import json
import math
import os
from pathlib import Path
import sys
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from service import Handler


@contextmanager
def service():
    class QuietHandler(Handler):
        def log_message(self, *args):
            pass

    with patch.dict(os.environ, RELEASE="test", STAGING_CONFIG="valid"):
        with HTTPServer(("127.0.0.1", 0), QuietHandler) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                yield f"http://127.0.0.1:{server.server_port}"
            finally:
                server.shutdown()
                thread.join()


def read(url):
    with urlopen(url, timeout=2) as response:
        return json.load(response)


class HttpContract(unittest.TestCase):
    def test_handover_cases(self):
        with service() as base:
            for query, expected in [
                ("", False), ("?site=", False), ("?site=signed&site=", False),
                ("?site=signed&site=pending&site=signed", False),
                ("?site=signed&site=signed&site=signed", True),
            ]:
                with self.subTest(query=query):
                    self.assertEqual(read(base + "/handover" + query),
                                     {"release": "test", "invoice_ready": expected})

    def test_readiness_and_unknown_route(self):
        with service() as base:
            self.assertTrue(read(base + "/health")["ready"])
            with patch.dict(os.environ, STAGING_CONFIG="invalid"):
                with self.assertRaises(HTTPError) as error:
                    read(base + "/health")
                self.assertEqual(error.exception.code, 503)
            with self.assertRaises(HTTPError) as error:
                read(base + "/missing")
            self.assertEqual(error.exception.code, 404)


def measure():
    # Loopback smoke budget only. It does not characterise production capacity.
    durations = []
    with service() as base:
        for _ in range(100):
            started = time.perf_counter()
            body = read(base + "/handover?site=signed&site=pending")
            if body != {"release": "test", "invoice_ready": False}:
                raise RuntimeError(f"Unexpected business response: {body}")
            durations.append((time.perf_counter() - started) * 1000)
    p95 = sorted(durations)[math.ceil(len(durations) * .95) - 1]
    print(f"100/100 handover requests correct; p95 {p95:.2f}ms; local budget 100ms")
    if p95 > 100:
        raise SystemExit(1)


if __name__ == "__main__":
    if sys.argv[1:] == ["--performance"]:
        measure()
    else:
        unittest.main()
