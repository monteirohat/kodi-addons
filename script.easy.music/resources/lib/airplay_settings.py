"""The settings of AirPlay, in a list: what plays now, the receiver of Kodi on or off, its name, whether the phone's
volume sets the volume, what Easy Music does when AirPlay starts and ends, and how to play from an iPhone.

The receiver, its name and the volume are settings of Kodi (services.airplay, services.devicename and
services.airplayvolumecontrol); the others are settings of Easy Music, read by its service."""

import os
import time

import xbmc
import xbmcgui

from resources.lib import airplay, kodi
from resources.lib.kodi import ADDON, TITLE, text


def on_off(value):
    return text(30067) if value else text(30068)


def item(label, detail, icon="airplay.png"):
    entry = xbmcgui.ListItem(label, detail)
    entry.setArt({"icon": os.path.join(kodi.MEDIA, icon)})
    return entry


def restart_receiver():
    """Turn the AirPlay receiver of Kodi off and on, so it announces itself again with its name and address."""
    kodi.set_setting("services.airplay", False)
    time.sleep(1)
    return kodi.set_setting("services.airplay", True)


def menu(from_screen=False):
    """The list of settings, until Back. from_screen: opened from the screen of AirPlay, which needs no entry for itself."""
    while True:
        enabled = bool(kodi.setting("services.airplay"))
        name = kodi.setting("services.devicename") or "Kodi"
        phone_volume = bool(kodi.setting("services.airplayvolumecontrol"))
        playing = airplay.is_airplay(kodi.playing_path())
        options = []
        if playing and not from_screen:
            options.append(("screen", item(text(30074), xbmc.getInfoLabel("MusicPlayer.Title"), "note.png")))
        options += [
            ("enabled", item(text(30064), on_off(enabled))),
            ("name", item(text(30065), name)),
            ("volume", item(text(30066), on_off(phone_volume))),
            ("volume_back", item(text(30062), on_off(ADDON.getSettingBool("airplay_volume_back")))),
            ("open", item(text(30061), on_off(ADDON.getSettingBool("airplay_screen")))),
            ("help", item(text(30069), text(30090, name))),
        ]
        choice = xbmcgui.Dialog().select(text(30060), [entry for _, entry in options], useDetails=True)
        if choice < 0:
            return
        key = options[choice][0]
        if key == "screen":
            from resources.lib import nowplaying
            nowplaying.show()
            return
        if key == "enabled":
            toggle_receiver(enabled, name)
        elif key == "name":
            rename(name, enabled)
        elif key == "volume":
            kodi.set_setting("services.airplayvolumecontrol", not phone_volume)
            if phone_volume:
                xbmcgui.Dialog().ok(TITLE, text(30084))
        elif key == "volume_back":
            ADDON.setSettingBool("airplay_volume_back", not ADDON.getSettingBool("airplay_volume_back"))
        elif key == "open":
            ADDON.setSettingBool("airplay_screen", not ADDON.getSettingBool("airplay_screen"))
        elif key == "help":
            xbmcgui.Dialog().textviewer(text(30069), text(30083, name))


def toggle_receiver(enabled, name):
    if enabled:
        if airplay.is_airplay(kodi.playing_path()) and not xbmcgui.Dialog().yesno(
                TITLE, text(30080, name), nolabel=text(30036), yeslabel=text(30081)):
            return
        kodi.set_setting("services.airplay", False)
        kodi.notify(text(30079))
        return
    # AirPlay needs Zeroconf, which announces the services of Kodi on the network.
    if not kodi.setting("services.zeroconf"):
        kodi.set_setting("services.zeroconf", True)
    if kodi.set_setting("services.airplay", True):
        kodi.notify(text(30082, name))


def rename(name, enabled):
    """Change the name of this device in Kodi, which phones show in AirPlay, after explaining what else uses it."""
    if not xbmcgui.Dialog().yesno(TITLE, text(30075, name), nolabel=text(30036), yeslabel=text(30076)):
        return
    new = xbmcgui.Dialog().input(text(30077), name).strip()
    if not new or new == name:
        return
    kodi.set_setting("services.devicename", new)
    # Kodi announces AirPlay with the new name only when the receiver starts again.
    if enabled and not airplay.is_airplay(kodi.playing_path()):
        restart_receiver()
    xbmcgui.Dialog().ok(TITLE, text(30078, new))
