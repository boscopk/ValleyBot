import pytest
from fastapi import HTTPException

from backend.rate_limit import SlidingWindowLimiter, _parse_limit


def test_parse_limit():
    assert _parse_limit("20/hour") == (20, 3600)
    assert _parse_limit("5/minute") == (5, 60)
    assert _parse_limit("10/second") == (10, 1)


def test_limiter_blocks_after_max():
    lim = SlidingWindowLimiter("2/minute")
    lim.check("ip-1")
    lim.check("ip-1")
    with pytest.raises(HTTPException) as exc:
        lim.check("ip-1")
    assert exc.value.status_code == 429
    assert "Retry-After" in exc.value.headers


def test_limiter_is_per_key():
    lim = SlidingWindowLimiter("1/minute")
    lim.check("ip-a")
    lim.check("ip-b")  # chave diferente, não deve estourar
    with pytest.raises(HTTPException):
        lim.check("ip-a")
