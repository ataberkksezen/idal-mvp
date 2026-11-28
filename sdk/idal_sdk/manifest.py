"""Object manifests: size, chunk size, per-chunk SHA-256 and whole-object SHA-256. The manifest
must come from the content owner over an authenticated channel; it is the integrity root."""
import hashlib, json
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class Manifest:
    name: str
    size: int
    chunk: int
    chunks: tuple          # hex SHA-256 per chunk
    sha256: str

    @property
    def n(self): return len(self.chunks)
    def span(self, i): return i * self.chunk, min(self.size, (i + 1) * self.chunk) - 1
    def to_json(self): return json.dumps(dict(asdict(self), chunks=list(self.chunks)))
    @classmethod
    def from_json(cls, s):
        d = json.loads(s); d['chunks'] = tuple(d['chunks']); return cls(**d)

def build_manifest(name, data=None, path=None, chunk=1 << 20):
    """From bytes or a file path (streamed, so multi-GB files are fine)."""
    hs, whole, size = [], hashlib.sha256(), 0
    fh = open(path, 'rb') if path else None
    try:
        off = 0
        while True:
            blk = fh.read(chunk) if fh else data[off:off + chunk]
            if not blk: break
            off += len(blk); size += len(blk); whole.update(blk); hs.append(hashlib.sha256(blk).hexdigest())
    finally:
        if fh: fh.close()
    return Manifest(name, size, chunk, tuple(hs), whole.hexdigest())
