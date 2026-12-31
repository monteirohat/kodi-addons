"""Answers the AI assistant of Easy AI (script.easy.ai), which lets an assistant such as Claude or ChatGPT control this
device. resources/mcp.json declares the tools. For each call, the service of Easy AI writes a request file and runs
RunScript(script.easy.weather,mcp,<request file>), and run writes the answer in the response file the request names.

The weather comes from the last forecast Easy Weather keeps, which its service updates every 30 minutes, so the
assistant does not wait for the internet. Only without a forecast of the place from now on, as before the first one of
a place, it is fetched, once.

weather_open answers at once: the screen shows on the TV after the answer, in the Easy Weather on screen, see
navigation.py, or in an Easy Weather that this call opens.
"""

import json
import os
import re
import time
import unicodedata

import xbmc

from resources.lib import gui, kodi, navigation, store, weather
from resources.lib.day import has_data

# The names of the days of the week, from Monday, in English and in Portuguese, besides the ones of the language of Kodi.
WEEKDAYS = (("monday", "segunda"), ("tuesday", "terca"), ("wednesday", "quarta"), ("thursday", "quinta"),
            ("friday", "sexta"), ("saturday", "sabado"), ("sunday", "domingo"))
TODAY, TOMORROW = ("today", "hoje"), ("tomorrow", "amanha")
AFTER_TOMORROW = ("day after tomorrow", "the day after tomorrow", "depois de amanha")
# Words around a day that say nothing more, as in "next Saturday" or "sábado que vem", and the ones that ask for the
# next one rather than today.
FILLERS = {"on", "this", "the", "coming", "o", "a", "no", "na", "este", "esta", "neste", "nesta", "de", "feira", "dia"}
NEXT_WORDS = {"next", "proximo", "proxima", "que", "vem"}
# A forecast older than this has its age said in the answer.
OLD_SECONDS = 2 * store.REFRESH_SECONDS
# The screens of weather_open and the sections of the window.
SECTIONS = {"today": "today", "next_days": "days", "location": "place"}
NO_PLACE = ("Easy Weather has no place yet. The user chooses a city in Easy Weather, in Location, which weather_open "
            "with the screen location opens.")


class Failure(Exception):
    """What the assistant asked cannot be done. The message says why, for the assistant to tell the user."""


class Answer:
    """A result, and what to do once it is sent, as opening Easy Weather on a day."""

    def __init__(self, result, after=None):
        self.result, self.after = result, after


def log(message, level=xbmc.LOGINFO):
    kodi.log("assistant: %s" % message, level)


def normalized(text):
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[\W_]+", " ", text.casefold()).strip()


# The forecast ---------------------------------------------------------------------------------------------------------

def forecast(fetch=True):
    """The place, its units, the saved forecast and what it shows now. Without a forecast of the place from now on, it
    is fetched once when fetch is True, and None is returned for them otherwise. Raises Failure."""
    place, _ = kodi.current_place()
    if not place:
        raise Failure(NO_PLACE)
    unit_set = kodi.units()
    saved = store.saved_forecast(kodi.PROFILE, place, unit_set)
    result = weather.forecast(saved["data"]) if saved else None
    if result is None and fetch:
        try:
            # One try: the service of Easy Weather tries again by itself.
            saved = kodi.update(place, unit_set, lambda seconds: True)
        except weather.FetchError as error:
            log("could not fetch the forecast: %s" % error, xbmc.LOGWARNING)
            if saved:
                raise Failure("The last forecast of %s, of %s, is too old, and Open-Meteo did not answer (%s). Easy "
                              "Weather tries again by itself." % (place["name"], kodi.updated(saved["fetched"]), error))
            raise Failure("Easy Weather has no forecast of %s yet, and Open-Meteo did not answer (%s). Easy Weather "
                          "tries again by itself." % (place["name"], error))
        result = weather.forecast(saved["data"])
        if result is None:
            raise Failure("Open-Meteo gave no forecast of %s from now on." % place["name"])
    return place, unit_set, saved, result


def about(place, unit_set, saved):
    """The place, the units and when the forecast arrived."""
    age = max(0, time.time() - saved["fetched"])
    found = {"place": place["name"], "region": place.get("region", ""), "updated": kodi.updated(saved["fetched"]),
             "updated_minutes_ago": int(age // 60),
             "units": {"temperature": "°F" if unit_set["temperature"] == "fahrenheit" else "°C",
                       "wind": weather.UNIT_LABELS[unit_set["wind"]],
                       "precipitation": weather.UNIT_LABELS[unit_set["precipitation"]]}}
    if age > OLD_SECONDS:
        found["note"] = "This forecast is old: Open-Meteo has not answered since. Easy Weather tries again by itself."
    return found


def whole(value):
    return None if value is None else kodi.rounded(value)


def condition(code):
    return None if code is None else kodi.text(weather.condition(code))


def wind_from(direction):
    point = weather.compass(direction)
    return None if point is None else kodi.text(30060 + point)


def iso_date(place_seconds):
    return time.strftime("%Y-%m-%d", time.gmtime(place_seconds))


def describe_hour(hour):
    return {"time": kodi.clock(hour["time"]), "condition": condition(hour["code"]),
            "temperature": whole(hour["temperature"]), "rain_chance": whole(hour["rain_chance"]),
            "wind": whole(hour["wind"]), "wind_from": wind_from(hour["wind_direction"])}


def describe_day(day, today):
    found = {"date": iso_date(day["date"]), "day": kodi.day_name(day["date"], today), "weekday": kodi.weekday(day["date"])}
    if not has_data(day):
        found["missing"] = "The forecast has nothing for this day."
        return found
    found.update({"condition": condition(day["code"]), "high": whole(day["high"]), "low": whole(day["low"]),
                  "feels_like_low": whole(day["feels_low"]), "feels_like_high": whole(day["feels_high"]),
                  "rain_chance": whole(day["rain_chance"]),
                  "precipitation": None if day["precipitation"] is None else round(day["precipitation"], 1),
                  "wind": whole(day["wind"]), "wind_from": wind_from(day["wind_direction"]), "gusts": whole(day["gusts"]),
                  "humidity": whole(day["humidity"]), "uv": whole(day["uv"]),
                  "uv_level": None if day["uv"] is None else kodi.text(weather.uv_level(day["uv"])),
                  "sunrise": kodi.clock(day["sunrise"]) if day["sunrise"] else None,
                  "sunset": kodi.clock(day["sunset"]) if day["sunset"] else None})
    return found


def find_day(wanted, result):
    """The day of the forecast that the assistant names: today, tomorrow, the day after tomorrow, a day of the week,
    the next one from today, in English, in Portuguese or in the language of Kodi, or a date as 2027-01-02, 02/01 or
    the day of the month. Raises Failure."""
    days = result["days"]
    if not days:
        raise Failure("The forecast has no days.")
    dates = [day["date"] for day in days]
    today = result["today"]
    words = normalized(wanted)
    date = None
    if words in TODAY + (normalized(kodi.text(30001)),):
        date = today
    elif words in TOMORROW + (normalized(kodi.text(30005)),):
        date = today + 86400
    elif words in AFTER_TOMORROW:
        date = today + 2 * 86400
    else:
        date = weekday_date(words, dates, today)
        if date is None:
            date = calendar_date(wanted, dates)
    if date is None:
        raise Failure("%s is not a day: give today, tomorrow, a day of the week or a date as 2027-01-02." % wanted)
    if date not in dates:
        raise Failure("The forecast has the days from %s to %s." % (iso_date(dates[0]), iso_date(dates[-1])))
    return days[dates.index(date)]


def weekday_date(words, dates, today):
    """The date of a day of the week, the first one from today, or the one after today with words such as next."""
    split = words.split()
    later = bool(NEXT_WORDS & set(split))
    name = " ".join(word for word in split if word not in FILLERS and word not in NEXT_WORDS)
    if not name:
        return None
    for index, names in enumerate(WEEKDAYS):
        kodi_name = normalized(xbmc.getLocalizedString(kodi.WEEKDAYS + index)).replace(" feira", "")
        known = set(names) | {kodi_name} | {each[:3] for each in names}
        if name in known:
            found = [date for date in dates if time.gmtime(date).tm_wday == index and not (later and date == today)]
            # A day out of the forecast is said as such by find_day.
            return found[0] if found else today + ((index - time.gmtime(today).tm_wday) % 7 or 7) * 86400
    return None


def calendar_date(wanted, dates):
    """The date of 2027-01-02, 02/01, 02/01/2027 or 2, among the dates of the forecast, or None."""
    text = wanted.strip()
    match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if match:
        year, month, day = (int(part) for part in match.groups())
    else:
        match = re.fullmatch(r"(?:dia\s+|day\s+)?(\d{1,2})(?:[/.-](\d{1,2})(?:[/.-](\d{2,4}))?)?", text, re.IGNORECASE)
        if not match:
            return None
        day = int(match.group(1))
        month = int(match.group(2)) if match.group(2) else None
        year = int(match.group(3)) if match.group(3) else None
        if year is not None and year < 100:
            year += 2000
    for date in dates:
        moment = time.gmtime(date)
        if moment.tm_mday == day and month in (None, moment.tm_mon) and year in (None, moment.tm_year):
            return date
    # Out of the forecast, or not a date: find_day says so.
    return -1 if 1 <= day <= 31 else None


# The tools ------------------------------------------------------------------------------------------------------------

def weather_now(arguments):
    place, unit_set, saved, result = forecast()
    current = result["current"]
    found = about(place, unit_set, saved)
    found["now"] = {"condition": condition(current["code"]), "temperature": whole(current["temperature"]),
                    "feels_like": whole(current["feels_like"]), "humidity": whole(current["humidity"]),
                    "wind": whole(current["wind"]), "wind_from": wind_from(current["wind_direction"]),
                    "uv": whole(current.get("uv"))}
    if current["estimated"]:
        found["now"]["estimated"] = "From the forecast of this hour, as the last answer of Open-Meteo is old."
    days = result["days"]
    if days and days[0]["date"] == result["today"]:
        found["today"] = describe_day(days[0], result["today"])
    found["next_hours"] = [describe_hour(hour) for hour in result["hours"][1:1 + arguments.get("hours", 6)]]
    return found


def weather_forecast(arguments):
    place, unit_set, saved, result = forecast()
    found = about(place, unit_set, saved)
    if arguments.get("day"):
        day = find_day(arguments["day"], result)
        found["day"] = describe_day(day, result["today"])
        if has_data(day):
            found["day"]["hours"] = [describe_hour(hour) for hour in day["hours"]]
    else:
        found["days"] = [describe_day(day, result["today"]) for day in result["days"]]
    return found


def show(request, result):
    """Answer at once, and show the request on the TV once the answer is sent: in the Easy Weather on screen, or in one
    that this call opens."""
    if navigation.state() == "closed":
        result["easy_weather"] = "opens now"
        return Answer(result, lambda: gui.run(request))
    result["easy_weather"] = "was open"
    return Answer(result, lambda: navigation.send(request))


def weather_open(arguments):
    screen = arguments.get("screen") or ("day" if arguments.get("day") else "today")
    if screen != "day" and arguments.get("day"):
        raise Failure("day goes with the screen day.")
    if screen == "day" and not arguments.get("day"):
        raise Failure("Say which day to show: today, tomorrow, a day of the week or a date as 2027-01-02.")
    place, _ = kodi.current_place()
    result = {"screen": screen}
    if not place:
        result["screen"], result["note"] = "location", NO_PLACE
        return show({"action": "place"}, result)
    result["place"] = place["name"]
    if screen != "day":
        return show({"action": SECTIONS[screen]}, result)
    _, _, saved, found = forecast(fetch=False)
    if found is None:
        # The forecast is not there yet: Next days shows it as soon as it arrives.
        result["screen"] = "next_days"
        result["note"] = "Easy Weather has no forecast yet; it shows Next days while it fetches one."
        return show({"action": "days"}, result)
    day = find_day(arguments["day"], found)
    result["day"] = {"date": iso_date(day["date"]), "day": kodi.day_name(day["date"], found["today"]),
                     "weekday": kodi.weekday(day["date"])}
    result["note"] = "Back on the remote returns to Next days."
    return show({"action": "day", "date": iso_date(day["date"])}, result)


TOOLS = {
    "weather_now": weather_now,
    "weather_forecast": weather_forecast,
    "weather_open": weather_open,
}


def write(path, value):
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as target:
        json.dump(value, target, ensure_ascii=False)
    os.replace(temporary, path)


def run(request_path):
    """Answer a request of Easy AI: read it, run its tool, and write the response file it names, next to it."""
    try:
        with open(request_path, encoding="utf-8") as source:
            request = json.load(source)
        response = request["response"]
        # The response goes next to the request, and nowhere else.
        if os.path.dirname(os.path.abspath(response)) != os.path.dirname(os.path.abspath(request_path)) \
                or not response.endswith(".response.json"):
            raise ValueError("unexpected response path")
    except (OSError, ValueError, KeyError, TypeError) as error:
        log("a request could not be read: %s" % error, xbmc.LOGWARNING)
        return
    tool, after = request.get("tool"), None
    try:
        if request.get("version") != 1:
            raise Failure("This version of Easy Weather does not understand the request. Update Easy Weather.")
        if tool not in TOOLS:
            raise Failure("Easy Weather has no tool %s. Update Easy Weather." % tool)
        value = TOOLS[tool](request.get("arguments") or {})
        if isinstance(value, Answer):
            value, after = value.result, value.after
        answer = {"result": value}
    except Failure as error:
        answer = {"error": str(error)}
    except Exception as error:
        log("%s failed: %s" % (tool, error), xbmc.LOGWARNING)
        answer = {"error": "Easy Weather could not do it: %s" % error}
    try:
        write(response, answer)
    except OSError as error:
        log("the answer could not be written: %s" % error, xbmc.LOGWARNING)
        return
    if after:
        after()
