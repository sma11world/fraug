import httpx
import pytest


def test_the_internet_guard_blocks_outside_hosts():
    with pytest.raises(RuntimeError, match="tried to reach"):
        httpx.get("https://93.184.216.34", timeout=2)
