"""Common normalization for the two verified OAuth access profiles."""
import re
from urllib.parse import urlsplit

def scope_set(value):
    if value=='':return frozenset()
    # RFC 6749 section 3.3, ASCII SP is the only scope separator.
    if type(value) is not str or len(value)>32768:raise ValueError('Invalid scope')
    parts=value.split(' ')
    if not all(re.fullmatch(r'[\x21\x23-\x5b\x5d-\x7e]+',s) for s in parts):raise ValueError('Invalid scope')
    return frozenset(parts)

def reviewed_https(value):
    if type(value) is not str or not value.startswith('https://') or len(value)>2048 or any(
        not 33<=ord(c)<=126 or c in '@?#\\' for c in value):raise ValueError('Invalid HTTPS URL')
    p=urlsplit(value)
    if not p.hostname or '%' in p.netloc or p.netloc.endswith(':') or p.port==0:raise ValueError('Invalid HTTPS authority')
    return value
