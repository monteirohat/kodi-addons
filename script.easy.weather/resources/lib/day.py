"""The screen of a day, opened by OK on a day of Next days: what Open-Meteo has for that day, with its hours.

The days are on a row at the top, and Left and Right move between them without going back. Down moves to the hours of
the day, whose Left and Right go through them, and Up returns to the days. Back closes the screen, and Next days selects
the day it showed last.

The screen reads the forecast from the main window, which goes on updating it and shows it here again meanwhile.
"""

import os

import xbmc
import xbmcgui

from resources.lib import kodi, weather
from resources.lib.kodi import text, weather_icon

ACTION_LEFT, ACTION_RIGHT = 1, 2
ACTION_BACK = (10, 92)
DAYS, HOURS = 600, 700
# The hours of the other days show from this hour, as the ones of the night come first; Left goes back to them.
MORNING = 6
# The hours that show at a time on their row.
PAGE = 8


def has_data(day):
    """Whether the forecast has anything for a day: the sky, a temperature or an hour."""
    return any(day.get(name) is not None for name in ("code", "high", "low")) or bool(day.get("hours"))


def title(date, today):
    """The day, its weekday and its date: Tomorrow  ·  Thursday, 31/12, or Saturday, 02/01."""
    date_text = "%s, %s" % (kodi.weekday(date), kodi.day_month(date))
    if date in (today, today + 86400):
        return "%s  ·  %s" % (kodi.day_name(date, today), date_text)
    return date_text


class DayWindow(xbmcgui.WindowXMLDialog):
    """Set before doModal: source, a function that returns what the screen shows, as MainWindow.day_source; lock, the
    lock of the main window, whose worker shows a new forecast here by refresh; and date, the day to show first, in
    place seconds. After the window closes, date is the day it showed last."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = None
        self.lock = None
        self.date = None
        self.loaded = False
        self.dates = []
        self.shown = None

    def onInit(self):
        # Also called when a dialog over the screen closes.
        if self.loaded:
            return
        self.day_list = self.getControl(DAYS)
        self.hour_list = self.getControl(HOURS)
        self.setProperty("big_font", "true" if xbmc.getSkinDir() == "skin.monteiro" else "false")
        self.loaded = True
        self.refresh()
        self.setFocusId(DAYS)

    def refresh(self):
        """Show the forecast of the main window again; the day stays, and the hour too while the forecast is the same."""
        with self.lock:
            if not self.loaded:
                return
            data = self.source()
            result = data["result"]
            self.setProperty("status", data["status"])
            self.setProperty("failed", data["failed"])
            self.setProperty("place", data["place"]["name"] if data["place"] else "")
            dates = [day["date"] for day in result["days"]] if result else []
            if dates != self.dates:
                self.show_days(result, dates)
            signature = (self.date, data["fetched"], result and result["hours"][0]["time"])
            if signature != self.shown:
                same_day = self.shown and self.shown[0] == self.date
                self.shown = signature
                self.show_day(result, data["units"], same_day)

    def show_days(self, result, dates):
        """The row of the days. A day that is no longer in the forecast, as today after midnight, gives its place to the
        nearest one."""
        self.dates = dates
        self.day_list.reset()
        self.day_list.addItems([xbmcgui.ListItem(kodi.day_name(date, result["today"]), kodi.day_month(date))
                                for date in dates])
        if not dates:
            return
        if self.date not in dates:
            later = [date for date in dates if date > (self.date or 0)]
            self.date = later[0] if later else dates[-1]
        self.day_list.selectItem(dates.index(self.date))

    def show_date(self, date):
        """Show another day of the row, as the AI assistant asks, with the focus on the days."""
        with self.lock:
            if date in self.dates and date != self.date:
                self.day_list.selectItem(self.dates.index(date))
                self.date = date
                self.shown = None
                self.refresh()
        self.setFocusId(DAYS)

    def follow_days(self):
        """Show the day selected on the row of the days."""
        with self.lock:
            index = self.day_list.getSelectedPosition()
            if 0 <= index < len(self.dates) and self.dates[index] != self.date:
                self.date = self.dates[index]
                self.shown = None
                self.refresh()

    def show_day(self, result, unit_set, same_day):
        day = next((day for day in result["days"] if day["date"] == self.date), None) if result else None
        if result and self.date is not None:
            self.setProperty("title", title(self.date, result["today"]))
        if not day or not has_data(day):
            # The last forecast does not have this day: the screen says so instead of showing empty fields.
            self.setProperty("has_day", "")
            self.setProperty("has_now", "")
            self.show_hours([], False, False)
            return
        self.setProperty("has_day", "true")
        known = day["code"] is not None
        self.setProperty("icon", weather_icon(day["icon"]) if known else os.path.join(kodi.MEDIA, "weather.png"))
        self.setProperty("condition", text(weather.condition(day["code"])) if known else "")
        self.setProperty("temperature", kodi.degrees(day["high"]))
        self.setProperty("high_low", text(30030, kodi.degrees(day["high"]), kodi.degrees(day["low"])))
        self.setProperty("sunrise", kodi.clock(day["sunrise"]) if day["sunrise"] else "—")
        self.setProperty("sunset", kodi.clock(day["sunset"]) if day["sunset"] else "—")
        feels = (day["feels_low"], day["feels_high"])
        uv = day["uv"]
        cards = {"rain": "  ·  ".join((kodi.percent(day["rain_chance"]), kodi.precipitation(day["precipitation"], unit_set))),
                 "wind": kodi.wind(day["wind"], day["wind_direction"], unit_set),
                 "gusts": kodi.wind(day["gusts"], None, unit_set),
                 "humidity": kodi.percent(day["humidity"]),
                 "uv": "—" if uv is None else "%s  ·  %s" % (kodi.number(uv), text(weather.uv_level(uv))),
                 "feels": "—" if feels == (None, None) else text(30045, *(kodi.degrees(value) for value in feels))}
        for name, value in cards.items():
            self.setProperty("card_" + name, value)
        today = self.date == result["today"]
        self.show_now(result["current"] if today else None, unit_set)
        self.show_hours(day["hours"], today, same_day)

    def show_now(self, current, unit_set):
        """Today also has the weather now: from the conditions of the answer, or from the forecast of the hour when the
        answer is old."""
        self.setProperty("has_now", "true" if current else "")
        if not current:
            return
        known = current["code"] is not None
        self.setProperty("now", "  ·  ".join([kodi.degrees(current["temperature"])] +
                                             ([text(weather.condition(current["code"]))] if known else [])))
        self.setProperty("now_feels", text(30031, kodi.degrees(current["feels_like"])))
        self.setProperty("now_details", text(30047, kodi.percent(current["humidity"]),
                                             kodi.wind(current["wind"], current["wind_direction"], unit_set)))

    def show_hours(self, hours, today, same_day):
        """The hours of the day. Today's start at the current one, as Now; the other days start at MORNING, with the
        hours of the night to the left."""
        items = []
        for index, hour in enumerate(hours):
            item = xbmcgui.ListItem(text(30004) if today and index == 0 else kodi.clock(hour["time"]),
                                    kodi.degrees(hour["temperature"]))
            item.setArt({"icon": weather_icon(hour["icon"])})
            item.setProperty("rain", kodi.percent(hour["rain_chance"]))
            items.append(item)
        position = self.hour_list.getSelectedPosition() if same_day else -1
        self.hour_list.reset()
        self.hour_list.addItems(items)
        self.setProperty("has_hours", "true" if items else "")
        if not items:
            if self.focused() == HOURS:
                self.setFocusId(DAYS)
            return
        if position >= 0:
            self.hour_list.selectItem(min(position, len(items) - 1))
            return
        start = 0 if today else next((index for index, hour in enumerate(hours) if hour["time"] % 86400 >= MORNING * 3600), 0)
        # Selecting an hour a page later first leaves the start of the row at the hour selected next.
        self.hour_list.selectItem(min(start + PAGE - 1, len(items) - 1))
        self.hour_list.selectItem(start)

    def onAction(self, action):
        action_id = action.getId()
        if action_id in ACTION_BACK:
            self.close()
        elif self.focused() == DAYS and action_id in (ACTION_LEFT, ACTION_RIGHT):
            self.follow_days()

    def onClick(self, control_id):
        if control_id == DAYS and self.hour_list.size():
            self.setFocusId(HOURS)

    def focused(self):
        """The control with the focus, or 0 without one."""
        try:
            return self.getFocusId()
        except RuntimeError:
            return 0
