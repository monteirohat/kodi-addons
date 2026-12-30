"""The weather of Open-Meteo, https://open-meteo.com, which is free and needs no key: the forecast of a place, the search
for places by name, and what Easy Weather shows of them.

The times of a forecast are the clock of its place, as Open-Meteo gives them with timezone=auto. This module keeps them
as seconds that read as UTC, "place seconds", so they show the hour of the place whatever the time zone of the device.

Does not import Kodi modules, so it can be tested with a regular Python 3 interpreter:

    python3 resources/lib/weather.py "São Paulo"
"""

import calendar
import http.client
import json
import math
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TIMEOUT = 15
USER_AGENT = "Kodi Easy Weather/1.0"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
SEARCH_URL = "https://geocoding-api.open-meteo.com/v1/search"
# Seven days show; the eighth keeps a week to show after a day without internet.
DAYS = 7
FORECAST_DAYS = DAYS + 1
HOURS = 24
CURRENT = ("temperature_2m", "relative_humidity_2m", "apparent_temperature", "is_day", "precipitation", "weather_code",
           "wind_speed_10m", "wind_direction_10m", "uv_index")
HOURLY = ("temperature_2m", "apparent_temperature", "relative_humidity_2m", "weather_code", "precipitation_probability",
          "wind_speed_10m", "wind_direction_10m", "uv_index", "is_day")
DAILY = ("weather_code", "temperature_2m_max", "temperature_2m_min", "precipitation_probability_max", "precipitation_sum",
         "wind_speed_10m_max", "sunrise", "sunset", "uv_index_max", "apparent_temperature_max", "apparent_temperature_min",
         "wind_gusts_10m_max", "wind_direction_10m_dominant", "relative_humidity_2m_mean")
# The current conditions of an answer count as now for an hour. After that, as when the device stays without internet,
# the conditions come from the hour of the forecast that holds now.
CURRENT_SECONDS = 3600
# A failed request is asked again after these seconds, as the DNS of a device that downloads a lot fails now and then
# for a few seconds. Longer failures are retried by the window and the service, after RETRY_DELAYS.
QUICK_RETRIES = (2, 5)
RETRY_DELAYS = (20, 40, 60, 120, 300, 600)

# The weather codes of the World Meteorological Organization that Open-Meteo uses, and the string of each condition.
CONDITIONS = {0: 30100, 1: 30101, 2: 30102, 3: 30103, 45: 30104, 48: 30105, 51: 30106, 53: 30107, 55: 30108, 56: 30109,
              57: 30109, 61: 30110, 63: 30111, 65: 30112, 66: 30113, 67: 30113, 71: 30114, 73: 30115, 75: 30116, 77: 30117,
              80: 30118, 81: 30119, 82: 30120, 85: 30121, 86: 30122, 95: 30123, 96: 30124, 99: 30125}
# The icons of the conditions. Their images are weather-<name>.png, in the media of Easy Weather and of the Monteiro skin.
ICONS = ("clear-day", "clear-night", "partly-day", "partly-night", "cloudy", "fog", "drizzle", "rain", "sleet", "snow",
         "storm")
# Kodi's units, as xbmc.getRegion gives them, and the ones Open-Meteo takes.
WIND_UNITS = {"km/h": "kmh", "kmh": "kmh", "m/s": "ms", "mph": "mph", "kts": "kn", "kn": "kn", "knots": "kn"}
UNIT_LABELS = {"kmh": "km/h", "ms": "m/s", "mph": "mph", "kn": "kn", "mm": "mm", "inch": "in"}
# The ultraviolet index levels of the World Health Organization, and their strings.
UV_LEVELS = ((11, 30144), (8, 30143), (6, 30142), (3, 30141), (0, 30140))


class FetchError(Exception):
    """The weather could not be fetched. retry tells whether asking again may work: the network failed, the server
    took too long, or it had a problem of its own."""

    def __init__(self, message, retry=True):
        super().__init__(message)
        self.retry = retry


# Requests ---------------------------------------------------------------------------------------------------------------

def get_json(url, opener=None):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with (opener or urllib.request.urlopen)(request, timeout=TIMEOUT) as response:
            body = response.read()
    except urllib.error.HTTPError as error:
        # Open-Meteo says what is wrong with a request in the reason of its answer.
        try:
            reason = json.loads(error.read().decode("utf-8")).get("reason", "")
        except (OSError, ValueError, AttributeError):
            reason = ""
        raise FetchError("HTTP %d %s" % (error.code, reason or error.reason), error.code >= 500 or error.code == 429)
    except urllib.error.URLError as error:
        # A name that does not resolve, a refused connection or a timeout.
        raise FetchError(str(error.reason))
    except (socket.timeout, OSError, http.client.HTTPException) as error:
        # A timeout or a connection that drops while the answer arrives.
        raise FetchError(str(error) or error.__class__.__name__)
    try:
        return json.loads(body.decode("utf-8"))
    except ValueError as error:
        raise FetchError("invalid answer: %s" % error)


def get_with_retries(url, delays=QUICK_RETRIES, sleep=time.sleep, opener=None):
    """get_json, asked again after each of delays seconds while the error may pass. sleep can return True to stop
    waiting, as xbmc.Monitor.waitForAbort does when Kodi closes."""
    for delay in tuple(delays) + (None,):
        try:
            return get_json(url, opener)
        except FetchError as error:
            if delay is None or not error.retry or sleep(delay):
                raise


def retry_delay(failures):
    """Seconds before trying again after a number of failures in a row, from 1."""
    return RETRY_DELAYS[min(max(failures, 1), len(RETRY_DELAYS)) - 1]


# Places -----------------------------------------------------------------------------------------------------------------

def make_place(name, latitude, longitude, region=""):
    """A place with its coordinates, or None when they are not a place: empty, out of range, or 0, 0, which a weather
    add-on keeps for a location that was never set."""
    try:
        latitude, longitude = float(latitude), float(longitude)
    except (TypeError, ValueError):
        return None
    name = (name or "").strip()
    if not name or not (-90 <= latitude <= 90 and -180 <= longitude <= 180) or (latitude == 0 and longitude == 0):
        return None
    return {"name": name, "region": (region or "").strip(), "latitude": round(latitude, 4), "longitude": round(longitude, 4)}


def place_from_settings(full_name, latitude, longitude, short_name=""):
    """A place from the settings of a weather add-on of Kodi, such as Open-Meteo, which keeps a location as "City,
    State, Country" with its coordinates, and an optional name of the user's own."""
    parts = [part.strip() for part in (full_name or "").split(",") if part.strip()]
    name = (short_name or "").strip() or (parts[0] if parts else "")
    region = ", ".join(parts[1:] if parts and name == parts[0] else parts)
    return make_place(name, latitude, longitude, region)


def search_url(name, language, count=10):
    query = {"name": name, "count": count, "language": language or "en", "format": "json"}
    return SEARCH_URL + "?" + urllib.parse.urlencode(query)


def search(query, language="en", sleep=time.sleep, opener=None):
    """Places named query, the largest first. Open-Meteo looks for a name only, so "Paris, France" looks for Paris and
    keeps the places whose state or country has France, when there are any."""
    name, _, detail = query.partition(",")
    name, detail = name.strip(), detail.strip().lower()
    if len(name) < 2:
        return []
    data = get_with_retries(search_url(name, language), sleep=sleep, opener=opener)
    places = [place for place in (place_from_result(result) for result in data.get("results") or []) if place]
    if detail:
        matching = [place for place in places if detail in place["region"].lower()]
        places = matching or places
    return places


def place_from_result(result):
    region = ", ".join(part for part in (result.get("admin1"), result.get("country")) if part)
    return make_place(result.get("name"), result.get("latitude"), result.get("longitude"), region)


# Forecast ---------------------------------------------------------------------------------------------------------------

def units_for(temperature_unit, speed_unit):
    """The units of Open-Meteo for the units of Kodi, as xbmc.getRegion("tempunit") and ("speedunit") give them.
    Fahrenheit brings inches of rain; anything else is in Celsius and millimeters. A speed unit that Open-Meteo does
    not have, as Beaufort, is in km/h."""
    fahrenheit = (temperature_unit or "").strip().upper().endswith("F")
    return {"temperature": "fahrenheit" if fahrenheit else "celsius",
            "wind": WIND_UNITS.get((speed_unit or "").strip().lower(), "kmh"),
            "precipitation": "inch" if fahrenheit else "mm"}


def forecast_url(place, units):
    query = {"latitude": "%.4f" % place["latitude"], "longitude": "%.4f" % place["longitude"],
             "current": ",".join(CURRENT), "hourly": ",".join(HOURLY), "daily": ",".join(DAILY), "timezone": "auto",
             "forecast_days": FORECAST_DAYS, "temperature_unit": units["temperature"], "wind_speed_unit": units["wind"],
             "precipitation_unit": units["precipitation"]}
    return FORECAST_URL + "?" + urllib.parse.urlencode(query, safe=",")


def fetch(place, units, sleep=time.sleep, opener=None):
    """The answer of Open-Meteo for a place, checked to be a forecast."""
    data = get_with_retries(forecast_url(place, units), sleep=sleep, opener=opener)
    if not isinstance(data, dict) or not isinstance(data.get("hourly"), dict) or not data["hourly"].get("time"):
        raise FetchError("the answer has no forecast")
    # A field of the days that the answer lacks counts as empty, so the answer is complete and is not asked again at once.
    daily = data.get("daily") if isinstance(data.get("daily"), dict) else {}
    for name in DAILY:
        daily.setdefault(name, [])
    data["daily"] = daily
    return data


def is_complete(data):
    """Whether an answer has every field of the days that Easy Weather asks for. One kept by an older version, without
    the details of the days, is fetched again at once rather than 30 minutes after it arrived."""
    daily = data.get("daily") if isinstance(data, dict) else None
    return isinstance(daily, dict) and all(name in daily for name in DAILY)


def place_seconds(stamp):
    """Seconds of a time of Open-Meteo, "2026-12-30T14:00" or "2026-12-30", read as UTC."""
    return calendar.timegm(time.strptime(stamp, "%Y-%m-%dT%H:%M" if "T" in stamp else "%Y-%m-%d"))


def icon(code, day=True):
    """The icon of a weather code, by day or by night."""
    if code in (0, 1):
        return "clear-day" if day else "clear-night"
    if code == 2:
        return "partly-day" if day else "partly-night"
    if code in (45, 48):
        return "fog"
    if code in (51, 53, 55):
        return "drizzle"
    if code in (56, 57, 66, 67):
        return "sleet"
    if code in (61, 63, 65, 80, 81, 82):
        return "rain"
    if code in (71, 73, 75, 77, 85, 86):
        return "snow"
    if code in (95, 96, 99):
        return "storm"
    return "cloudy"


def condition(code):
    """The string of a weather code; an unknown code is cloudy."""
    return CONDITIONS.get(code, CONDITIONS[3])


def uv_level(index):
    """The level of an ultraviolet index, from the whole number it shows as: 2.5 shows as 3, which is moderate."""
    shown = math.floor((index or 0) + 0.5)
    for minimum, string_id in UV_LEVELS:
        if shown >= minimum:
            return string_id
    return UV_LEVELS[-1][1]


def compass(degrees):
    """The point of the compass of a wind direction, 0 for north to 7 for north-west, or None."""
    if degrees is None:
        return None
    return int((degrees % 360) / 45 + 0.5) % 8


def _column(block, name, index):
    values = block.get(name) or []
    return values[index] if index < len(values) else None


def forecast(data, now=None):
    """What Easy Weather shows of an answer of Open-Meteo, at now, in seconds since the epoch. None when the answer
    has no hour from now on, as one kept for more than a week.

    "current" has the conditions now, with the highest and lowest of the day and the sunrise and sunset; "estimated"
    is True when they come from the forecast of the hour, as the answer is old. "hours" has the next HOURS hours from
    the current one, and "days" the next DAYS days from today, each with its own "hours": all of them, or for today the
    ones from the current hour. Times are place seconds.
    """
    now = time.time() if now is None else now
    offset = data.get("utc_offset_seconds") or 0
    here = now + offset
    hourly, daily = data.get("hourly") or {}, data.get("daily") or {}
    times = [place_seconds(stamp) for stamp in hourly.get("time") or []]
    # The hour that holds now.
    start = max((index for index, moment in enumerate(times) if moment <= here), default=None)
    if start is None or here - times[start] >= 3600:
        return None
    hour = lambda index: {
        "time": times[index], "temperature": _column(hourly, "temperature_2m", index),
        "feels_like": _column(hourly, "apparent_temperature", index), "humidity": _column(hourly, "relative_humidity_2m", index),
        "code": _column(hourly, "weather_code", index), "rain_chance": _column(hourly, "precipitation_probability", index),
        "wind": _column(hourly, "wind_speed_10m", index), "wind_direction": _column(hourly, "wind_direction_10m", index),
        "uv": _column(hourly, "uv_index", index), "day": _column(hourly, "is_day", index) != 0}
    # Every hour from the current one: the next HOURS show in Today, and each day shows its own.
    later = [hour(index) for index in range(start, len(times))]
    for item in later:
        item["icon"] = icon(item["code"], item["day"])
    hours = later[:HOURS]

    today = here - here % 86400
    day_times = [place_seconds(stamp) for stamp in daily.get("time") or []]
    days = []
    for index, moment in enumerate(day_times):
        if moment < today or len(days) == DAYS:
            continue
        sunrise, sunset = _column(daily, "sunrise", index), _column(daily, "sunset", index)
        code = _column(daily, "weather_code", index)
        days.append({"date": moment, "code": code, "icon": icon(code), "high": _column(daily, "temperature_2m_max", index),
                     "low": _column(daily, "temperature_2m_min", index),
                     "rain_chance": _column(daily, "precipitation_probability_max", index),
                     "precipitation": _column(daily, "precipitation_sum", index),
                     "wind": _column(daily, "wind_speed_10m_max", index), "uv": _column(daily, "uv_index_max", index),
                     "sunrise": place_seconds(sunrise) if sunrise else None,
                     "sunset": place_seconds(sunset) if sunset else None,
                     "feels_high": _column(daily, "apparent_temperature_max", index),
                     "feels_low": _column(daily, "apparent_temperature_min", index),
                     "gusts": _column(daily, "wind_gusts_10m_max", index),
                     "wind_direction": _column(daily, "wind_direction_10m_dominant", index),
                     "humidity": _column(daily, "relative_humidity_2m_mean", index),
                     "hours": [item for item in later if moment <= item["time"] < moment + 86400]})

    current = dict(hours[0], estimated=True, precipitation=None)
    block = data.get("current") or {}
    if block.get("time") and abs(here - place_seconds(block["time"])) < CURRENT_SECONDS:
        current.update(time=place_seconds(block["time"]), estimated=False, temperature=block.get("temperature_2m"),
                       feels_like=block.get("apparent_temperature"), humidity=block.get("relative_humidity_2m"),
                       code=block.get("weather_code"), wind=block.get("wind_speed_10m"),
                       wind_direction=block.get("wind_direction_10m"), uv=block.get("uv_index"),
                       precipitation=block.get("precipitation"), day=block.get("is_day") != 0)
        # The current hour of the list shows the conditions now.
        hours[0].update(temperature=current["temperature"], code=current["code"], day=current["day"])
        hours[0]["icon"] = icon(current["code"], current["day"])
    current["icon"] = icon(current["code"], current["day"])
    if days and days[0]["date"] == today:
        current.update(high=days[0]["high"], low=days[0]["low"], day_rain_chance=days[0]["rain_chance"],
                       day_precipitation=days[0]["precipitation"], sunrise=days[0]["sunrise"], sunset=days[0]["sunset"])
    return {"current": current, "hours": hours, "days": days, "offset": offset, "today": today}


# Command line -----------------------------------------------------------------------------------------------------------

def main(arguments):
    if not arguments:
        print('Usage: python3 weather.py "City name"')
        return 1
    places = search(" ".join(arguments))
    if not places:
        print("No place found.")
        return 1
    place = places[0]
    units = units_for("°C", "km/h")
    result = forecast(fetch(place, units))
    clock = lambda moment: time.strftime("%a %d/%m %H:%M", time.gmtime(moment))
    current = result["current"]
    print("%s, %s: %s°C, feels like %s°C, code %s (%s), humidity %s%%, wind %s km/h%s" % (
        place["name"], place["region"], current["temperature"], current["feels_like"], current["code"], current["icon"],
        current["humidity"], current["wind"], ", estimated" if current["estimated"] else ""))
    for item in result["hours"]:
        print("  %s  %5s°C  %3s%%  %s" % (clock(item["time"]), item["temperature"], item["rain_chance"], item["icon"]))
    for item in result["days"]:
        print("  %s  %5s / %5s°C  %3s%%  %s" % (clock(item["date"])[:9], item["high"], item["low"], item["rain_chance"],
                                               item["icon"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
