"""Generate the Easy Network window layouts with the palette and parts shared with Easy Channel and Easy Bluetooth."""

import os

import generate_m3u_channels_skin as skin
from generate_m3u_channels_skin import (ACCENT, BG, DANGER, FOCUS, ON_FOCUS, ON_FOCUS2, RAISED, SURFACE, TEXT, TEXT2, has,
                                        image, join, label, panel, window)


ADDON_ID = "script.easy.network"
FILTERS, PROGRESS, DEVICES = 200, 300, 400
SCAN_BUTTON, KNOWN_BUTTON = 210, 211
# The modal of a device: its buttons, in a column on the right.
OPTIONS, RENAME_OPTION, KNOWN_OPTION, TEST_OPTION, WAKE_OPTION, FORGET_OPTION = 600, 601, 602, 603, 604, 605
GREEN = "FF3DD68C"  # the dot of a device online
prop = lambda name: f"$INFO[Window.Property({name})]"
item_prop = lambda name: f"!String.IsEmpty(ListItem.Property({name}))"


def both(*conditions):
    return " + ".join(f"[{condition}]" if "|" in condition else condition for condition in conditions if condition) or None


def filters():
    """All, Online, New and Offline on the left, with their counts. Without a toolbar above, they start at the top of
    the panel; Down after the last one reaches the buttons."""
    return (skin.groups.replace("<top>266</top>", "<top>130</top>").replace("<height>748</height>", "<height>272</height>")
            .replace("<onup>100</onup>", f"<onup>noop</onup>\n  <ondown>{KNOWN_BUTTON}</ondown>"))


def button(control_id, top, nav, condition=None):
    up, down, right = nav
    return f"""<control type="button" id="{control_id}">
  <left>60</left>
  <top>{top}</top>
  <width>480</width>
  <height>64</height>
  <onup>{up}</onup>
  <ondown>{down}</ondown>
  <onleft>noop</onleft>
  <onright>{right}</onright>
  <font>font13</font>
  <align>center</align>
  <aligny>center</aligny>
  <textcolor>{TEXT}</textcolor>
  <focusedcolor>{ON_FOCUS}</focusedcolor>
  <texturefocus border="16" colordiffuse="{FOCUS}">panel.png</texturefocus>
  <texturenofocus border="16" colordiffuse="{RAISED}">panel.png</texturenofocus>
  <label>$ADDON[{ADDON_ID} 30020]</label>{skin.visible(condition)}
</control>"""


def network_card():
    """The address of this device, the router and the time of the last search, under the filters."""
    row = lambda top, title_id, value: [
        label(64, top, 230, 44, f"$ADDON[{ADDON_ID} {title_id}]", "font13", TEXT2),
        label(264, top, 272, 44, prop(value), "font13", TEXT, align="right")]
    return [image(60, 422, 480, 2, "white.png", RAISED),
            label(64, 440, 470, 36, f"$ADDON[{ADDON_ID} 30010]", "font12", ACCENT),
            *row(486, 30011, "address"),
            *row(536, 30012, "router"),
            *row(586, 30013, "last_scan")]


def progress():
    """A bar under the title while a search runs."""
    return f"""<control type="progress" id="{PROGRESS}">
  <left>604</left>
  <top>203</top>
  <width>1252</width>
  <height>6</height>
  <texturebg colordiffuse="{RAISED}">white.png</texturebg>
  <midtexture colordiffuse="{ACCENT}">white.png</midtexture>
  <visible>String.IsEqual(Window.Property(scanning),true)</visible>
</control>"""


def badge(left, top, condition, color, text_color):
    """NEW, on a pill."""
    return [panel(left, top, 112, 40, color, condition),
            label(left, top, 112, 40, f"$ADDON[{ADDON_ID} 30046]", "font12", text_color, condition, align="center")]


def device_list():
    """Devices with the icon of their kind, the kind and maker under the name, the address and whether they are online
    or when they were last seen, and NEW on the right for the ones not marked as known."""
    focus = has(DEVICES)
    online, offline, new = item_prop("online"), "String.IsEmpty(ListItem.Property(online))", item_prop("new")

    def item(name, detail, icon_color, condition=None, scroll=False, on_focus=False):
        return [image(26, 22, 52, 52, "$INFO[ListItem.Icon]", icon_color, condition),
                label(100, 8, 640, 44, "$INFO[ListItem.Label]", "font13", name, condition, scroll=scroll),
                label(100, 50, 640, 36, "$INFO[ListItem.Label2]", "font12", detail, condition),
                label(770, 8, 310, 44, "$INFO[ListItem.Property(address)]", "font12", detail, condition),
                image(772, 60, 16, 16, "dot.png", GREEN, both(condition, online)),
                label(798, 50, 290, 36, "$INFO[ListItem.Property(seen)]", "font12", detail, both(condition, online)),
                label(770, 50, 318, 36, "$INFO[ListItem.Property(seen)]", "font12", detail, both(condition, offline)),
                *badge(1100, 30, both(condition, new), ON_FOCUS if on_focus else ACCENT, FOCUS if on_focus else ON_FOCUS)]

    return f"""<control type="list" id="{DEVICES}">
  <left>612</left>
  <top>226</top>
  <width>1240</width>
  <height>800</height>
  <onup>noop</onup>
  <ondown>noop</ondown>
  <onleft>{FILTERS}</onleft>
  <onright>noop</onright>
  <scrolltime>120</scrolltime>
  <itemlayout height="100">
{join(*item(TEXT, TEXT2, TEXT2), spaces=4)}
  </itemlayout>
  <focusedlayout height="100">
{join(panel(0, 2, 1240, 96, FOCUS, focus), panel(0, 2, 1240, 96, RAISED, "!" + focus),
      *item(ON_FOCUS, ON_FOCUS2, ON_FOCUS, focus, True, True), *item(TEXT, TEXT2, TEXT2, "!" + focus), spaces=4)}
  </focusedlayout>
</control>"""


def main_screen():
    return join(
        image(0, 0, 1920, 1080, "white.png", BG),
        image(56, 30, 56, 56, "logo.png"),
        label(128, 28, 900, 60, f"$ADDON[{ADDON_ID} 30000]", "font32_title", TEXT),
        label(1360, 28, 500, 60, "$INFO[System.Time]", "font32_title", TEXT2, align="right"),
        "<!-- Filters, the network of this device and the buttons -->",
        panel(40, 110, 520, 930, SURFACE),
        filters(),
        *network_card(),
        button(KNOWN_BUTTON, 876, (FILTERS, SCAN_BUTTON, DEVICES), "String.IsEqual(Window.Property(has_new),true)")
        .replace(f"$ADDON[{ADDON_ID} 30020]", f"$ADDON[{ADDON_ID} 30022]"),
        button(SCAN_BUTTON, 956, (KNOWN_BUTTON, "noop", DEVICES)),
        "<!-- The devices of the filter, with its title, the counts and a bar while a search runs -->",
        panel(580, 110, 1300, 930, SURFACE),
        label(612, 114, 1240, 56, prop("title"), "font32_title", TEXT),
        label(612, 166, 1240, 32, prop("subtitle"), "font12", TEXT2),
        image(604, 206, 1252, 2, "white.png", RAISED),
        progress(),
        device_list(),
        label(612, 380, 1240, 200, prop("empty"), "font13", TEXT2, "!String.IsEmpty(Window.Property(empty))",
              align="center", wrap=True),
        spaces=0)


def device_screen():
    """A device: its icon, name, kind, maker and state, its details on the left and a button for each option on the
    right."""
    left, top, width, height = 260, 150, 1400, 780
    inner = 760

    def option(control_id, string_id, color=TEXT, condition=None):
        return f"""<control type="button" id="{control_id}">
  <width>500</width>
  <height>80</height>
  <font>font13</font>
  <aligny>center</aligny>
  <textoffsetx>32</textoffsetx>
  <textcolor>{color}</textcolor>
  <focusedcolor>{ON_FOCUS}</focusedcolor>
  <texturefocus border="16" colordiffuse="{FOCUS}">panel.png</texturefocus>
  <texturenofocus border="16" colordiffuse="{RAISED}">panel.png</texturenofocus>
  <label>$ADDON[{ADDON_ID} {string_id}]</label>{skin.visible(condition)}
</control>"""

    row = lambda y, title_id, value: [
        label(left + 40, y, 330, 54, f"$ADDON[{ADDON_ID} {title_id}]", "font13", TEXT2),
        label(left + 380, y, inner - 330, 54, prop(value), "font13", TEXT)]
    rows = [row(top + 166 + index * 54, title_id, value) for index, (title_id, value) in enumerate(
        ((30070, "maker"), (30076, "model"), (30071, "address"), (30072, "mac"), (30073, "first_seen"),
         (30074, "last_seen"), (30075, "latency")))]
    options = f"""<control type="grouplist" id="{OPTIONS}">
  <left>{left + 860}</left>
  <top>{top + 166}</top>
  <width>500</width>
  <height>{5 * 88}</height>
  <itemgap>8</itemgap>
  <orientation>vertical</orientation>
  <onleft>noop</onleft>
  <onright>noop</onright>
{join(option(RENAME_OPTION, 30090), option(KNOWN_OPTION, 30091), option(TEST_OPTION, 30093),
      option(WAKE_OPTION, 30094, condition="String.IsEqual(Window.Property(can_wake),true)"),
      option(FORGET_OPTION, 30095, DANGER), spaces=2)}
</control>"""
    services = f"""<control type="textbox">
  <left>{left + 40}</left>
  <top>{top + 600}</top>
  <width>{inner}</width>
  <height>140</height>
  <font>font13</font>
  <textcolor>{TEXT}</textcolor>
  <label>{prop("services")}</label>
</control>"""
    controls = join(
        image(0, 0, 1920, 1080, "white.png", "D9000000"),
        panel(left, top, width, height, SURFACE),
        image(left + 40, top + 44, 64, 64, prop("icon"), TEXT),
        label(left + 128, top + 30, 1000, 60, prop("name"), "font32_title", TEXT),
        label(left + 128, top + 86, 1000, 36, prop("detail"), "font12", TEXT2),
        *badge(left + width - 152, top + 40, "String.IsEqual(Window.Property(new),true)", ACCENT, ON_FOCUS),
        image(left + 30, top + 150, width - 60, 2, "white.png", RAISED),
        *[control for pair in rows for control in pair],
        label(left + 40, top + 556, 400, 44, f"$ADDON[{ADDON_ID} 30077]", "font13", TEXT2),
        services,
        image(left + 830, top + 166, 2, 574, "white.png", RAISED),
        options, spaces=0)
    return window("Modal of a device, opened from the list of devices.", OPTIONS, controls, always=True)


def main():
    skin.ADDON_ID, skin.GENERATOR = ADDON_ID, "generate_easy_network_skin.py"
    folder = skin.skin_folder(ADDON_ID)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "script-easy-network-main.xml"), "w") as output:
        output.write(window("Main screen: the filters and the network of this device on the left, the devices on the "
                            "right.", FILTERS, main_screen()))
    with open(os.path.join(folder, "script-easy-network-device.xml"), "w") as output:
        output.write(device_screen())


if __name__ == "__main__":
    main()
