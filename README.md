# Kabalah Chart API

FastAPI service for birth charts, synastry, composites, transits, forecasts and the current sky. It uses upstream Kerykeion 6.1.2 and LibEphemeris 4.2.0 with the Kabalah client’s original points, orbs and SVG themes.

## Run locally

Use Python 3.12 and Poetry 2.3.1. Set `KERYKEION_API_KEY` to your local secret.

```sh
poetry install --no-root
poetry run python scripts/install_ephemeris.py
export API_KEY="$KERYKEION_API_KEY"
poetry run uvicorn app.main:app --port 8100
```

The setup script installs the base ephemeris and verifies the Chiron data. Docker runs this step at build time. Calculations run offline and accept years 1850 through 2149. Supply longitude, latitude and an IANA timezone in production.

See [local API docs](http://127.0.0.1:8100/docs) for request examples. Send the key in the `X-API-Key` header.

## Test and compare

```sh
poetry run ruff check app tests
poetry run pytest
```

With the previous service on port 8000 and both services using the same key, run the comparison in a shell with `API_KEY` exported.

```sh
poetry run python scripts/compare_engines.py --old http://127.0.0.1:8000 --new http://127.0.0.1:8100 --out /tmp/chart-comparison
```

[AGPL-3.0 license](LICENSE) · [Source code](https://github.com/raydevkit/kerykeion)
