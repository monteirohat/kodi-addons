"""Generate the Easy Weather window layout with the palette and parts shared with Easy Channel and Easy Movie."""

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
# The hours of today, side by side: eight show at a time.
HOUR_WIDTH, HOUR_HEIGHT = 155, 300
DAY_HEIGHT = 110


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


def hours():
    """The next 24 hours, one card each: the hour, the sky, the temperature and the chance of rain."""
    focus = has(HOURS)
    inner = HOUR_WIDTH - 8
    icon = 88
    item = lambda name, detail, icon_color, rain_color, condition=None: [
        label(4, 16, inner, 40, "$INFO[ListItem.Label]", "font12", detail, condition, align="center"),
        image(4 + (inner - icon) // 2, 64, icon, icon, "$INFO[ListItem.Icon]", icon_color, condition, keep=True),
        label(4, 164, inner, 56, "$INFO[ListItem.Label2]", "font32_title", name, condition, align="center"),
        image(32, 241, 26, 26, "humidity.png", rain_color, condition),
        label(64, 230, inner - 64, 48, "$INFO[ListItem.Property(rain)]", "font12", detail, condition)]
    return f"""<control type="list" id="{HOURS}">
  <left>612</left>
  <top>270</top>
  <width>{8 * HOUR_WIDTH}</width>
  <height>{HOUR_HEIGHT}</height>
  <orientation>horizontal</orientation>
  <onup>noop</onup>
  <ondown>noop</ondown>
  <onleft>{GROUPS}</onleft>
  <onright>noop</onright>
  <scrolltime>120</scrolltime>
  <itemlayout width="{HOUR_WIDTH}" height="{HOUR_HEIGHT}">
{join(panel(4, 0, inner, HOUR_HEIGHT, RAISED), *item(TEXT, TEXT2, TEXT, ACCENT), spaces=4)}
  </itemlayout>
  <focusedlayout width="{HOUR_WIDTH}" height="{HOUR_HEIGHT}">
{join(panel(4, 0, inner, HOUR_HEIGHT, FOCUS, focus), panel(4, 0, inner, HOUR_HEIGHT, RAISED, "!" + focus),
      *item(ON_FOCUS, ON_FOCUS2, ON_FOCUS, ON_FOCUS, focus), *item(TEXT, TEXT2, TEXT, ACCENT, "!" + focus), spaces=4)}
  </focusedlayout>{skin.visible(section("today") + " + " + has_weather)}
</control>"""


def card(index, icon, title_id, name):
    """A detail of today, in two rows of three."""
    left, top = 612 + index % 3 * 420, 644 + index // 3 * 166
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


def main():
    skin.ADDON_ID, skin.GENERATOR = ADDON_ID, "generate_easy_weather_skin.py"
    folder = skin.skin_folder(ADDON_ID)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "script-easy-weather-main.xml"), "w") as output:
        output.write(window("Main screen: the sections and the weather now on the left, today, the next days or the "
                            "location on the right.", GROUPS, main_screen()))


if __name__ == "__main__":
    main()
