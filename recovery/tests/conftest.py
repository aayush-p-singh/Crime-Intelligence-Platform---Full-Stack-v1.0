"""Recovery and existing briefing tests must not spend provider credits."""
import socket
import pytest


@pytest.fixture(autouse=True)
def block_external_network(monkeypatch):
    original = socket.socket.connect

    def guarded(sock, address):
        if isinstance(address, tuple) and address[0] in {"127.0.0.1", "::1"}:
            return original(sock, address)
        raise RuntimeError("External network blocked in recovery tests")

    monkeypatch.setattr(socket.socket, "connect", guarded)
