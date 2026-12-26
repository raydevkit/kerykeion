"""
Forecast Service

Solar returns (PlanetaryReturnFactory) and secondary progressions (a day after birth for each year of life).
"""

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Optional
from zoneinfo import ZoneInfo

from kerykeion import AstrologicalSubjectFactory, PlanetaryReturnFactory
from kerykeion.schemas import AstrologicalSubjectModel
from kerykeion.settings.translations import get_translations
from kerykeion.utilities import check_and_adjust_polar_latitude

from app.schemas.common import MIN_YEAR
from app.schemas.requests import ReturnLocation
from app.services.chart_service import _drawer_svg
from app.services.kerykeion_service import (
    SWE_LOCK,
    check_ephemeris,
    get_synastry_aspects,
    set_forecast_local_time,
    subject_to_dict,
)

PROGRESSIONS = {
    "ES": "Progresiones",
    "FR": "Progressions",
    "PT": "Progressões",
    "IT": "Progressioni",
    "DE": "Progressionen",
}
TROPICAL_YEAR_DAYS = 365.242189


def _require_tropical(natal) -> None:
    if natal.zodiac_type != "Tropical":
        raise ValueError("forecast charts support the Tropical zodiac only")


def solar_return(
    natal: AstrologicalSubjectModel,
    year: int,
    location: Optional[ReturnLocation],
    theme: str = "light",
    language: str = "EN",
    style: str = "modern",
) -> Dict[str, Any]:
    """The Sun's return to its natal longitude around the birthday in `year`, cast for `location` (default: birth place)."""
    _require_tropical(natal)
    loc = location or ReturnLocation(
        longitude=natal.lng,
        latitude=natal.lat,
        timezone=natal.tz_str,
        city=natal.city,
        nation=natal.nation,
    )
    # A January 1 birthday can have its return in December UTC.
    start = datetime(year, natal.month, 1, tzinfo=timezone.utc) + timedelta(days=natal.day - 4)
    start = max(start, datetime(MIN_YEAR, 1, 1, tzinfo=timezone.utc))
    with SWE_LOCK:
        factory = PlanetaryReturnFactory(
            natal,
            city=loc.city or "Unknown",
            nation=loc.nation or "GB",
            lng=loc.longitude,
            lat=check_and_adjust_polar_latitude(loc.latitude),
            tz_str=loc.timezone,
            online=False,
        )
        return_model = factory.next_return_from_iso_formatted_time(start.isoformat(), "Solar")

    check_ephemeris(return_model)
    set_forecast_local_time(return_model)
    if datetime.fromisoformat(return_model.iso_formatted_utc_datetime) - start > timedelta(days=6):
        raise ValueError("Solar return is outside the supported dates")
    svg = _drawer_svg(
        "SingleReturnChart",
        return_model,
        theme=theme,
        language=language,
        style=style,
        title=f"{natal.name} - {get_translations('solar_return', 'Solar Return', language=language)} {year}",
    )
    return {
        "svg": svg,
        "data": {
            "return_moment_utc": return_model.iso_formatted_utc_datetime,
            "return_moment_local": return_model.iso_formatted_local_datetime,
            "natal_chart": subject_to_dict(natal),
            "return_chart": subject_to_dict(return_model, natal=False),
            "aspects_to_natal": get_synastry_aspects(natal, return_model),
        },
    }


def progressed_moment(natal_local: datetime, target: date) -> datetime:
    """Birth moment plus one day per tropical year lived up to `target`, both read on the birth's local calendar.

    `natal_local` is the timezone-aware local birth moment; the result is in UTC.
    """
    target_local = datetime.combine(target, natal_local.time(), tzinfo=natal_local.tzinfo)
    if target_local < natal_local:
        raise ValueError("target_date must be on or after the birth date")
    years = (target_local - natal_local).total_seconds() / 86400 / TROPICAL_YEAR_DAYS
    return (natal_local + timedelta(days=years)).astimezone(timezone.utc)


def secondary_progressions(
    natal: AstrologicalSubjectModel,
    target: date,
    theme: str = "light",
    language: str = "EN",
    style: str = "modern",
) -> Dict[str, Any]:
    """Secondary progressions for `target`; the progressed chart is cast at the birth place (angles by real time)."""
    _require_tropical(natal)
    natal_local = datetime.fromisoformat(natal.iso_formatted_utc_datetime).astimezone(ZoneInfo(natal.tz_str))
    moment = progressed_moment(natal_local, target)
    with SWE_LOCK:
        progressed = AstrologicalSubjectFactory.from_iso_utc_time(
            name=f"{natal.name} Progressed",
            iso_utc_time=moment.isoformat(),
            city=natal.city,
            nation=natal.nation,
            tz_str=natal.tz_str,
            lng=natal.lng,
            lat=natal.lat,
            online=False,
            zodiac_type=natal.zodiac_type,
            sidereal_mode=natal.sidereal_mode,
            houses_system_identifier=natal.houses_system_identifier,
            perspective_type=natal.perspective_type,
            active_points=natal.active_points,
            suppress_geonames_warning=True,
        )

    check_ephemeris(progressed)
    set_forecast_local_time(progressed)
    svg = _drawer_svg(
        "Progression",
        natal,
        progressed,
        theme=theme,
        language=language,
        style=style,
        title=f"{natal.name} - {PROGRESSIONS.get(language, 'Progressions')} {target.isoformat()}",
    )
    return {
        "svg": svg,
        "data": {
            "target_date": target.isoformat(),
            "progressed_moment_utc": moment.isoformat(),
            "natal_chart": subject_to_dict(natal),
            "progressed_chart": subject_to_dict(progressed, natal=False),
            "aspects_to_natal": get_synastry_aspects(natal, progressed),
        },
    }
