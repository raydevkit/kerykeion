"""
Chart Service

Handles SVG chart generation using Kerykeion's ChartDrawer (v5).
Falls back to legacy KerykeionChartSVG for compatibility.
"""

from kerykeion import AstrologicalSubject, KerykeionChartSVG
from kerykeion.charts.chart_drawer import ChartDrawer
from kerykeion.chart_data_factory import ChartDataFactory
import logging
import warnings
from xml.etree import ElementTree as ET

logger = logging.getLogger(__name__)

SVG_NS = "http://www.w3.org/2000/svg"
KR_NS = "https://www.kerykeion.net/"
ET.register_namespace("", SVG_NS)
ET.register_namespace("kr", KR_NS)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")


def _to_model(subject):
    if hasattr(subject, 'model'):
        return subject.model()
    return subject


def generate_birth_chart_svg(
    subject: AstrologicalSubject,
    theme: str = "light",
    language: str = "EN",
    style: str = "modern",
) -> str:
    if style == "modern":
        return generate_birth_chart_svg_modern(subject, theme=theme, language=language)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        chart = KerykeionChartSVG(
            subject,
            chart_type="Natal",
            theme=theme,
            chart_language=language,
        )

        return chart.makeTemplate()


def generate_birth_chart_svg_modern(
    subject: AstrologicalSubject,
    theme: str = "light",
    language: str = "EN",
) -> str:
    model = _to_model(subject)
    chart_data = ChartDataFactory.create_natal_chart_data(model)
    drawer = ChartDrawer(chart_data, theme=theme, chart_language=language, style="modern")
    return drawer.generate_svg_string()


def _hide_synastry_houses_and_times(svg: str) -> str:
    root = ET.fromstring(svg)
    node = f"{{{KR_NS}}}node"
    house_nodes = {
        "Cusp", "CuspRing", "HouseRing", "Houses_Wheel", "House_Comparison_Table",
        "Main_Houses_Grid", "Secondary_Houses_Grid", "Bottom_Left_Text_3",
    }
    for parent in root.iter():
        planet_ring = parent.get(node) == "PlanetRing"
        for child in list(parent):
            kind = child.get(node)
            # The modern wheel draws house dividers directly inside each planet ring.
            if kind in house_nodes or (planet_ring and child.tag == f"{{{SVG_NS}}}line"):
                parent.remove(child)
            elif kind in ("Top_Left_Text_2", "Top_Left_Text_5") and child.text:
                child.text = child.text.partition(" ")[0]
            elif kind == "ChartPoint":
                child.attrib.pop(f"{{{KR_NS}}}house", None)
    return ET.tostring(root, encoding="unicode")


def generate_synastry_chart_svg(
    subject_one: AstrologicalSubject,
    subject_two: AstrologicalSubject,
    theme: str = "light",
    language: str = "EN",
    style: str = "modern",
    hide_axes: bool = False,
) -> str:
    if style == "modern":
        chart_data = ChartDataFactory.create_synastry_chart_data(
            _to_model(subject_one),
            _to_model(subject_two),
        )
        drawer = ChartDrawer(chart_data, theme=theme, chart_language=language, style="modern")
        svg = drawer.generate_svg_string()
        return _hide_synastry_houses_and_times(svg) if hide_axes else svg

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        chart = KerykeionChartSVG(
            subject_one,
            chart_type="Synastry",
            second_obj=subject_two,
            theme=theme,
            chart_language=language,
        )

        svg = chart.makeTemplate()
        return _hide_synastry_houses_and_times(svg) if hide_axes else svg


def generate_transit_chart_svg(
    natal_subject: AstrologicalSubject,
    transit_subject: AstrologicalSubject,
    theme: str = "light",
    language: str = "EN",
    style: str = "modern",
) -> str:
    if style == "modern":
        chart_data = ChartDataFactory.create_transit_chart_data(
            _to_model(natal_subject),
            _to_model(transit_subject),
        )
        drawer = ChartDrawer(chart_data, theme=theme, chart_language=language, style="modern")
        return drawer.generate_svg_string()

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        chart = KerykeionChartSVG(
            natal_subject,
            chart_type="Transit",
            second_obj=transit_subject,
            theme=theme,
            chart_language=language,
        )

        return chart.makeTemplate()


def generate_composite_chart_svg(
    composite_subject: AstrologicalSubject,
    theme: str = "light",
    language: str = "EN",
    style: str = "modern",
) -> str:
    if style == "modern":
        chart_data = ChartDataFactory.create_composite_chart_data(_to_model(composite_subject))
        drawer = ChartDrawer(chart_data, theme=theme, chart_language=language, style="modern")
        return drawer.generate_svg_string()

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        chart = KerykeionChartSVG(
            composite_subject,
            chart_type="Composite",
            theme=theme,
            chart_language=language,
        )

        return chart.makeTemplate()
