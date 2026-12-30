"""What the windows and the service of Easy Music share: its strings, notifications, and the settings of Kodi."""

import json
import os

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import airplay

ADDON = xbmcaddon.Addon("script.easy.music")
TITLE = ADDON.getAddonInfo("name")
PATH = ADDON.getAddonInfo("path")
MEDIA = os.path.join(PATH, "resources", "skins", "default", "media")
HOME = xbmcgui.Window(10000)
# The window of Kodi that shows the music that plays, which Kodi opens when AirPlay starts.
VISUALISATION = 12006


def text(string_id, *arguments):
    return ADDON.getLocalizedString(string_id).format(*arguments)


def notify(message, icon=None):
    xbmcgui.Dialog().notification(TITLE, message, icon or ADDON.getAddonInfo("icon"), 3000)


def rpc(method, **params):
    request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    return json.loads(xbmc.executeJSONRPC(json.dumps(request))).get("result") or {}


def setting(name):
    """A setting of Kodi, such as services.airplay."""
    return rpc("Settings.GetSettingValue", setting=name).get("value")


def set_setting(name, value):
    return rpc("Settings.SetSettingValue", setting=name, value=value) is True


def playing_path():
    """The path of what plays, or "" when nothing does."""
    player = xbmc.Player()
    try:
        return player.getPlayingFile() if player.isPlaying() else ""
    except RuntimeError:
        return ""


def log(message):
    xbmc.log("[script.easy.music] " + message, xbmc.LOGINFO)


class AirPlayCover:
    """The cover of the song that comes by AirPlay, as a copy with a name of its own, so windows load each new cover
    (see airplay.copy_cover). current() looks at the file of Kodi and copies it only when it changed."""

    FOLDER = "special://temp/easy-music-airplay"

    def __init__(self):
        self.seen, self.path = None, ""

    def current(self):
        art = xbmc.getInfoLabel("Player.Art(thumb)")
        source = xbmcvfs.translatePath(art) if art else ""
        try:
            info = os.stat(source)
            signature = (source, info.st_mtime, info.st_size)
        except OSError:
            signature = None
        if signature != self.seen:
            self.seen = signature
            self.path = airplay.copy_cover(source, xbmcvfs.translatePath(self.FOLDER)) if signature else ""
        return self.path
