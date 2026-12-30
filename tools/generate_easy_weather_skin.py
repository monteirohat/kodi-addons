"""Generate the Easy Weather window layouts, the main screen and the screen of a day, with the palette and parts shared
with Easy Channel and Easy Movie."""

import os

import generate_m3u_channels_skin as skin
from generate_m3u_channels_skin import (ACCENT, BG, FOCUS, ON_FOCUS, ON_FOCUS2, RAISED, STAR, SURFACE, TEXT, TEXT2, TEXT3,
                                        has, image, join, label, panel, textbox, window)


ADDON_ID = "script.easy.weather"
section = lambda name: f"String.IsEqual(Window.Property(section),{name})"
is_set = lambda name: f"!String.IsEmpty(Window.Property({name}))"
# The Monteiro skin has a font for the large temperature; other skins show it smaller. Set by gui.py.
big_font = "String.IsEqual(Window.Property(big_font),true)"
has_weather = is_set("has_weather")
GROUPS, HOURS, DAYS = 200, 300, 400
BUTTONS, SEARCH_BUTTON, KODI_BUTTON, UPDATE_BUTTON = 500, 501, 502, 503
# The screen of a day: the row of the days and the hours of the day.
DAY_TABS, DAY_HOURS = 600, 700
# The hours of today, side by side: eight show at a time.
HOUR_WIDTH, HOUR_HEIGHT = 155, 300
DAY_HEIGHT = 110
# The days on the row at the top of the screen of a day: the seven of the forecast fit.
TAB_WIDTH, TAB_HEIGHT = 260, 100
has_day = is_set("has_day")


def groups():
    """The sections on the left. Without a toolbar above, they start at the top of the panel."""
    return (skin.groups.replace("<top>266</top>", "<top>130</top>").replace("<height>748</height>", "<height>204</height>")
            .replace("<onup>100</onup>", "<onup>noop</onup>"))


def weather_now():
    """The weather now, under the sections: the place, the sky, the temperature and the day, and when it was updated."""
    return [image(60, 358, 480, 2, "white.png", RAISED),
            label(64, 378, 470, 36, "$INFO[Window.Property(place)]", "font12", ACCENT),
            image(64, 432, 176, 176, "$INFO[Window.Property(icon)]", TEXT, has_weather, keep=True),
            image(64, 432, 176, 176, "weather.png", TEXT3, "!" + has_weather, keep=True),
            label(256, 440, 290, 160, "$INFO[Window.Property(temperature)]", "font100_title", TEXT, big_font),
            label(256, 466, 290, 110, "$INFO[Window.Property(temperature)]", "font52_title", TEXT, "!" + big_font),
            label(64, 630, 470, 48, "$INFO[Window.Property(condition)]", "font13", TEXT),
            label(64, 680, 470, 40, "$INFO[Window.Property(high_low)]", "font12", TEXT2),
            label(64, 722, 470, 40, "$INFO[Window.Property(feels)]", "font12", TEXT2),
            "<!-- When it was updated, or that Open-Meteo did not answer -->",
            image(60, 900, 480, 2, "white.png", RAISED),
            textbox(64, 920, 470, 100, "$INFO[Window.Property(status)]", "font12", TEXT2, "!" + is_set("failed")),
            textbox(64, 920, 470, 100, "$INFO[Window.Property(status)]", "font12", STAR, is_set("failed"))]


def hours(control_id=HOURS, top=270, onup="noop", onleft=GROUPS, shown=section("today") + " + " + has_weather):
    """The next 24 hours, one card each: the hour, the sky, the temperature and the chance of rain. The screen of a
    day shows its hours the same way."""
    focus = has(control_id)
    inner = HOUR_WIDTH - 8
    icon = 88
    item = lambda name, detail, icon_color, rain_color, condition=None: [
        label(4, 16, inner, 40, "$INFO[ListItem.Label]", "font12", detail, condition, align="center"),
        image(4 + (inner - icon) // 2, 64, icon, icon, "$INFO[ListItem.Icon]", icon_color, condition, keep=True),
        label(4, 164, inner, 56, "$INFO[ListItem.Label2]", "font32_title", name, condition, align="center"),
        image(32, 241, 26, 26, "humidity.png", rain_color, condition),
        label(64, 230, inner - 64, 48, "$INFO[ListItem.Property(rain)]", "font12", detail, condition)]
    return f"""<control type="list" id="{control_id}">
  <left>612</left>
  <top>{top}</top>
  <width>{8 * HOUR_WIDTH}</width>
  <height>{HOUR_HEIGHT}</height>
  <orientation>horizontal</orientation>
  <onup>{onup}</onup>
  <ondown>noop</ondown>
  <onleft>{onleft}</onleft>
  <onright>noop</onright>
  <scrolltime>120</scrolltime>
  <itemlayout width="{HOUR_WIDTH}" height="{HOUR_HEIGHT}">
{join(panel(4, 0, inner, HOUR_HEIGHT, RAISED), *item(TEXT, TEXT2, TEXT, ACCENT), spaces=4)}
  </itemlayout>
  <focusedlayout width="{HOUR_WIDTH}" height="{HOUR_HEIGHT}">
{join(panel(4, 0, inner, HOUR_HEIGHT, FOCUS, focus), panel(4, 0, inner, HOUR_HEIGHT, RAISED, "!" + focus),
      *item(ON_FOCUS, ON_FOCUS2, ON_FOCUS, ON_FOCUS, focus), *item(TEXT, TEXT2, TEXT, ACCENT, "!" + focus), spaces=4)}
  </focusedlayout>{skin.visible(shown)}
</control>"""


def card(index, icon, title_id, name, top=644):
    """A detail of today, or of a day, in two rows of three."""
    left, top = 612 + index % 3 * 420, top + index // 3 * 166
    return [panel(left, top, 400, 150, RAISED),
            image(left + 24, top + 24, 40, 40, icon, ACCENT),
            label(left + 80, top + 18, 300, 52, f"$ADDON[{ADDON_ID} {title_id}]", "font12", TEXT2),
            label(left + 24, top + 78, 360, 56, f"$INFO[Window.Property(card_{name})]", "font32_title", TEXT)]


def today_section():
    shown = section("today") + " + " + has_weather
    return [label(612, 226, 1240, 40, f"$ADDON[{ADDON_ID} 30020]", "font12", ACCENT, shown),
            hours(),
            f'<control type="group">{skin.visible(shown)}\n' + join(
                label(612, 600, 1240, 40, f"$ADDON[{ADDON_ID} 30023]", "font12", ACCENT),
                *card(0, "humidity.png", 30032, "humidity"), *card(1, "wind.png", 30033, "wind"),
                *card(2, "umbrella.png", 30034, "rain"), *card(3, "uv.png", 30035, "uv"),
                *card(4, "sunrise.png", 30036, "sunrise"), *card(5, "sunset.png", 30037, "sunset"), spaces=2) + "\n</control>"]


def days():
    """The next seven days: the day and its date, the sky, the chance of rain, the wind and the highest and lowest."""
    focus = has(DAYS)
    item = lambda name, detail, icon_color, condition=None, scroll=False: [
        label(28, 12, 270, 44, "$INFO[ListItem.Label]", "font13", name, condition, scroll=scroll),
        label(28, 56, 270, 40, "$INFO[ListItem.Property(date)]", "font12", detail, condition),
        image(310, 17, 76, 76, "$INFO[ListItem.Icon]", name, condition, keep=True),
        label(410, 0, 400, DAY_HEIGHT, "$INFO[ListItem.Label2]", "font13", name, condition),
        image(820, 41, 28, 28, "humidity.png", icon_color, condition),
        label(856, 0, 100, DAY_HEIGHT, "$INFO[ListItem.Property(rain)]", "font13", detail, condition),
        image(960, 41, 28, 28, "wind.png", icon_color, condition),
        label(998, 0, 112, DAY_HEIGHT, "$INFO[ListItem.Property(wind)]", "font12", detail, condition),
        label(1100, 0, 64, DAY_HEIGHT, "$INFO[ListItem.Property(high)]", "font13", name, condition, align="right"),
        label(1166, 0, 58, DAY_HEIGHT, "$INFO[ListItem.Property(low)]", "font13", detail, condition, align="right")]
    return f"""<control type="list" id="{DAYS}">
  <left>612</left>
  <top>226</top>
  <width>1240</width>
  <height>{7 * DAY_HEIGHT}</height>
  <onup>noop</onup>
  <ondown>noop</ondown>
  <onleft>{GROUPS}</onleft>
  <onright>noop</onright>
  <scrolltime>120</scrolltime>
  <itemlayout height="{DAY_HEIGHT}">
{join(*item(TEXT, TEXT2, ACCENT), spaces=4)}
  </itemlayout>
  <focusedlayout height="{DAY_HEIGHT}">
{join(panel(0, 2, 1240, DAY_HEIGHT - 4, FOCUS, focus), panel(0, 2, 1240, DAY_HEIGHT - 4, RAISED, "!" + focus),
      *item(ON_FOCUS, ON_FOCUS2, ON_FOCUS, focus, True), *item(TEXT, TEXT2, ACCENT, "!" + focus), spaces=4)}
  </focusedlayout>{skin.visible(section("days") + " + " + has_weather)}
</control>"""


def option(control_id, string_id, condition=None):
    return f"""<control type="button" id="{control_id}">
  <width>560</width>
  <height>80</height>
  <font>font13</font>
  <align>center</align>
  <aligny>center</aligny>
  <textcolor>{TEXT}</textcolor>
  <focusedcolor>{ON_FOCUS}</focusedcolor>
  <texturefocus border="16" colordiffuse="{FOCUS}">panel.png</texturefocus>
  <texturenofocus border="16" colordiffuse="{RAISED}">panel.png</texturenofocus>
  <label>$ADDON[{ADDON_ID} {string_id}]</label>{skin.visible(condition)}
</control>"""


def place_section():
    """The place of the forecast, where it comes from and the units, with the buttons to change it."""
    shown = section("place")
    buttons = f"""<control type="grouplist" id="{BUTTONS}">
  <left>612</left>
  <top>470</top>
  <width>560</width>
  <height>264</height>
  <itemgap>12</itemgap>
  <orientation>vertical</orientation>
  <onup>noop</onup>
  <ondown>noop</ondown>
  <onleft>{GROUPS}</onleft>
  <onright>noop</onright>
{join(option(SEARCH_BUTTON, 30010), option(KODI_BUTTON, 30011, is_set("can_follow")),
      option(UPDATE_BUTTON, 30012, is_set("has_place")), spaces=2)}{skin.visible(shown)}
</control>"""
    return [f'<control type="group">{skin.visible(shown)}\n' + join(
                image(612, 234, 64, 64, "place.png", ACCENT),
                label(700, 226, 1150, 60, "$INFO[Window.Property(place_name)]", "font32_title", TEXT),
                label(700, 284, 1150, 40, "$INFO[Window.Property(place_region)]", "font13", TEXT2),
                label(612, 350, 1240, 40, "$INFO[Window.Property(place_source)]", "font13", TEXT),
                label(612, 394, 1240, 40, "$INFO[Window.Property(units)]", "font12", TEXT2),
                label(612, 980, 1240, 40, f"$ADDON[{ADDON_ID} 30084]", "font12", TEXT3), spaces=2) + "\n</control>",
            buttons]


def main_screen():
    return join(
        image(0, 0, 1920, 1080, "white.png", BG),
        image(56, 30, 56, 56, "logo.png"),
        label(128, 28, 900, 60, f"$ADDON[{ADDON_ID} 30000]", "font32_title", TEXT),
        label(1360, 28, 500, 60, "$INFO[System.Time]", "font32_title", TEXT2, align="right"),
        "<!-- Sections and the weather now -->",
        panel(40, 110, 520, 930, SURFACE),
        groups(),
        *weather_now(),
        "<!-- The selected section, with its title and a line under it -->",
        panel(580, 110, 1300, 930, SURFACE),
        label(612, 114, 1240, 56, "$INFO[Window.Property(title)]", "font32_title", TEXT),
        label(612, 166, 1240, 32, "$INFO[Window.Property(subtitle)]", "font12", TEXT2),
        image(604, 206, 1252, 2, "white.png", RAISED),
        "<!-- Today: the next 24 hours and the details of the day -->",
        *today_section(),
        "<!-- Next days -->",
        days(),
        "<!-- Without a forecast: that it is on its way, or why there is none -->",
        label(652, 380, 1160, 240, "$INFO[Window.Property(message)]", "font13", TEXT2,
              f"[{section('today')} | {section('days')}] + !{has_weather}", align="center", wrap=True),
        "<!-- Location -->",
        *place_section(),
        spaces=0)


# The screen of a day --------------------------------------------------------------------------------------------------

def day_tabs():
    """The days of the forecast on a row: Left and Right move between them, and the screen shows the selected one."""
    focus = has(DAY_TABS)
    inner = TAB_WIDTH - 8
    item = lambda name, detail, condition=None: [
        label(4, 10, inner, 44, "$INFO[ListItem.Label]", "font13", name, condition, align="center"),
        label(4, 52, inner, 36, "$INFO[ListItem.Label2]", "font12", detail, condition, align="center")]
    return f"""<control type="list" id="{DAY_TABS}">
  <left>50</left>
  <top>118</top>
  <width>{7 * TAB_WIDTH}</width>
  <height>{TAB_HEIGHT}</height>
  <orientation>horizontal</orientation>
  <onup>noop</onup>
  <ondown>{DAY_HOURS}</ondown>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <scrolltime>120</scrolltime>
  <itemlayout width="{TAB_WIDTH}" height="{TAB_HEIGHT}">
{join(*item(TEXT2, TEXT3), spaces=4)}
  </itemlayout>
  <focusedlayout width="{TAB_WIDTH}" height="{TAB_HEIGHT}">
{join(panel(4, 0, inner, TAB_HEIGHT, FOCUS, focus), panel(4, 0, inner, TAB_HEIGHT, RAISED, "!" + focus),
      image(TAB_WIDTH // 2 - 30, 88, 60, 5, "white.png", ACCENT, "!" + focus),
      *item(ON_FOCUS, ON_FOCUS2, focus), *item(TEXT, TEXT2, "!" + focus), spaces=4)}
  </focusedlayout>
</control>"""


def day_summary():
    """The left of the screen of a day: the sky, the highest and lowest, the sunrise and sunset, the weather now when
    the day is today, and when the forecast was updated."""
    sun = lambda top, icon, title_id, name: [
        image(64, top + 6, 36, 36, icon, ACCENT),
        label(116, top, 250, 48, f"$ADDON[{ADDON_ID} {title_id}]", "font12", TEXT2),
        label(330, top, 204, 48, f"$INFO[Window.Property({name})]", "font13", TEXT, align="right")]
    now = has_day + " + " + is_set("has_now")
    return [label(64, 262, 470, 36, "$INFO[Window.Property(place)]", "font12", ACCENT),
            image(64, 310, 176, 176, "weather.png", TEXT3, "!" + has_day, keep=True),
            f'<control type="group">{skin.visible(has_day)}\n' + join(
                image(64, 310, 176, 176, "$INFO[Window.Property(icon)]", TEXT, keep=True),
                label(256, 318, 290, 160, "$INFO[Window.Property(temperature)]", "font100_title", TEXT, big_font),
                label(256, 344, 290, 110, "$INFO[Window.Property(temperature)]", "font52_title", TEXT, "!" + big_font),
                label(64, 508, 470, 48, "$INFO[Window.Property(condition)]", "font13", TEXT),
                label(64, 558, 470, 40, "$INFO[Window.Property(high_low)]", "font12", TEXT2),
                *sun(608, "sunrise.png", 30036, "sunrise"), *sun(658, "sunset.png", 30037, "sunset"),
                spaces=2) + "\n</control>",
            "<!-- Today: the weather now -->",
            f'<control type="group">{skin.visible(now)}\n' + join(
                image(60, 728, 480, 2, "white.png", RAISED),
                label(64, 744, 470, 36, f"$ADDON[{ADDON_ID} 30004]", "font12", ACCENT),
                label(64, 782, 470, 48, "$INFO[Window.Property(now)]", "font13", TEXT),
                label(64, 830, 470, 40, "$INFO[Window.Property(now_feels)]", "font12", TEXT2),
                label(64, 870, 470, 40, "$INFO[Window.Property(now_details)]", "font12", TEXT2), spaces=2) + "\n</control>",
            "<!-- When it was updated, or that Open-Meteo did not answer -->",
            image(60, 924, 480, 2, "white.png", RAISED),
            textbox(64, 938, 470, 92, "$INFO[Window.Property(status)]", "font12", TEXT2, "!" + is_set("failed")),
            textbox(64, 938, 470, 92, "$INFO[Window.Property(status)]", "font12", STAR, is_set("failed"))]


def day_details():
    """The right of the screen of a day: its hours and its details."""
    return [f'<control type="group">{skin.visible(has_day)}\n' + join(
                label(612, 262, 1240, 40, f"$ADDON[{ADDON_ID} 30040]", "font12", ACCENT),
                label(612, 306, 1240, HOUR_HEIGHT, f"$ADDON[{ADDON_ID} 30048]", "font13", TEXT2, "!" + is_set("has_hours"),
                      align="center"),
                label(612, 626, 1240, 40, f"$ADDON[{ADDON_ID} 30041]", "font12", ACCENT),
                *card(0, "umbrella.png", 30042, "rain", 670), *card(1, "wind.png", 30033, "wind", 670),
                *card(2, "wind.png", 30043, "gusts", 670), *card(3, "humidity.png", 30046, "humidity", 670),
                *card(4, "uv.png", 30035, "uv", 670), *card(5, "thermometer.png", 30044, "feels", 670),
                spaces=2) + "\n</control>",
            hours(DAY_HOURS, 306, DAY_TABS, "noop", has_day + " + " + is_set("has_hours")),
            "<!-- Without the day in the forecast -->",
            label(652, 380, 1160, 240, f"$ADDON[{ADDON_ID} 30049]", "font13", TEXT2, "!" + has_day, align="center",
                  wrap=True)]


def day_screen():
    return join(
        image(0, 0, 1920, 1080, "white.png", BG),
        image(56, 30, 56, 56, "logo.png"),
        label(128, 28, 1200, 60, "$INFO[Window.Property(title)]", "font32_title", TEXT),
        label(1360, 28, 500, 60, "$INFO[System.Time]", "font32_title", TEXT2, align="right"),
        "<!-- The days -->",
        panel(40, 110, 1840, 116, SURFACE),
        day_tabs(),
        "<!-- The day: its sky and temperatures on the left -->",
        panel(40, 246, 520, 794, SURFACE),
        *day_summary(),
        "<!-- Its hours and details on the right -->",
        panel(580, 246, 1300, 794, SURFACE),
        *day_details(),
        spaces=0)


def main():
    skin.ADDON_ID, skin.GENERATOR = ADDON_ID, "generate_easy_weather_skin.py"
    folder = skin.skin_folder(ADDON_ID)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "script-easy-weather-main.xml"), "w") as output:
        output.write(window("Main screen: the sections and the weather now on the left, today, the next days or the "
                            "location on the right.", GROUPS, main_screen()))
    with open(os.path.join(folder, "script-easy-weather-day.xml"), "w") as output:
        output.write(window("Screen of a day: the days at the top, the sky and temperatures of the selected one on the "
                            "left, its hours and details on the right.", DAY_TABS, day_screen()))


if __name__ == "__main__":
    main()
