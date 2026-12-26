"""SVG charts for the Kabalah client."""

import re
from pathlib import Path
from xml.etree import ElementTree as ET

from kerykeion import ChartDataFactory, ChartDrawer
from kerykeion.aspects.factory import AXES_LIST

from app.services.kerykeion_service import ASPECT_OPTIONS, set_phase_labels

SVG_NS = "http://www.w3.org/2000/svg"
KR_NS = "https://www.kerykeion.net/"
ET.register_namespace("", SVG_NS)
ET.register_namespace("kr", KR_NS)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")

MODERN_CUSP_INK = re.compile(
    r"var\(--kerykeion-modern-cusp(?:-dim(?:-outer)?)?, (?:var\(--kerykeion-modern-stroke, #\w+\)|#\w+)\)"
)
THEMES = {p.stem: p.read_text(encoding="utf-8") for p in Path(__file__).parents[1].joinpath("themes").glob("*.css")}
LANGUAGE_PACKS = {
    "EN": {"house_position": "Natal House"},
    "FR": {"house_position": "Maison natale"},
    "PT": {"house_position": "Casa natal", "transit_point": "Ponto em trânsito"},
    "IT": {"house_position": "Casa natale", "transit_point": "Punto in transito"},
    "ES": {"house_position": "Casa natal", "transit_point": "Punto en tránsito"},
    "DE": {
        "celestial_points": {"Ascendant": "As", "Descendant": "Ds"},
        "house_position": "Geburtshaus",
        "natal_house": "Geburtshaus",
        "cusp_position_comparison": "Vergleich der Häuserspitzen",
        "transit_cusp": "Transitspitze",
        "return_cusp": "Rückkehrspitze",
    },
}


def _drawer_svg(chart_type, first, second=None, *, theme, language, style, title=None, hide_axes=False):
    set_phase_labels(first)
    if second is not None:
        set_phase_labels(second)
    chart_data = ChartDataFactory.create_chart_data(chart_type, first, second, **ASPECT_OPTIONS)
    theme = theme.replace("_", "-")
    if theme not in THEMES:
        raise ValueError(f"Unknown chart theme: {theme}")
    # The discontinued v5 palettes share the variable references of the dark theme.
    base = theme if theme in ("classic", "black-and-white") else "dark"
    drawer = ChartDrawer(
        chart_data,
        theme=base,
        style=style,
        chart_language=language,
        language_pack=LANGUAGE_PACKS.get(language),
        custom_title=title,
        show_diurnality=False,
    )
    palette = THEMES[base] + (THEMES[theme] if theme != base else "")
    svg = drawer.generate_svg_string().replace("</style>", palette + "</style>", 1)
    # v6 repeats the birth date, time and place in a description. The client drops only a bare <title> before sharing.
    svg = re.sub(r"\s*<desc\b.*?</desc>", "", svg, count=1, flags=re.S)
    svg = re.sub(r"\s*aria-labelledby='[^']*'", "", svg, count=1).replace("<title id='kerykeion-chart-title'>", "<title>", 1)
    # The client recolours the wheel by variable name and knows only the stroke, not v6's cusp shades.
    svg = MODERN_CUSP_INK.sub("var(--kerykeion-modern-stroke, #b0b0bf)", svg)
    return _hide_synastry_houses_and_times(svg) if hide_axes else svg


def generate_birth_chart_svg(subject, *, theme, language, style):
    return _drawer_svg("Natal", subject, theme=theme, language=language, style=style)


def generate_synastry_chart_svg(subject_one, subject_two, *, theme, language, style, hide_axes):
    return _drawer_svg(
        "Synastry", subject_one, subject_two, theme=theme, language=language, style=style, hide_axes=hide_axes
    )


def generate_transit_chart_svg(natal_subject, transit_subject, *, theme, language, style):
    return _drawer_svg("Transit", natal_subject, transit_subject, theme=theme, language=language, style=style)


def generate_composite_chart_svg(composite_subject, *, theme, language, style):
    return _drawer_svg("Composite", composite_subject, theme=theme, language=language, style=style)


def _hide_synastry_houses_and_times(svg: str) -> str:
    root = ET.fromstring(svg)
    node = f"{{{KR_NS}}}node"
    house_nodes = {
        "Cusp",
        "CuspRing",
        "HouseRing",
        "Houses_Wheel",
        "House_Comparison_Table",
        "Main_Houses_Grid",
        "Secondary_Houses_Grid",
        "Bottom_Left_Text_2",
        "Bottom_Left_Text_4",
        "House_Sectors",
        "HouseSector",
    }
    for parent in root.iter():
        planet_ring = parent.get(node) == "PlanetRing"
        for child in list(parent):
            kind = child.get(node)
            # The modern wheel draws house dividers directly inside each planet ring.
            if (
                kind in house_nodes
                or child.get("id") in AXES_LIST
                or (planet_ring and child.tag == f"{{{SVG_NS}}}line")
            ):
                parent.remove(child)
            elif kind == "Bottom_Left_Text_3":
                child.set(node, "Bottom_Left_Text_2")
            elif kind == "Bottom_Left_Text_5":
                child.set(node, "Bottom_Left_Text_4")
            elif kind in ("Top_Left_Text_2", "Top_Left_Text_5") and child.text:
                child.text = child.text.partition(" ")[0]
            elif kind == "ChartPoint":
                for key in ("house", "projectedhouse", "projectedhoroscope", "angularity"):
                    child.attrib.pop(f"{{{KR_NS}}}{key}", None)
    return ET.tostring(root, encoding="unicode")
