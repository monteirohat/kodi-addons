"""Generate the Easy Movie window layouts with the palette and parts shared with Easy Channel."""

import os

import generate_m3u_channels_skin as skin
from generate_m3u_channels_skin import (ACCENT, BG, DANGER, FOCUS, ON_FOCUS, ON_FOCUS2, RAISED, RAISED2, STAR, SURFACE,
                                        TEXT, TEXT2, TEXT3, has, image, join, label, panel, textbox, window)


ADDON_ID = "script.m3u.movies"
# The check of what is downloaded, the green of Easy Connect and Easy Speed.
GREEN = "FF3DD68C"
favorite = "String.IsEqual(ListItem.Property(favorite),true)"
watched = "String.IsEqual(ListItem.Property(watched),true)"
downloaded = "!String.IsEmpty(Window.Property(downloaded))"


def poster_item(title_color, detail_color, scroll=False):
    return [label(9, 308, 192, 40, "$INFO[ListItem.Label]", "font12", title_color, center=False, scroll=scroll),
            label(9, 346, 192, 32, "$INFO[ListItem.Property(duration)]", "font12", detail_color, center=False)]


def poster():
    return [panel(9, 10, 192, 288, RAISED),
            image(9, 10, 192, 288, "$INFO[ListItem.Art(poster)]", keep=True, fallback="film.png"),
            image(166, 18, 28, 28, "star.png", STAR, favorite),
            # Watched badge: an eye on a dark disc, readable on any poster.
            panel(15, 16, 38, 38, BG, watched),
            image(18, 19, 32, 32, "eye.png", ACCENT, watched)]


def catalog(control_id=300, onup=100, comment="Movie posters. Left in the first column returns to the groups, handled in gui.py."):
    """Six posters a row, two rows on the screen, with the title and detail line of each."""
    focus = has(control_id)
    return f"""<!-- {comment} -->
<control type="panel" id="{control_id}">
  <left>600</left>
  <top>220</top>
  <width>1260</width>
  <height>816</height>
  <onup>{onup}</onup>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <orientation>vertical</orientation>
  <scrolltime>150</scrolltime>
  <itemlayout width="210" height="408">
{join(*poster(), *poster_item(TEXT2, TEXT3), spaces=4)}
  </itemlayout>
  <focusedlayout width="210" height="408">
{join(panel(1, 2, 208, 304, FOCUS, focus), panel(1, 2, 208, 304, RAISED, "!" + focus),
      *poster(), *poster_item(TEXT, TEXT2, scroll=True), spaces=4)}
  </focusedlayout>
</control>"""


def main_screen():
    return join(
        image(0, 0, 1920, 1080, "white.png", BG),
        image(56, 30, 56, 56, "logo.png"),
        label(128, 28, 900, 60, f"$ADDON[{ADDON_ID} 30050]", "font32_title", TEXT),
        label(1360, 28, 500, 60, "$INFO[System.Time]", "font32_title", TEXT2, align="right"),
        "<!-- Toolbar. Tools are added from Python, see TOOLS in gui.py. -->",
        skin.make_toolbar(104),
        label(44, 212, 516, 36, "$INFO[Container(100).ListItem.Label]", "font12", ACCENT, has(100)),
        "<!-- Groups -->",
        panel(40, 256, 520, 784, SURFACE),
        skin.groups,
        "<!-- Catalog, with the group name, movie count and hints in the header -->",
        panel(580, 110, 1300, 930, SURFACE),
        label(612, 114, 940, 56, "", "font32_title", TEXT, control_id=401),
        label(1560, 114, 290, 56, "", "font12", TEXT2, align="right", control_id=402),
        label(612, 166, 1240, 32, f"$ADDON[{ADDON_ID} 30051]", "font12", TEXT3, "!Player.HasVideo"),
        image(612, 176, 12, 12, "panel.png", ACCENT, "Player.HasVideo"),
        label(636, 166, 1216, 32, f"$ADDON[{ADDON_ID} 30052]: $INFO[VideoPlayer.Title]", "font12", ACCENT, "Player.HasVideo"),
        image(604, 206, 1252, 2, "white.png", RAISED),
        label(620, 300, 1220, 300, "", "font13", TEXT2, align="center", center=False, control_id=403, wrap=True),
        catalog(),
        spaces=0)


def poster_check(left, top):
    """A green check on a dark disc at the top left of the poster of a details window, while the title is downloaded."""
    return [panel(left + 6, top + 6, 44, 44, BG, downloaded), image(left + 10, top + 10, 36, 36, "check.png", GREEN, downloaded)]


def place_line(left, top, width, prop, color, font="font13"):
    """The line that names where a title is, or, with a green check before it, what of it is downloaded."""
    return [label(left, top, width, 40, f"$INFO[Window.Property({prop})]", font, color, "!" + downloaded),
            image(left, top + 6, 28, 28, "check.png", GREEN, downloaded),
            label(left + 40, top, width - 40, 40, "$INFO[Window.Property(downloaded)]", font, GREEN, downloaded)]


def details_button(control_id, left, onleft, onright, string_id, focus_color, focus_text, top=840, width=270, ondown="noop",
                   condition=None, height=76):
    """A button of a details window. Without onleft and onright, a grouplist places it and moves between its buttons."""
    label_text = f"\n  <label>$ADDON[{ADDON_ID} {string_id}]</label>" if string_id else ""
    sides = f"\n  <onleft>{onleft}</onleft>\n  <onright>{onright}</onright>" if onleft else ""
    return f"""<control type="button" id="{control_id}">
  <left>{left}</left>
  <top>{top}</top>
  <width>{width}</width>
  <height>{height}</height>
  <onup>noop</onup>
  <ondown>{ondown}</ondown>{sides}
  <font>font13</font>
  <align>center</align>
  <aligny>center</aligny>
  <textcolor>{TEXT}</textcolor>
  <focusedcolor>{focus_text}</focusedcolor>
  <texturefocus border="16" colordiffuse="{focus_color}">panel.png</texturefocus>
  <texturenofocus border="16" colordiffuse="{RAISED}">panel.png</texturenofocus>{label_text}{skin.visible(condition)}
</control>"""


def details_screen():
    favorite_on = "String.IsEqual(Window.Property(favorite),true)"
    return join(
        image(0, 0, 1920, 1080, "white.png", "D9000000"),
        panel(260, 130, 1400, 820, SURFACE),
        panel(310, 180, 400, 600, RAISED),
        image(310, 180, 400, 600, "$INFO[Window.Property(poster)]", keep=True, fallback="film.png"),
        *poster_check(310, 180),
        image(660, 196, 36, 36, "star.png", STAR, favorite_on),
        textbox(760, 180, 850, 120, "$INFO[Window.Property(title)]", "font36_title", TEXT),
        label(760, 310, 850, 44, "$INFO[Window.Property(group)]", "font13", ACCENT),
        label(760, 360, 850, 40, "$INFO[Window.Property(duration)]", "font12", TEXT2),
        *place_line(760, 404, 850, "list", TEXT2, "font12"),
        "<!-- Description from Cinemeta, for the videos of folders -->",
        textbox(760, 460, 850, 340, "$INFO[Window.Property(plot)]", "font12", TEXT2),
        details_button(201, 760, 203, 202, 30110, FOCUS, ON_FOCUS),
        details_button(202, 1050, 201, 203, None, FOCUS, ON_FOCUS),
        details_button(203, 1340, 202, 201, 30018, DANGER, TEXT),
        spaces=0)


def seasons_and_episodes(onup=201, top=444, height=420, condition=None):
    """Seasons as a row of tabs, and the episodes of the selected season below."""
    seasons_focus, episodes_focus = has(300), has(400)
    season_label = lambda color, condition=None: label(0, 0, 208, 64, "$INFO[ListItem.Label]", "font13", color, condition, align="center")
    seasons = f"""<control type="list" id="300">
  <left>620</left>
  <top>{top}</top>
  <width>1100</width>
  <height>64</height>
  <orientation>horizontal</orientation>
  <onup>{onup}</onup>
  <ondown>400</ondown>
  <scrolltime>120</scrolltime>
  <itemlayout width="222" height="64">
{join(panel(0, 0, 208, 64, RAISED), season_label(TEXT2), spaces=4)}
  </itemlayout>
  <focusedlayout width="222" height="64">
{join(panel(0, 0, 208, 64, FOCUS, seasons_focus), panel(0, 0, 208, 64, RAISED2, "!" + seasons_focus),
      season_label(ON_FOCUS, seasons_focus), season_label(ACCENT, "!" + seasons_focus), spaces=4)}
  </focusedlayout>{skin.visible(condition)}
</control>"""
    # A green check on the left for a downloaded episode, and an eye before the date for a watched one.
    episode_downloaded = "String.IsEqual(ListItem.Property(downloaded),true)"
    episode = lambda name, detail, condition=None, scroll=False: [
        image(22, 19, 32, 32, "check.png", GREEN, skin.both(episode_downloaded, condition)),
        image(804, 19, 32, 32, "eye.png", detail, skin.both(watched, condition)),
        label(72, 0, 716, 70, "$INFO[ListItem.Label]", "font13", name, condition, scroll=scroll),
        label(860, 0, 216, 70, "$INFO[ListItem.Label2]", "font12", detail, condition, align="right")]
    episodes = f"""<control type="list" id="400">
  <left>620</left>
  <top>{top + 84}</top>
  <width>1100</width>
  <height>{height}</height>
  <onup>300</onup>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <scrolltime>120</scrolltime>
  <itemlayout height="70">
{join(*episode(TEXT2, TEXT3), spaces=4)}
  </itemlayout>
  <focusedlayout height="70">
{join(panel(0, 2, 1100, 66, FOCUS, episodes_focus), panel(0, 2, 1100, 66, RAISED, "!" + episodes_focus),
      *episode(ON_FOCUS, ON_FOCUS2, episodes_focus, True), *episode(TEXT, TEXT2, "!" + episodes_focus), spaces=4)}
  </focusedlayout>{skin.visible(condition)}
</control>"""
    return seasons, episodes


def series_screen():
    seasons, episodes = seasons_and_episodes()
    return join(
        image(0, 0, 1920, 1080, "white.png", "D9000000"),
        panel(160, 80, 1600, 920, SURFACE),
        panel(210, 130, 360, 540, RAISED),
        image(210, 130, 360, 540, "$INFO[Window.Property(poster)]", keep=True, fallback="film.png"),
        *poster_check(210, 130),
        image(522, 146, 34, 34, "star.png", STAR, "String.IsEqual(Window.Property(favorite),true)"),
        textbox(620, 126, 1100, 110, "$INFO[Window.Property(title)]", "font36_title", TEXT),
        label(620, 240, 1100, 40, "$INFO[Window.Property(info)]", "font12", TEXT2),
        *place_line(620, 282, 1100, "group", ACCENT),
        "<!-- Description from Cinemeta, below the poster -->",
        textbox(210, 696, 360, 280, "$INFO[Window.Property(plot)]", "font12", TEXT2),
        details_button(201, 620, 203, 202, None, FOCUS, ON_FOCUS, top=340, width=360, ondown="300"),
        details_button(202, 1000, 201, 203, None, FOCUS, ON_FOCUS, top=340, width=340, ondown="300"),
        details_button(203, 1360, 202, 201, 30122, DANGER, TEXT, top=340, width=360, ondown="300"),
        seasons,
        episodes,
        spaces=0)


def catalog_details_screen():
    """Details of a catalog title. Series show their seasons and episodes, movies a longer description."""
    is_series = "String.IsEqual(Window.Property(series),true)"
    buttons = f"""<control type="grouplist" id="250">
  <left>620</left>
  <top>380</top>
  <width>1100</width>
  <height>76</height>
  <orientation>horizontal</orientation>
  <itemgap>20</itemgap>
  <onleft>noop</onleft>
  <onright>noop</onright>
{join(details_button(203, 0, None, None, 30300, FOCUS, ON_FOCUS, top=0, width=300, ondown="300",
                     condition="String.IsEqual(Window.Property(sources),true)"),
      details_button(201, 0, None, None, 30110, FOCUS, ON_FOCUS, top=0, width=300, ondown="300",
                     condition="String.IsEqual(Window.Property(playable),true)"),
      details_button(202, 0, None, None, None, FOCUS, ON_FOCUS, top=0, width=440, ondown="300"), spaces=2)}
</control>"""
    seasons, episodes = seasons_and_episodes(onup=250, top=480, height=386, condition=is_series)
    # The seasons and episodes come a moment after the details. Meanwhile a spinner turns where they will show,
    # and a message takes its place when they could not be loaded.
    loading = "String.IsEqual(Window.Property(loading),true)"
    spin = '<animation effect="rotate" end="-360" center="auto" time="900" loop="true" reversible="false" condition="true">Conditional</animation>'
    # The spinner goes as soon as the first season shows, while the episodes of a long series are still being listed.
    no_seasons = "Integer.IsEqual(Container(300).NumItems,0)"
    spinner = f"""<control type="group">{skin.visible(is_series + " + " + loading + " + " + no_seasons)}
  <control type="image">
    <left>620</left>
    <top>500</top>
    <width>56</width>
    <height>56</height>
    <texture colordiffuse="{ACCENT}">spinner.png</texture>
    {spin}
  </control>
{join(label(700, 500, 1000, 56, f"$ADDON[{ADDON_ID} 30355]", "font13", TEXT2), spaces=2)}
</control>"""
    failed = label(620, 500, 1100, 56, "$INFO[Window.Property(episodes_error)]", "font13", TEXT2,
                   is_series + " + !" + loading + " + !String.IsEmpty(Window.Property(episodes_error))")
    return join(
        image(0, 0, 1920, 1080, "white.png", "D9000000"),
        panel(160, 80, 1600, 920, SURFACE),
        panel(210, 130, 360, 540, RAISED),
        image(210, 130, 360, 540, "$INFO[Window.Property(poster)]", keep=True, fallback="film.png"),
        *poster_check(210, 130),
        image(522, 146, 34, 34, "star.png", STAR, "String.IsEqual(Window.Property(favorite),true)"),
        textbox(620, 126, 1100, 110, "$INFO[Window.Property(title)]", "font36_title", TEXT),
        label(620, 240, 1100, 40, "$INFO[Window.Property(info)]", "font12", TEXT2),
        label(620, 282, 1100, 40, "$INFO[Window.Property(people)]", "font12", TEXT2),
        *place_line(620, 324, 1100, "library", ACCENT),
        buttons,
        "<!-- Description: below the poster for a series, where it follows the highlighted episode, and below the buttons for a movie -->",
        textbox(210, 696, 360, 280, "$INFO[Window.Property(plot)]", "font12", TEXT2, is_series + " + !" + has(400)),
        textbox(210, 696, 360, 280, "$INFO[Container(400).ListItem.Property(plot)]", "font12", TEXT2, is_series + " + " + has(400)),
        textbox(620, 490, 1100, 460, "$INFO[Window.Property(plot)]", "font13", TEXT2, "!" + is_series),
        seasons,
        episodes,
        spinner,
        failed,
        spaces=0)


# The sources screen: places the mock of the screen also reads.
SOURCES_LIST = (596, 244, 1252, 784)
SOURCES_ROW = 112
SOURCES_FILTERS = (50, 242, 500, 680)
# The flags of a row: four places at the right of its detail line, filled from the right.
FLAG_SLOTS = [(952 + 72 * slot, 60, 60, 40) for slot in range(4)]


def sources_screen():
    """The sources of a movie or an episode, over the whole screen: the poster, title and what the addons are doing at
    the top, with the order of the sources on the right, the filters on the left, and the sources on the right, each
    with its quality, kind, name, detail line and the flags of its languages. gui.py sets Window.Property(poster),
    title, info, status, searching, order and message, and the properties of the rows."""
    searching = "String.IsEqual(Window.Property(searching),true)"
    filters_focus, list_focus, order_focus = has(300), has(500), has(202)
    header = "String.IsEqual(ListItem.Property(kind),header)"
    value = "!" + header
    active = "String.IsEqual(ListItem.Property(active),true)"
    flagged = "!String.IsEmpty(ListItem.Property(flag))"

    def check(color, condition=None):
        return image(16, 23, 22, 22, "check.png", color, skin.both(condition, value, active))

    def filter_texts(name, count, condition=None, scroll=False):
        """The name of a filter, after the flag of a language, and its count."""
        return [label(106, 0, 270, 68, "$INFO[ListItem.Label]", "font13", name, skin.both(condition, value, flagged), scroll=scroll),
                label(50, 0, 326, 68, "$INFO[ListItem.Label]", "font13", name, skin.both(condition, value, "!" + flagged),
                      scroll=scroll),
                label(380, 0, 96, 68, "$INFO[ListItem.Label2]", "font12", count, skin.both(condition, value), align="right")]

    marks = [label(20, 14, 460, 54, "$INFO[ListItem.Label]", "font12", ACCENT, header),
             image(50, 20, 42, 28, "$INFO[ListItem.Property(flag)]", None, skin.both(value, flagged)),
             label(50, 20, 42, 28, "$INFO[ListItem.Property(code)]", "font10", TEXT, skin.both(value, flagged), align="center")]
    filters = f"""<!-- Filters with their counts, under the name of each group. OK turns one on or off, and the arrows go past the
     names of the groups, in gui.py. Right goes to the sources, in gui.py. -->
<control type="list" id="300">
  <left>{SOURCES_FILTERS[0]}</left>
  <top>{SOURCES_FILTERS[1]}</top>
  <width>{SOURCES_FILTERS[2]}</width>
  <height>{SOURCES_FILTERS[3]}</height>
  <onup>202</onup>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <scrolltime>120</scrolltime>
  <itemlayout height="68">
{join(*marks, check(ACCENT), *filter_texts(TEXT2, TEXT3, "!" + active), *filter_texts(TEXT, TEXT2, active), spaces=4)}
  </itemlayout>
  <focusedlayout height="68">
{join(panel(0, 2, 500, 64, FOCUS, skin.both(filters_focus, value)), panel(0, 2, 500, 64, RAISED, skin.both("!" + filters_focus, value)),
      *marks, check(ON_FOCUS, filters_focus), check(ACCENT, "!" + filters_focus),
      *filter_texts(ON_FOCUS, ON_FOCUS2, filters_focus, True), *filter_texts(TEXT, TEXT2, "!" + filters_focus), spaces=4)}
  </focusedlayout>
</control>"""
    width = SOURCES_LIST[2]
    torrent = "String.IsEqual(ListItem.Property(kind),torrent)"
    quality = lambda name: "String.IsEqual(ListItem.Property(quality),%s)" % name

    def badge(focused, condition=None):
        """The quality: gold for 4K, blue for 1080p, light for 720p and dark for SD."""
        styles = [("4K", STAR, SURFACE), ("1080p", ON_FOCUS if focused else ACCENT, FOCUS if focused else ON_FOCUS),
                  ("720p", TEXT2, SURFACE), ("SD", RAISED2, TEXT2)]
        drawn = []
        for name, back, front in styles:
            drawn += [panel(20, 34, 112, 44, back, skin.both(condition, quality(name))),
                      label(20, 34, 112, 44, name, "font25_title", front, skin.both(condition, quality(name)), align="center")]
        return drawn

    def flags():
        """The flags of the languages, with the code of a language that has no flag of its own over a plain one."""
        drawn = []
        for slot, (left, top, flag_width, flag_height) in enumerate(FLAG_SLOTS, 1):
            shown = "!String.IsEmpty(ListItem.Property(flag%d))" % slot
            drawn += [image(left, top, flag_width, flag_height, "$INFO[ListItem.Property(flag%d)]" % slot, None, shown),
                      label(left, top, flag_width, flag_height, "$INFO[ListItem.Property(code%d)]" % slot, "font10", TEXT, shown,
                            align="center")]
        return drawn

    def row(name, detail, icon, focused, condition=None):
        return [*badge(focused, condition),
                image(152, 32, 48, 48, "download.png", icon, skin.both(condition, torrent)),
                image(152, 32, 48, 48, "play.png", icon, skin.both(condition, "!" + torrent)),
                label(220, 8, width - 244, 50, "$INFO[ListItem.Label]", "font13", name, condition, scroll=focused),
                label(220, 60, FLAG_SLOTS[0][0] - 236, 40, "$INFO[ListItem.Label2]", "font12", detail, condition)]

    sources = f"""<!-- Sources. Up goes to the order, Left to the filters. -->
<control type="list" id="500">
  <left>{SOURCES_LIST[0]}</left>
  <top>{SOURCES_LIST[1]}</top>
  <width>{width}</width>
  <height>{SOURCES_LIST[3]}</height>
  <onup>202</onup>
  <onleft>300</onleft>
  <onright>noop</onright>
  <pagecontrol>110</pagecontrol>
  <scrolltime>120</scrolltime>
  <itemlayout height="{SOURCES_ROW}">
{join(*row(TEXT, TEXT2, TEXT2, False), *flags(), spaces=4)}
  </itemlayout>
  <focusedlayout height="{SOURCES_ROW}">
{join(panel(0, 4, width, SOURCES_ROW - 8, FOCUS, list_focus), panel(0, 4, width, SOURCES_ROW - 8, RAISED, "!" + list_focus),
      *row(ON_FOCUS, ON_FOCUS2, ON_FOCUS, True, list_focus), *row(TEXT, TEXT2, TEXT2, False, "!" + list_focus), *flags(), spaces=4)}
  </focusedlayout>
</control>"""
    order = f"""<!-- The order of the sources, which OK changes, in gui.py. -->
<control type="button" id="202">
  <left>1400</left>
  <top>120</top>
  <width>480</width>
  <height>80</height>
  <onup>noop</onup>
  <ondown>500</ondown>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <font>font13</font>
  <align>center</align>
  <aligny>center</aligny>
  <textcolor>{TEXT}</textcolor>
  <focusedcolor>{ON_FOCUS}</focusedcolor>
  <texturefocus border="16" colordiffuse="{FOCUS}">panel.png</texturefocus>
  <texturenofocus border="16" colordiffuse="{RAISED}">panel.png</texturenofocus>
  <label>$INFO[Window.Property(order)]</label>
</control>"""
    hint = lambda condition, string_id: label(68, 948, 472, 80, f"$ADDON[{ADDON_ID} {string_id}]", "font12", TEXT3, condition,
                                               center=False, wrap=True)
    no_rows = "Integer.IsEqual(Container(500).NumItems,0)"
    fade = """<animation effect="fade" start="0" end="100" time="150">WindowOpen</animation>
<animation effect="fade" start="100" end="0" time="150">WindowClose</animation>"""
    return f"""<control type="group">
{skin.indent(fade, 2)}
{join(image(0, 0, 1920, 1080, "white.png", BG),
      "<!-- The title: its poster, name, year or episode, and what the addons are doing -->",
      panel(40, 24, 120, 180, RAISED),
      image(40, 24, 120, 180, "$INFO[Window.Property(poster)]", keep=True, fallback="film.png"),
      label(188, 24, 1160, 40, f"$ADDON[{ADDON_ID} 30300]", "font12", ACCENT),
      label(188, 62, 1160, 64, "$INFO[Window.Property(title)]", "font36_title", TEXT),
      label(188, 124, 1160, 40, "$INFO[Window.Property(info)]", "font13", TEXT2),
      spinner(188, 172, 28, searching),
      label(228, 166, 1120, 40, "$INFO[Window.Property(status)]", "font12", TEXT2, searching, scroll=True),
      label(188, 166, 1160, 40, "$INFO[Window.Property(status)]", "font12", TEXT2, "!" + searching),
      label(1360, 28, 520, 60, "$INFO[System.Time]", "font32_title", TEXT2, align="right"),
      order,
      panel(40, 232, 520, 808, SURFACE),
      filters,
      "<!-- What the keys do where the focus is -->",
      hint(list_focus, 30728),
      hint(filters_focus, 30729),
      hint(order_focus, 30730),
      panel(580, 232, 1300, 808, SURFACE),
      spinner(1202, 470, 56, searching + " + " + no_rows),
      label(620, 550, 1220, 300, "$INFO[Window.Property(message)]", "font13", TEXT2, align="center", center=False, wrap=True),
      sources,
      scrollbar(110, SOURCES_LIST[0] + width + 12, SOURCES_LIST[1] + 4, SOURCES_LIST[3] - 8, 500), spaces=2)}
</control>"""


def player_screen():
    """Playback controls over the video: the time bar, play and pause between back and forward 10 seconds, the speed,
    and subtitles and audio, which open their tracks in a panel from the right. controls.py sets Window.Property(mode) to
    bar while the arrows skip, or full while they move between the buttons. Both show all of the controls."""
    shown = "!String.IsEmpty(Window.Property(mode))"
    tracks_open = "!String.IsEmpty(Window.Property(panel))"
    fade = """<animation effect="fade" start="0" end="100" time="200">Visible</animation>
<animation effect="fade" start="100" end="0" time="300">Hidden</animation>"""

    def group(condition, *controls):
        return f"""<control type="group">
  <visible>{condition}</visible>
{skin.indent(fade, 2)}
{join(*controls, spaces=2)}
</control>"""

    def round_button(control_id, left, top, size, icons, onleft, onright):
        """A round button: a light disc with a dark icon when focused, a faint disc with a white icon otherwise."""
        focus = has(control_id)
        inset = size // 4
        drawn = []
        for texture, condition in icons:
            drawn += [image(left + inset, top + inset, size - 2 * inset, size - 2 * inset, texture, ON_FOCUS, skin.both(focus, condition)),
                      image(left + inset, top + inset, size - 2 * inset, size - 2 * inset, texture, TEXT, skin.both("!" + focus, condition))]
        return join(f"""<control type="button" id="{control_id}">
  <left>{left}</left>
  <top>{top}</top>
  <width>{size}</width>
  <height>{size}</height>
  <onup>206</onup>
  <ondown>noop</ondown>
  <onleft>{onleft}</onleft>
  <onright>{onright}</onright>
  <texturefocus colordiffuse="{FOCUS}">circle.png</texturefocus>
  <texturenofocus colordiffuse="33FFFFFF">circle.png</texturenofocus>
  <label></label>
</control>""", *drawn, spaces=0)

    def text_button(control_id, left, string_id, icon, onleft, onright, width=340, text=None, condition=None):
        """A button with an icon and a label: string_id, or the text of an info label. Without icon, the label alone,
        centered. With condition, it shows only then, and the arrows go past it while it is hidden."""
        focus = has(control_id)
        text = text or f"$ADDON[{ADDON_ID} {string_id}]"
        button = f"""<control type="button" id="{control_id}">
  <left>{left}</left>
  <top>920</top>
  <width>{width}</width>
  <height>84</height>
  <onup>206</onup>
  <ondown>noop</ondown>
  <onleft>{onleft}</onleft>
  <onright>{onright}</onright>
  <font>font13</font>
  <align>{"left" if icon else "center"}</align>
  <aligny>center</aligny>
  <textoffsetx>{84 if icon else 0}</textoffsetx>
  <textcolor>{TEXT}</textcolor>
  <focusedcolor>{ON_FOCUS}</focusedcolor>
  <texturefocus border="16" colordiffuse="{FOCUS}">panel.png</texturefocus>
  <texturenofocus border="16" colordiffuse="33FFFFFF">panel.png</texturenofocus>
  <label>{text}</label>{skin.visible(condition)}
</control>"""
        if not icon:
            return button
        return join(button, image(left + 28, 942, 40, 40, icon, ON_FOCUS, skin.both(focus, condition)),
                    image(left + 28, 942, 40, 40, icon, TEXT, skin.both("!" + focus, condition)), spaces=0)

    paused = "Player.Paused"
    bar = [
        f"""<control type="image">
  <left>0</left>
  <top>600</top>
  <width>1920</width>
  <height>480</height>
  <texture colordiffuse="F2000000">shade.png</texture>
</control>""",
        f"""<control type="progress" id="300">
  <left>120</left>
  <top>864</top>
  <width>1680</width>
  <height>8</height>
  <texturebg colordiffuse="4DFFFFFF">white.png</texturebg>
  <midtexture colordiffuse="{ACCENT}">white.png</midtexture>
</control>""",
        f"""<!-- The time bar takes the focus while the arrows skip, drawn thicker and brighter then. -->
<control type="progress" id="301">
  <left>120</left>
  <top>860</top>
  <width>1680</width>
  <height>16</height>
  <texturebg colordiffuse="66FFFFFF">white.png</texturebg>
  <midtexture colordiffuse="{ACCENT}">white.png</midtexture>{skin.visible(has(207))}
</control>""",
        f"""<control type="button" id="207">
  <left>120</left>
  <top>840</top>
  <width>1680</width>
  <height>56</height>
  <onup>noop</onup>
  <ondown>noop</ondown>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <texturefocus>-</texturefocus>
  <texturenofocus>-</texturenofocus>
  <label></label>
</control>""",
        label(120, 816, 600, 40, "$INFO[Window.Property(elapsed)]", "font12", TEXT),
        label(1200, 816, 600, 40, "$INFO[Window.Property(duration)]", "font12", TEXT2, align="right")]
    controls = [
        f"""<control type="image">
  <left>0</left>
  <top>0</top>
  <width>1920</width>
  <height>300</height>
  <texture flipy="true" colordiffuse="CC000000">shade.png</texture>
</control>""",
        "<!-- Below the time bar that the Kodi skin shows at the top while paused -->",
        label(120, 100, 1680, 64, "$INFO[Window.Property(title)]", "font32_title", TEXT),
        label(120, 166, 1680, 40, "$INFO[Window.Property(detail)]", "font13", TEXT2),
        text_button(201, 120, 30320, "subtitles.png", "noop", 202),
        round_button(202, 744, 914, 96, [("back10.png", None)], 201, 203),
        round_button(203, 900, 902, 120, [("pause.png", "!" + paused), ("player_play.png", paused)], 202, 204),
        round_button(204, 1080, 914, 96, [("forward10.png", None)], 203, 208),
        "<!-- The speed, as 1.5x, which OK changes. Hidden for a live stream, which has no duration. -->",
        text_button(208, 1236, None, None, 204, 205, width=200, text="$INFO[Window.Property(speed)]",
                    condition="!String.IsEmpty(Window.Property(speed))"),
        text_button(205, 1460, 30321, "audio.png", 208, "noop")]
    width = 820
    left = 1920 - width
    focus = has(400)
    track = lambda name, detail, condition=None: [
        image(24, 30, 40, 40, "check.png", name, skin.both(condition, "String.IsEqual(ListItem.Property(current),true)")),
        label(84, 12, width - 140, 44, "$INFO[ListItem.Label]", "font13", name, condition),
        label(84, 56, width - 140, 34, "$INFO[ListItem.Label2]", "font12", detail, condition)]
    tracks = f"""<control type="list" id="400">
  <left>{left + 20}</left>
  <top>196</top>
  <width>{width - 40}</width>
  <height>798</height>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <scrolltime>120</scrolltime>
  <itemlayout height="104">
{join(*track(TEXT, TEXT2), spaces=4)}
  </itemlayout>
  <focusedlayout height="104">
{join(panel(0, 2, width - 40, 98, FOCUS, focus), panel(0, 2, width - 40, 98, RAISED, "!" + focus),
      *track(ON_FOCUS, ON_FOCUS2, focus), *track(TEXT, TEXT2, "!" + focus), spaces=4)}
  </focusedlayout>
</control>"""
    tracks_panel = f"""<control type="group">
  <visible>{tracks_open}</visible>
  <animation effect="slide" start="{width},0" end="0,0" time="260" tween="cubic" easing="out">Visible</animation>
  <animation effect="slide" start="0,0" end="{width},0" time="200" tween="cubic" easing="in">Hidden</animation>
{join(image(left, 0, width, 1080, "white.png", SURFACE),
      label(left + 40, 56, width - 80, 64, "$INFO[Window.Property(panel_title)]", "font32_title", TEXT),
      image(left + 20, 184, width - 40, 2, "white.png", RAISED),
      tracks,
      label(left + 40, 1012, width - 80, 40, f"$ADDON[{ADDON_ID} 30327]", "font12", TEXT3), spaces=2)}
</control>"""
    # Near the end of an episode, the next one, above the time bar on the right, with the controls, which show
    # with it.
    next_focus = has(206)
    next_button = f"""<control type="button" id="206">
  <left>1080</left>
  <top>712</top>
  <width>720</width>
  <height>84</height>
  <onup>noop</onup>
  <ondown>203</ondown>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <font>font13</font>
  <align>left</align>
  <aligny>center</aligny>
  <textoffsetx>84</textoffsetx>
  <textcolor>{TEXT}</textcolor>
  <focusedcolor>{ON_FOCUS}</focusedcolor>
  <texturefocus border="16" colordiffuse="{FOCUS}">panel.png</texturefocus>
  <texturenofocus border="16" colordiffuse="CC17181B">panel.png</texturenofocus>
  <label>$INFO[Window.Property(next_label)]</label>
</control>"""
    next_offer = group(shown + " + String.IsEqual(Window.Property(next),true) + String.IsEmpty(Window.Property(panel))", next_button,
                       image(1108, 734, 40, 40, "next.png", ON_FOCUS, next_focus),
                       image(1108, 734, 40, 40, "next.png", TEXT, "!" + next_focus))
    return join(
        group(shown, *bar, *controls),
        next_offer,
        tracks_panel,
        spaces=0)


def progress_bar(top, background, condition=None, width=1288, left=24):
    """Progress of a download, from ListItem.Property(progress), drawn over a background track."""
    return f"""<control type="progress">
  <left>{left}</left>
  <top>{top}</top>
  <width>{width}</width>
  <height>8</height>
  <texturebg colordiffuse="{background}">white.png</texturebg>
  <midtexture colordiffuse="{ACCENT}">white.png</midtexture>
  <info>ListItem.Property(progress)</info>{skin.visible(condition)}
</control>"""


def downloads_screen():
    """Downloads: Add magnet link, Add .torrent file, Change folder and Clear list at the top, with the folder and its
    free space on their right and how many download below them. On the left, the filters with their counts, the order of
    the list and how many download at the same time, and on the right the downloads, with a header that marks the
    column the list is ordered by. gui.py sets Window.Property(folder), free, summary, sort, order, at_once, moving and
    message, and each row its position in the queue, kind, status, size, speed, left, progress, percent and moving."""
    focus = has(500)
    moving = "String.IsEqual(Window.Property(moving),true)"
    row_moving = "String.IsEqual(ListItem.Property(moving),true)"
    finished = "String.IsEqual(ListItem.Property(group),finished)"
    no_poster = "String.IsEmpty(ListItem.Art(poster))"
    # The list leaves room on its right for the scroll bar.
    left, width = 596, 1248
    # The columns of the second line of a row, and of the header: left, width and the order they mark.
    columns = [(width - 700, 230, "size"), (width - 460, 170, "speed"), (width - 280, 160, None), (width - 110, 86, "progress")]
    values = ["size", "speed", "left", "percent"]

    def item(name, detail, track, focused, condition=None):
        status = lambda color, when: label(144, 52, 404, 36, "$INFO[ListItem.Property(status)]", "font12", color,
                                           skin.both(condition, when), scroll=focused)
        return [label(4, 2, 52, 112, "$INFO[ListItem.Property(position)]", "font13", detail, condition, align="center"),
                panel(64, 12, 64, 96, RAISED2 if focused else SURFACE, condition),
                image(76, 40, 40, 40, "download.png", detail, skin.both(condition, no_poster)),
                image(64, 12, 64, 96, "$INFO[ListItem.Art(poster)]", None, skin.both(condition, "!" + no_poster), keep=True),
                label(144, 8, width - 400, 44, "$INFO[ListItem.Label]", "font13", name, condition, scroll=focused),
                label(width - 250, 8, 226, 44, "$INFO[ListItem.Property(kind)]", "font12", detail, condition, align="right"),
                status(detail, "!" + finished if not focused else None),
                *([] if focused else [status(GREEN, finished)]),
                *[label(column, 52, column_width, 36, f"$INFO[ListItem.Property({value})]", "font12", detail, condition,
                        align="right") for (column, column_width, _), value in zip(columns, values)],
                progress_bar(98, track, condition, width - 168, 144)]

    # The download that moves in the queue has a yellow frame.
    downloads = f"""<!-- Downloads. Up on the first row goes to the buttons, Left to the filters, and Menu or OK opens the menu
     of a download, all in gui.py. While a download moves, Up and Down move it. -->
<control type="list" id="500">
  <left>{left}</left>
  <top>304</top>
  <width>{width}</width>
  <height>720</height>
  <onup>noop</onup>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <pagecontrol>510</pagecontrol>
  <scrolltime>120</scrolltime>
  <itemlayout height="120">
{join(panel(0, 2, width, 112, RAISED), *item(TEXT, TEXT2, SURFACE, False), spaces=4)}
  </itemlayout>
  <focusedlayout height="120">
{join(panel(0, 2, width, 112, STAR, skin.both(focus, row_moving)), panel(4, 6, width - 8, 104, FOCUS, skin.both(focus, row_moving)),
      panel(0, 2, width, 112, FOCUS, skin.both(focus, "!" + row_moving)), panel(0, 2, width, 112, RAISED, "!" + focus),
      *item(ON_FOCUS, ON_FOCUS2, TEXT2, True, focus), *item(TEXT, TEXT2, SURFACE, False, "!" + focus), spaces=4)}
  </focusedlayout>
</control>"""
    filters_focus = has(300)
    filter_name = lambda color, condition=None, scroll=False: skin.group_name(color, condition, scroll)
    filters = f"""<!-- Filters of the downloads, with their counts. Right goes to the downloads, in gui.py. -->
<control type="list" id="300">
  <left>50</left>
  <top>266</top>
  <width>500</width>
  <height>408</height>
  <onup>201</onup>
  <ondown>310</ondown>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <scrolltime>120</scrolltime>
  <itemlayout height="68">
{join(filter_name(TEXT2), skin.group_count(TEXT3), spaces=4)}
  </itemlayout>
  <focusedlayout height="68">
{join(panel(0, 2, 500, 64, FOCUS, filters_focus), panel(0, 2, 500, 64, RAISED, "!" + filters_focus),
      image(10, 20, 5, 28, "white.png", ACCENT, "!" + filters_focus),
      filter_name(ON_FOCUS, filters_focus, True), filter_name(TEXT, "!" + filters_focus),
      skin.group_count(ON_FOCUS2, filters_focus), skin.group_count(TEXT2, "!" + filters_focus), spaces=4)}
  </focusedlayout>
</control>"""

    def setting(control_id, top, onup, ondown, string_id, prop):
        """A button of the column with its name on the left and its value on the right. OK changes it, in gui.py."""
        focused = has(control_id)
        return [f"""<control type="button" id="{control_id}">
  <left>50</left>
  <top>{top}</top>
  <width>500</width>
  <height>64</height>
  <onup>{onup}</onup>
  <ondown>{ondown}</ondown>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <texturefocus border="16" colordiffuse="{FOCUS}">panel.png</texturefocus>
  <texturenofocus border="16" colordiffuse="{RAISED}">panel.png</texturenofocus>
  <label></label>
</control>""",
                label(78, top, 260, 64, f"$ADDON[{ADDON_ID} {string_id}]", "font13", ON_FOCUS, focused),
                label(78, top, 260, 64, f"$ADDON[{ADDON_ID} {string_id}]", "font13", TEXT, "!" + focused),
                label(330, top, 196, 64, f"$INFO[Window.Property({prop})]", "font12", ON_FOCUS2, focused, align="right"),
                label(330, top, 196, 64, f"$INFO[Window.Property({prop})]", "font12", ACCENT, "!" + focused, align="right")]

    def heading(column, column_width, string, sort, align="right"):
        """A heading of a column, in the color of the accent while the list is ordered by it."""
        marked = f"String.IsEqual(Window.Property(sort),{sort})" if sort else None
        texts = [label(left + column, 264, column_width, 36, string, "font12", TEXT3, "!" + marked if marked else None, align)]
        return texts + ([label(left + column, 264, column_width, 36, string, "font12", ACCENT, marked, align)] if marked else [])

    hint = lambda condition, string_id: label(68, 872, 472, 150, f"$ADDON[{ADDON_ID} {string_id}]", "font12", TEXT3, condition,
                                               center=False, wrap=True)
    button = lambda control_id, left, width, onleft, onright, string_id: details_button(
        control_id, left, onleft, onright, string_id, FOCUS, ON_FOCUS, top=110, width=width, height=88)
    return join(
        image(0, 0, 1920, 1080, "white.png", BG),
        image(56, 30, 56, 56, "download.png", ACCENT),
        label(128, 28, 900, 60, f"$ADDON[{ADDON_ID} 30160]", "font32_title", TEXT),
        label(1360, 28, 500, 60, "$INFO[System.Time]", "font32_title", TEXT2, align="right"),
        "<!-- Down from the buttons goes to the downloads, or to the filters without them, in gui.py. -->",
        button(201, 40, 340, "noop", 202, 30161),
        button(202, 392, 340, 201, 203, 30162),
        button(203, 744, 300, 202, 205, 30163),
        button(205, 1056, 260, 203, "noop", 30375),
        label(1336, 112, 544, 42, "$INFO[Window.Property(folder)]", "font12", TEXT2, align="right"),
        label(1336, 156, 544, 40, "$INFO[Window.Property(free)]", "font12", TEXT3, align="right"),
        "<!-- How many download, how many wait their turn, and how fast -->",
        label(44, 206, 1836, 44, "$INFO[Window.Property(summary)]", "font12", TEXT2),
        panel(40, 256, 520, 784, SURFACE),
        filters,
        image(64, 690, 472, 2, "white.png", RAISED),
        "<!-- The order of the list, and how many download at the same time -->",
        *setting(310, 706, 300, 311, 30467, "order"),
        *setting(311, 782, 310, "noop", 30475, "at_once"),
        "<!-- What the keys do where the focus is -->",
        hint(skin.both(focus, "!" + moving), 30486),
        hint(skin.both(focus, moving), 30492),
        hint(filters_focus, 30487),
        hint(has(310), 30490),
        hint(has(311), 30491),
        panel(580, 256, 1300, 784, SURFACE),
        "<!-- The headings of the columns. The one the list is ordered by is in the color of the accent. -->",
        *heading(4, 52, "#", "priority", "center"),
        *heading(144, 400, f"$ADDON[{ADDON_ID} 30469]", "name", None),
        *[part for (column, column_width, sort), string_id in zip(columns, (30471, 30474, 30477, None))
          for part in heading(column, column_width, f"$ADDON[{ADDON_ID} {string_id}]" if string_id else "%", sort)],
        label(620, 480, 1220, 300, "$INFO[Window.Property(message)]", "font13", TEXT2, align="center", center=False, wrap=True),
        downloads,
        scrollbar(510, left + width + 12, 306, 716, 500),
        spaces=0)


def discover_screen():
    """The addons of stremio-addons.net: Search, Show and Close at the top, and the addons below, each with its logo,
    stars, description, what it gives and whether it is installed or must be configured first."""
    focus = has(100)
    # The list leaves room on its right for the scroll bar.
    width = 1456
    state = lambda name: "String.IsEqual(ListItem.Property(state),%s)" % name
    no_logo = "String.IsEmpty(ListItem.Property(logo))"

    def item(name, detail, third, tile, focused, condition=None):
        status = lambda color, when: label(width - 308, 84, 284, 36, "$INFO[ListItem.Property(status)]", "font12", color,
                                           skin.both(condition, when))
        return [panel(16, 16, 96, 96, tile, condition),
                image(36, 36, 56, 56, "puzzle.png", detail, skin.both(condition, no_logo)),
                image(20, 20, 88, 88, "$INFO[ListItem.Property(logo)]", None, skin.both(condition, "!" + no_logo), keep=True,
                      fallback="puzzle.png"),
                label(132, 10, width - 340, 44, "$INFO[ListItem.Label]", "font13", name, condition),
                image(width - 176, 19, 26, 26, "star.png", ON_FOCUS if focused else STAR, condition),
                label(width - 140, 10, 116, 44, "$INFO[ListItem.Property(stars)]", "font12", detail, condition),
                label(132, 50, width - 156, 36, "$INFO[ListItem.Label2]", "font12", detail, condition, scroll=focused),
                label(132, 84, width - 480, 36, "$INFO[ListItem.Property(gives)]", "font12", third, condition),
                image(width - 344, 88, 28, 28, "check.png", ON_FOCUS if focused else GREEN, skin.both(condition, state("installed"))),
                status(ON_FOCUS if focused else GREEN, state("installed")),
                status(ON_FOCUS if focused else STAR, state("required")),
                status(ON_FOCUS2 if focused else TEXT2, state("configurable"))]

    addons = f"""<control type="list" id="100">
  <left>220</left>
  <top>310</top>
  <width>{width}</width>
  <height>640</height>
  <onup>201</onup>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <pagecontrol>110</pagecontrol>
  <scrolltime>120</scrolltime>
  <itemlayout height="128">
{join(panel(0, 2, width, 124, RAISED), *item(TEXT, TEXT2, TEXT3, SURFACE, False), spaces=4)}
  </itemlayout>
  <focusedlayout height="128">
{join(panel(0, 2, width, 124, FOCUS, focus), panel(0, 2, width, 124, RAISED, "!" + focus),
      *item(ON_FOCUS, ON_FOCUS2, ON_FOCUS2, SURFACE, True, focus), *item(TEXT, TEXT2, TEXT3, SURFACE, False, "!" + focus), spaces=4)}
  </focusedlayout>
</control>"""
    button = lambda control_id, left, width, onleft, onright, string_id: details_button(
        control_id, left, onleft, onright, string_id, FOCUS, ON_FOCUS, top=214, width=width, ondown="100")
    return join(
        image(0, 0, 1920, 1080, "white.png", "D9000000"),
        panel(180, 60, 1560, 960, SURFACE),
        image(220, 96, 56, 56, "puzzle.png", ACCENT),
        label(298, 94, 900, 60, f"$ADDON[{ADDON_ID} 30400]", "font32_title", TEXT),
        label(1200, 94, 500, 60, "$INFO[Window.Property(summary)]", "font12", TEXT2, align="right"),
        label(220, 160, 1480, 40, "$INFO[Window.Property(status)]", "font12", TEXT2),
        "<!-- The labels of Search and Show are set from Python, with the search and the filter in use. -->",
        button(201, 220, 480, 203, 202, 30401),
        button(202, 716, 480, 201, 203, 30404),
        button(203, 1212, 488, 202, 201, 30063),
        label(260, 480, 1400, 200, "", "font13", TEXT2, align="center", center=False, control_id=300, wrap=True),
        addons,
        scrollbar(110, 220 + width + 16, 310, 640, 100),
        "<!-- The credit the terms of stremio-addons.net ask for. -->",
        label(220, 964, 1480, 40, f"$ADDON[{ADDON_ID} 30408]", "font12", TEXT3),
        spaces=0)


def phone_screen():
    """The QR code of the page where a phone sends the install link of an addon configured on its site, with the steps,
    the address of the page and what the phone did, in green once the addon is added and in red when its link failed."""
    state = lambda name: "String.IsEqual(Window.Property(state),%s)" % name
    status = lambda color, condition: label(880, 664, 670, 130, "$INFO[Window.Property(status)]", "font12", color, condition,
                                            center=False, wrap=True)
    return join(
        image(0, 0, 1920, 1080, "white.png", "D9000000"),
        panel(330, 150, 1260, 780, SURFACE),
        image(370, 186, 56, 56, "puzzle.png", ACCENT),
        label(448, 184, 1100, 60, "$INFO[Window.Property(title)]", "font32_title", TEXT),
        "<!-- The QR code is black on white, with a white margin of its own. -->",
        image(370, 270, 460, 460, "$INFO[Window.Property(qr)]", keep=True),
        textbox(880, 270, 670, 340, "$INFO[Window.Property(steps)]", "font13", TEXT),
        label(880, 614, 670, 44, "$INFO[Window.Property(address)]", "font13", ACCENT),
        status(TEXT2, f"![{state('failed')} | {state('added')}]"),
        status(DANGER, state("failed")),
        status(GREEN, state("added")),
        details_button(201, 880, "noop", "noop", 30040, FOCUS, ON_FOCUS, top=816, width=300),
        spaces=0)


def spinner(left, top, size, condition):
    """The spinner of something loading, turning while condition holds."""
    return f"""<control type="image">
  <left>{left}</left>
  <top>{top}</top>
  <width>{size}</width>
  <height>{size}</height>
  <texture colordiffuse="{ACCENT}">spinner.png</texture>
  <animation effect="rotate" end="-360" center="auto" time="900" loop="true" reversible="false" condition="true">Conditional</animation>
  <visible>{condition}</visible>
</control>"""


def search_screen():
    """The search: the box with the words searched and Clear at the top, the filters of the results on the left, or the
    recent searches while the box is empty, with what the search is doing above them, and the posters of the results
    on the right, as in the main screen. gui.py sets Window.Property(query), mode (results or recent), searching,
    status and message."""
    box_focus = has(201)
    empty = "String.IsEmpty(Window.Property(query))"
    typed = "!" + empty
    searching = "String.IsEqual(Window.Property(searching),true)"
    recent = "String.IsEqual(Window.Property(mode),recent)"
    box = """<!-- OK opens the keyboard with the words searched. Down goes to the results, or to the column without them, in gui.py. -->
<control type="button" id="201">
  <left>40</left>
  <top>110</top>
  <width>1580</width>
  <height>88</height>
  <onup>noop</onup>
  <ondown>noop</ondown>
  <onleft>noop</onleft>
  <onright>202</onright>
  <texturefocus border="16" colordiffuse="{focus}">panel.png</texturefocus>
  <texturenofocus border="16" colordiffuse="{raised}">panel.png</texturenofocus>
  <label></label>
</control>""".format(focus=FOCUS, raised=RAISED)
    words = lambda color, condition: label(148, 110, 1440, 88, "$INFO[Window.Property(query)]", "font32_title", color, condition)
    hint = lambda condition, string_id: label(68, 958, 472, 72, f"$ADDON[{ADDON_ID} {string_id}]", "font12", TEXT3, condition,
                                               center=False, wrap=True)
    filters_focus = has(300)
    filter_name = lambda color, condition=None, scroll=False: skin.group_name(color, condition, scroll)
    filters = f"""<!-- Filters of the results, with their counts, or the recent searches. Right goes to the results, in gui.py. -->
<control type="list" id="300">
  <left>50</left>
  <top>266</top>
  <width>500</width>
  <height>680</height>
  <onup>201</onup>
  <onleft>noop</onleft>
  <onright>noop</onright>
  <scrolltime>120</scrolltime>
  <itemlayout height="68">
{join(filter_name(TEXT2), skin.group_count(TEXT3), spaces=4)}
  </itemlayout>
  <focusedlayout height="68">
{join(panel(0, 2, 500, 64, FOCUS, filters_focus), panel(0, 2, 500, 64, RAISED, "!" + filters_focus),
      image(10, 20, 5, 28, "white.png", ACCENT, "!" + filters_focus),
      filter_name(ON_FOCUS, filters_focus, True), filter_name(TEXT, "!" + filters_focus),
      skin.group_count(ON_FOCUS2, filters_focus), skin.group_count(TEXT2, "!" + filters_focus), spaces=4)}
  </focusedlayout>
</control>"""
    no_results = "Integer.IsEqual(Container(500).NumItems,0)"
    return join(
        image(0, 0, 1920, 1080, "white.png", BG),
        image(56, 30, 56, 56, "search.png", ACCENT),
        label(128, 28, 900, 60, f"$ADDON[{ADDON_ID} 30002]", "font32_title", TEXT),
        label(1360, 28, 500, 60, "$INFO[System.Time]", "font32_title", TEXT2, align="right"),
        box,
        image(72, 128, 52, 52, "search.png", ON_FOCUS, box_focus),
        image(72, 128, 52, 52, "search.png", TEXT2, "!" + box_focus),
        words(ON_FOCUS, skin.both(typed, box_focus)),
        words(TEXT, skin.both(typed, "!" + box_focus)),
        label(148, 110, 1440, 88, f"$ADDON[{ADDON_ID} 30440]", "font13", ON_FOCUS2, skin.both(empty, box_focus)),
        label(148, 110, 1440, 88, f"$ADDON[{ADDON_ID} 30440]", "font13", TEXT3, skin.both(empty, "!" + box_focus)),
        details_button(202, 1636, 201, "noop", 30441, FOCUS, ON_FOCUS, top=110, width=244, height=88),
        "<!-- What the search is doing, or the heading of the recent searches -->",
        spinner(44, 212, 32, searching),
        label(88, 206, 472, 44, "$INFO[Window.Property(status)]", "font12", TEXT2, searching, scroll=True),
        label(44, 206, 516, 44, "$INFO[Window.Property(status)]", "font12", TEXT2, "!" + searching + " + !" + recent),
        label(44, 206, 516, 44, "$INFO[Window.Property(status)]", "font12", ACCENT, recent),
        panel(40, 256, 520, 784, SURFACE),
        filters,
        "<!-- What the keys do where the focus is -->",
        hint(has(500), 30454),
        hint(filters_focus + " + " + recent, 30455),
        hint(filters_focus + " + !" + recent, 30456),
        hint(f"[{box_focus} | {has(202)}]", 30457),
        panel(580, 212, 1300, 828, SURFACE),
        spinner(1202, 330, 56, searching + " + " + no_results),
        label(620, 410, 1220, 300, "$INFO[Window.Property(message)]", "font13", TEXT2, align="center", center=False, wrap=True),
        catalog(500, 201, "Results. Left in the first column returns to the filters, handled in gui.py."),
        spaces=0)


def scrollbar(control_id, left, top, height, list_id):
    """A thin scroll bar next to a list, which shows how far down the list is and how much of it fits. It shows only
    when the list does not fit, and the remote never reaches it: the list moves it."""
    return f"""<control type="scrollbar" id="{control_id}">
  <left>{left}</left>
  <top>{top}</top>
  <width>8</width>
  <height>{height}</height>
  <onleft>{list_id}</onleft>
  <onright>{list_id}</onright>
  <texturesliderbackground colordiffuse="{RAISED}">white.png</texturesliderbackground>
  <texturesliderbar colordiffuse="{TEXT2}">white.png</texturesliderbar>
  <texturesliderbarfocus colordiffuse="{ACCENT}">white.png</texturesliderbarfocus>
  <orientation>vertical</orientation>
  <showonepage>false</showonepage>
</control>"""


def main():
    skin.ADDON_ID, skin.GENERATOR = ADDON_ID, "generate_m3u_movies_skin.py"
    files = {
        "script-m3u-movies-main.xml": window("Main screen: toolbar and groups on the left, the posters of the lists and of the catalogs on the right.", 200, main_screen()),
        "script-m3u-movies-details.xml": window("Modal movie details opened from a poster.", 201, details_screen(), always=True),
        "script-m3u-movies-series.xml": window("Modal series details with seasons and episodes, opened from a series poster.", 201,
                                               series_screen(), always=True),
        "script-m3u-movies-catalog-details.xml": window("Modal details of a title of a catalog, with seasons and episodes for a series.", 202,
                                                        catalog_details_screen(), always=True),
        "script-m3u-movies-sources.xml": window("Modal sources of a movie or an episode over the whole screen, opened from its details: the "
                                                "filters, the order and the sources.", 202, sources_screen(), always=True),
        "script-m3u-movies-player.xml": window("Modal playback controls over the video of a movie or an episode.", 203, player_screen()),
        "script-m3u-movies-downloads.xml": window("Downloads screen opened from the download icon of the toolbar: the buttons, the filters and the order on the left, and the downloads.",
                                                  201, downloads_screen()),
        "script-m3u-movies-manager.xml": skin.manager("Modal list manager opened from the gear icon.", "gear.png", 30060, "film.png",
            [skin.button(201, 290, 256, 203, 204, 30000), skin.button(204, 561, 256, 201, 205, 30093),
             skin.button(205, 832, 256, 204, 202, 30001), skin.button(202, 1103, 256, 205, 203, 30062),
             skin.button(203, 1374, 256, 202, 201, 30063)], width=1400),
        "script-m3u-movies-addons.xml": skin.manager("Modal Stremio addons opened from the addons icon.", "puzzle.png", 30270, "puzzle.png",
            [skin.button(202, 440, 336, 203, 201, 30400), skin.button(201, 792, 336, 202, 203, 30272),
             skin.button(203, 1144, 336, 201, 202, 30063)], logos=True),
        "script-m3u-movies-discover.xml": window("Modal addons of stremio-addons.net, opened from Discover addons in Addons.", 201,
                                                 discover_screen(), always=False),
        "script-m3u-movies-phone.xml": window("Modal QR code of the page where a phone sends the link of an addon configured on its site.",
                                              201, phone_screen(), always=True),
        "script-m3u-movies-search.xml": window("Search screen opened from the magnifier of the toolbar: the box, the filters and the results.",
                                               201, search_screen()),
        "script-m3u-movies-repos.xml": skin.manager("Modal GitHub repository manager opened from the list manager.", "search.png", 30075, "search.png",
            [skin.button(201, 440, 512, 203, 203, 30076), skin.button(203, 968, 512, 201, 201, 30063)]),
    }
    folder = skin.skin_folder(ADDON_ID)
    os.makedirs(folder, exist_ok=True)
    for name, content in files.items():
        with open(os.path.join(folder, name), "w") as output:
            output.write(content)


if __name__ == "__main__":
    main()
