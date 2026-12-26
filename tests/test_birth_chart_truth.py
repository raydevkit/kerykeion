"""Fixed births checked against an independent calculation.

The fixture was not made with this library: Sun and Moon come from NASA's JPL DE421 through Skyfield, the houses from
the Placidus formula, and the UTC time from the IANA time zone data 2026f.
"""

from datetime import datetime, timedelta
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.main import app
from app.services import calculation_service
from kerykeion import AstrologicalSubjectFactory

client = TestClient(app)
HEADERS = {"X-API-Key": settings.API_KEY}
BIRTHS = json.loads((Path(__file__).parent / "fixtures" / "birth_chart_truth.json").read_text())


def _apart(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def _birth(local: str, zone: str, latitude: float, longitude: float) -> dict:
    moment = datetime.fromisoformat(local)
    response = client.post(
        "/api/v1/birth/data",
        headers=HEADERS,
        json={
            "subject": {
                "name": "Test",
                "year": moment.year,
                "month": moment.month,
                "day": moment.day,
                "hour": moment.hour,
                "minute": moment.minute,
                "longitude": longitude,
                "latitude": latitude,
                "timezone": zone,
            }
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("birth", BIRTHS, ids=[birth["case"] for birth in BIRTHS])
def test_birth_matches_independent_calculation(birth):
    chart = _birth(birth["local"], birth["timezone"], birth["latitude"], birth["longitude"])

    assert _apart(chart["sun"]["abs_pos"], birth["sun"]) < 0.002
    assert _apart(chart["moon"]["abs_pos"], birth["moon"]) < 0.002
    assert [h for h, true in zip(chart["houses"], birth["houses"]) if _apart(h["abs_pos"], true) > 0.01] == []


@pytest.mark.parametrize("zone", ["UTC", "Europe/Rome", "America/Sao_Paulo", "America/Mexico_City", "Asia/Kolkata"])
def test_sky_now_is_the_same_moment_in_every_zone(zone):
    params = {"timezone": zone, "longitude": -46.63, "latitude": -23.55}
    here = client.get("/api/v1/sky/now", headers=HEADERS, params=params).json()
    utc = client.get("/api/v1/sky/now", headers=HEADERS, params={**params, "timezone": "UTC"}).json()

    # The two calls may fall on either side of a minute: the first house moves about a quarter degree in one.
    assert _apart(here["moon"]["abs_pos"], utc["moon"]["abs_pos"]) < 0.03
    assert _apart(here["houses"][0]["abs_pos"], utc["houses"][0]["abs_pos"]) < 1


@pytest.mark.parametrize("utc", ["2026-10-25T00:30:00", "2026-10-25T01:30:00", "2027-03-28T01:30:00"])
def test_sky_answers_on_the_nights_the_clocks_change(monkeypatch, utc):
    class Frozen(datetime):
        @classmethod
        def now(cls, tz):
            return cls.fromisoformat(utc).replace(tzinfo=tz)

    monkeypatch.setattr(calculation_service, "datetime", Frozen)
    params = {"longitude": 12.5, "latitude": 41.9}
    for path in ("now", "moon-phase"):
        answers = [
            client.get(f"/api/v1/sky/{path}", headers=HEADERS, params={**params, "timezone": zone})
            for zone in ("Europe/Rome", "UTC")
        ]
        assert [answer.status_code for answer in answers] == [200, 200]
        if path == "now":
            rome, true = (answer.json()["houses"][0]["abs_pos"] for answer in answers)
            assert _apart(rome, true) < 0.001


@pytest.mark.parametrize(
    "zone, first",
    [
        ("Europe/Rome", "2026-10-25T00:30:00+00:00"),
        # The clock went back here without a change of summer time.
        ("Europe/London", "1971-10-31T01:47:00+00:00"),
        ("Europe/Moscow", "2014-10-25T21:30:00+00:00"),
    ],
)
def test_utc_moment_keeps_its_hour_when_the_local_clock_repeats_it(zone, first):
    for moment in (datetime.fromisoformat(first), datetime.fromisoformat(first) + timedelta(hours=1)):
        subject = AstrologicalSubjectFactory.from_iso_utc_time(
            name="Return", iso_utc_time=moment.isoformat(), tz_str=zone, lng=12.5, lat=41.9, online=False
        )
        assert datetime.fromisoformat(subject.iso_formatted_utc_datetime) == moment


def test_time_zone_data_is_recent_enough():
    # GeoNames already answers with this zone (2025b) for towns in the south of Chile.
    assert ZoneInfo("America/Coyhaique").key == "America/Coyhaique"


@pytest.mark.parametrize("zone, local, utc", [
    ("Europe/Madrid", "1900-03-21T00:00", "1900-03-21T00:15"),
    ("Africa/Monrovia", "1919-02-28T23:59", "1919-03-01T00:42"),
    ("Europe/London", "1943-06-21T15:15", "1943-06-21T13:15"),
    ("Europe/Dublin", "2026-10-25T01:30", "2026-10-25T00:30"),
    ("Europe/Dublin", "2026-03-29T01:30", "2026-03-29T01:30"),
    ("America/New_York", "2026-11-01T01:30", "2026-11-01T06:30"),
    ("America/New_York", "2026-03-08T02:30", "2026-03-08T07:30"),
])
def test_birth_uses_v5_local_time_rules(zone, local, utc):
    assert _birth(local, zone, 40, -4) == _birth(utc, "UTC", 40, -4)


def test_sky_keeps_the_28_equal_phase_bins(monkeypatch):
    class Frozen(datetime):
        @classmethod
        def now(cls, tz):
            return cls(2026, 5, 1, tzinfo=tz)

    monkeypatch.setattr(calculation_service, "datetime", Frozen)
    for endpoint, field in (("now", "lunar_phase"), ("moon-phase", "phase")):
        response = client.get(f"/api/v1/sky/{endpoint}", headers=HEADERS, params={"timezone": "Asia/Tokyo"})
        sky = response.json()
        assert sky["location"]["timezone"] == "Asia/Tokyo"
        assert (sky[field]["name"], sky[field]["emoji"]) == ("Full Moon", "🌕")
