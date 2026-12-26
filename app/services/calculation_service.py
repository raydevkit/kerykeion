"""Birth and current sky calculations."""

from collections import Counter
from datetime import UTC, datetime
import math

from kerykeion import MoonPhaseDetailsFactory
from kerykeion.moon_phase_details.factory import SYNODIC_MONTH_DAYS
from kerykeion.schemas import AstrologicalSubjectModel

from app.schemas.common import SubjectInput
from app.services.kerykeion_service import (
    PLANETS,
    PLANET_FIELDS,
    SWE_LOCK,
    create_astrological_subject,
    extract_aspect_data,
    extract_house_data,
    set_phase_labels,
    subject_to_dict,
)


def calculate_birth_data(
    subject_input: SubjectInput, zodiac_type="Tropic", house_system="P", sidereal_mode=None
) -> dict:
    return subject_to_dict(create_astrological_subject(subject_input, zodiac_type, house_system, sidereal_mode))


def _current_sky(longitude, latitude):
    # The timezone query is display metadata. Both endpoints use the UTC clock to the minute.
    now = datetime.now(UTC)
    subject = create_astrological_subject(
        SubjectInput(
            name="Current Sky",
            year=now.year,
            month=now.month,
            day=now.day,
            hour=now.hour,
            minute=now.minute,
            longitude=longitude,
            latitude=latitude,
            timezone="UTC",
            city="Sky Position",
        )
    )
    set_phase_labels(subject)
    return now.isoformat().replace("+00:00", "Z"), subject


def _illumination(degrees):
    return round((1 - math.cos(math.radians(degrees))) * 50, 1)


def get_current_sky_positions(timezone: str = "UTC", longitude: float = 0.0, latitude: float = 0.0) -> dict:
    timestamp, subject = _current_sky(longitude, latitude)
    phase = subject.lunar_phase
    return {
        "date": timestamp,
        "location": {"longitude": longitude, "latitude": latitude, "timezone": timezone},
        **{key: getattr(subject, key).model_dump(include=PLANET_FIELDS) for key in PLANETS},
        "houses": extract_house_data(subject),
        "lunar_phase": {
            "name": phase.moon_phase_name,
            "emoji": phase.moon_emoji,
            "day": phase.moon_phase,
            "illumination": _illumination(phase.degrees_between_s_m),
            "degrees_between_sun_moon": phase.degrees_between_s_m,
        },
    }


def get_detailed_moon_phase(timezone: str = "UTC", longitude: float = 0.0, latitude: float = 0.0) -> dict:
    timestamp, subject = _current_sky(longitude, latitude)
    with SWE_LOCK:
        overview = MoonPhaseDetailsFactory.from_subject(
            subject, using_default_location=(longitude == 0.0 and latitude == 0.0)
        )

    phase = subject.lunar_phase
    moon = subject.moon
    degrees = phase.degrees_between_s_m
    fraction = degrees / 360
    # v6 already computes the eight surrounding lunations as part of the overview.
    windows = overview.moon.detailed.upcoming_phases.model_dump(exclude_none=True)
    days, name = min(
        (event["days_ahead"], key)
        for key, window in windows.items()
        if (event := window.get("next")) and event["days_ahead"] > 0
    )
    sun = overview.sun
    sun_info = {"sky_position": sun.position.model_dump() if sun.position else None}
    if sun.sunrise and sun.sunset:
        # The API defines solar noon as the midpoint of daylight.
        length = sun.sunset - sun.sunrise
        hours, minutes = divmod(round(length.total_seconds() / 60), 60)
        sun_info.update(
            sunrise=int(sun.sunrise.timestamp()),
            sunrise_time=sun.sunrise.strftime("%H:%M"),
            sunset=int(sun.sunset.timestamp()),
            sunset_time=sun.sunset.strftime("%H:%M"),
            solar_noon=(sun.sunrise + length / 2).strftime("%H:%M"),
            day_length=f"{hours}:{minutes:02d}",
        )
    result = {
        "timestamp": timestamp,
        "location": {"longitude": longitude, "latitude": latitude, "timezone": timezone},
        "phase": {
            "name": phase.moon_phase_name,
            "emoji": phase.moon_emoji,
            "illumination": _illumination(degrees),
            "is_waxing": degrees < 180,
        },
        "age": {
            "days": round(fraction * SYNODIC_MONTH_DAYS, 2),
            "phase_day": phase.moon_phase,
            "synodic_month": SYNODIC_MONTH_DAYS,
            "percent_complete": round(fraction * 100, 1),
        },
        "next_phase": {"name": name.replace("_", " ").title(), "days_until": float(days)},
        "moon_position": {
            "sign": moon.sign,
            "sign_emoji": moon.emoji,
            "degree": round(moon.position, 2),
            "abs_degree": round(moon.abs_pos, 2),
            "element": moon.element,
            "quality": moon.quality,
        },
        "sun_position": {"sign": subject.sun.sign, "degree": round(subject.sun.position, 2)},
        "geometry": {"elongation": round(degrees, 2), "sun_phase": 0},
        "upcoming_phases": windows,
        "sun_info": sun_info,
    }
    if sun.next_solar_eclipse:
        result["next_solar_eclipse"] = sun.next_solar_eclipse.model_dump(include={"timestamp", "datestamp", "type"})
    if overview.moon.next_lunar_eclipse:
        result["next_lunar_eclipse"] = overview.moon.next_lunar_eclipse.model_dump(
            include={"timestamp", "datestamp", "type"}
        )
    return result


def calculate_aspect_statistics(subject: AstrologicalSubjectModel) -> dict:
    aspects = extract_aspect_data(subject)
    return {
        "total_aspects": len(aspects),
        "aspect_breakdown": dict(Counter(a["aspect"] for a in aspects)),
        "aspects": aspects,
    }
