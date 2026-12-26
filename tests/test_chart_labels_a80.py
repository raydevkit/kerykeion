"""Check localized labels and coordinate formatting on the SVG the client sees."""

from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

CLIENT = TestClient(app, headers={"X-API-Key": settings.API_KEY})
FIRST = dict(
    name="A & B", year=1990, month=5, day=15, hour=14, minute=30, latitude=41.9, longitude=12.5, timezone="Europe/Rome"
)
SECOND = dict(FIRST, name="Bob", year=2001)
KR = "{https://www.kerykeion.net/}"


def chart(path, language, **payload):
    response = CLIENT.post("/api/v1/" + path, json={**payload, "config": {"language": language}})
    assert response.status_code == 200, response.text
    return ET.fromstring(response.json()["svg"])


def test_seconds_never_read_60():
    root = chart("birth/chart", "EN", subject=FIRST)
    text = "".join(root.itertext())
    assert "41°54'0" in text
    assert "'60\"" not in text and "'60'" not in text


@pytest.mark.parametrize("path", ["birth/chart", "synastry/chart", "composite/chart"])
def test_a_shared_wheel_carries_no_name_or_birth_details(path):
    """The app shares the wheel without its title and grids: nothing private may sit anywhere else."""
    first = dict(FIRST, name="Zelda", city="Orvieto")
    payload = dict(subject=first) if path.startswith("birth") else dict(subject_one=first, subject_two=SECOND)
    root = chart(path, "EN", **payload)
    title = root.find("{http://www.w3.org/2000/svg}title")
    assert title is not None and not title.attrib
    assert "aria-labelledby" not in root.attrib
    root.remove(title)
    assert "var(--kerykeion-modern-cusp" not in ET.tostring(root, encoding="unicode")
    wheel = root.find(f".//*[@{KR}node='Full_Wheel']")
    main = root.find(f".//*[@{KR}node='Main_Chart']")
    for child in list(main):
        if wheel not in child.iter():
            main.remove(child)
    shared = ET.tostring(root, encoding="unicode")
    assert not [private for private in ("Zelda", "Bob", "Orvieto", "1990-05", "2001-05", "14:30") if private in shared]


def test_german_angle_labels_match_the_wheel_glyphs():
    root = chart("birth/chart", "DE", subject=FIRST)
    labels = set(root.itertext())
    assert {"As", "Ds"} <= labels
    assert labels.isdisjoint({"Asz", "DSC"})


@pytest.mark.parametrize(
    "language, title",
    [
        ("EN", "Synastry"),
        ("ES", "Sinastría"),
        ("PT", "Sinastria"),
        ("IT", "Sinastria"),
        ("FR", "Synastrie"),
        ("DE", "Synastrie"),
        ("RU", "Синастрия"),
        ("TR", "Sinastri"),
        ("CN", "合盤"),
        ("HI", "सिनेस्ट्री"),
    ],
)
def test_every_language_has_a_synastry_title_label(language, title):
    root = chart("synastry/chart", language, subject_one=FIRST, subject_two=SECOND)
    assert root.findtext(f".//*[@{KR}node='Chart_Title']").startswith(title + ": A & B ")


@pytest.mark.parametrize(
    "language, transit, house, progressions",
    [
        ("EN", "Transit Point", "Natal House", "Progressions"),
        ("ES", "Punto en tránsito", "Casa natal", "Progresiones"),
        ("PT", "Ponto em trânsito", "Casa natal", "Progressões"),
        ("IT", "Punto in transito", "Casa natale", "Progressioni"),
        ("FR", "Point de transit", "Maison natale", "Progressions"),
        ("DE", "Transitpunkt", "Geburtshaus", "Progressionen"),
    ],
)
def test_transit_and_progression_labels(language, transit, house, progressions):
    root = chart("transit/chart", language, subject=FIRST, transit_date=SECOND)
    assert {transit, house} <= set(root.itertext())
    root = chart("progressions", language, subject=FIRST, target_date="2026-11-07")
    assert progressions in root.findtext(f".//*[@{KR}node='Chart_Title']")


@pytest.mark.parametrize("theme", ["classic", "light", "dark", "dark_high_contrast", "black-and-white", "strawberry"])
def test_client_can_crop_and_recolor_each_theme(theme):
    response = CLIENT.post("/api/v1/birth/chart", json={"subject": FIRST, "config": {"theme": theme}})
    svg = response.json()["svg"]
    root = ET.fromstring(svg)
    assert root.get("viewBox") == "0 -15 890 580"
    for name in ("Main_Chart", "Full_Wheel"):
        assert root.find(f".//*[@{KR}node='{name}']") is not None
    for name in ("color-primary", "modern-stroke", "chart-color-regulus"):
        assert f"--kerykeion-{name}:" in svg
