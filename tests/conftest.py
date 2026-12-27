"""Offline guard: any test that opens a network connection fails."""
import socket

import pytest


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    connect = socket.socket.connect

    def blocked(*args, **kwargs):
        raise RuntimeError("Network access is not allowed in offline tests")

    def loopback_only(self, address):
        # On Windows asyncio builds its internal socket pair over 127.0.0.1.
        if isinstance(address, tuple) and address[0] in ("127.0.0.1", "::1"):
            return connect(self, address)
        return blocked()
    monkeypatch.setattr(socket.socket, "connect", loopback_only)
    monkeypatch.setattr(socket, "create_connection", blocked)
