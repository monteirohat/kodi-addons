"""Lets Kodi draw the playing channel inside the preview of the channel list.

On Linux boxes such as the Raspberry Pi, Kodi shows video on a layer of its own under the interface. When the screen has
more pixels than the interface, as a 4K screen with an interface of 1080 lines, Kodi 21 keeps that layer at full screen,
and the preview shows a piece of the video. Drawn with the interface, by the setting "PRIME Render Method", the video
fits the preview. Films in 4K look better on the layer, so the setting is changed only while Easy Channel is open.
"""

import json
import os

import xbmc

from resources.lib import storage


SETTING = "videoplayer.useprimerenderer"
LAYER, WITH_INTERFACE = 0, 1
# Lines of the interface where Kodi limits it.
INTERFACE_HEIGHT = 1080
# Exists while the setting is changed, so it is put back even when Kodi ends without closing Easy Channel.
MARKER = os.path.join(storage.PROFILE, "renderer.json")


def call(method, **parameters):
    request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": parameters}
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(request))).get("result")
    except ValueError:
        return None


def current():
    """Value of the setting. None where Kodi does not have it."""
    result = call("Settings.GetSettingValue", setting=SETTING)
    return result.get("value") if isinstance(result, dict) else None


def needed():
    if not xbmc.getCondVisibility("System.Platform.Linux"):
        return False
    try:
        height = int(xbmc.getInfoLabel("System.ScreenHeight").replace(",", "").replace(".", ""))
    except ValueError:
        return False
    return height > INTERFACE_HEIGHT


def prepare():
    """Draw the channels opened from now on with the interface, where the preview needs it."""
    if needed() and current() == LAYER:
        storage.write_json(MARKER, {"value": LAYER})
        call("Settings.SetSettingValue", setting=SETTING, value=WITH_INTERFACE)


def restore():
    """Put the setting back, if prepare changed it. One that the user changed meanwhile is kept."""
    if not os.path.exists(MARKER):
        return
    if current() == WITH_INTERFACE:
        call("Settings.SetSettingValue", setting=SETTING, value=LAYER)
    os.unlink(MARKER)
