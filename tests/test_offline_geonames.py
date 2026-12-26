import socket

from fastapi.testclient import TestClient
import pytest

from app.core.config import settings
from app.main import app
from app.services import kerykeion_service


def test_production_still_looks_up_a_city_without_coordinates(monkeypatch):
    def fetch(location, *_args):
        location.lng, location.lat, location.tz_str, location.nation = 12.4964, 41.9028, "Europe/Rome", "IT"

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(kerykeion_service.LocationData, "fetch_from_geonames", fetch)
    birth = dict(name="City", city="Rome", nation="IT", year=1990, month=5, day=15, hour=14, minute=30)
    client, headers = TestClient(app), {"X-API-Key": settings.API_KEY}
    by_city = client.post("/api/v1/birth/data", json={"subject": birth}, headers=headers)
    located = {**birth, "longitude": 12.4964, "latitude": 41.9028, "timezone": "Europe/Rome"}
    assert by_city.status_code == 200
    assert by_city.json() == client.post("/api/v1/birth/data", json={"subject": located}, headers=headers).json()


def test_unmocked_network_connections_fail_loudly():
    with socket.socket() as connection, pytest.raises(pytest.fail.Exception, match="Network access is disabled"):
        connection.connect(("127.0.0.1", 9))
