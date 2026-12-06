from pathlib import Path

import pytest
from kerykeion import AstrologicalSubject, KerykeionChartSVG, CompositeSubjectFactory, KerykeionException
from .compare_svg_lines import compare_svg_lines


class TestCharts:
    # The expected SVGs carry full-precision ephemeris numbers, so they are regenerated, never edited by hand:
    # set True, run this file, set it back to False.
    WRITE_TO_FILE = False
    SVG_DIR = Path(__file__).parent / 'svg'

    def _compare_chart_svg(self, file_name, chart_svg):
        chart_svg_lines = chart_svg.splitlines()

        if self.WRITE_TO_FILE:
            with open(self.SVG_DIR / file_name, "w", encoding="utf-8") as f:
                f.write(chart_svg)

        with open(self.SVG_DIR / file_name, "r", encoding="utf-8") as f:
            file_content = f.read()

        file_content_lines = file_content.splitlines()

        assert len(chart_svg_lines) == len(file_content_lines), (
            f"Line count mismatch: Expected {len(file_content_lines)} lines, "
            f"but found {len(chart_svg_lines)} lines in the chart SVG."
        )

        for expected_line, actual_line in zip(file_content_lines, chart_svg_lines):
            compare_svg_lines(expected_line, actual_line)

    def setup_class(self):
        self.first_subject = AstrologicalSubject("John Lennon", 1940, 10, 9, 18, 30, "Liverpool", "GB", geonames_username="century.boy")
        self.second_subject = AstrologicalSubject("Paul McCartney", 1942, 6, 18, 15, 30, "Liverpool", "GB", geonames_username="century.boy")
        self.lahiri_subject = AstrologicalSubject("John Lennon Lahiri", 1940, 10, 9, 18, 30, "Liverpool", "GB", zodiac_type="Sidereal", sidereal_mode="LAHIRI", geonames_username="century.boy")
        self.fagan_bradley_subject = AstrologicalSubject("John Lennon Fagan-Bradley", 1940, 10, 9, 18, 30, "Liverpool", "GB", zodiac_type="Sidereal", sidereal_mode="FAGAN_BRADLEY", geonames_username="century.boy")
        self.deluce_subject = AstrologicalSubject("John Lennon DeLuce", 1940, 10, 9, 18, 30, "Liverpool", "GB", zodiac_type="Sidereal", sidereal_mode="DELUCE", geonames_username="century.boy")
        self.j2000_subject = AstrologicalSubject("John Lennon J2000", 1940, 10, 9, 18, 30, "Liverpool", "GB", zodiac_type="Sidereal", sidereal_mode="J2000", geonames_username="century.boy")
        self.morinus_house_system_subject = AstrologicalSubject("John Lennon - House System Morinus", 1940, 10, 9, 18, 30, "Liverpool", "GB", houses_system_identifier="M", geonames_username="century.boy")
        self.heliocentric_perspective_natal_chart = AstrologicalSubject("John Lennon - Heliocentric", 1940, 10, 9, 18, 30, "Liverpool", "GB", geonames_username="century.boy", perspective_type="Heliocentric")
        self.topocentric_perspective_natal_chart = AstrologicalSubject("John Lennon - Topocentric", 1940, 10, 9, 18, 30, "Liverpool", "GB", geonames_username="century.boy", perspective_type="Topocentric")
        self.true_geocentric_perspective_natal_chart = AstrologicalSubject("John Lennon - True Geocentric", 1940, 10, 9, 18, 30, "Liverpool", "GB", geonames_username="century.boy", perspective_type="True Geocentric")
        self.minified_natal_chart = AstrologicalSubject("John Lennon - Minified", 1940, 10, 9, 18, 30, "Liverpool", "GB", geonames_username="century.boy")
        self.dark_theme_natal_chart = AstrologicalSubject("John Lennon - Dark Theme", 1940, 10, 9, 18, 30, "Liverpool", "GB", geonames_username="century.boy")
        self.dark_high_contrast_theme_natal_chart = AstrologicalSubject("John Lennon - Dark High Contrast Theme", 1940, 10, 9, 18, 30, "Liverpool", "GB", geonames_username="century.boy")
        self.light_theme_natal_chart = AstrologicalSubject("John Lennon - Light Theme", 1940, 10, 9, 18, 30, "Liverpool", "GB", geonames_username="century.boy")
        self.dark_theme_external_subject = AstrologicalSubject("John Lennon - Dark Theme External", 1940, 10, 9, 18, 30, "Liverpool", "GB")
        self.dark_theme_synastry_subject = AstrologicalSubject("John Lennon - DTS", 1940, 10, 9, 18, 30, "Liverpool", "GB")
        self.wheel_only_subject = AstrologicalSubject("John Lennon - Wheel Only", 1940, 10, 9, 18, 30, "Liverpool", "GB")

        self.wheel_external_subject = AstrologicalSubject("John Lennon - Wheel External Only", 1940, 10, 9, 18, 30, "Liverpool", "GB")
        self.wheel_synastry_subject = AstrologicalSubject("John Lennon - Wheel Synastry Only", 1940, 10, 9, 18, 30, "Liverpool", "GB")
        self.wheel_transit_subject = AstrologicalSubject("John Lennon - Wheel Transit Only", 1940, 10, 9, 18, 30, "Liverpool", "GB")
        self.sidereal_dark_subject = AstrologicalSubject("John Lennon Lahiri - Dark Theme", 1940, 10, 9, 18, 30, "Liverpool", "GB", zodiac_type="Sidereal", sidereal_mode="LAHIRI")
        self.sidereal_light_subject = AstrologicalSubject("John Lennon Fagan-Bradley - Light Theme", 1940, 10, 9, 18, 30, "Liverpool", "GB", zodiac_type="Sidereal", sidereal_mode="FAGAN_BRADLEY")
        self.aspect_grid_only_subject = AstrologicalSubject("John Lennon - Aspect Grid Only", 1940, 10, 9, 18, 30, "Liverpool", "GB")
        self.aspect_grid_dark_subject = AstrologicalSubject("John Lennon - Aspect Grid Dark Theme", 1940, 10, 9, 18, 30, "Liverpool", "GB")
        self.aspect_grid_light_subject = AstrologicalSubject("John Lennon - Aspect Grid Light Theme", 1940, 10, 9, 18, 30, "Liverpool", "GB")
        self.aspect_grid_synastry_subject = AstrologicalSubject("John Lennon - Aspect Grid Synastry", 1940, 10, 9, 18, 30, "Liverpool", "GB")
        self.aspect_grid_transit_subject = AstrologicalSubject("John Lennon - Aspect Grid Transit", 1940, 10, 9, 18, 30, "Liverpool", "GB")
        self.aspect_grid_dark_synastry_subject = AstrologicalSubject("John Lennon - Aspect Grid Dark Synastry", 1940, 10, 9, 18, 30, "Liverpool", "GB")
        self.transit_chart_with_table_grid_subject = AstrologicalSubject("John Lennon - TCWTG", 1940, 10, 9, 18, 30, "Liverpool", "GB")

        # Language Tests
        self.chinese_subject = AstrologicalSubject("Hua Chenyu", 1990, 2, 7, 12, 0, "Hunan", "CN")
        self.french_subject = AstrologicalSubject("Jeanne Moreau", 1928, 1, 23, 10, 0, "Paris", "FR")
        self.spanish_subject = AstrologicalSubject("Antonio Banderas", 1960, 8, 10, 12, 0, "Malaga", "ES")
        self.portuguese_subject = AstrologicalSubject("Cristiano Ronaldo", 1985, 2, 5, 5, 25, "Funchal", "PT")
        self.italian_subject = AstrologicalSubject("Sophia Loren", 1934, 9, 20, 2, 0, "Rome", "IT")
        self.russian_subject = AstrologicalSubject("Mikhail Bulgakov", 1891, 5, 15, 12, 0, "Kiev", "UA")
        self.turkish_subject = AstrologicalSubject("Mehmet Oz", 1960, 6, 11, 12, 0, "Istanbul", "TR")
        self.german_subject = AstrologicalSubject("Albert Einstein", 1879, 3, 14, 11, 30, "Ulm", "DE")
        self.hindi_subject = AstrologicalSubject("Amitabh Bachchan", 1942, 10, 11, 4, 0, "Allahabad", "IN")

        # Composite Chart
        self.angelina_jolie = AstrologicalSubject("Angelina Jolie", 1975, 6, 4, 9, 9, "Los Angeles", "US", lng=-118.15, lat=34.03, tz_str="America/Los_Angeles")
        self.brad_pit = AstrologicalSubject("Brad Pitt", 1963, 12, 18, 6, 31, "Shawnee", "US", lng=-96.56, lat=35.20, tz_str="America/Chicago")


    def test_natal_chart(self):
        self._compare_chart_svg("John Lennon - Natal Chart.svg", KerykeionChartSVG(self.first_subject).makeTemplate())

    def test_synastry_chart(self):
        self._compare_chart_svg(
            "John Lennon - Synastry Chart.svg", KerykeionChartSVG(self.first_subject, "Synastry", self.second_subject).makeTemplate()
        )

    def test_transit_chart(self):
        self._compare_chart_svg(
            "John Lennon - Transit Chart.svg", KerykeionChartSVG(self.first_subject, "Transit", self.second_subject).makeTemplate()
        )

    def test_transit_chart_with_composite_first_subject(self):
        # A composite first subject is bound as composite_user, not subject, which the Transit code used to read.
        composite = CompositeSubjectFactory(self.angelina_jolie, self.brad_pit).get_midpoint_composite_subject_model()
        KerykeionChartSVG(composite, "Transit", self.second_subject).makeTemplate()

    def test_external_natal_chart(self):
        self._compare_chart_svg("John Lennon - ExternalNatal Chart.svg", KerykeionChartSVG(self.first_subject, "ExternalNatal").makeTemplate())

    def test_lahiri_birth_chart(self):
        self._compare_chart_svg("John Lennon Lahiri - Natal Chart.svg", KerykeionChartSVG(self.lahiri_subject).makeTemplate())

    def test_fagan_bradley_birth_chart(self):
        self._compare_chart_svg("John Lennon Fagan-Bradley - Natal Chart.svg", KerykeionChartSVG(self.fagan_bradley_subject).makeTemplate())

    def test_deluce_birth_chart(self):
        self._compare_chart_svg("John Lennon DeLuce - Natal Chart.svg", KerykeionChartSVG(self.deluce_subject).makeTemplate())

    def test_j2000_birth_chart(self):
        self._compare_chart_svg("John Lennon J2000 - Natal Chart.svg", KerykeionChartSVG(self.j2000_subject).makeTemplate())

    def test_morinus_house_system_birth_chart(self):
        self._compare_chart_svg(
            "John Lennon - House System Morinus - Natal Chart.svg", KerykeionChartSVG(self.morinus_house_system_subject).makeTemplate()
        )

    def test_heliocentric_perspective_natals_chart(self):
        self._compare_chart_svg(
            "John Lennon - Heliocentric - Natal Chart.svg", KerykeionChartSVG(self.heliocentric_perspective_natal_chart).makeTemplate()
        )

    def test_topocentric_perspective_natals_chart(self):
        self._compare_chart_svg(
            "John Lennon - Topocentric - Natal Chart.svg", KerykeionChartSVG(self.topocentric_perspective_natal_chart).makeTemplate()
        )

    def test_true_geocentric_perspective_natals_chart(self):
        self._compare_chart_svg(
            "John Lennon - True Geocentric - Natal Chart.svg",
            KerykeionChartSVG(self.true_geocentric_perspective_natal_chart).makeTemplate(),
        )

    def test_natal_chart_from_model(self):
        self._compare_chart_svg("John Lennon - Natal Chart.svg", KerykeionChartSVG(self.first_subject.model()).makeTemplate())

    def test_minified_natal_chart(self):
        self._compare_chart_svg(
            "John Lennon - Minified - Natal Chart.svg", KerykeionChartSVG(self.minified_natal_chart).makeTemplate(minify=True)
        )

    def test_dark_theme_natal_chart(self):
        self._compare_chart_svg("John Lennon - Dark Theme - Natal Chart.svg", KerykeionChartSVG(self.dark_theme_natal_chart, theme="dark").makeTemplate())

    def test_dark_high_contrast_theme_natal_chart(self):
        self._compare_chart_svg(
            "John Lennon - Dark High Contrast Theme - Natal Chart.svg",
            KerykeionChartSVG(self.dark_high_contrast_theme_natal_chart, theme="dark-high-contrast").makeTemplate(),
        )

    def test_light_theme_natal_chart(self):
        self._compare_chart_svg(
            "John Lennon - Light Theme - Natal Chart.svg", KerykeionChartSVG(self.light_theme_natal_chart, theme="light").makeTemplate()
        )

    def test_dark_theme_external_natal_chart(self):
        self._compare_chart_svg(
            "John Lennon - Dark Theme External - ExternalNatal Chart.svg",
            KerykeionChartSVG(self.dark_theme_external_subject, theme="dark", chart_type="ExternalNatal").makeTemplate(),
        )

    def test_dark_theme_synastry_chart(self):
        self._compare_chart_svg(
            "John Lennon - DTS - Synastry Chart.svg",
            KerykeionChartSVG(self.dark_theme_synastry_subject, "Synastry", self.second_subject, theme="dark").makeTemplate(),
        )

    def test_wheel_only_chart(self):
        self._compare_chart_svg(
            "John Lennon - Wheel Only - Natal Chart - Wheel Only.svg", KerykeionChartSVG(self.wheel_only_subject).makeWheelOnlyTemplate()
        )

    def test_wheel_external_chart(self):
        self._compare_chart_svg(
            "John Lennon - Wheel External Only - ExternalNatal Chart - Wheel Only.svg",
            KerykeionChartSVG(self.wheel_external_subject, chart_type="ExternalNatal").makeWheelOnlyTemplate(),
        )

    def test_wheel_synastry_chart(self):
        self._compare_chart_svg(
            "John Lennon - Wheel Synastry Only - Synastry Chart - Wheel Only.svg",
            KerykeionChartSVG(self.wheel_synastry_subject, chart_type="Synastry", second_obj=self.second_subject).makeWheelOnlyTemplate(),
        )

    def test_wheel_transit_chart(self):
        self._compare_chart_svg(
            "John Lennon - Wheel Transit Only - Transit Chart - Wheel Only.svg",
            KerykeionChartSVG(self.wheel_transit_subject, chart_type="Transit", second_obj=self.second_subject).makeWheelOnlyTemplate(),
        )

    def test_aspect_grid_only_chart(self):
        self._compare_chart_svg(
            "John Lennon - Aspect Grid Only - Natal Chart - Aspect Grid Only.svg",
            KerykeionChartSVG(self.aspect_grid_only_subject).makeAspectGridOnlyTemplate(),
        )

    def test_aspect_grid_dark_chart(self):
        self._compare_chart_svg(
            "John Lennon - Aspect Grid Dark Theme - Natal Chart - Aspect Grid Only.svg",
            KerykeionChartSVG(self.aspect_grid_dark_subject, theme="dark").makeAspectGridOnlyTemplate(),
        )

    def test_aspect_grid_light_chart(self):
        self._compare_chart_svg(
            "John Lennon - Aspect Grid Light Theme - Natal Chart - Aspect Grid Only.svg",
            KerykeionChartSVG(self.aspect_grid_light_subject, theme="light").makeAspectGridOnlyTemplate(),
        )

    def test_aspect_grid_synastry_chart(self):
        self._compare_chart_svg(
            "John Lennon - Aspect Grid Synastry - Synastry Chart - Aspect Grid Only.svg",
            KerykeionChartSVG(self.aspect_grid_synastry_subject, "Synastry", self.second_subject).makeAspectGridOnlyTemplate(),
        )

    def test_aspect_grid_transit(self):
        self._compare_chart_svg(
            "John Lennon - Aspect Grid Transit - Transit Chart - Aspect Grid Only.svg",
            KerykeionChartSVG(self.aspect_grid_transit_subject, "Transit", self.second_subject).makeAspectGridOnlyTemplate(),
        )

    def test_aspect_grid_dark_synastry(self):
        self._compare_chart_svg(
            "John Lennon - Aspect Grid Dark Synastry - Synastry Chart - Aspect Grid Only.svg",
            KerykeionChartSVG(self.aspect_grid_dark_synastry_subject, "Synastry", self.second_subject, theme="dark").makeAspectGridOnlyTemplate(),
        )

    def test_transit_chart_with_table_grid(self):
        self._compare_chart_svg(
            "John Lennon - TCWTG - Transit Chart.svg",
            KerykeionChartSVG(
                self.transit_chart_with_table_grid_subject,
                "Transit",
                self.second_subject,
                double_chart_aspect_grid_type="table",
                theme="dark",
            ).makeTemplate(),
        )

    def test_chinese_chart(self):
        chinese_chart_svg = KerykeionChartSVG(self.chinese_subject, chart_language="CN").makeTemplate()
        self._compare_chart_svg("Hua Chenyu - Natal Chart.svg", chinese_chart_svg)

    def test_french_chart(self):
        french_chart_svg = KerykeionChartSVG(self.french_subject, chart_language="FR").makeTemplate()
        self._compare_chart_svg("Jeanne Moreau - Natal Chart.svg", french_chart_svg)

    def test_spanish_chart(self):
        spanish_chart_svg = KerykeionChartSVG(self.spanish_subject, chart_language="ES").makeTemplate()
        self._compare_chart_svg("Antonio Banderas - Natal Chart.svg", spanish_chart_svg)

    def test_portuguese_chart(self):
        portuguese_chart_svg = KerykeionChartSVG(self.portuguese_subject, chart_language="PT").makeTemplate()
        self._compare_chart_svg("Cristiano Ronaldo - Natal Chart.svg", portuguese_chart_svg)

    def test_italian_chart(self):
        italian_chart_svg = KerykeionChartSVG(self.italian_subject, chart_language="IT").makeTemplate()
        self._compare_chart_svg("Sophia Loren - Natal Chart.svg", italian_chart_svg)

    def test_russian_chart(self):
        russian_chart_svg = KerykeionChartSVG(self.russian_subject, chart_language="RU").makeTemplate()
        self._compare_chart_svg("Mikhail Bulgakov - Natal Chart.svg", russian_chart_svg)

    def test_turkish_chart(self):
        turkish_chart_svg = KerykeionChartSVG(self.turkish_subject, chart_language="TR").makeTemplate()
        self._compare_chart_svg("Mehmet Oz - Natal Chart.svg", turkish_chart_svg)

    def test_german_chart(self):
        german_chart_svg = KerykeionChartSVG(self.german_subject, chart_language="DE").makeTemplate()
        self._compare_chart_svg("Albert Einstein - Natal Chart.svg", german_chart_svg)

    def test_hindi_chart(self):
        hindi_chart_svg = KerykeionChartSVG(self.hindi_subject, chart_language="HI").makeTemplate()
        self._compare_chart_svg("Amitabh Bachchan - Natal Chart.svg", hindi_chart_svg)

    def test_composite_chart(self):
        factory = CompositeSubjectFactory(self.angelina_jolie, self.brad_pit)
        composite_chart_svg = factory.get_midpoint_composite_subject_model()
        composite_chart_svg = KerykeionChartSVG(composite_chart_svg, "Composite").makeTemplate()
        self._compare_chart_svg("Angelina Jolie and Brad Pitt Composite Chart - Composite Chart.svg", composite_chart_svg)

    @pytest.mark.parametrize("chart_type", ["Natal", "Synastry"])
    def test_composite_subject_with_unsupported_chart_type(self, chart_type):
        composite = CompositeSubjectFactory(self.angelina_jolie, self.brad_pit).get_midpoint_composite_subject_model()
        with pytest.raises(KerykeionException, match=f"Composite or Transit chart, not {chart_type}."):
            KerykeionChartSVG(composite, chart_type, self.second_subject)


if __name__ == "__main__":
    import pytest
    import logging

    # Set the log level to CRITICAL
    logging.basicConfig(level=logging.CRITICAL)

    pytest.main(["-vv", "--log-level=CRITICAL", "--log-cli-level=CRITICAL", __file__])
