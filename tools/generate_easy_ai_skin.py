"""Generate the Easy AI window layout with the palette and parts shared with Easy Channel, Easy Movie and Easy Connect."""

import os

import generate_m3u_channels_skin as skin
from generate_m3u_channels_skin import (ACCENT, BG, DANGER, FOCUS, ON_FOCUS, ON_FOCUS2, RAISED, SURFACE, TEXT, TEXT2, has,
                                        image, join, label, panel, textbox, window)


ADDON_ID = "script.easy.ai"
section = lambda name: f"String.IsEqual(Window.Property(section),{name})"
POWER_BUTTON, KEY_BUTTON, NEW_KEY_BUTTON, PORT_BUTTON, ADDON_TOOLS_BUTTON = 210, 501, 502, 503, 504
DETAILS, TOOLS, CALLS = 300, 400, 450
CHAT, ASK_BUTTON, STOP_BUTTON, NEW_CHAT_BUTTON, CHOOSE_BUTTON = 600, 601, 602, 603, 604
PHONE_BUTTON, CLOSE_PHONE_BUTTON = 605, 606
AGENTS, UPDATE_BUTTON, SIGN_OUT_BUTTON, CHECK_BUTTON = 700, 701, 702, 703
TYPE_CODE_BUTTON, CANCEL_SIGN_IN_BUTTON = 711, 712
SIRI_BUTTON, CLOSE_SIRI_BUTTON = 721, 722
SECTION_COUNT = 7
CHAT_ROW, CHAT_ROWS = 52, 13
signing = "!String.IsEmpty(Window.Property(signin))"
siri_shown = "!String.IsEmpty(Window.Property(siri))"
phone_shown = "!String.IsEmpty(Window.Property(phone))"
phone_hidden = "String.IsEmpty(Window.Property(phone))"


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


def item_list(control_id, condition, bottom_button=None, icons=False, height=None):
    """Rows with a name, a line under it and a value on the right. A row whose property header is true names a group
    instead, as the add-on that offers the tools under it."""
    focus = has(control_id)
    header = "String.IsEqual(ListItem.Property(header),true)"
    text_left = 100 if icons else 32

    def item(name, detail, icon_color, condition=None, scroll=False):
        row = skin.both(condition, "!" + header)
        found = [label(text_left, 8, 900 - text_left, 44, "$INFO[ListItem.Label]", "font13", name, row, scroll=scroll),
                 label(text_left, 50, 900 - text_left, 36, "$INFO[ListItem.Label2]", "font12", detail, row, scroll=scroll),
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
  <height>{height or (700 if bottom_button else 800)}</height>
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


def chat_section(shown, left=612, width=1240, back=200):
    """The conversation, a line a row: what was asked, on the right, with where it came from (Siri or Phone) on the
    left; the steps, with an icon of how they went; the answers; and what went wrong. Buttons to ask, stop, start
    again, choose the assistant and open the conversation on a phone, across its width; while the QR code of the phone
    shows, it shows instead, with Close. Left goes back to the control back. The lines are wrapped by gui.py, in as
    many letters as the width holds."""
    listed = skin.both(shown, phone_hidden)
    showing = skin.both(shown, phone_shown)
    focus = has(CHAT)
    kind = lambda name: f"String.IsEqual(ListItem.Property(kind),{name})"
    inner = width - 64

    def texts(colors, condition=None):
        user, answer, step, error, note, tag = colors
        both = skin.both
        return [label(32, 0, inner, CHAT_ROW, "$INFO[ListItem.Label]", "font13", user, both(condition, kind("user")),
                      align="right"),
                label(32, 0, 200, CHAT_ROW, "$INFO[ListItem.Label2]", "font12", tag, both(condition, kind("user"))),
                label(32, 0, inner, CHAT_ROW, "$INFO[ListItem.Label]", "font13", answer, both(condition, kind("answer"))),
                image(32, 10, 32, 32, "$INFO[ListItem.Icon]", step, both(condition, kind("step"))),
                label(80, 0, inner - 48, CHAT_ROW, "$INFO[ListItem.Label]", "font12", step, both(condition, kind("step"))),
                label(32, 0, inner, CHAT_ROW, "$INFO[ListItem.Label]", "font13", error, both(condition, kind("error"))),
                label(32, 0, inner, CHAT_ROW, "$INFO[ListItem.Label]", "font13", note, both(condition, kind("note")))]

    plain = (ACCENT, TEXT, TEXT2, DANGER, TEXT2, TEXT2)
    lighted = (ON_FOCUS, ON_FOCUS, ON_FOCUS2, ON_FOCUS, ON_FOCUS2, ON_FOCUS2)
    chat = f"""<control type="list" id="{CHAT}">
  <left>{left}</left>
  <top>236</top>
  <width>{width}</width>
  <height>{CHAT_ROW * CHAT_ROWS}</height>
  <onup>noop</onup>
  <ondown>{ASK_BUTTON}</ondown>
  <onleft>{back}</onleft>
  <onright>noop</onright>
  <scrolltime>120</scrolltime>
  <itemlayout height="{CHAT_ROW}">
{join(*texts(plain), spaces=4)}
  </itemlayout>
  <focusedlayout height="{CHAT_ROW}">
{join(panel(0, 1, width, CHAT_ROW - 2, FOCUS, focus), *texts(lighted, focus), *texts(plain, "!" + focus), spaces=4)}
  </focusedlayout>{skin.visible(listed)}
</control>"""
    gap = 16
    ids = [ASK_BUTTON, STOP_BUTTON, NEW_CHAT_BUTTON, CHOOSE_BUTTON, PHONE_BUTTON]
    # Across the screen the buttons are alike; in the window, as wide as their words need, as "Nova conversa" and
    # "Escolher assistente".
    weights = (1, 1, 1, 1, 1) if width > 1500 else (6, 5, 7, 9, 6)
    room = width - gap * (len(ids) - 1)
    sizes = [room * weight // sum(weights) for weight in weights]
    sizes[-1] += room - sum(sizes)
    lefts = [left + sum(sizes[:index]) + gap * index for index in range(len(ids))]
    last = len(ids) - 1
    buttons = [button(control, lefts[index], sizes[index], 956,
                      (CHAT, "noop", back if index == 0 else ids[index - 1], ids[index + 1] if index < last else "noop"),
                      listed) for index, control in enumerate(ids)]
    return [chat,
            label(left, 380, width, 300, "$INFO[Window.Property(chat_empty)]", "font13", TEXT2,
                  skin.both(listed, "!String.IsEmpty(Window.Property(chat_empty))"), align="center", wrap=True),
            *buttons,
            *qr_panel(showing, "phone", left, width),
            button(CLOSE_PHONE_BUTTON, left, 392, 956, ("noop", "noop", back, "noop"), showing)]


def qr_panel(condition, prefix, left=612, width=1240):
    """A QR code on white, on the left, with a title, what to do and a large code on the right, and a line under them
    with how it goes."""
    right = left + 478
    return [panel(left, 236, 440, 440, "FFFFFFFF", condition),
            image(left + 10, 246, 420, 420, f"$INFO[Window.Property({prefix}_qr)]", None, condition, keep=True),
            label(right, 236, width - 478, 50, f"$INFO[Window.Property({prefix}_title)]", "font13", ACCENT, condition),
            textbox(right, 296, width - 478, 300, f"$INFO[Window.Property({prefix}_steps)]", "font12", TEXT, condition),
            label(right, 606, width - 478, 70, f"$INFO[Window.Property({prefix}_code)]", "font32_title", TEXT, condition),
            textbox(left, 700, width, 230, f"$INFO[Window.Property({prefix}_status)]", "font12", TEXT2, condition)]


def assistants_section():
    """Claude Code, Codex and Antigravity: each with its account, the plans of its maker and its state; OK on one
    installs it, signs in or uses it. Buttons to update, sign out and check again. While one signs in, the QR code of
    its page, with what to do, instead."""
    shown = section("assistants")
    listed = f"{shown} + !{signing}"
    sign_in = f"{shown} + {signing}"
    typing = f"{sign_in} + String.IsEqual(Window.Property(signin_typing),true)"
    return [item_list(AGENTS, listed, UPDATE_BUTTON, icons=True, height=300),
            textbox(612, 560, 1240, 370, "$INFO[Window.Property(assistants_note)]", "font12", TEXT2, listed),
            button(UPDATE_BUTTON, 612, 392, 956, (AGENTS, "noop", 200, SIGN_OUT_BUTTON), listed),
            button(SIGN_OUT_BUTTON, 1036, 392, 956, (AGENTS, "noop", UPDATE_BUTTON, CHECK_BUTTON), listed),
            button(CHECK_BUTTON, 1460, 392, 956, (AGENTS, "noop", SIGN_OUT_BUTTON, "noop"), listed),
            *qr_panel(sign_in, "signin"),
            button(TYPE_CODE_BUTTON, 612, 392, 956, ("noop", "noop", 200, CANCEL_SIGN_IN_BUTTON), typing),
            button(CANCEL_SIGN_IN_BUTTON, 1036, 392, 956, ("noop", "noop", TYPE_CODE_BUTTON, "noop"), sign_in)]


def siri_section():
    """How to ask the TV by voice with Siri, and the button that shows the QR code of the page that sets it up, or
    that QR code."""
    shown = section("siri")
    hidden = f"{shown} + !{siri_shown}"
    showing = f"{shown} + {siri_shown}"
    return [textbox(612, 236, 1240, 690, "$INFO[Window.Property(siri_help)]", "font13", TEXT, hidden),
            button(SIRI_BUTTON, 612, 600, 956, ("noop", "noop", 200, "noop"), hidden),
            *qr_panel(showing, "siri"),
            button(CLOSE_SIRI_BUTTON, 612, 392, 956, ("noop", "noop", 200, "noop"), showing)]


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
        "<!-- The conversation with the assistant -->",
        *chat_section(section("chat")),
        "<!-- The assistants: install, sign in, update, sign out -->",
        *assistants_section(),
        "<!-- Siri on an iPhone -->",
        *siri_section(),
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


def chat_screen():
    """The conversation alone, as the home screen of the Monteiro skin opens it: the header and the panel of the main
    screen, with the conversation across the whole panel."""
    left, width = 72, 1776
    return join(
        image(0, 0, 1920, 1080, "white.png", BG),
        image(56, 30, 56, 56, "logo.png"),
        label(128, 28, 900, 60, f"$ADDON[{ADDON_ID} 30000]", "font32_title", TEXT),
        label(1360, 28, 500, 60, "$INFO[System.Time]", "font32_title", TEXT2, align="right"),
        panel(40, 110, 1840, 930, SURFACE),
        label(left, 114, width, 56, "$INFO[Window.Property(title)]", "font32_title", TEXT),
        label(left, 166, width, 32, "$INFO[Window.Property(subtitle)]", "font12", TEXT2),
        image(left - 8, 206, width + 12, 2, "white.png", RAISED),
        *chat_section(None, left, width, "noop"),
        spaces=0)


def main():
    skin.ADDON_ID, skin.GENERATOR = ADDON_ID, "generate_easy_ai_skin.py"
    folder = skin.skin_folder(ADDON_ID)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "script-easy-ai-main.xml"), "w") as output:
        output.write(window("Main screen: the sections and the switch of the assistant on the left; on the right the "
                            "conversation with the assistant, the assistants, Siri, the status, tools, last calls or "
                            "how to connect it.", 200, main_screen()))
    with open(os.path.join(folder, "script-easy-ai-chat.xml"), "w") as output:
        output.write(window("The conversation with the assistant alone, which RunScript(script.easy.ai,chat) opens, as "
                            "the home screen of the Monteiro skin does.", ASK_BUTTON, chat_screen()))


if __name__ == "__main__":
    main()
