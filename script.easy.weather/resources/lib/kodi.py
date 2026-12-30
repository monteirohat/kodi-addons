"""What the window and the service of Easy Weather share inside Kodi: the strings, the units and formats of the regional
settings of Kodi, the place to show, fetching the forecast, and the weather of the home screen of the Monteiro skin."""

import json
import math
import os
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import store, weather

ADDON = xbmcaddon.Addon()
TITLE = ADDON.getAddonInfo("name")
PATH = ADDON.getAddonInfo("path")
MEDIA = os.path.join(PATH, "resources", "skins", "default", "media")
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
HOME_WINDOW = 10000
# The Monteiro skin shows the weather on its home screen from these properties of the home window, as
# Window(Home).Property(EasyWeather.Temperature). Icon names an image weather-<icon>.png of the media of the skin.
PROPERTIES = ("Icon", "Temperature", "Condition", "Location", "High", "Low")
# The weather add-on whose location Easy Weather follows when Kodi names none.
OPEN_METEO = "weather.openmeteo"
# Kodi's own strings of the days of the week, from Monday.
WEEKDAYS = 11


def text(string_id, *arguments):
    return ADDON.getLocalizedString(string_id).format(*arguments)


def log(message, level=xbmc.LOGINFO):
    xbmc.log("Easy Weather: %s" % message, level)


def weather_icon(name):
    """The image of an icon of the weather, as weather.icon names it."""
    return os.path.join(MEDIA, "weather-%s.png" % name)


# Units and formats ------------------------------------------------------------------------------------------------------

def units():
    """The units of Open-Meteo for the regional settings of Kodi."""
    return weather.units_for(xbmc.getRegion("tempunit"), xbmc.getRegion("speedunit"))


def rounded(value):
    """A whole number, rounding halves up, as 22.5 to 23."""
    return int(math.floor(value + 0.5))


def degrees(value):
    """A temperature, as 28°, or — without one."""
    return "—" if value is None else "%d°" % rounded(value)


def number(value, decimals=0):
    if value is None:
        return "—"
    if not decimals:
        return str(rounded(value))
    return ("%.*f" % (decimals, value)).replace(".", text(30090))


def percent(value):
    return "—" if value is None else "%d%%" % rounded(value)


def wind(value, direction, unit_set):
    """A wind speed with its unit and the point of the compass it comes from, as 12 km/h NE."""
    if value is None:
        return "—"
    point = weather.compass(direction)
    return "%s %s" % (number(value), weather.UNIT_LABELS[unit_set["wind"]]) + ("" if point is None else " " + text(30060 + point))


def precipitation(value, unit_set):
    if value is None:
        return "—"
    return "%s %s" % (number(value, 1 if value and value < 10 else 0), weather.UNIT_LABELS[unit_set["precipitation"]])


def hour_format():
    return xbmc.getRegion("time").replace(":%S", "")


def clock(place_seconds):
    """The hour of a time of the place, as 14:00."""
    return time.strftime(hour_format(), time.gmtime(place_seconds))


def without_year(date_format):
    """A short date format of Kodi without its year, as %d/%m/%Y to %d/%m."""
    for year in ("%Y", "%y"):
        if date_format.startswith(year):
            return date_format[len(year):].lstrip(" ./-")
        if year in date_format:
            before, _, after = date_format.partition(year)
            return (before.rstrip(" ./-") + after).strip()
    return date_format


def day_month(place_seconds):
    return time.strftime(without_year(xbmc.getRegion("dateshort")), time.gmtime(place_seconds))


def weekday(place_seconds):
    return xbmc.getLocalizedString(WEEKDAYS + time.gmtime(place_seconds).tm_wday)


def day_name(place_seconds, today):
    if place_seconds == today:
        return text(30001)
    if place_seconds == today + 86400:
        return text(30005)
    return weekday(place_seconds)


def updated(seconds):
    """When a forecast arrived, by the clock of the device: the hour, and the date when it was not today."""
    moment = time.localtime(seconds)
    shown = time.strftime(hour_format(), moment)
    if moment[:3] != time.localtime()[:3]:
        shown = time.strftime(without_year(xbmc.getRegion("dateshort")), moment) + " " + shown
    return shown


def language():
    return xbmc.getLanguage(xbmc.ISO_639_1) or "en"


# The place --------------------------------------------------------------------------------------------------------------

def setting(name):
    """A setting of Kodi, read by JSON-RPC, or None."""
    request = {"jsonrpc": "2.0", "id": 1, "method": "Settings.GetSettingValue", "params": {"setting": name}}
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(request)))["result"]["value"]
    except (ValueError, KeyError, TypeError):
        return None


def weather_addon():
    """The weather add-on of Kodi whose location Easy Weather can read, or None."""
    for addon_id in dict.fromkeys(candidate for candidate in (setting("weather.addon"), OPEN_METEO) if candidate):
        if xbmc.getCondVisibility("System.HasAddon(%s)" % addon_id):
            return addon_id
    return None


def kodi_place():
    """The location of the weather of Kodi, from the settings of its weather add-on: the location Kodi shows, or the
    first one. Open-Meteo keeps each one as loc1 to loc5 with its coordinates in loc1lat and loc1lon, and so do other
    weather add-ons. None without such an add-on or location."""
    addon_id = weather_addon()
    if not addon_id:
        return None
    try:
        settings = xbmcaddon.Addon(addon_id)
        current = int(setting("weather.currentlocation") or 1)
    except (RuntimeError, TypeError, ValueError):
        return None
    for index in dict.fromkeys((current, 1)):
        read = lambda name: settings.getSetting(name % index)
        place = weather.place_from_settings(read("loc%d"), read("loc%dlat"), read("loc%dlon"), read("loc%duser"))
        if place:
            return place
    return None


def current_place():
    """The place to show, and where it comes from: "chosen" in Easy Weather, or "kodi", the location of the weather of
    Kodi. (None, None) without either."""
    place = store.chosen_place(PROFILE)
    if place:
        return place, "chosen"
    place = kodi_place()
    return (place, "kodi") if place else (None, None)


def update(place, unit_set, sleep):
    """Fetch the forecast of a place and keep it. Returns it as saved; raises weather.FetchError."""
    return store.save_forecast(PROFILE, place, unit_set, weather.fetch(place, unit_set, sleep=sleep))


# The home screen --------------------------------------------------------------------------------------------------------

def publish(saved, now=None):
    """Show the weather now of a saved forecast on the home screen of the Monteiro skin, or clear it without one."""
    home = xbmcgui.Window(HOME_WINDOW)
    result = weather.forecast(saved["data"], now) if saved else None
    if not result:
        for name in PROPERTIES:
            home.clearProperty("EasyWeather." + name)
        return
    current = result["current"]
    values = {"Icon": current["icon"], "Temperature": degrees(current["temperature"]),
              "Condition": text(weather.condition(current["code"])), "Location": saved["place"]["name"],
              "High": degrees(current.get("high")), "Low": degrees(current.get("low"))}
    for name, value in values.items():
        home.setProperty("EasyWeather." + name, value)
