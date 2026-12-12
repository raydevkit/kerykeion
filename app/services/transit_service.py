"""
Transit Range Service

Computes major planetary transits to a natal chart across a date range using
EphemerisDataFactory and TransitsTimeRangeFactory.
"""

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from kerykeion import AstrologicalSubject
from kerykeion.ephemeris_data_factory import EphemerisDataFactory
from kerykeion.schemas.kr_literals import AstrologicalPoint
from kerykeion.schemas.kr_models import ActiveAspect, TransitMomentModel
from kerykeion.settings.config_constants import DEFAULT_ACTIVE_ASPECTS
from kerykeion.transits_time_range_factory import TransitsTimeRangeFactory

from app.services.kerykeion_service import SWE_LOCK

TRANSIT_PLANETS: List[AstrologicalPoint] = [
    "Sun",
    "Moon",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Uranus",
    "Neptune",
    "Pluto",
]

MAJOR_ASPECT_NAMES = frozenset({"conjunction", "opposition", "square", "trine", "sextile"})

MAJOR_ACTIVE_ASPECTS: List[ActiveAspect] = [
    aspect for aspect in DEFAULT_ACTIVE_ASPECTS if aspect["name"] in MAJOR_ASPECT_NAMES
]

# Hourly sampling gives ~0.55° Moon resolution.
SAMPLE_STEP_HOURS = 1
CHUNK_HOURS = 24


def _resolve_timezone(tz_name: str) -> ZoneInfo:
    if not tz_name:
        raise ValueError("Invalid timezone: empty string")
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise ValueError(f"Invalid timezone: {tz_name}") from exc


def collapse_transit_moments(
    moments: Iterable[TransitMomentModel],
    tz: ZoneInfo,
) -> List[Dict[str, Any]]:
    """Collapse consecutive samples of the same (transiting, natal, aspect) to their minimum orb."""
    active_runs: Dict[Tuple[str, str, str], Tuple[float, str]] = {}
    completed: List[Tuple[Tuple[str, str, str], float, str]] = []
    first_date: Optional[str] = None
    last_date: Optional[str] = None

    for moment in moments:
        if first_date is None:
            first_date = moment.date
        last_date = moment.date

        current: Dict[Tuple[str, str, str], float] = {}
        for aspect in moment.aspects:
            key = (aspect.p1_name, aspect.p2_name, aspect.aspect)
            orb = abs(float(aspect.orbit))
            prev = current.get(key)
            if prev is None or orb < prev:
                current[key] = orb

        ended = [key for key in active_runs if key not in current]
        for key in ended:
            best_orb, best_exact_at = active_runs.pop(key)
            completed.append((key, best_orb, best_exact_at))

        for key, orb in current.items():
            existing = active_runs.get(key)
            if existing is None or orb < existing[0]:
                active_runs[key] = (orb, moment.date)

    if first_date is None or first_date == last_date:
        return []

    for key, (best_orb, best_exact_at) in active_runs.items():
        completed.append((key, best_orb, best_exact_at))

    events_with_sort_key = []
    for (transiting, natal, aspect_name), best_orb, exact_at in completed:
        if exact_at == first_date or exact_at == last_date:
            continue
        exact_dt_utc = datetime.fromisoformat(exact_at).astimezone(timezone.utc)
        local_date = exact_dt_utc.astimezone(tz).date().isoformat()
        events_with_sort_key.append(
            (
                (exact_dt_utc, transiting, natal, aspect_name),
                {
                    "date": local_date,
                    "transiting": transiting,
                    "natal": natal,
                    "aspect": aspect_name,
                    "orb": best_orb,
                    "exact_at": exact_at,
                },
            )
        )

    events_with_sort_key.sort(key=lambda item: item[0])
    return [event for _, event in events_with_sort_key]


def _ephemeris_day_chunks(
    start_utc: datetime,
    last_sample_utc: datetime,
) -> List[Tuple[datetime, datetime]]:
    """Split [start_utc, last_sample_utc] into contiguous 24-hour chunks."""
    chunks: List[Tuple[datetime, datetime]] = []
    chunk_step = timedelta(hours=CHUNK_HOURS)
    cursor = start_utc
    while cursor <= last_sample_utc:
        chunk_end = min(cursor + chunk_step - timedelta(seconds=1), last_sample_utc)
        chunks.append((cursor, chunk_end))
        cursor += chunk_step
    return chunks


def calculate_transit_range(
    natal: AstrologicalSubject,
    start: Optional[date] = None,
    days: int = 7,
    tz_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Calculate collapsed major transit events for `natal` over `[start, start + days)`."""
    natal_model = natal.model()
    start_date = start if start is not None else datetime.now(timezone.utc).date()
    effective_tz_name = tz_name if tz_name is not None else natal_model.tz_str
    tz = _resolve_timezone(effective_tz_name)

    start_utc = datetime(start_date.year, start_date.month, start_date.day, 0, 0, tzinfo=tz).astimezone(timezone.utc)
    end_date = start_date + timedelta(days=days)
    end_utc_exclusive = datetime(end_date.year, end_date.month, end_date.day, 0, 0, tzinfo=tz).astimezone(timezone.utc)
    last_sample_utc = end_utc_exclusive - timedelta(seconds=1)
    pad = timedelta(hours=SAMPLE_STEP_HOURS)

    ephemeris_points = []
    for chunk_start, chunk_end in _ephemeris_day_chunks(start_utc - pad, last_sample_utc + pad):
        with SWE_LOCK:
            ephemeris_factory = EphemerisDataFactory(
                start_datetime=chunk_start.replace(tzinfo=None),
                end_datetime=chunk_end.replace(tzinfo=None),
                step_type="hours",
                step=SAMPLE_STEP_HOURS,
                lat=natal_model.lat,
                lng=natal_model.lng,
                tz_str="Etc/UTC",
                zodiac_type=natal_model.zodiac_type,
                sidereal_mode=natal_model.sidereal_mode,
                houses_system_identifier=natal_model.houses_system_identifier,
                perspective_type=natal_model.perspective_type,
            )
            ephemeris_points.extend(ephemeris_factory.get_ephemeris_data_as_astrological_subjects())

    transit_factory = TransitsTimeRangeFactory(
        natal_chart=natal_model,
        ephemeris_data_points=ephemeris_points,
        active_points=TRANSIT_PLANETS,
        active_aspects=MAJOR_ACTIVE_ASPECTS,
    )
    transit_results = transit_factory.get_transit_moments()

    events = [
        event
        for event in collapse_transit_moments(transit_results.transits, tz)
        if start_utc <= datetime.fromisoformat(event["exact_at"]).astimezone(timezone.utc) < end_utc_exclusive
    ]

    return {
        "start": start_date.isoformat(),
        "days": days,
        "events": events,
    }
