"""Compare two running /api/v1 services using deterministic synthetic requests.

Supply API_KEY in the environment. Synastry exports have one row per couple
(axes visible), with null in place of missing data to preserve alignment.
"""

import argparse
import json
import math
import os
import random
import re
import statistics
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from io import StringIO
from pathlib import Path
from urllib.parse import urlencode, urlsplit

SEED = 20261226
EPS = 0.02
LIMITS = dict(conjunction=10, opposition=10, trine=8, sextile=6, square=5, quintile=1)
ANGLES = {"abs_pos", "position", "angle", "orb", "degree", "abs_degree", "elongation",
          "degrees_between_sun_moon", "altitude", "azimuth", "longitude", "latitude"}
SIGNS = "Ari Tau Gem Can Leo Vir Lib Sco Sag Cap Aqu Pis".split()
ASPECTS = ("aspects", "transit_aspects", "aspects_to_natal")
INDEX = re.compile(r"\[\d+\]")
LANGS = "EN ES FR DE IT PT".split()
THEMES = "light dark classic dark-high-contrast black-and-white strawberry".split()
CITIES = [
    ("Rome", "IT", 41.90, 12.50, "Europe/Rome", "1943-07-25 23:59"),
    ("Madrid", "ES", 40.42, -3.70, "Europe/Madrid", "1900-03-21 00:00"),
    ("Sao Paulo", "BR", -23.55, -46.63, "America/Sao_Paulo", "2000-02-29 08:20"),
    ("London", "GB", 51.51, -0.13, "Europe/London", "1943-06-21 15:15"),
    ("Paris", "FR", 48.86, 2.35, "Europe/Paris", "1925-09-23 11:14"),
    ("Berlin", "DE", 52.52, 13.41, "Europe/Berlin", "1943-12-22 21:23"),
    ("Mexico City", "MX", 19.43, -99.13, "America/Mexico_City", "1956-04-20 16:10"),
    ("Buenos Aires", "AR", -34.60, -58.38, "America/Argentina/Buenos_Aires", "1975-05-21 19:00"),
    ("Bogota", "CO", 4.71, -74.07, "America/Bogota", "2000-07-22 09:40"),
    ("Caracas", "VE", 10.48, -66.90, "America/Caracas", "2025-03-20 05:01"),
    ("Lima", "PE", -12.05, -77.04, "America/Lima", "1972-02-29 04:45"),
    ("Santiago", "CL", -33.45, -70.67, "America/Santiago", "1982-11-22 07:20"),
    ("Havana", "CU", 23.11, -82.37, "America/Havana", "1959-01-01 00:00"),
    ("Lisbon", "PT", 38.72, -9.14, "Europe/Lisbon", "1998-08-23 11:57"),
    ("New York", "US", 40.71, -74.01, "America/New_York", "1943-03-21 14:00"),
    ("Sydney", "AU", -33.87, 151.21, "Australia/Sydney", "2000-12-31 23:59"),
    ("Reykjavik", "IS", 64.15, -21.94, "Atlantic/Reykjavik", "2025-06-21 00:00"),
    ("Tromso", "NO", 69.65, 18.96, "Europe/Oslo", "2025-12-21 12:00"),
]
# Local wall times in the skipped and repeated hours.
CHANGES = {
    "Rome": ("2024-03-31 02:30", "2024-10-27 02:30"),
    "Sao Paulo": ("2018-11-04 00:30", "2019-02-16 23:30"),
    "New York": ("2024-03-10 02:30", "2024-11-03 01:30"),
    "London": ("2024-03-31 01:30", "2024-10-27 01:30"),
    "Lisbon": ("2024-03-31 01:30", "2024-10-27 01:30"),
    "Sydney": ("2024-10-06 02:30", "2024-04-07 02:30"),
}


def subject(city, when, name):
    place, nation, lat, lon, zone, _ = city
    return dict(name=name, city=place, nation=nation, latitude=lat, longitude=lon, timezone=zone,
                year=when.year, month=when.month, day=when.day, hour=when.hour, minute=when.minute)


def cases(births, couples):
    rng = random.Random(SEED)
    start = datetime(1930, 1, 1)
    minutes = (datetime(2011, 1, 1) - start).days * 1440

    def random_birth(name):
        return subject(rng.choice(CITIES), start + timedelta(minutes=rng.randrange(minutes)), name)

    fixed = [(c, c[-1]) for c in CITIES] + [(c, t) for c in CITIES for t in CHANGES.get(c[0], ())]
    for i in range(births):
        if i < len(fixed):
            city, when = fixed[i]
            person = subject(city, datetime.fromisoformat(when), 'Zoé < & "Test"' if not i else f"Fixed {i}")
        else:
            person = random_birth(f"Birth {i}")
        config = dict(language=LANGS[i % 6], theme=THEMES[(i + i // 6) % 6])
        for style in ("classic", "modern"):
            yield "birth/chart", dict(subject=person, config=dict(config, style=style))
        if i >= len(fixed) and (i - len(fixed) + 1) % 10:
            continue
        yield "birth/data", dict(subject=person)
        if i % 3 == 0:
            yield "birth/data", dict(subject=person, config=dict(house_system="Whole Sign"))
            yield "birth/data", dict(subject=person, config=dict(zodiac_type="Sidereal", sidereal_mode="LAHIRI"))
        transit = dict(person, name="Transit", year=2026, month=6, day=21, hour=12, minute=0)
        for endpoint in ("transit/chart", "transit/data"):
            yield endpoint, dict(subject=person, transit_date=transit, config=config)
        for days, date in ((7, "2026-03-27"), (30, "2026-10-15")):
            yield "transit/range", dict(subject=person, days=days, start=date)
        for year in (2026, 2027):
            yield "return/solar", dict(subject=person, year=year, config=config)
        yield "progressions", dict(subject=person, target_date="2026-12-26", config=config)

    for i in range(1, couples + 1):
        pair = dict(subject_one=random_birth(f"A{i}"), subject_two=random_birth(f"B{i}"))
        for hidden in ([False, True] if i % 5 == 0 else [False]):
            for endpoint in ("synastry/chart", "synastry/data", "relationship/score"):
                yield endpoint, dict(pair, hide_axes=hidden)
        for endpoint in ("composite/chart", "composite/data"):
            yield endpoint, pair


def svg_features(svg):
    xml = ET.iterparse(StringIO(svg), events=("start-ns",))
    attrs = {"{" + uri + "}node" for _, (prefix, uri) in xml if prefix == "kr"}
    root = xml.root
    nodes = {v for e in root.iter() for k, v in e.items() if k in attrs}
    texts = ["".join(e.itertext()) for e in root.iterfind(".//{*}text")]
    return dict(nodes=sorted(nodes), variables=sorted(set(re.findall(r"--kerykeion-[\w-]+", svg))),
                viewBox=root.get("viewBox"), text=texts)


def compare_svg(old, new, add):
    features = []
    for side, svg in (("old", old), ("new", new)):
        try:
            features.append(svg_features(svg))
        except (ET.ParseError, ValueError, TypeError, LookupError) as exc:
            add("svg.parse_" + side, "svg", str(exc) if side == "old" else None,
                str(exc) if side == "new" else None)
    if len(features) == 2:
        for key, a in features[0].items():
            b = features[1][key]
            if a != b:
                add("svg." + key, "svg", a, b)


def number(x):
    return type(x) in (int, float)


def near(d):
    return d <= EPS + 1e-12


def house_edge(a, b, charts):
    # Only the shared cusp of the two houses can explain a switch.
    for chart, point in zip(charts, (a, b)):
        pos, houses = point.get("abs_pos"), chart.get("houses")
        if not number(pos) or not isinstance(houses, list):
            continue
        for i, cusp in enumerate(houses):
            if not isinstance(cusp, dict) or not number(cusp.get("abs_pos")):
                continue
            if not near(abs(math.remainder(pos - cusp["abs_pos"], 360))):
                continue
            n = cusp.get("number", i + 1)
            prev = houses[i - 1]
            if isinstance(n, int) and {a["house"], b["house"]} == {n, n - 1 or 12}:
                return True
            if isinstance(prev, dict) and (a["house"], b["house"]) in (
                (prev.get("name"), cusp.get("name")), (cusp.get("name"), prev.get("name"))
            ):
                return True
    return False


def sign_edge(a, b):
    if not all(isinstance(p.get("sign"), str) and p["sign"][:3] in SIGNS for p in (a, b)):
        return False
    i, j = (SIGNS.index(p["sign"][:3]) for p in (a, b))
    if (i - j) % 12 not in (1, 11):
        return False
    cusp = i if (i - j) % 12 == 1 else j
    for point, sign in ((a, i), (b, j)):
        pos = point.get("abs_pos", point.get("abs_degree"))
        if number(pos):
            if near(abs(math.remainder(pos - cusp * 30, 360))):
                return True
        else:
            degree = point.get("position", point.get("degree"))
            if number(degree) and near(abs(degree - (0 if sign == cusp else 30))):
                return True
    return False


def indexed(items, keys):
    # Preserve repeated identities instead of silently overwriting a duplicate.
    result, counts = {}, Counter()
    for i, row in enumerate(items):
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) for k in keys):
            return None
        key = tuple(row[k] for k in keys)
        counts[key] += 1
        result[key, counts[key]] = (i, row)
    return result


def compare(old, new, endpoint, deltas):
    changes = []

    def add(kind, path, a, b):
        changes.append((kind, path, a, b))

    def walk(a, b, path="", key="", charts=({}, {}), crossing=False):
        if type(a) is not type(b):
            add("null" if a is None or b is None else "type", path, a, b)
        elif key == "svg":
            compare_svg(a, b, add)
        elif isinstance(a, dict):
            if "houses" in a or "houses" in b:
                charts = a, b
            edge = a.get("sign") != b.get("sign") and sign_edge(a, b)
            for k in a | b:
                field = f"{path}.{k}" if path else k
                x, y = a.get(k), b.get(k)
                if k not in a or k not in b:
                    add("missing" if k not in b else "extra", field, x, y)
                elif x != y and type(x) is type(y) and (
                    (edge and k in ("sign", "sign_num", "emoji", "sign_emoji", "element", "quality"))
                    or (k == "house" and isinstance(x, (str, int)) and house_edge(a, b, charts))
                ):
                    add("boundary", field, x, y)
                elif k == "aspect_count" and x != y and type(x) is type(y) is int and any(
                    isinstance(a.get(s), list) and isinstance(b.get(s), list)
                    and (x, y) == (len(a[s]), len(b[s])) for s in ASPECTS
                ):
                    add("aspect_count", field, x, y)  # Unmatched aspects determine severity.
                else:
                    walk(x, y, field, k, charts, edge)
        elif isinstance(a, list):
            aspects = key in ASPECTS
            keys = ("planet1", "planet2", "aspect") if aspects else ("name",) if key == "planets" else ()
            left, right = (indexed(a, keys), indexed(b, keys)) if keys else (None, None)
            if len(a) != len(b) and (not aspects or left is None or right is None):
                add("length", path, len(a), len(b))
            if left is None or right is None:
                for i, (x, y) in enumerate(zip(a, b)):
                    walk(x, y, f"{path}[{i}]", charts=charts)
                return
            common = [k for k in left if k in right]
            other = [k for k in right if k in left]
            if common != other:
                add("order", path, common, other)
            for k in left | right:
                i, x = left.get(k, (None, None))
                j, y = right.get(k, (None, None))
                field = f"{path}[{i if x else j}]"
                if x and y:
                    walk(x, y, field, charts=charts)
                elif aspects:
                    row = x or y
                    limit = LIMITS.get(row["aspect"].lower())
                    edge = limit and number(row.get("orb")) and near(abs(abs(row["orb"]) - limit))
                    add("aspect_edge" if edge else "aspect", field, x, y)
                else:
                    add("planet", field, x, y)
        elif number(a):
            d = abs(a - b)
            if key in ("abs_pos", "abs_degree"):
                d = abs(math.remainder(d, 360))
            elif crossing and key in ("position", "degree"):
                d = abs(math.remainder(d, 30))
            deltas[INDEX.sub("[]", path)].append(d)
            if a != b:
                tiny = key in ANGLES and near(d)
                if key.endswith(("speed", "declination", "magnitude", "distance")):
                    tiny = math.isclose(a, b, rel_tol=1e-4, abs_tol=1e-8)
                add("tiny" if tiny else "number", path, a, b)
        elif a != b and not (endpoint.startswith("sky/") and path in ("date", "timestamp") and isinstance(a, str)):
            add("string" if isinstance(a, str) else "boolean", path, a, b)

    walk(old, new)
    return changes


def fetch(server, endpoint, payload):
    url = urlsplit(server)
    connection = HTTPSConnection if url.scheme == "https" else HTTPConnection
    conn = connection(url.netloc, timeout=90)
    path = url.path.rstrip("/") + "/api/v1/" + endpoint
    sky = endpoint.startswith("sky/")
    if sky:
        path += "?" + urlencode(payload)
    headers = {"X-API-Key": os.environ["API_KEY"], "Content-Type": "application/json"}
    start = time.perf_counter()
    status = None
    try:
        conn.request("GET" if sky else "POST", path, None if sky else json.dumps(payload), headers)
        response = conn.getresponse()
        status = response.status
        raw = response.read()
        elapsed = (time.perf_counter() - start) * 1000
        return status, json.loads(raw), elapsed, None
    except (OSError, HTTPException, ValueError) as exc:
        return status, None, (time.perf_counter() - start) * 1000, type(exc).__name__
    finally:
        conn.close()


def results(args):
    with ThreadPoolExecutor(max_workers=8) as pool:
        def submit(endpoint, payload):
            return [pool.submit(fetch, server, endpoint, payload) for server in (args.old, args.new)]

        for zone, lat, lon in (("UTC", 0, 0), ("Europe/Rome", 41.9, 12.5), ("America/Sao_Paulo", -23.55, -46.63)):
            for endpoint, clock in (("sky/now", "date"), ("sky/moon-phase", "timestamp")):
                payload = dict(timezone=zone, latitude=lat, longitude=lon)
                for _ in range(2):
                    pair = [f.result() for f in submit(endpoint, payload)]
                    minutes = [str(body.get(clock, ""))[:16] if isinstance(body, dict) else ""
                               for _, body, _, _ in pair]
                    if not all(minutes) or minutes[0] == minutes[1]:
                        break
                yield endpoint, payload, pair

        # Bound outstanding SVG responses and consume pairs in input order.
        pending = deque()
        for endpoint, payload in cases(args.births, args.couples):
            pending.append((endpoint, payload, submit(endpoint, payload)))
            if len(pending) >= 12:
                ep, request, futures = pending.popleft()
                yield ep, request, [f.result() for f in futures]
        for ep, request, futures in pending:
            yield ep, request, [f.result() for f in futures]


def severity(kind):
    if kind == "tiny":
        return "tiny"
    if kind in ("order", "boundary", "aspect_edge", "aspect_count") or (kind.startswith("svg.") and kind != "svg.parse_new"):
        return "soft"
    return "hard"


def percentile(values, p):
    return sorted(values)[math.ceil(len(values) * p / 100) - 1]


def run(args, files):
    rows = {}
    kinds = {}
    deltas = defaultdict(lambda: defaultdict(list))
    times = defaultdict(lambda: defaultdict(list))
    for ep, request, pair in results(args):
        row = rows.setdefault(ep, dict(requests=0, identical=0, tiny=0, soft=0, hard=0, statuses=Counter()))
        (s1, old, _, err1), (s2, new, _, err2) = pair
        row["statuses"][f"{s1}/{s2}"] += 1
        for side, (_, body, elapsed, _) in zip(("old", "new"), pair):
            times[ep][side].append(elapsed)
            if ep == "synastry/chart" and not request["hide_axes"]:
                print(json.dumps(body.get("data") if isinstance(body, dict) else None), file=files[side])
        changes = []
        if s1 != s2:
            changes.append(("status", "HTTP", s1, s2))
        if err1 or err2:
            changes.append(("request_error", "HTTP", err1, err2))
        elif s1 == s2 and s1 in (401, 403):
            raise SystemExit("Both servers rejected API_KEY")
        else:
            changes.extend(compare(old, new, ep, deltas[ep]))
        seen = set()
        for kind, path, a, b in changes:
            group = kinds.setdefault(kind, dict(count=0, severity=severity(kind), fields=Counter(), examples=[]))
            group["count"] += 1
            group["fields"][ep + " " + INDEX.sub("[]", path)] += 1
            if kind not in seen and len(group["examples"]) < (3 if kind.startswith("svg.") else 5):
                group["examples"].append(dict(endpoint=ep, request=request, path=path, old=a, new=b))
            seen.add(kind)
        row["requests"] += 1
        levels = {severity(k) for k in seen}
        worst = next((level for level in ("hard", "soft", "tiny") if level in levels), "identical")
        row[worst] += 1

    metrics = {ep: {path: dict(max=max(v), p99=percentile(v, 99), count=len(v)) for path, v in fields.items()}
               for ep, fields in deltas.items()}
    latency = {ep: {side: dict(median=round(statistics.median(t), 2), p95=round(percentile(t, 95), 2))
                    for side, t in sides.items()} for ep, sides in times.items()}
    ordered = sorted(kinds, key=lambda k: -kinds[k]["count"])
    report = dict(seed=SEED, births=args.births, couples=args.couples, endpoints=rows,
                  differences={k: kinds[k] for k in ordered if not k.startswith("svg.")},
                  svg={k[4:]: kinds[k] for k in ordered if k.startswith("svg.")},
                  deltas=metrics, latency_ms=latency)
    (args.out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    lines = ["# Engine comparison", "", "| Endpoint | Requests | Identical | Tiny only | Soft | Hard |",
             "|---|---:|---:|---:|---:|---:|"]
    for ep, row in sorted(rows.items()):
        lines.append(f"| {ep} | {row['requests']} | {row['identical']} | {row['tiny']} | {row['soft']} | {row['hard']} |")
    lines += ["", "## Differences by count", ""]
    lines += [f"- {k} ({severity(k)}) — {kinds[k]['count']}" for k in ordered] or ["None."]
    lines += ["", "## Response times (ms)", "", "| Endpoint | Old median | Old p95 | New median | New p95 |",
              "|---|---:|---:|---:|---:|"]
    for ep, t in sorted(latency.items()):
        lines.append(f"| {ep} | {t['old']['median']} | {t['old']['p95']} | {t['new']['median']} | {t['new']['p95']} |")
    (args.out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{sum(r['requests'] for r in rows.values())} pairs, {sum(v['count'] for v in kinds.values())} differences")
    return int(any(r["hard"] for r in rows.values()))


def self_test():
    deltas = defaultdict(list)

    def kinds(a, b, ep="birth/chart"):
        return [k for k, *_ in compare(a, b, ep, deltas)]

    assert kinds(dict(x=None, y=True, z=1), dict(x=0, y=1, w=1)) == ["null", "type", "missing", "extra"]
    assert kinds(["x"], ["y", 0]) == ["length", "string"]
    assert kinds(dict(date="a"), dict(date="b"), "sky/now") == []
    assert kinds(dict(date="a"), dict(date="b")) == ["string"]
    assert kinds(dict(orb=1.0), dict(orb=1.02)) == ["tiny"]
    assert kinds(dict(orb=1.0), dict(orb=1.021)) == ["number"]
    assert kinds(dict(speed=0.1), dict(speed=0.101)) == ["number"]
    a = dict(name="Moon", abs_pos=359.995, sign="Pis", house=12)
    b = dict(name="Moon", abs_pos=0.005, sign="Ari", house=1)
    sun = dict(name="Sun")
    houses = [dict(number=1, abs_pos=0.0), dict(number=12, abs_pos=330.0)]
    assert kinds(dict(planets=[a, sun], houses=houses), dict(planets=[sun, b], houses=houses)) == [
        "order", "tiny", "boundary", "boundary"]
    assert math.isclose(max(deltas["planets[].abs_pos"]), 0.01)
    assert kinds(dict(a, abs_pos=12.0), dict(b, abs_pos=12.0)) == ["string", "number"]
    aspect = dict(planet1="Sun", planet2="Mars", aspect="Square", orb=-4.99)
    assert kinds(dict(aspects=[aspect], aspect_count=1), dict(aspects=[], aspect_count=0)) == ["aspect_edge", "aspect_count"]
    assert kinds(dict(aspects=[]), dict(aspects=[dict(aspect, orb=4.9)])) == ["aspect"]
    assert kinds(dict(aspects=[aspect]), dict(aspects=[dict(aspect, planet1_owner="B")])) == ["extra"]
    svg = '<svg xmlns:kr="urn:kr" kr:node="A" viewBox="1"><text>abc</text><style>--kerykeion-a:1</style></svg>'
    assert kinds(dict(svg=svg), dict(svg="<svg/>")) == ["svg.nodes", "svg.variables", "svg.viewBox", "svg.text"]
    assert kinds(dict(svg=svg), dict(svg="<")) == ["svg.parse_new"]
    assert severity("svg.parse_new") == "hard" and severity("svg.text") == "soft"
    assert percentile(range(1, 101), 99) == 99
    print("Self-test passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--old")
    parser.add_argument("--new")
    parser.add_argument("--births", type=int, default=300)
    parser.add_argument("--couples", type=int, default=300)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not (args.old and args.new and args.out and os.getenv("API_KEY")):
        parser.error("--old, --new, --out and the API_KEY environment variable are required")
    if min(args.births, args.couples) < 0:
        parser.error("counts must be nonnegative")
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "synastry-old.jsonl").open("w") as old, (args.out / "synastry-new.jsonl").open("w") as new:
        return run(args, dict(old=old, new=new))


if __name__ == "__main__":
    raise SystemExit(main())
