"""Local administrator-selected executable; no request-controlled PATH search."""
import hashlib
import hmac
import os
from pathlib import Path


def trusted_uvx():
    configured = os.environ.get('ORIGEN_UVX_PATH')
    candidate = Path(configured) if configured else Path.home() / '.local' / 'bin' / ('uvx.exe' if os.name == 'nt' else 'uvx')
    if not candidate.is_absolute():
        raise ValueError('Configure an absolute reviewed uvx executable path')
    if candidate.is_symlink():
        raise ValueError("Executable symlink not allowed")
    candidate = candidate.resolve(strict=True)
    if not candidate.is_file() or candidate.name.lower() not in ('uvx', 'uvx.exe'):
        raise ValueError('Invalid uvx executable')
    if os.name == 'nt' and candidate.suffix.lower() != '.exe':
        raise ValueError('Windows uvx must be an executable, not a shell script')
    expected = os.environ.get('ORIGEN_UVX_SHA256')
    if not expected:
        raise ValueError("Configure independently reviewed ORIGEN_UVX_SHA256")
    if expected is not None:
        if len(expected) != 64 or any(c not in '0123456789abcdefABCDEF' for c in expected):
            raise ValueError('Invalid configured executable digest')
        with candidate.open('rb') as fp:
            actual = hashlib.file_digest(fp, 'sha256').hexdigest()
        if not hmac.compare_digest(actual, expected.lower()):
            raise ValueError('Executable digest mismatch')
    return candidate
