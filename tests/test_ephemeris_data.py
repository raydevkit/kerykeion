from kerykeion import EphemerisDataFactory
from datetime import datetime

def test_ephemeris_data():
    start_date = datetime.fromisoformat("2020-01-01")
    end_date = datetime.fromisoformat("2020-01-03")

    factory = EphemerisDataFactory(
        start_datetime=start_date,
        end_datetime=end_date,
        step_type="days",
        step=1,
        lat=37.9838,
        lng=23.7275,
        tz_str="Europe/Athens",
        is_dst=False,
        max_hours=None,
        max_minutes=None,
        max_days=None,
    )

    ephemeris_data = factory.get_ephemeris_data(as_model=True)

    assert ephemeris_data is not None
    assert ephemeris_data[0].planets is not None
    assert ephemeris_data[0].houses is not None
    assert ephemeris_data[0].planets[0].name == "Sun"
    assert ephemeris_data[0].houses[0].name == "First_House"


def test_ephemeris_data_as_astrological_subjects():
    factory = EphemerisDataFactory(
        start_datetime=datetime.fromisoformat("2020-01-01"),
        end_datetime=datetime.fromisoformat("2020-01-03"),
        step_type="days",
        lat=37.9838,
        lng=23.7275,
        tz_str="Europe/Athens",
    )

    subjects = factory.get_ephemeris_data_as_astrological_subjects()
    models = factory.get_ephemeris_data_as_astrological_subjects(as_model=True)
    data = factory.get_ephemeris_data()

    assert len(subjects) == 3
    assert models == [subject.model() for subject in subjects]
    assert [entry["date"] for entry in data] == ["2020-01-01T00:00:00", "2020-01-02T00:00:00", "2020-01-03T00:00:00"]
    assert [point.name for point in data[0]["planets"]][:3] == ["Sun", "Moon", "Mercury"]


if __name__ == "__main__":
    import pytest
    import logging

    # Set the log level to CRITICAL
    logging.basicConfig(level=logging.CRITICAL)

    pytest.main(["-vv", "--log-level=CRITICAL", "--log-cli-level=CRITICAL", __file__])
