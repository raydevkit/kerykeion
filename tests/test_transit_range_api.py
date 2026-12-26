from datetime import date, datetime, timedelta, timezone
import time
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
import pytest
import libephemeris as ephe

from app.core.config import settings
from app.main import app
from app.services import transit_service
from app.services.transit_service import (
    MAJOR_ACTIVE_ASPECTS,
    TRANSIT_PLANETS,
    _ephemeris_day_chunks,
    calculate_transit_range,
    collapse_transit_moments,
)

client = TestClient(app)
HEADERS = {"X-API-Key": settings.API_KEY}
SUBJECT = {
    "name": "Test",
    "year": 1990,
    "month": 5,
    "day": 15,
    "hour": 14,
    "minute": 30,
    "longitude": 12.4964,
    "latitude": 41.9028,
    "timezone": "Europe/Rome",
    "city": "Rome",
    "nation": "IT",
}

ALLOWED_PLANETS = set(TRANSIT_PLANETS)
ALLOWED_ASPECTS = {"conjunction", "opposition", "square", "trine", "sextile"}
DEFAULT_ORBS = {a["name"]: a["orb"] for a in MAJOR_ACTIVE_ASPECTS}
ASPECT_DEGREES = {
    "conjunction": 0,
    "sextile": 60,
    "square": 90,
    "trine": 120,
    "opposition": 180,
}
BODIES = {
    "Sun": ephe.SUN,
    "Moon": ephe.MOON,
    "Mercury": ephe.MERCURY,
    "Venus": ephe.VENUS,
    "Mars": ephe.MARS,
    "Jupiter": ephe.JUPITER,
    "Saturn": ephe.SATURN,
    "Uranus": ephe.URANUS,
    "Neptune": ephe.NEPTUNE,
    "Pluto": ephe.PLUTO,
}


def _julian(dt: datetime) -> float:
    utc = dt.astimezone(timezone.utc)
    hours = utc.hour + utc.minute / 60 + (utc.second + utc.microsecond / 1e6) / 3600
    return ephe.julday(utc.year, utc.month, utc.day, hours)


def _longitude(dt: datetime, planet: str) -> float:
    return ephe.calc_ut(_julian(dt), BODIES[planet])[0][0]


def _orb_for_aspect(lon_a: float, lon_b: float, aspect: str) -> float:
    sep = abs((lon_a - lon_b + 180) % 360 - 180)
    return abs(sep - ASPECT_DEGREES[aspect])


def test_transit_range_shape_sorting_and_ephemeris_accuracy():
    response = client.post(
        "/api/v1/transit/range",
        json={"subject": SUBJECT, "start": "2026-06-01", "days": 7},
        headers=HEADERS,
    )

    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {"start", "days", "events"}
    assert body["start"] == "2026-06-01"
    assert body["days"] == 7
    events = body["events"]
    assert len(events) > 0

    rome = ZoneInfo("Europe/Rome")
    birth_utc = datetime(1990, 5, 15, 12, 30, tzinfo=timezone.utc)
    natal_lons = {name: _longitude(birth_utc, name) for name in ALLOWED_PLANETS}

    parsed_times = []
    for event in events:
        assert set(event.keys()) == {"date", "transiting", "natal", "aspect", "orb", "exact_at"}
        assert event["transiting"] in ALLOWED_PLANETS
        assert event["natal"] in ALLOWED_PLANETS
        assert event["aspect"] in ALLOWED_ASPECTS
        assert isinstance(event["orb"], (int, float))
        assert 0.0 <= event["orb"] <= DEFAULT_ORBS[event["aspect"]]

        exact_dt = datetime.fromisoformat(event["exact_at"])
        assert exact_dt.tzinfo is not None
        assert exact_dt.utcoffset() == timedelta(0)
        parsed_times.append(exact_dt)

        assert event["date"] == exact_dt.astimezone(rome).date().isoformat()
        assert "2026-06-01" <= event["date"] <= "2026-06-07"

    assert parsed_times == sorted(parsed_times)

    # Independent check against raw LibEphemeris for a sample of returned events.
    for event in events[:10]:
        exact_dt = datetime.fromisoformat(event["exact_at"])
        expected_orb = _orb_for_aspect(
            _longitude(exact_dt, event["transiting"]),
            natal_lons[event["natal"]],
            event["aspect"],
        )
        assert abs(event["orb"] - expected_orb) < 0.01


def test_transit_range_defaults_and_timezone_boundaries():
    default_resp = client.post("/api/v1/transit/range", json={"subject": SUBJECT}, headers=HEADERS)
    assert default_resp.status_code == 200
    default_body = default_resp.json()
    assert default_body["start"] == datetime.now(timezone.utc).date().isoformat()
    assert default_body["days"] == 7

    tokyo_resp = client.post(
        "/api/v1/transit/range",
        json={"subject": SUBJECT, "start": "2026-06-01", "days": 3, "timezone": "Asia/Tokyo"},
        headers=HEADERS,
    )
    assert tokyo_resp.status_code == 200
    tokyo_tz = ZoneInfo("Asia/Tokyo")
    for event in tokyo_resp.json()["events"]:
        exact_dt = datetime.fromisoformat(event["exact_at"])
        assert event["date"] == exact_dt.astimezone(tokyo_tz).date().isoformat()
        assert "2026-06-01" <= event["date"] <= "2026-06-03"

    # DST spring-forward in New York (2026-03-08 02:00 does not exist) must not fail.
    dst_resp = client.post(
        "/api/v1/transit/range",
        json={"subject": SUBJECT, "start": "2026-03-08", "days": 2, "timezone": "America/New_York"},
        headers=HEADERS,
    )
    assert dst_resp.status_code == 200
    assert {event["date"] for event in dst_resp.json()["events"]}.issubset({"2026-03-08", "2026-03-09"})

    bad_tz_resp = client.post(
        "/api/v1/transit/range",
        json={"subject": SUBJECT, "start": "2026-06-01", "days": 1, "timezone": "Not/A_Timezone"},
        headers=HEADERS,
    )
    assert bad_tz_resp.status_code == 400
    assert bad_tz_resp.json()["detail"]["error"] == "INVALID_INPUT"


@pytest.mark.parametrize("days", [0, 31, -5])
def test_transit_range_rejects_out_of_bounds_days(days):
    response = client.post(
        "/api/v1/transit/range",
        json={"subject": SUBJECT, "start": "2026-06-01", "days": days},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_transit_range_single_day_bound():
    response = client.post(
        "/api/v1/transit/range",
        json={"subject": SUBJECT, "start": "2026-06-01", "days": 1},
        headers=HEADERS,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["days"] == 1
    assert all(event["date"] == "2026-06-01" for event in body["events"])


def test_transit_range_requires_api_key():
    assert client.post("/api/v1/transit/range", json={"subject": SUBJECT}).status_code == 401


def test_transit_range_fixture_subject_gets_moon_event_every_three_days():
    start = date(2026, 6, 1)
    days = 15
    response = client.post(
        "/api/v1/transit/range",
        json={"subject": SUBJECT, "start": start.isoformat(), "days": days},
        headers=HEADERS,
    )

    assert response.status_code == 200
    moon_dates = [
        date.fromisoformat(event["date"])
        for event in response.json()["events"]
        if event["transiting"] == "Moon"
    ]
    assert len(moon_dates) >= days // 3
    for offset in range(0, days, 3):
        window_start = start + timedelta(days=offset)
        window_end = window_start + timedelta(days=2)
        assert any(window_start <= d <= window_end for d in moon_dates), (
            f"No Moon event in 3-day window {window_start}..{window_end}"
        )


def test_collapse_transit_moments_merges_contiguous_runs_only():
    def _moment(iso_utc: str, specs):
        return SimpleNamespace(
            date=iso_utc,
            aspects=[
                SimpleNamespace(p1_name=p1, p2_name=p2, aspect=asp, orbit=orb)
                for p1, p2, asp, orb in specs
            ],
        )

    moments = [
        # Slow Pluto aspect spans all 5 samples; minimum is at 02:00 UTC.
        # Fast Moon aspect is active at 00:00-01:00, drops out at 02:00, re-enters at 03:00-04:00.
        _moment("2026-06-01T00:00:00+00:00", [("Pluto", "Sun", "trine", 3.5), ("Moon", "Sun", "square", 1.2)]),
        _moment("2026-06-01T01:00:00+00:00", [("Pluto", "Sun", "trine", 3.2), ("Moon", "Sun", "square", 0.4)]),
        _moment("2026-06-01T02:00:00+00:00", [("Pluto", "Sun", "trine", 3.0)]),
        _moment("2026-06-01T03:00:00+00:00", [("Pluto", "Sun", "trine", 3.1), ("Moon", "Sun", "square", 0.9)]),
        _moment("2026-06-01T04:00:00+00:00", [("Pluto", "Sun", "trine", 3.4), ("Moon", "Sun", "square", 0.2)]),
        _moment("2026-06-01T05:00:00+00:00", [("Pluto", "Sun", "trine", 3.6), ("Moon", "Sun", "square", 0.6)]),
    ]

    events = collapse_transit_moments(moments, ZoneInfo("America/New_York"))

    assert events == [
        {
            "date": "2026-05-31",  # 01:00 UTC is 21:00 previous day in EDT (-04:00)
            "transiting": "Moon",
            "natal": "Sun",
            "aspect": "square",
            "orb": 0.4,
            "exact_at": "2026-06-01T01:00:00+00:00",
        },
        {
            "date": "2026-05-31",
            "transiting": "Pluto",
            "natal": "Sun",
            "aspect": "trine",
            "orb": 3.0,
            "exact_at": "2026-06-01T02:00:00+00:00",
        },
        {
            "date": "2026-06-01",  # 04:00 UTC is 00:00 in EDT (-04:00)
            "transiting": "Moon",
            "natal": "Sun",
            "aspect": "square",
            "orb": 0.2,
            "exact_at": "2026-06-01T04:00:00+00:00",
        },
    ]


def test_transit_range_30_days_is_fast_and_has_no_contiguous_duplicates():
    t0 = time.perf_counter()
    response = client.post(
        "/api/v1/transit/range",
        json={"subject": SUBJECT, "start": "2026-06-01", "days": 30},
        headers=HEADERS,
    )
    elapsed = time.perf_counter() - t0

    assert response.status_code == 200
    assert elapsed < 3.0, f"30-day transit range took {elapsed:.2f}s (>= 3.0s)"

    events = response.json()["events"]
    assert len(events) > 0

    parsed_times = [datetime.fromisoformat(e["exact_at"]) for e in events]
    assert parsed_times == sorted(parsed_times)

    # Whenever the same (transiting, natal, aspect) occurs more than once in 30 days
    # (e.g. the Moon returning after its ~27.3d cycle or hitting both +60° and -60°),
    # there must be an out-of-orb gap between the two peaks (never two events in one run).
    birth_utc = datetime(1990, 5, 15, 12, 30, tzinfo=timezone.utc)
    natal_lons = {name: _longitude(birth_utc, name) for name in ALLOWED_PLANETS}
    by_key = {}
    for event in events:
        key = (event["transiting"], event["natal"], event["aspect"])
        by_key.setdefault(key, []).append(datetime.fromisoformat(event["exact_at"]))

    for (transiting, natal, aspect), times in by_key.items():
        orb_limit = DEFAULT_ORBS[aspect]
        for first, second in zip(times, times[1:]):
            # Sample hourly strictly between `first` and `second`; at least one hour must be outside orb.
            cursor = first + timedelta(hours=1)
            left_orb = False
            while cursor < second:
                if _orb_for_aspect(_longitude(cursor, transiting), natal_lons[natal], aspect) > orb_limit:
                    left_orb = True
                    break
                cursor += timedelta(hours=1)
            assert left_orb, (
                f"Duplicate {(transiting, natal, aspect)} inside one contiguous run: "
                f"{first.isoformat()} and {second.isoformat()}"
            )


def test_collapse_transit_moments_drops_edge_minimum_runs():
    def _moment(iso_utc: str, specs):
        return SimpleNamespace(
            date=iso_utc,
            aspects=[
                SimpleNamespace(p1_name=p1, p2_name=p2, aspect=asp, orbit=orb)
                for p1, p2, asp, orb in specs
            ],
        )

    moments = [
        _moment(
            "2026-06-01T00:00:00+00:00",
            [
                ("Pluto", "Sun", "trine", 0.5),
                ("Moon", "Sun", "square", 1.2),
                ("Saturn", "Moon", "opposition", 2.0),
            ],
        ),
        _moment(
            "2026-06-01T01:00:00+00:00",
            [
                ("Pluto", "Sun", "trine", 0.8),
                ("Moon", "Sun", "square", 0.3),
                ("Saturn", "Moon", "opposition", 1.5),
            ],
        ),
        _moment(
            "2026-06-01T02:00:00+00:00",
            [
                ("Pluto", "Sun", "trine", 1.1),
                ("Moon", "Sun", "square", 0.9),
                ("Saturn", "Moon", "opposition", 0.4),
            ],
        ),
    ]

    events = collapse_transit_moments(moments, ZoneInfo("UTC"))
    assert events == [
        {
            "date": "2026-06-01",
            "transiting": "Moon",
            "natal": "Sun",
            "aspect": "square",
            "orb": 0.3,
            "exact_at": "2026-06-01T01:00:00+00:00",
        }
    ]
    assert collapse_transit_moments(moments[:1], ZoneInfo("UTC")) == []


def test_ephemeris_day_chunks_contiguous_and_dst_aware():
    tz = ZoneInfo("Europe/Rome")

    def _expand_hours(start_date: date, days: int):
        start_utc = datetime(start_date.year, start_date.month, start_date.day, 0, 0, tzinfo=tz).astimezone(timezone.utc)
        end_date = start_date + timedelta(days=days)
        end_utc_exclusive = datetime(end_date.year, end_date.month, end_date.day, 0, 0, tzinfo=tz).astimezone(timezone.utc)
        last_sample_utc = end_utc_exclusive - timedelta(seconds=1)
        chunks = _ephemeris_day_chunks(start_utc, last_sample_utc)
        samples = []
        for chunk_start, chunk_end in chunks:
            cursor = chunk_start
            while cursor <= chunk_end:
                samples.append(cursor)
                cursor += timedelta(hours=1)
        return chunks, samples

    chunks, jan_samples = _expand_hours(date(2026, 1, 10), 3)
    assert len(chunks) == 3
    assert len(jan_samples) == 72
    assert all(b - a == timedelta(hours=1) for a, b in zip(jan_samples, jan_samples[1:]))

    _, spring_dst_samples = _expand_hours(date(2026, 3, 29), 1)
    assert len(spring_dst_samples) == 23

    _, fall_dst_samples = _expand_hours(date(2026, 10, 25), 1)
    assert len(fall_dst_samples) == 25


def test_calculate_transit_range_keeps_exact_aspect_in_first_hour(monkeypatch):
    exact_first_hour = datetime(2026, 6, 1, 0, 20, tzinfo=timezone.utc)
    exact_last_hour = datetime(2026, 6, 1, 23, 20, tzinfo=timezone.utc)
    exact_before_window = datetime(2026, 5, 31, 22, 30, tzinfo=timezone.utc)
    exact_after_window = datetime(2026, 6, 2, 0, 20, tzinfo=timezone.utc)

    class FakeEphemerisDataFactory:
        def __init__(self, *, start_datetime, end_datetime, step, **_kwargs):
            self.start_datetime = start_datetime
            self.end_datetime = end_datetime
            self.step = step

        def get_ephemeris_data_as_astrological_subjects(self):
            points = []
            cursor = self.start_datetime
            while cursor <= self.end_datetime:
                points.append(cursor.replace(tzinfo=timezone.utc))
                cursor += timedelta(hours=self.step)
            return points

    class FakeTransitsTimeRangeFactory:
        def __init__(self, *, ephemeris_data_points, **_kwargs):
            self.points = ephemeris_data_points

        def get_transit_moments(self):
            moments = []
            for dt in self.points:
                aspects = []
                for p1, p2, asp, exact_dt in [
                    ("Moon", "Sun", "square", exact_first_hour),
                    ("Moon", "Venus", "trine", exact_last_hour),
                    ("Pluto", "Sun", "conjunction", exact_before_window),
                    ("Mars", "Sun", "opposition", exact_after_window),
                ]:
                    orb = abs((dt - exact_dt).total_seconds()) / 3600.0 * 0.55
                    if orb <= 5.0:
                        aspects.append(SimpleNamespace(p1_name=p1, p2_name=p2, aspect=asp, orbit=orb))
                moments.append(SimpleNamespace(date=dt.isoformat(), aspects=aspects))
            return SimpleNamespace(transits=moments)

    monkeypatch.setattr(transit_service, "check_ephemeris", lambda *_: None)
    monkeypatch.setattr(transit_service, "EphemerisDataFactory", FakeEphemerisDataFactory)
    monkeypatch.setattr(transit_service, "TransitsTimeRangeFactory", FakeTransitsTimeRangeFactory)

    fake_natal = SimpleNamespace(
        tz_str="UTC",
        lat=0.0,
        lng=0.0,
        zodiac_type="Tropic",
        sidereal_mode=None,
        houses_system_identifier="P",
        perspective_type="Apparent Geocentric",
    )

    result = calculate_transit_range(fake_natal, start=date(2026, 6, 1), days=1, tz_name="UTC")
    assert [(e["transiting"], e["natal"], e["aspect"], e["exact_at"]) for e in result["events"]] == [
        ("Moon", "Sun", "square", "2026-06-01T00:00:00+00:00"),
        ("Moon", "Venus", "trine", "2026-06-01T23:00:00+00:00"),
    ]


@pytest.mark.parametrize("start", ["0001-01-01", "1849-12-31", "2150-01-01", "9999-12-20"])
def test_transit_range_rejects_extreme_start_dates(start):
    response = client.post(
        "/api/v1/transit/range",
        json={"subject": SUBJECT, "start": start, "days": 1},
        headers=HEADERS,
    )
    assert response.status_code == 422


@pytest.mark.parametrize("start", ["1850-01-01", "2149-12-31"])
def test_transit_range_accepts_boundary_start_dates(start):
    response = client.post(
        "/api/v1/transit/range",
        json={"subject": SUBJECT, "start": start, "days": 1},
        headers=HEADERS,
    )
    assert response.status_code != 422
    assert response.status_code == 200
