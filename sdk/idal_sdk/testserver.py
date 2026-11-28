"""A small Range-capable HTTP source server, used by the tests, the examples and the pilot.

It serves files from a directory (or in-memory objects) with optional pacing, first-byte
latency, connection-setup delay, outages, corruption and bearer-token checks, and logs every
response (bytes, start, duration) so real per-source upload traces can be recorded.

    py -3 -m idal_sdk.testserver --dir objects --host 0.0.0.0 --port 9001 [--token T] [--log up.jsonl]

On loopback with pacing it is an *emulated* network. Run on separate machines without pacing,
it is a genuine independent-internet source.
"""
import argparse, http.server, json, os, socketserver, threading, time, urllib.parse

BLOCK = 16384; MIB = 2 ** 20

class _H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def setup(self):
        super().setup()
        if self.server.setup_s: time.sleep(self.server.setup_s)
    def do_GET(self):
        S = self.server; name = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path.lstrip('/'))
        if S.token and self.headers.get('Authorization') != 'Bearer ' + S.token: return self._send(401)
        if S.down(): self.close_connection = True; return self._send(503)
        data = S.get(name)
        if data is None: return self._send(404)
        rng = self.headers.get('Range'); a, b = 0, len(data) - 1
        if rng and rng.startswith('bytes='):
            x, y = rng[6:].split('-'); a = int(x); b = min(int(y), len(data) - 1) if y else len(data) - 1
        body = data[a:b + 1]
        if S.corrupt: body = bytes(v ^ 0x5A for v in body)
        if S.latency: time.sleep(S.latency)
        self.send_response(206 if rng else 200); self.send_header('Content-Length', str(len(body))); self.end_headers()
        t0 = time.time(); off = 0; due = time.monotonic()
        with S.lock: S.active += 1
        try:
            while off < len(body):
                if S.down(): self.close_connection = True; return
                blk = body[off:off + BLOCK]
                if S.rate:
                    with S.lock: share = S.rate() / max(1, S.active)
                    if share <= 0: self.close_connection = True; return
                    due = max(due, time.monotonic()) + len(blk) / MIB / share; time.sleep(max(0., due - time.monotonic()))
                self.wfile.write(blk); off += len(blk)
        except (ConnectionError, OSError): self.close_connection = True
        finally:
            with S.lock:
                S.active -= 1; S.sent += off; S.log.append(dict(obj=name, a=a, bytes=off, start=t0, seconds=time.time() - t0))
    def _send(self, code):
        self.send_response(code); self.send_header('Content-Length', '0'); self.end_headers()

class RangeServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True; allow_reuse_address = True
    def __init__(self, objects=None, directory=None, host='127.0.0.1', port=0, rate_mib_s=None, latency=0., setup_s=0.,
                 corrupt=False, token='', outage=None):
        """rate_mib_s: None (unpaced), a number, or a callable(t_since_start) -> MiB/s.
        outage: optional (start_s, end_s) during which requests fail and transfers drop."""
        super().__init__((host, port), _H)
        self.objects = objects or {}; self.directory = directory; self.latency = latency; self.setup_s = setup_s
        self.corrupt = corrupt; self.token = token; self.lock = threading.Lock(); self.active = 0; self.sent = 0; self.log = []
        self.t0 = time.monotonic(); self.outage = outage
        r = rate_mib_s
        self.rate = None if r is None else (lambda: r(time.monotonic() - self.t0)) if callable(r) else (lambda: float(r))
        self._cache = {}
    def down(self):
        if not self.outage: return False
        t = time.monotonic() - self.t0; return self.outage[0] <= t < self.outage[1]
    def get(self, name):
        if name in self.objects: return self.objects[name]
        if self.directory:
            p = os.path.realpath(os.path.join(self.directory, name))
            if not p.startswith(os.path.realpath(self.directory) + os.sep) or not os.path.isfile(p): return None
            if p not in self._cache:
                with open(p, 'rb') as fh: self._cache[p] = fh.read()
            return self._cache[p]
        return None
    @property
    def url(self): return f'http://{self.server_address[0]}:{self.server_address[1]}'
    def start(self):
        threading.Thread(target=self.serve_forever, kwargs={'poll_interval': .05}, daemon=True).start(); return self
    def stop(self): self.shutdown(); self.server_close()

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--dir', required=True); p.add_argument('--host', default='127.0.0.1'); p.add_argument('--port', type=int, default=9001)
    p.add_argument('--token', default=''); p.add_argument('--rate', type=float); p.add_argument('--log', help='write per-response upload trace (JSONL) here on exit')
    a = p.parse_args()
    s = RangeServer(directory=a.dir, host=a.host, port=a.port, rate_mib_s=a.rate, token=a.token)
    print(f'serving {a.dir} on {s.url} (token {"on" if a.token else "off"})', flush=True)
    try: s.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        if a.log:
            with open(a.log, 'w') as fh:
                for r in s.log: fh.write(json.dumps(r) + '\n')

if __name__ == '__main__': main()
