"""Kerykeion factories and the chart API's response fields."""

from cmath import phase, rect
from datetime import UTC, datetime, timedelta, timezone
from math import degrees, radians
from pathlib import Path
import threading
from zoneinfo import ZoneInfo, reset_tzpath

import libephemeris
from kerykeion import AspectsFactory, AstrologicalSubjectFactory, CompositeSubjectFactory
from kerykeion.aspects.factory import AXES_LIST
from kerykeion.astrological_subject.factory import DEFAULT_GEONAMES_CACHE_EXPIRE_AFTER_DAYS, LocationData
from kerykeion.schemas import AstrologicalBaseModel, AstrologicalSubjectModel, CompositeSubjectModel
from kerykeion.settings import V5_DEFAULT_ACTIVE_POINTS
from kerykeion.utilities import (
    HOUSE_FIELD_NAMES,
    check_and_adjust_polar_latitude,
    circular_mean,
    get_kerykeion_point_from_degree,
    get_planet_house,
    get_moon_emoji_from_phase_int,
    get_moon_phase_name_from_phase_int,
)

from app.core.config import settings as app_settings
from app.schemas.common import SubjectInput
from app.utils.validators import normalize_house_system, normalize_zodiac_type

# Use the locked tzdata, including its negative DST rules, on every host.
reset_tzpath(())

# Some operations span multiple backend sessions.
SWE_LOCK = threading.Lock()
libephemeris.set_network_policy("sealed")
libephemeris.set_strict_precision(True)
libephemeris.set_leb_file(Path(__file__).resolve().parents[2] / ".ephemeris/leb/base_core.leb2")

ASPECT_OPTIONS = {
    "active_points": V5_DEFAULT_ACTIVE_POINTS,
    "active_aspects": [
        {"name": "conjunction", "orb": 10},
        {"name": "opposition", "orb": 10},
        {"name": "trine", "orb": 8},
        {"name": "sextile", "orb": 6},
        {"name": "square", "orb": 5},
        {"name": "quintile", "orb": 1},
    ],
    "point_orb_adjustments": {},
}
PLANETS = ("sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto")
PLANET_FIELDS = {"name", "sign", "position", "abs_pos", "house", "retrograde", "element", "quality"}
POINT_FIELDS = PLANET_FIELDS | {"sign_num", "emoji", "point_type", "speed", "declination", "magnitude"}


def check_ephemeris(subject: AstrologicalBaseModel, points=V5_DEFAULT_ACTIVE_POINTS) -> None:
    if subject.ephemeris_warnings:
        raise ValueError("Ephemeris data unavailable for this date")
    for name in points:
        point = getattr(subject, name.lower())
        if point is None or point.precision_class == "approximate":
            raise ValueError(f"Accurate ephemeris data unavailable for {name}")


def _offset_at(utc: datetime, zone: ZoneInfo) -> tuple[int, bool]:
    # pytz read only the 32-bit transition table and rounded offsets to whole minutes.
    if utc.timestamp() < -(2**31):
        utc = datetime(1800, 1, 1, tzinfo=UTC)
    elif utc.timestamp() >= 2**31:
        utc = datetime(2038, 1, 19, 3, 14, 7, tzinfo=UTC)
    instant = utc.astimezone(zone)
    return int((instant.utcoffset().total_seconds() + 30) // 60) * 60, bool(instant.dst())


def _birth_offset(local: datetime) -> int:
    zone = local.tzinfo
    wall = local.replace(tzinfo=UTC)
    before, was_dst = _offset_at(wall - timedelta(days=1), zone)
    after, is_dst = _offset_at(wall + timedelta(days=1), zone)
    # A skipped hour takes the earlier offset. A repeated hour prefers standard time, then the later instant.
    if before == after or _offset_at(wall - timedelta(seconds=after), zone)[0] != after:
        return before
    if is_dst and not was_dst and _offset_at(wall - timedelta(seconds=before), zone)[0] == before:
        return before
    return after


def set_forecast_local_time(subject: AstrologicalBaseModel) -> None:
    utc = datetime.fromisoformat(subject.iso_formatted_utc_datetime)
    offset, _ = _offset_at(utc, ZoneInfo(subject.tz_str))
    subject.iso_formatted_local_datetime = utc.astimezone(timezone(timedelta(seconds=offset))).isoformat()


def create_astrological_subject(
    subject_input: SubjectInput,
    zodiac_type: str = "Tropic",
    house_system: str = "P",
    sidereal_mode: str | None = None,
    hide_axes: bool = False,
) -> AstrologicalSubjectModel:
    lng, lat, tz_str = subject_input.longitude, subject_input.latitude, subject_input.timezone
    nation = subject_input.nation or "GB"
    if lng is None or lat is None or not tz_str:
        if not (subject_input.city and subject_input.nation):
            raise ValueError("Must provide either (longitude, latitude, timezone) or (city, nation)")
        location = LocationData(city=subject_input.city, nation=subject_input.nation)
        location.fetch_from_geonames(app_settings.GEONAMES_USERNAME, DEFAULT_GEONAMES_CACHE_EXPIRE_AFTER_DAYS)
        lng, lat, tz_str, nation = location.lng, location.lat, location.tz_str, location.nation

    try:
        zone = ZoneInfo(tz_str)
    except KeyError as exc:
        raise ValueError(f"Invalid timezone: {tz_str}") from exc
    local = datetime(
        subject_input.year,
        subject_input.month,
        subject_input.day,
        subject_input.hour,
        subject_input.minute,
        tzinfo=zone,
    )
    points = [p for p in V5_DEFAULT_ACTIVE_POINTS if not hide_axes or p not in AXES_LIST]
    with SWE_LOCK:
        subject = AstrologicalSubjectFactory.from_birth_data(
            name=subject_input.name,
            year=local.year,
            month=local.month,
            day=local.day,
            hour=local.hour,
            minute=local.minute,
            lng=lng,
            lat=check_and_adjust_polar_latitude(lat),
            tz_str=tz_str,
            # Like from_iso_utc_time, supply the resolved offset to avoid reinterpreting historical LMT.
            _lmt_offset_seconds=_birth_offset(local),
            city=subject_input.city or "Unknown",
            nation=nation,
            zodiac_type=normalize_zodiac_type(zodiac_type),
            houses_system_identifier=normalize_house_system(house_system),
            sidereal_mode=sidereal_mode,
            active_points=points,
            online=False,
        )
    subject.lng = lng
    check_ephemeris(subject, points)
    return subject


def set_phase_labels(subject: AstrologicalBaseModel) -> None:
    phase = subject.lunar_phase
    if phase:
        phase.moon_phase_name = get_moon_phase_name_from_phase_int(phase.moon_phase)
        phase.moon_emoji = get_moon_emoji_from_phase_int(phase.moon_phase)


def extract_house_data(subject: AstrologicalBaseModel) -> list[dict]:
    return [
        {"number": i, **getattr(subject, field).model_dump(include={"name", "sign", "position", "abs_pos"})}
        for i, field in enumerate(HOUSE_FIELD_NAMES, start=1)
    ]


def extract_aspect_data(subject: AstrologicalBaseModel) -> list[dict]:
    aspects = AspectsFactory.single_chart_aspects(subject, **ASPECT_OPTIONS).aspects
    return [
        {
            "planet1": a.p1_name,
            "planet2": a.p2_name,
            "aspect": a.aspect.capitalize(),
            "angle": a.aspect_degrees,
            "orb": a.orbit,
            "is_active": True,
        }
        for a in aspects
    ]


def get_synastry_aspects(subject_one: AstrologicalBaseModel, subject_two: AstrologicalBaseModel) -> list[dict]:
    aspects = AspectsFactory.dual_chart_aspects(subject_one, subject_two, **ASPECT_OPTIONS).aspects
    return [
        {
            "planet1": a.p1_name,
            "planet1_owner": subject_one.name,
            "planet2": a.p2_name,
            "planet2_owner": subject_two.name,
            "aspect": a.aspect.capitalize(),
            "angle": a.aspect_degrees,
            "orb": a.orbit,
            "color": "",
        }
        for a in aspects
    ]


def create_composite_subject(
    subject_one: AstrologicalSubjectModel, subject_two: AstrologicalSubjectModel
) -> CompositeSubjectModel:
    factory = CompositeSubjectFactory(subject_one, subject_two, house_anchor="ascendant")
    composite = factory.get_midpoint_composite_subject_model()
    # v5 sorted the vector midpoints from cusp one, even for exactly opposed whole-sign cusps.
    cusps = []
    for key in HOUSE_FIELD_NAMES:
        a = rect(1, radians(getattr(subject_one, key).abs_pos))
        b = rect(1, radians(getattr(subject_two, key).abs_pos))
        cusps.append(degrees(phase(a + b)) % 360)
    first = cusps[0]
    cusps.sort(key=lambda angle: (angle - first) % 360)
    for key, degree in zip(HOUSE_FIELD_NAMES, cusps):
        setattr(composite, key, get_kerykeion_point_from_degree(degree, getattr(composite, key).name, "House"))

    # v5 averaged the meridian separately, even on the opposite side of the house ring.
    for name in ("Medium_Coeli", "Imum_Coeli"):
        key = name.lower()
        degree = circular_mean(getattr(subject_one, key).abs_pos, getattr(subject_two, key).abs_pos)
        setattr(composite, key, get_kerykeion_point_from_degree(degree, name, "AstrologicalPoint"))
    for name in composite.active_points:
        point = getattr(composite, name.lower())
        point.house = get_planet_house(point.abs_pos, cusps)
    return composite


def subject_to_dict(subject: AstrologicalBaseModel, include_houses: bool = True, *, natal: bool = True) -> dict:
    composite = isinstance(subject, CompositeSubjectModel)
    points = {name: getattr(subject, name) for name in PLANETS}
    # Only the v5 natal wrapper exposed the legacy node aliases.
    if natal and not composite:
        if subject.mean_north_lunar_node:
            points["mean_node"] = subject.mean_north_lunar_node
        points["true_node"] = subject.true_north_lunar_node
    points["chiron"] = subject.chiron

    result = {"name": subject.name, "planets": []}
    for name, point in points.items():
        data = point.model_dump(include=POINT_FIELDS)
        if not include_houses:
            data["house"] = None
        result[name] = data
        result["planets"].append({key: value for key, value in data.items() if key in PLANET_FIELDS})
    result["houses"] = extract_house_data(subject) if include_houses else []
    result["aspects"] = extract_aspect_data(subject)
    if composite:
        result["composite_chart_type"] = subject.composite_chart_type
        result["first_subject_name"] = subject.first_subject.name
        result["second_subject_name"] = subject.second_subject.name
    else:
        when = datetime.fromisoformat(subject.iso_formatted_local_datetime)
        result["date"] = {key: getattr(when, key) for key in ("year", "month", "day", "hour", "minute")}
        result["location"] = {
            "city": subject.city,
            "nation": subject.nation,
            "longitude": subject.lng,
            "latitude": subject.lat,
            "timezone": subject.tz_str,
        }
    return result
