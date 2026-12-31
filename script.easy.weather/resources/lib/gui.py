"""Weather window: the sections and the weather now on the left, and today, the next days or the location on the right.
OK on a day of Next days opens the screen of that day, in day.py.

The last forecast shows at once. A worker fetches a new one when it is older than 30 minutes, and when that fails it
keeps the last one on the screen, says from when it is, and tries again by itself after a while.

The window also shows what the AI assistant asks for, see navigation.py.
"""

import os
import threading
import time

import xbmc
import xbmcgui

from resources.lib import kodi, navigation, store, weather
from resources.lib.day import DayWindow
from resources.lib.kodi import PROFILE, TITLE, text, weather_icon

MEDIA = kodi.MEDIA
ACTION_LEFT, ACTION_RIGHT, ACTION_UP, ACTION_DOWN = 1, 2, 3, 4
ACTION_BACK = (10, 92)
GROUPS, HOURS, DAYS = 200, 300, 400
BUTTONS, SEARCH_BUTTON, KODI_BUTTON, UPDATE_BUTTON = 500, 501, 502, 503
SECTIONS = [("today", 30001), ("days", 30002), ("place", 30003)]
# The window shows the weather of the hour again every minute, from the forecast it has.
TICK_SECONDS = 60


def notify(message):
    xbmcgui.Dialog().notification(TITLE, message, kodi.ADDON.getAddonInfo("icon"), 4000)


def busy(active):
    xbmc.executebuiltin("ActivateWindow(busydialognocancel)" if active else "Dialog.Close(busydialognocancel)")


class MainWindow(xbmcgui.WindowXML):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.loaded = False
        self.closing = False
        self.closed = threading.Event()
        self.wake = threading.Event()
        self.lock = threading.RLock()
        self.section = "today"
        self.place, self.source = None, None
        self.units = None
        self.saved = None
        self.failures = 0
        self.last_try = 0
        self.wanted = False
        self.fetching = False
        self.shown = None
        self.worker = None
        # The dates of the days of Next days, and the screen of a day while it is open.
        self.day_dates = []
        self.day_window = None
        # What to show once the window is ready, as the AI assistant asks, see handle; and a request to show once the
        # screen of a day closed.
        self.start_request = None
        self.pending = None
        self.window_id = None

    def onInit(self):
        if self.window_id is None:
            self.window_id = xbmcgui.getCurrentWindowId()
        navigation.on_top(self.window_id)
        if self.loaded:
            return
        self.loaded = True
        self.group_list = self.getControl(GROUPS)
        self.hour_list = self.getControl(HOURS)
        self.day_list = self.getControl(DAYS)
        self.setProperty("big_font", "true" if xbmc.getSkinDir() == "skin.monteiro" else "false")
        for control_id, string_id in ((SEARCH_BUTTON, 30010), (KODI_BUTTON, 30011), (UPDATE_BUTTON, 30012)):
            self.getControl(control_id).setLabel(text(string_id))
        self.group_list.addItems([xbmcgui.ListItem(text(label)) for _, label in SECTIONS])
        self.units = kodi.units()
        place, source = kodi.current_place()
        self.set_place(place, source, fetch=False)
        if place:
            self.show_section("today")
            self.setFocusId(GROUPS)
        else:
            # Without a place, the window opens where one is chosen.
            self.show_section("place")
            self.setFocusId(SEARCH_BUTTON)
        self.worker = threading.Thread(target=self.loop, daemon=True)
        self.worker.start()
        request, self.start_request = self.start_request, None
        if request:
            self.handle(request, starting=True)
        # A request sent while Easy Weather was opening.
        self.take_request()

    # Requests of the AI assistant, and of a start while Easy Weather is open

    def take_request(self):
        """Show the request that waits. The screen of a day shows another day itself; for the rest it closes, and the
        request shows once it closed, see open_day. Called by the Listener of navigation.py."""
        if not self.loaded:
            # onInit takes it.
            return
        request = navigation.take() or self.pending
        self.pending = None
        if not request:
            return
        if not self.day_window:
            self.handle(request)
            return
        date = self.request_date(request)
        if request.get("action") == "day" and date in self.day_window.dates:
            navigation.to_front()
            self.day_window.show_date(date)
            return
        self.pending = request
        self.day_window.close()

    @staticmethod
    def request_date(request):
        """The day of a request, in place seconds, or None."""
        try:
            return weather.place_seconds(request.get("date") or "")
        except ValueError:
            return None

    def handle(self, request, starting=False):
        """Show what a request asks for, with the screen of a day closed. Its action is show, to bring Easy Weather to
        the front; today, days or place, a section; or day, with a date as 2027-01-02, the screen of that day. Without a
        place, the window stays on Location."""
        if not starting:
            navigation.to_front()
        action = request.get("action")
        if not self.place and action in ("today", "days", "day"):
            action = "place"
        if action == "today":
            self.show_section("today")
            self.setFocusId(GROUPS)
        elif action in ("days", "place"):
            self.show_section(action)
            self.setFocusId(GROUPS)
            self.focus_section()
        elif action == "day":
            self.show_section("days")
            date = self.request_date(request)
            if date in self.day_dates:
                self.day_list.selectItem(self.day_dates.index(date))
                self.setFocusId(DAYS)
                self.open_day()
            else:
                # No forecast with that day yet: Next days shows the days once one arrives.
                self.setFocusId(GROUPS)
                self.focus_section()

    # The forecast

    def set_place(self, place, source, fetch=True):
        with self.lock:
            self.place, self.source = place, source
            self.saved = store.saved_forecast(PROFILE, place, self.units) if place else None
            self.failures, self.shown = 0, None
            self.wanted = fetch and bool(place)
            # Use the location of Kodi shows while a place chosen here is in its place.
            self.setProperty("can_follow", "true" if source == "chosen" and kodi.weather_addon() else "")
            self.show()
        self.wake.set()

    def due(self):
        """When to fetch the forecast next, in seconds since the epoch."""
        if self.wanted:
            return 0
        if self.failures:
            return self.last_try + weather.retry_delay(self.failures)
        # A forecast kept by an older version, without the details of the days, is fetched again at once.
        if self.saved and weather.is_complete(self.saved["data"]):
            return self.saved["fetched"] + store.REFRESH_SECONDS
        return 0

    def loop(self):
        monitor = xbmc.Monitor()
        while not self.closing and not monitor.abortRequested():
            if self.place and time.time() >= self.due():
                self.fetch()
            if self.closing:
                break
            with self.lock:
                self.show()
            wait = TICK_SECONDS
            if self.place:
                wait = max(1, min(wait, self.due() - time.time()))
            self.wake.wait(wait)
            self.wake.clear()

    def pause(self, seconds):
        """Wait between the quick retries of a request. True stops them, when the window closes."""
        return self.closed.wait(seconds) or self.closing

    def fetch(self):
        place, unit_set = self.place, self.units
        self.wanted, self.fetching = False, True
        self.show_status()
        try:
            saved = kodi.update(place, unit_set, self.pause)
        except weather.FetchError as error:
            self.failures += 1
            self.last_try = time.time()
            kodi.log("could not update the weather (%d in a row): %s" % (self.failures, error), xbmc.LOGWARNING)
        else:
            with self.lock:
                # Another place may have been chosen meanwhile; its forecast comes next.
                if store.same_coordinates(place, self.place) and unit_set == self.units:
                    self.saved, self.failures = saved, 0
            kodi.publish(saved)
        finally:
            self.fetching = False

    # Showing it

    def show(self):
        result = weather.forecast(self.saved["data"]) if self.saved else None
        self.show_current(result)
        self.show_status()
        self.show_place()
        # The lists are built again when the forecast or the hour changes, so the selection stays meanwhile.
        signature = (self.saved and self.saved["fetched"], result and result["hours"][0]["time"])
        if signature != self.shown:
            self.shown = signature
            self.show_hours(result)
            self.show_days(result)
        self.show_titles(result)
        if self.day_window:
            self.day_window.refresh()

    def show_current(self, result):
        self.setProperty("has_weather", "true" if result else "")
        self.setProperty("place", self.place["name"] if self.place else text(30083))
        if not result:
            for name in ("icon", "temperature", "condition", "high_low", "feels", "card_humidity", "card_wind", "card_rain",
                         "card_uv", "card_sunrise", "card_sunset"):
                self.setProperty(name, "")
            return
        current = result["current"]
        self.setProperty("icon", weather_icon(current["icon"]))
        self.setProperty("temperature", kodi.degrees(current["temperature"]))
        self.setProperty("condition", text(weather.condition(current["code"])))
        self.setProperty("high_low", text(30030, kodi.degrees(current.get("high")), kodi.degrees(current.get("low"))))
        self.setProperty("feels", text(30031, kodi.degrees(current["feels_like"])))
        uv = current.get("uv")
        cards = {"humidity": kodi.percent(current["humidity"]),
                 "wind": kodi.wind(current["wind"], current["wind_direction"], self.units),
                 "rain": "  ·  ".join((kodi.percent(current.get("day_rain_chance")),
                                       kodi.precipitation(current.get("day_precipitation"), self.units))),
                 "uv": "—" if uv is None else "%s  ·  %s" % (kodi.number(uv), text(weather.uv_level(uv))),
                 "sunrise": kodi.clock(current["sunrise"]) if current.get("sunrise") else "—",
                 "sunset": kodi.clock(current["sunset"]) if current.get("sunset") else "—"}
        for name, value in cards.items():
            self.setProperty("card_" + name, value)

    def show_status(self):
        """The line under the weather now: when it was updated, or what went wrong."""
        status, message, failed = self.status()
        self.setProperty("status", status)
        self.setProperty("message", message if not self.saved else "")
        self.setProperty("failed", failed)

    def status(self):
        """The line of the status, the message that shows without a forecast, and "true" when the last try failed."""
        if not self.place:
            status, message = text(30055), text(30056)
        elif self.fetching:
            status, message = text(30051 if self.saved else 30050), text(30050)
        elif self.failures and self.saved:
            status, message = text(30053, kodi.updated(self.saved["fetched"])), ""
        elif self.failures:
            status, message = text(30054), text(30057)
        elif self.saved:
            status, message = text(30052, kodi.updated(self.saved["fetched"])), ""
        else:
            status, message = text(30050), text(30050)
        return status, message, "true" if self.failures and not self.fetching else ""

    def show_hours(self, result):
        items = []
        for index, hour in enumerate(result["hours"] if result else []):
            item = xbmcgui.ListItem(text(30004) if index == 0 else kodi.clock(hour["time"]), kodi.degrees(hour["temperature"]))
            item.setArt({"icon": weather_icon(hour["icon"])})
            item.setProperty("rain", kodi.percent(hour["rain_chance"]))
            items.append(item)
        position = max(self.hour_list.getSelectedPosition(), 0)
        self.hour_list.reset()
        self.hour_list.addItems(items)
        if items:
            self.hour_list.selectItem(min(position, len(items) - 1))

    def show_days(self, result):
        items = []
        self.day_dates = [day["date"] for day in result["days"]] if result else []
        for day in result["days"] if result else []:
            item = xbmcgui.ListItem(kodi.day_name(day["date"], result["today"]), text(weather.condition(day["code"])))
            item.setArt({"icon": weather_icon(day["icon"])})
            item.setProperty("date", kodi.day_month(day["date"]))
            item.setProperty("high", kodi.degrees(day["high"]))
            item.setProperty("low", kodi.degrees(day["low"]))
            item.setProperty("rain", kodi.percent(day["rain_chance"]))
            item.setProperty("wind", kodi.wind(day["wind"], None, self.units))
            items.append(item)
        position = max(self.day_list.getSelectedPosition(), 0)
        self.day_list.reset()
        self.day_list.addItems(items)
        if items:
            self.day_list.selectItem(min(position, len(items) - 1))

    def show_place(self):
        self.setProperty("place_name", self.place["name"] if self.place else text(30083))
        self.setProperty("place_region", self.place.get("region", "") if self.place else "")
        self.setProperty("has_place", "true" if self.place else "")
        if self.source == "kodi":
            name = xbmc.getInfoLabel("System.AddonTitle(%s)" % kodi.weather_addon()) or kodi.OPEN_METEO
            self.setProperty("place_source", text(30080, name))
        else:
            self.setProperty("place_source", text(30081) if self.place else "")
        self.setProperty("units", text(30082, xbmc.getRegion("tempunit"), weather.UNIT_LABELS[self.units["wind"]]))

    def show_titles(self, result):
        if self.section == "today":
            self.setProperty("title", text(30001))
            subtitle = [kodi.weekday(result["today"]) + ", " + kodi.day_month(result["today"])] if result else []
            self.setProperty("subtitle", "  ·  ".join(subtitle + ([self.place["name"]] if self.place else [])))
        elif self.section == "days":
            self.setProperty("title", text(30002))
            self.setProperty("subtitle", text(30021, self.place["name"]) if self.place else "")
        else:
            self.setProperty("title", text(30003))
            self.setProperty("subtitle", text(30022))

    # Sections and keys

    def show_section(self, name):
        with self.lock:
            self.section = name
            self.setProperty("section", name)
            self.group_list.selectItem([key for key, _ in SECTIONS].index(name))
            self.show_titles(weather.forecast(self.saved["data"]) if self.saved else None)

    def follow_group(self):
        index = self.group_list.getSelectedPosition()
        if 0 <= index < len(SECTIONS) and SECTIONS[index][0] != self.section:
            self.show_section(SECTIONS[index][0])

    def focus_section(self):
        """Move to the list or the buttons of the section, when it has something to select."""
        self.follow_group()
        if self.section == "today" and self.hour_list.size():
            self.setFocusId(HOURS)
        elif self.section == "days" and self.day_list.size():
            self.setFocusId(DAYS)
        elif self.section == "place":
            self.setFocusId(BUTTONS)

    def onAction(self, action):
        action_id = action.getId()
        try:
            focus = self.getFocusId()
        except RuntimeError:
            focus = 0
        if action_id in ACTION_BACK:
            # Without a focus, after the skin reloads, Back also closes.
            if focus in (GROUPS, 0):
                self.close_window()
            else:
                self.setFocusId(GROUPS)
        elif focus == GROUPS and action_id in (ACTION_UP, ACTION_DOWN):
            self.follow_group()
        elif focus == GROUPS and action_id == ACTION_RIGHT:
            self.focus_section()

    def onClick(self, control_id):
        if control_id == GROUPS:
            self.focus_section()
        elif control_id == DAYS:
            self.open_day()
        elif control_id == SEARCH_BUTTON:
            self.search_place()
        elif control_id == KODI_BUTTON:
            self.follow_kodi()
        elif control_id == UPDATE_BUTTON and self.place:
            with self.lock:
                self.failures, self.wanted = 0, True
            self.wake.set()

    def open_day(self):
        """Open the screen of the selected day of Next days. Back from it selects the day it showed last."""
        index = self.day_list.getSelectedPosition()
        if not 0 <= index < len(self.day_dates):
            return
        window = DayWindow("script-easy-weather-day.xml", kodi.PATH, "default", "1080i")
        window.source, window.lock, window.date = self.day_source, self.lock, self.day_dates[index]
        self.day_window = window
        try:
            window.doModal()
        finally:
            self.day_window = None
        with self.lock:
            if window.date in self.day_dates:
                self.day_list.selectItem(self.day_dates.index(window.date))
        del window
        if self.pending:
            # A request closed the screen of the day: it shows once this ends.
            navigation.ring()

    def day_source(self):
        """What the screen of a day shows: the forecast now, the place, the units and the line of the status."""
        with self.lock:
            result = weather.forecast(self.saved["data"]) if self.saved else None
            status, _, failed = self.status()
            return {"result": result, "place": self.place, "units": self.units, "status": status, "failed": failed,
                    "fetched": self.saved and self.saved["fetched"]}

    def search_place(self):
        query = xbmcgui.Dialog().input(text(30070)).strip()
        if not query:
            return
        busy(True)
        try:
            places = weather.search(query, kodi.language(), sleep=self.pause)
        except weather.FetchError as error:
            kodi.log("could not search for a city: %s" % error, xbmc.LOGWARNING)
            places = None
        finally:
            busy(False)
        if places is None:
            notify(text(30071))
            return
        if not places:
            notify(text(30072, query))
            return
        items = []
        for place in places:
            item = xbmcgui.ListItem(place["name"], place["region"])
            item.setArt({"icon": os.path.join(MEDIA, "place.png")})
            items.append(item)
        choice = xbmcgui.Dialog().select(text(30073), items, useDetails=True)
        if choice < 0:
            return
        store.save(PROFILE, store.PLACE, places[choice])
        self.set_place(places[choice], "chosen")
        self.show_section("today")
        self.setFocusId(GROUPS)

    def follow_kodi(self):
        place = kodi.kodi_place()
        if not place:
            notify(text(30074))
            return
        store.remove(PROFILE, store.PLACE)
        self.set_place(place, "kodi")
        self.show_section("today")
        self.setFocusId(GROUPS)

    def close_window(self):
        self.closing = True
        self.closed.set()
        self.wake.set()
        self.close()


def run(arguments=()):
    """Open Easy Weather. arguments are the ones of RunScript, as screen=days or day=2027-01-02, see
    navigation.from_arguments, or a request of the AI assistant, see MainWindow.handle. When Easy Weather is already
    open, the one on screen shows the request instead, and no other opens over it."""
    request = arguments if isinstance(arguments, dict) else navigation.from_arguments(arguments)
    state = navigation.state()
    if state == "open":
        navigation.send(request or {"action": "show"})
        return
    if state == "starting":
        # Another start is opening it, as when OK was pressed twice. It takes the request once its window shows.
        if request:
            navigation.send(request)
        return
    navigation.opened()
    try:
        window = MainWindow("script-easy-weather-main.xml", kodi.PATH, "default", "1080i")
        window.start_request = request
        # Made here, on the thread of the windows, which Kodi calls it on.
        listener = navigation.Listener(window.take_request)
        window.doModal()
        del listener
        # Closed: a start from now on opens it again.
        navigation.closed()
        # The worker stops when the window closes; wait for it, as it still changes the window.
        if window.worker:
            window.worker.join(10)
        del window
    finally:
        navigation.closed()
