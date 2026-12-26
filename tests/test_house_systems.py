import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

BIRTH = dict(
    name="A", year=1990, month=5, day=15, hour=14, minute=30, latitude=41.9, longitude=12.5, timezone="Europe/Rome"
)


@pytest.mark.parametrize("house_system", ["Equal", "E", "A"])
def test_equal_houses_are_thirty_degrees_wide(house_system):
    response = TestClient(app).post(
        "/api/v1/birth/chart",
        json={"subject": BIRTH, "config": {"house_system": house_system}},
        headers={"X-API-Key": settings.API_KEY},
    )
    assert response.status_code == 200, response.text
    first, second = response.json()["data"]["houses"][:2]
    assert (second["abs_pos"] - first["abs_pos"]) % 360 == pytest.approx(30)
