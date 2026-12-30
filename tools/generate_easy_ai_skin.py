"""Generate the Easy AI window layout with the palette and parts shared with Easy Channel, Easy Movie and Easy Connect."""

import os

import generate_m3u_channels_skin as skin
from generate_m3u_channels_skin import (ACCENT, BG, FOCUS, ON_FOCUS, ON_FOCUS2, RAISED, SURFACE, TEXT, TEXT2, has, image, join,
                                        label, panel, textbox, window)


ADDON_ID = "script.easy.ai"
section = lambda name: f"String.IsEqual(Window.Property(section),{name})"
POWER_BUTTON, KEY_BUTTON, NEW_KEY_BUTTON, PORT_BUTTON, ADDON_TOOLS_BUTTON = 210, 501, 502, 503, 504
DETAILS, TOOLS, CALLS = 300, 400, 450
SECTION_COUNT = 4


def groups():
    """The sections on the left. Without a toolbar above, they start at the top of the panel; Down after the last one
    reaches the switch of the assistant."""
    return (skin.groups.replace("<top>266</top>", "<top>130</top>")
            .replace("<height>748</height>", f"<height>{68 * SECTION_COUNT}</height>")
            .replace("<onup>100</onup>", f"<onup>noop</onup>\n  <ondown>{POWER_BUTTON}</ondown>"))


def button(control_id, left, width, top, nav, condition=None):
    up, down, left_to, right_to = nav
    return f"""<control type="button" id="{control_id}">
  <left>{left}</left>
  <top>{top}</top>
  <width>{width}</width>
  <height>64</height>
  <onup>{up}</onup>
  <ondown>{down}</ondown>
  <onleft>{left_to}</onleft>
  <onright>{right_to}</onright>
  <font>font13</font>
  <align>center</align>
  <aligny>center</aligny>
  <textcolor>{TEXT}</textcolor>
  <focusedcolor>{ON_FOCUS}</focusedcolor>
  <texturefocus border="16" colordiffuse="{FOCUS}">panel.png</texturefocus>
  <texturenofocus border="16" colordiffuse="{RAISED}">panel.png</texturenofocus>{skin.visible(condition)}
</control>"""


def power_card():
    """Whether the assistant is on, with its port, and its switch, at the bottom of the left panel."""
    top = 130 + 68 * SECTION_COUNT + 24
    return [image(60, top, 480, 2, "white.png", RAISED),
            label(64, top + 20, 470, 36, f"$ADDON[{ADDON_ID} 30005]", "font12", ACCENT),
            image(64, top + 70, 56, 56, "$INFO[Window.Property(link_icon)]", TEXT2),
            label(140, top + 58, 400, 40, "$INFO[Window.Property(link_title)]", "font13", TEXT),
            label(140, top + 98, 400, 34, "$INFO[Window.Property(link_detail)]", "font12", TEXT2),
            button(POWER_BUTTON, 60, 480, 956, (200, "noop", "noop", "noop"))]


def status_section():
    """The state of the assistant: a row for each detail, the key hidden until asked, and buttons for the key and the
    port."""
    shown = section("status")
    row = join(label(24, 0, 400, 72, "$INFO[ListItem.Label]", "font13", TEXT2),
               label(440, 0, 776, 72, "$INFO[ListItem.Label2]", "font13", TEXT, align="right", scroll=True),
               image(16, 71, 1208, 1, "white.png", RAISED), spaces=4)
    details = f"""<control type="list" id="{DETAILS}">
  <left>612</left>
  <top>226</top>
  <width>1240</width>
  <height>720</height>
  <scrolltime>0</scrolltime>
  <itemlayout height="72">
{row}
  </itemlayout>
  <focusedlayout height="72">
{row}
  </focusedlayout>{skin.visible(shown)}
</control>"""
    return [details,
            button(KEY_BUTTON, 612, 392, 956, ("noop", "noop", 200, NEW_KEY_BUTTON), shown),
            button(NEW_KEY_BUTTON, 1036, 392, 956, ("noop", "noop", KEY_BUTTON, PORT_BUTTON), shown),
            button(PORT_BUTTON, 1460, 392, 956, ("noop", "noop", NEW_KEY_BUTTON, "noop"), shown)]


def item_list(control_id, condition, bottom_button=None, icons=False):
    """Rows with a name, a line under it and a value on the right. A row whose property header is true names a group
    instead, as the add-on that offers the tools under it."""
    focus = has(control_id)
    header = "String.IsEqual(ListItem.Property(header),true)"
    text_left = 100 if icons else 32

    def item(name, detail, icon_color, condition=None, scroll=False):
        row = skin.both(condition, "!" + header)
        found = [label(text_left, 8, 900 - text_left, 44, "$INFO[ListItem.Label]", "font13", name, row, scroll=scroll),
                 label(text_left, 50, 900 - text_left, 36, "$INFO[ListItem.Label2]", "font12", detail, row),
                 label(900, 0, 312, 96, "$INFO[ListItem.Property(value)]", "font12", detail, row, align="right")]
        if icons:
            found.insert(0, image(26, 22, 52, 52, "$INFO[ListItem.Icon]", icon_color, row))
        found.append(label(32, 30, 1176, 66, "$INFO[ListItem.Label]", "font13", ON_FOCUS if condition == focus else ACCENT,
                           skin.both(condition, header)))
        return found

    down = f"\n  <ondown>{bottom_button}</ondown>" if bottom_button else ""
    plain = join(*item(TEXT, TEXT2, TEXT2), spaces=4)
    return f"""<control type="list" id="{control_id}">
  <left>612</left>
  <top>226</top>
  <width>1240</width>
  <height>{700 if bottom_button else 800}</height>
  <onup>noop</onup>{down}
  <onleft>200</onleft>
  <onright>noop</onright>
  <scrolltime>120</scrolltime>
  <itemlayout height="100">
{plain}
  </itemlayout>
  <focusedlayout height="100">
{join(panel(0, 2, 1240, 96, FOCUS, focus), panel(0, 2, 1240, 96, RAISED, "!" + focus),
      *item(ON_FOCUS, ON_FOCUS2, ON_FOCUS, focus, True), *item(TEXT, TEXT2, TEXT2, "!" + focus), spaces=4)}
  </focusedlayout>{skin.visible(condition)}
</control>"""


def main_screen():
    tools = section("tools")
    activity = section("activity")
    return join(
        image(0, 0, 1920, 1080, "white.png", BG),
        image(56, 30, 56, 56, "logo.png"),
        label(128, 28, 900, 60, f"$ADDON[{ADDON_ID} 30000]", "font32_title", TEXT),
        label(1360, 28, 500, 60, "$INFO[System.Time]", "font32_title", TEXT2, align="right"),
        "<!-- Sections and the switch of the assistant -->",
        panel(40, 110, 520, 930, SURFACE),
        groups(),
        *power_card(),
        "<!-- The selected section, with its title and a line under it -->",
        panel(580, 110, 1300, 930, SURFACE),
        label(612, 114, 1240, 56, "$INFO[Window.Property(title)]", "font32_title", TEXT),
        label(612, 166, 1240, 32, "$INFO[Window.Property(subtitle)]", "font12", TEXT2),
        image(604, 206, 1252, 2, "white.png", RAISED),
        "<!-- Status, with buttons for the key and the port -->",
        *status_section(),
        "<!-- Tools, by the add-on that offers them, with the switch of the tools of other add-ons -->",
        item_list(TOOLS, tools, ADDON_TOOLS_BUTTON),
        button(ADDON_TOOLS_BUTTON, 932, 600, 956, (TOOLS, "noop", 200, "noop"), tools),
        "<!-- The last calls of the assistant -->",
        item_list(CALLS, activity, icons=True),
        label(612, 380, 1240, 200, "$INFO[Window.Property(empty)]", "font13", TEXT2,
              f"[{tools} | {activity}] + !String.IsEmpty(Window.Property(empty))", align="center", wrap=True),
        "<!-- How to connect an assistant -->",
        textbox(612, 236, 1240, 780, "$INFO[Window.Property(help)]", "font13", TEXT, section("help")),
        spaces=0)


def main():
    skin.ADDON_ID, skin.GENERATOR = ADDON_ID, "generate_easy_ai_skin.py"
    folder = skin.skin_folder(ADDON_ID)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "script-easy-ai-main.xml"), "w") as output:
        output.write(window("Main screen: the sections and the switch of the assistant on the left, its status, tools, "
                            "last calls or how to connect it on the right.", 200, main_screen()))


if __name__ == "__main__":
    main()
