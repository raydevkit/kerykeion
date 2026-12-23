"""A subject's name is text, never a path: any name renders and no chart is written to disk."""

import json
import tempfile
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

PLACE = {
    "month": 5, "day": 14, "hour": 8, "minute": 30, "longitude": 12.4964, "latitude": 41.9028,
    "timezone": "Europe/Rome", "city": "Rome", "nation": "IT",
}


@pytest.mark.parametrize("name", ["Tom/Bo", "../../x", "é" * 200], ids=["slash", "parent-dirs", "over-255-bytes"])
@pytest.mark.parametrize("endpoint, second_key", [
    ("birth", None), ("synastry", "subject_two"), ("composite", "subject_two"), ("transit", "transit_date"),
])
def test_classic_chart_never_uses_the_name_as_a_path(endpoint, second_key, name, tmp_path, monkeypatch):
    # Two levels below tmp_path, so "../../x" would still land inside it.
    deep = tmp_path / "a" / "b"
    deep.mkdir(parents=True)
    monkeypatch.setattr(tempfile, "tempdir", str(deep))
    monkeypatch.setenv("HOME", str(deep))
    before = set(tmp_path.rglob("*"))

    first = {**PLACE, "name": name, "year": 1992}
    body = {"config": {"style": "classic"}}
    if second_key:
        body["subject_one" if second_key == "subject_two" else "subject"] = first
        body[second_key] = {**PLACE, "name": "Bo", "year": 1990}
    else:
        body["subject"] = first

    config = Settings(ENVIRONMENT="test", API_KEY="name-path-test", _env_file=None)
    with TestClient(create_app(config), headers={"X-API-Key": config.API_KEY}) as client:
        response = client.post(f"/api/v1/{endpoint}/chart", json=body)

    assert response.status_code == 200, response.text
    ET.fromstring(response.json()["svg"])
    assert set(tmp_path.rglob("*")) == before


@pytest.mark.parametrize("hide_axes", [False, True])
@pytest.mark.parametrize("bad", ["\x00", "\x07", "\x01", "\uffff", "\ud800"], ids=ascii)
def test_characters_xml_forbids_are_dropped_from_the_request(bad, hide_axes):
    first = {**PLACE, "name": f"An{bad}na", "city": f"Ro{bad}me", "nation": f"I{bad}T", "year": 1992}
    body = {"subject_one": first, "subject_two": {**PLACE, "name": "שרה 👩‍🚀", "year": 1990}, "hide_axes": hide_axes}

    config = Settings(ENVIRONMENT="test", API_KEY="name-path-test", _env_file=None)
    with TestClient(create_app(config), headers={"X-API-Key": config.API_KEY}) as client:
        # ASCII JSON: a lone surrogate can only arrive as an escape.
        response = client.post(
            "/api/v1/synastry/chart", content=json.dumps(body), headers={"Content-Type": "application/json"}
        )

    assert response.status_code == 200, response.text
    svg = response.json()["svg"]
    ET.fromstring(svg)
    assert "Anna" in svg and "Rome, IT" in svg and "שרה 👩‍🚀" in svg


def test_characters_xml_forbids_are_dropped_from_the_return_location():
    place = {"longitude": 12.4964, "latitude": 41.9028, "timezone": "Europe/Rome", "city": "Ro\ud800me", "nation": "I\x07T"}
    body = {"subject": {**PLACE, "name": "Anna", "year": 1992}, "year": 2027, "location": place}
    config = Settings(ENVIRONMENT="test", API_KEY="name-path-test", _env_file=None)
    with TestClient(create_app(config), headers={"X-API-Key": config.API_KEY}) as client:
        response = client.post(
            "/api/v1/return/solar", content=json.dumps(body), headers={"Content-Type": "application/json"}
        )
    assert response.status_code == 200, response.text
