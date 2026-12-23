"""User-supplied text must reach every SVG variant as valid XML, escaped exactly once."""

from xml.etree import ElementTree as ET

import pytest

from kerykeion import AstrologicalSubjectFactory, ChartDataFactory, CompositeSubjectFactory
from kerykeion.charts.chart_drawer import ChartDrawer
from kerykeion.charts.charts_utils import escape_svg_text

SVG = "{http://www.w3.org/2000/svg}"
CHART_TYPES = ["Natal", "Synastry", "Transit", "Composite"]
RENDERERS = {
    "modern": lambda d, **kw: d.generate_svg_string(style="modern", **kw),
    "classic": lambda d, **kw: d.generate_svg_string(style="classic", **kw),
    "wheel": lambda d, **kw: d.generate_wheel_only_svg_string(style="classic", **kw),
    "modern-wheel": lambda d, **kw: d.generate_wheel_only_svg_string(style="modern", **kw),
    "aspect-grid": lambda d, **kw: d.generate_aspect_grid_only_svg_string(**kw),
}


def subject(name, city="Rome", nation="IT", year=1990):
    return AstrologicalSubjectFactory.from_birth_data(
        name, year, 6, 15, 12, 30, lng=12.4964, lat=41.9028, tz_str="Europe/Rome",
        city=city, nation=nation, online=False, suppress_geonames_warning=True,
    )


def drawer(chart_type, first, second, **kwargs):
    if chart_type == "Natal":
        data = ChartDataFactory.create_natal_chart_data(first)
    elif chart_type == "Synastry":
        data = ChartDataFactory.create_synastry_chart_data(first, second)
    elif chart_type == "Transit":
        data = ChartDataFactory.create_transit_chart_data(first, second)
    else:
        composite = CompositeSubjectFactory(first, second).get_midpoint_composite_subject_model()
        data = ChartDataFactory.create_composite_chart_data(composite)
    return ChartDrawer(data, **kwargs)


def texts(svg):
    return ["".join(node.itertext()) for tag in ("title", "text") for node in ET.fromstring(svg).iter(SVG + tag)]


@pytest.mark.parametrize("minify", [False, True])
@pytest.mark.parametrize("variant", RENDERERS)
@pytest.mark.parametrize("chart_type", CHART_TYPES)
def test_markup_characters_give_valid_xml(chart_type, variant, minify):
    first = subject("Anna <Bo>", 'R&D "City"', "<IT>")
    second = subject("Tom & Bo", "A&B", "G<B", year=1988)
    ET.fromstring(RENDERERS[variant](drawer(chart_type, first, second), minify=minify))


@pytest.mark.parametrize("style", ["modern", "classic"])
@pytest.mark.parametrize("chart_type", CHART_TYPES)
def test_text_is_escaped_exactly_once(chart_type, style):
    first = subject('A<&"\'>', 'R&D "City"', "<IT>")
    second = subject("Tom&amp;", "A&B", "G<B", year=1988)
    shown = "\n".join(texts(RENDERERS[style](drawer(chart_type, first, second))))

    assert 'A<&"\'>' in shown
    if chart_type != "Composite":
        assert 'R&D "City", <IT>' in shown
    if chart_type in ("Synastry", "Transit"):
        assert "A&B, G<B" in shown
    if chart_type in ("Synastry", "Composite"):
        assert "Tom&amp;" in shown
    assert "&lt;" not in shown and "&quot;" not in shown and "&amp;amp;" not in shown


@pytest.mark.parametrize("variant", ["modern", "classic", "wheel", "modern-wheel"])
def test_custom_title_is_escaped(variant):
    title = 'Tom & <Bo> "2027"'
    svg = RENDERERS[variant](drawer("Natal", subject("Anna"), None, custom_title=title))
    assert texts(svg)[0] == title


def test_names_are_truncated_before_escaping():
    svg = RENDERERS["modern"](drawer("Synastry", subject("&" * 60), subject("<" * 60, year=1988)))
    shown = texts(svg)
    for char in "&<":
        assert any(char * 49 + "…" in text for text in shown)  # title
        assert char * 17 + "… (" in "\n".join(shown)  # planet grid
        assert char * 7 + "…" in shown  # house comparison column


@pytest.mark.parametrize("variant", RENDERERS)
@pytest.mark.parametrize("chart_type", CHART_TYPES)
def test_ordinary_names_are_left_untouched(chart_type, variant):
    def render(name, city):
        return RENDERERS[variant](drawer(chart_type, subject(name, city), subject("Bo", year=1988)))

    # Coordinates end in a seconds mark that is not user text: it stays as it was.
    assert "&quot;" not in render("Zoë D'Àngelò", "São Paulo")
    assert render("Zoë D'Àngelò", "São Paulo") == (
        render("Zoe DQAngelo", "Sao Paulo").replace("Zoe DQAngelo", "Zoë D'Àngelò").replace("Sao Paulo", "São Paulo")
        .replace("Zoe", "Zoë")
    )


@pytest.mark.parametrize("bad", ["\x00", "\x07", "\x01", "\x1f", "\ufffe", "\uffff", "\ud800"], ids=ascii)
def test_characters_xml_forbids_are_dropped(bad):
    svg = RENDERERS["classic"](drawer("Natal", subject(f"An{bad}na", f"Ro{bad}me"), None))
    shown = texts(svg)
    assert shown[0].startswith("Anna - ")
    assert "Rome, IT" in shown


def test_allowed_characters_are_kept():
    text = "Zoë 👩‍🚀 שרה 李\t\n\r\x85\ue000\ufffd"
    assert escape_svg_text(text) == text
