"""IDAL SDK: cost-aware, deadline-aware multi-source delivery (no ML). See SDK_SPEC.md."""
from .manifest import Manifest, build_manifest
from .sources import Source, HttpRangeSource, S3CompatibleSource, PeerSource, SourceError
from .engine import fetch, FetchResult, FetchError, BudgetExceeded
from .testserver import RangeServer

__all__ = ['Manifest', 'build_manifest', 'Source', 'HttpRangeSource', 'S3CompatibleSource', 'PeerSource', 'SourceError',
           'fetch', 'FetchResult', 'FetchError', 'BudgetExceeded', 'RangeServer']
__version__ = '0.1.0'
