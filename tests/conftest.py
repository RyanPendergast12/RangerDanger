"""Test-wide guard: no test may open a socket to port 8087, where the owner's local AI server runs.

Tests use mocked endpoints (httpx.MockTransport). If anything tries to connect to 8087 the connect call raises an
AssertionError (which HTTP clients do not swallow) and the test also fails afterwards in case it was caught.
"""
import socket

import pytest

FORBIDDEN_PORT = 8087


def _port(address) -> int | None:
    try:
        return int(address[1])
    except (TypeError, IndexError, ValueError):
        return None


@pytest.fixture(autouse=True)
def no_local_ai_server(monkeypatch):
    attempts: list = []

    def refuse(address):
        attempts.append(address)
        raise AssertionError(f"TEST TRIED TO REACH PORT {FORBIDDEN_PORT} (local AI server): {address!r}")

    real_connect, real_ex, real_create = socket.socket.connect, socket.socket.connect_ex, socket.create_connection

    def connect(self, address):
        if _port(address) == FORBIDDEN_PORT:
            refuse(address)
        return real_connect(self, address)

    def connect_ex(self, address):
        if _port(address) == FORBIDDEN_PORT:
            refuse(address)
        return real_ex(self, address)

    def create_connection(address, *a, **k):
        if _port(address) == FORBIDDEN_PORT:
            refuse(address)
        return real_create(address, *a, **k)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket, "create_connection", create_connection)
    yield attempts
    assert not attempts, f"a test attempted a connection to port {FORBIDDEN_PORT}: {attempts}"


@pytest.fixture(autouse=True)
def no_real_serial_port(monkeypatch):
    """A test that forgot to patch serial.Serial must fail loudly, never open a real COM port."""
    import serial

    def refuse(*a, **k):
        raise AssertionError(f"TEST TRIED TO OPEN A REAL SERIAL PORT: {a!r}")
    monkeypatch.setattr(serial, "Serial", refuse)
