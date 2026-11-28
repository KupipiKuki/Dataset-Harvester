"""
R-14 iteration-1 QAQC — is the --timeout knob a true PER-CALL bound?

`urllib.request.urlopen(req, timeout=T)` installs T as the SOCKET timeout
(http.client -> sock.settimeout(T)).  A socket timeout bounds each individual
socket operation, NOT the total duration of a call.  A server that trickles
its response therefore keeps the call alive far beyond T.

This probe drives the REAL _gemma_chat_completion against:
  (a) a server that sends the whole body at once after a delay > T
      -> the socket timeout fires (expected: bounded)
  (b) a server that TRICKLES the body, one chunk every T/2 seconds
      -> does the call still finish after many*T?  (the question)
"""

import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import gemma_dataset_harvester as gh  # noqa: E402

PAYLOAD = b'{"choices": [{"message": {"content": "{}"}}]}'


class DelayOnce(BaseHTTPRequestHandler):
    delay = 1.0

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        time.sleep(self.delay)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(PAYLOAD)))
        self.end_headers()
        self.wfile.write(PAYLOAD)

    def log_message(self, *a):
        pass


class Trickle(BaseHTTPRequestHandler):
    gap = 0.30

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(PAYLOAD)))
        self.end_headers()
        for i in range(0, len(PAYLOAD), 8):
            self.wfile.write(PAYLOAD[i:i + 8])
            self.wfile.flush()
            time.sleep(self.gap)

    def log_message(self, *a):
        pass


def serve(handler):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


def main() -> int:
    # (a) delayed whole body
    srv = serve(DelayOnce)
    port = srv.server_address[1]
    try:
        t0 = time.perf_counter()
        try:
            gh._gemma_chat_completion("m", f"http://127.0.0.1:{port}/v1", "k",
                                      [{"role": "user", "content": "x"}], timeout=0.3)
            print(f"(a) delayed-body: returned normally after "
                  f"{time.perf_counter() - t0:.2f}s (UNEXPECTED)")
        except Exception as exc:
            print(f"(a) delayed-body: raised {type(exc).__name__} after "
                  f"{time.perf_counter() - t0:.2f}s  (socket timeout fires)")
    finally:
        srv.shutdown()
        srv.server_close()

    # (b) trickled body, socket timeout T = 0.3s, gap 0.15s (each chunk < T)
    srv = serve(Trickle)
    port = srv.server_address[1]
    try:
        t0 = time.perf_counter()
        try:
            out = gh._gemma_chat_completion("m", f"http://127.0.0.1:{port}/v1", "k",
                                            [{"role": "user", "content": "x"}], timeout=0.3)
            print(f"(b) trickled-body: RETURNED NORMALLY after "
                  f"{time.perf_counter() - t0:.2f}s "
                  f"(socket timeout 0.3s did NOT bound the call) -> {out[:40]}")
        except Exception as exc:
            print(f"(b) trickled-body: raised {type(exc).__name__} after "
                  f"{time.perf_counter() - t0:.2f}s")
    finally:
        srv.shutdown()
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
