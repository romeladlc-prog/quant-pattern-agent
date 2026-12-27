"""The offline guard also holds where a local proxy gives access to the internet."""
import os

import pytest
import requests


@pytest.fixture(scope="module", autouse=True)
def local_proxy():
    with pytest.MonkeyPatch.context() as patch:
        for name in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
            patch.setenv(name, "http://127.0.0.1:9")
        yield


def test_a_local_proxy_is_not_a_way_out():
    assert not {"HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"} & set(os.environ)
    with pytest.raises(RuntimeError, match="not allowed in offline tests"):
        requests.get("http://192.0.2.1", timeout=5)  # an address, so no name is looked up
