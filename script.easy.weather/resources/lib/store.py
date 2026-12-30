"""The files of Easy Weather in its profile folder, shared by the window and the service of the home screen:

- place.json: the place chosen in Easy Weather. Without it, Easy Weather follows the location of the weather of Kodi.
- forecast.json: the last answer of Open-Meteo, with its place, its units and when it arrived. It shows while a new one
  cannot be fetched, as when the internet is down.

A file is written next to its place and then moved over it in one step, so the other never reads half of one.

Does not import Kodi modules, so it can be tested with a regular Python 3 interpreter.
"""

import json
import os
import time

PLACE = "place.json"
FORECAST = "forecast.json"
# A forecast is fetched again after this many seconds.
REFRESH_SECONDS = 30 * 60


def load(folder, name, default=None):
    try:
        with open(os.path.join(folder, name), encoding="utf-8") as source:
            return json.load(source)
    except (OSError, ValueError):
        return default


def save(folder, name, value):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    temporary = "%s.%d.tmp" % (path, os.getpid())
    with open(temporary, "w", encoding="utf-8") as output:
        json.dump(value, output, ensure_ascii=False)
    os.replace(temporary, path)


def remove(folder, name):
    try:
        os.remove(os.path.join(folder, name))
    except OSError:
        pass


def chosen_place(folder):
    place = load(folder, PLACE)
    return place if isinstance(place, dict) and "latitude" in place and "longitude" in place else None


def saved_forecast(folder, place, units):
    """The last forecast when it is of this place and in these units, or None."""
    saved = load(folder, FORECAST)
    if not isinstance(saved, dict) or not place or not isinstance(saved.get("data"), dict):
        return None
    if saved.get("units") != units or not same_coordinates(saved.get("place"), place):
        return None
    return saved


def save_forecast(folder, place, units, data, fetched=None):
    saved = {"place": place, "units": units, "fetched": time.time() if fetched is None else fetched, "data": data}
    save(folder, FORECAST, saved)
    return saved


def same_coordinates(first, second):
    try:
        return (round(first["latitude"], 4), round(first["longitude"], 4)) == (round(second["latitude"], 4),
                                                                              round(second["longitude"], 4))
    except (KeyError, TypeError):
        return False


def is_fresh(saved, now=None):
    """Whether a saved forecast is recent enough not to fetch it again."""
    now = time.time() if now is None else now
    return bool(saved) and 0 <= now - saved.get("fetched", 0) < REFRESH_SECONDS
