"""Block external requests throughout the API suite."""

import socket

import pytest


def pytest_configure(config):
    def deny_network(*args, **kwargs):
        pytest.fail("Network access is disabled in tests")

    patch = pytest.MonkeyPatch()
    config.add_cleanup(patch.undo)
    patch.setattr(socket.socket, "connect", deny_network)
    patch.setattr(socket.socket, "connect_ex", deny_network)
    patch.setattr(socket, "getaddrinfo", deny_network)
