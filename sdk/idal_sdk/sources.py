"""Source adapters. Every adapter fetches a byte range of a named object over HTTP(S) with a
keep-alive connection pool (connection reuse was the largest engineering effect measured:
11-12 pp of deadline reliability in iteration 2).

  HttpRangeSource      any HTTP server or CDN that honours Range requests
  S3CompatibleSource   S3 / R2 / B2 / MinIO objects via public or presigned GET URLs
                       (no credentials in the SDK: the caller passes a URL signer)
  PeerSource           an *authorised* peer: HTTP range server plus a bearer token issued by
                       the content owner; unauthorised peers must never be configured
"""
import http.client, threading, time, urllib.parse
from dataclasses import dataclass, field

BLOCK = 65536

class SourceError(Exception): pass

@dataclass
class Source:
    name: str
    price_per_gb: float                 # USD per GB (10^9 bytes) this source charges for bytes sent
    concurrency: int = 2                # parallel range requests allowed on this source
    holds: object = None                # callable(object_name) -> bool, or None = holds everything
    prior_mib_s: float = 4.             # initial goodput estimate before any observation
    complete: bool = True               # advertises every chunk of every object it holds

    def has(self, obj): return True if self.holds is None else bool(self.holds(obj))
    def url_for(self, obj): raise NotImplementedError
    def headers(self): return {}

    # --- connection pool (keep-alive) -------------------------------------------------------------
    def __post_init__(self):
        self._free = {}; self._lock = threading.Lock(); self.cold_connections = 0; self.setup_seconds = []
    def _conn(self, scheme, host):
        key = (scheme, host)
        with self._lock:
            free = self._free.setdefault(key, [])
            if free: return free.pop(), False
            self.cold_connections += 1
        cls = http.client.HTTPSConnection if scheme == 'https' else http.client.HTTPConnection
        return cls(host, timeout=10), True
    def _release(self, scheme, host, c):
        with self._lock: self._free.setdefault((scheme, host), []).append(c)
    def close(self):
        with self._lock:
            for cs in self._free.values():
                for c in cs: c.close()
            self._free.clear()

    def fetch_range(self, obj, a, b, cancel, timeout):
        """GET bytes a..b (inclusive). Returns (status, bytes, seconds); status in
        ok / timeout / cancelled / down / dropped. Never raises for network errors."""
        u = urllib.parse.urlsplit(self.url_for(obj)); path = u.path + ('?' + u.query if u.query else '')
        t0 = time.monotonic(); got = bytearray(); reusable = False
        c, cold = self._conn(u.scheme, u.netloc)
        try:
            c.timeout = max(.2, timeout)
            if cold:
                c.connect(); self.setup_seconds.append(time.monotonic() - t0)
            c.request('GET', path, headers={'Range': f'bytes={a}-{b}', **self.headers()})
            r = c.getresponse()
            if r.status not in (200, 206):
                r.read(); reusable = True; return 'down', bytes(got), time.monotonic() - t0
            want = b - a + 1
            if r.status == 200:                       # server ignored Range: skip to offset a
                skip = a
                while skip > 0:
                    x = r.read(min(BLOCK, skip))
                    if not x: return 'dropped', b'', time.monotonic() - t0
                    skip -= len(x)
            while len(got) < want:
                if cancel.is_set(): return 'cancelled', bytes(got), time.monotonic() - t0
                if time.monotonic() - t0 > timeout: return 'timeout', bytes(got), time.monotonic() - t0
                x = r.read(min(BLOCK, want - len(got)))
                if not x: return 'dropped', bytes(got), time.monotonic() - t0
                got += x
            reusable = r.status == 206
            return 'ok', bytes(got), time.monotonic() - t0
        except Exception:
            return 'dropped', bytes(got), time.monotonic() - t0
        finally:
            if reusable: self._release(u.scheme, u.netloc, c)
            else: c.close()

@dataclass
class HttpRangeSource(Source):
    base_url: str = ''
    extra_headers: dict = field(default_factory=dict)
    def url_for(self, obj): return self.base_url.rstrip('/') + '/' + urllib.parse.quote(obj)
    def headers(self): return dict(self.extra_headers)

@dataclass
class S3CompatibleSource(Source):
    """`signer(object_name) -> URL`: a public-bucket URL builder or a presigned-URL function the
    caller owns (credentials stay outside the SDK)."""
    signer: object = None
    def url_for(self, obj):
        if self.signer is None: raise SourceError('S3CompatibleSource needs a signer')
        return self.signer(obj)

@dataclass
class PeerSource(HttpRangeSource):
    """An authorised peer. `token` is a per-peer bearer token issued by the content owner's
    tracker; peers are never trusted for integrity (every chunk is hash-checked)."""
    token: str = ''
    def headers(self):
        h = dict(self.extra_headers)
        if self.token: h['Authorization'] = 'Bearer ' + self.token
        return h
