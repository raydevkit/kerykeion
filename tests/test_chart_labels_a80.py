"""A80: wheel text fixes (seconds carry, German angle labels, translated synastry title)."""
import re
from pathlib import Path

import pytest

from kerykeion.charts import chart_drawer
from kerykeion.charts.charts_utils import convert_decimal_to_degree_string, convert_latitude_coordinate_to_string
from kerykeion.schemas.settings_models import KerykeionLanguageModel
from kerykeion.settings.translation_strings import LANGUAGE_SETTINGS


def test_seconds_never_read_60():
    # 24 + 2/60 + 59.7/3600 used to render 24°02'60"
    assert convert_decimal_to_degree_string(24 + 2 / 60 + 59.7 / 3600) == "24°03'00\""
    assert convert_decimal_to_degree_string(24 + 59 / 60 + 59.7 / 3600) == "25°00'00\""
    assert convert_decimal_to_degree_string(10 + 22 / 60 + 48 / 3600) == "10°22'48\""
    assert convert_latitude_coordinate_to_string(-41.9, "N", "S") == "41°54'0\" S"


def test_german_angle_labels_match_the_wheel_glyphs():
    points = LANGUAGE_SETTINGS["DE"]["celestial_points"]
    assert (points["Ascendant"], points["Descendant"]) == ("As", "Ds")


def test_every_language_has_a_synastry_title_label():
    for lang, strings in LANGUAGE_SETTINGS.items():
        assert strings.get("Synastry"), lang


@pytest.mark.parametrize("language", ["EN", "ES", "PT", "IT", "FR", "DE"])
def test_every_drawer_label_has_a_translation(language):
    """A key missing here prints its English fallback on the chart ("Transit Point" on an Italian forecast)."""
    source = Path(chart_drawer.__file__).read_text()
    keys = set(re.findall(r'_translate\(\s*"([\w.]+)"', source))
    assert "transit_point" in keys
    strings = KerykeionLanguageModel(**LANGUAGE_SETTINGS[language]).model_dump()  # what the drawer reads
    assert sorted(key for key in keys if "." not in key and key not in strings) == []
