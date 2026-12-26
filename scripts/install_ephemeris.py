"""Install the verified base data before starting the offline service."""

import hashlib
import os
from pathlib import Path
from urllib.request import urlopen

os.environ["LIBEPHEMERIS_DATA_DIR"] = str(Path(__file__).resolve().parents[1] / ".ephemeris")

from libephemeris.download import DATA_FILES, download_leb_for_tier

# Chiron's companion file is discovered only alongside a materialized core.
core = download_leb_for_tier("base")
asteroids = core.with_name("base_asteroids.leb2")
asset = DATA_FILES[asteroids.name]
with urlopen(asset["url"], timeout=60) as response:
    data = response.read()
if hashlib.sha256(data).hexdigest() != asset["sha256"]:
    raise ValueError("Invalid LibEphemeris asteroid data")
asteroids.write_bytes(data)
