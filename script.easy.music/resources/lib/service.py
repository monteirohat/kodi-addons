"""Easy Music in the background, for AirPlay.

- When music starts to come by AirPlay, it leaves the visualisation that Kodi opens and shows the screen of Easy Music,
  with the name of the phone that sends it.
- When AirPlay ends, it gives the TV the volume it had before, since the phone's volume sets the volume of Kodi.
- When Kodi starts before the network, as on Wi-Fi, its AirPlay receiver answers phones with a made-up address and
  iPhones cannot play to it. Once the network is up, and every few minutes, it asks the receiver for its address and
  starts the receiver again when it is wrong.
"""

import json
import threading
import time

import xbmc
import xbmcgui

from resources.lib import airplay, kodi
from resources.lib.kodi import ADDON, HOME

TICK = 1
# Seconds between checks of the receiver: while the network is not up yet, after a restart, and afterwards.
CHECK_SOON, CHECK_AFTER_RESTART, CHECK_LATER = 15, 20, 300
# Restarts of the receiver in a row before waiting for the next regular check, so a broken network does not loop.
MAX_RESTARTS = 3
# Seconds to wait for the visualisation that Kodi opens when AirPlay starts.
VISUALISATION_WAIT = 8


class Service(xbmc.Monitor):
    def __init__(self):
        super().__init__()
        self.volumes = [(time.time() - 60, self.volume())]
        self.session = None
        self.playing = False
        self.next_check = time.time() + CHECK_SOON
        self.restarts = 0

    @staticmethod
    def volume():
        return kodi.rpc("Application.GetProperties", properties=["volume"]).get("volume")

    def onNotification(self, sender, method, data):
        if method != "Application.OnVolumeChanged" or self.session:
            return
        # While a phone is connected to the receiver, the changes come from it.
        if airplay.sender_address():
            return
        try:
            volume = json.loads(data).get("volume")
        except ValueError:
            return
        if volume is not None:
            self.volumes = (self.volumes + [(time.time(), volume)])[-20:]

    def run(self):
        kodi.log("Service started")
        HOME.clearProperty(airplay.SENDER_PROPERTY)
        while not self.abortRequested():
            plays = airplay.is_airplay(kodi.playing_path())
            if plays and not self.playing:
                # The music starts to come: a new session, or the same one after the player of Kodi stopped.
                if not self.session:
                    self.started()
                if ADDON.getSettingBool("airplay_screen"):
                    threading.Thread(target=self.show, daemon=True).start()
            self.playing = plays
            if not plays and self.session and not airplay.sender_address():
                # A pause on the phone keeps the connection: the session ends when the phone leaves.
                self.ended()
            elif not plays and not self.session and time.time() >= self.next_check:
                self.check_receiver()
            if self.waitForAbort(TICK):
                break
        HOME.clearProperty(airplay.SENDER_PROPERTY)

    # The session

    def started(self):
        now = time.time()
        self.session = {"volume": airplay.volume_before(self.volumes, now)}
        kodi.log("AirPlay started, the volume of Kodi before it was %s" % self.session["volume"])
        threading.Thread(target=self.find_sender, daemon=True).start()

    def find_sender(self):
        name = airplay.sender_name(airplay.sender_address())
        if name and self.session is not None:
            HOME.setProperty(airplay.SENDER_PROPERTY, name)

    def show(self):
        """Leave the visualisation that Kodi opens as the music starts, then open the screen of Easy Music."""
        from resources.lib import nowplaying
        deadline = time.time() + VISUALISATION_WAIT
        while time.time() < deadline and xbmcgui.getCurrentWindowId() != kodi.VISUALISATION:
            if self.waitForAbort(0.2):
                return
        if nowplaying.is_open():
            return
        if xbmcgui.getCurrentWindowId() == kodi.VISUALISATION:
            xbmc.executebuiltin("Action(Back)")
            deadline = time.time() + 3
            while time.time() < deadline and xbmcgui.getCurrentWindowId() == kodi.VISUALISATION:
                if self.waitForAbort(0.1):
                    return
        xbmc.executebuiltin("RunScript(script.easy.music,nowplaying)")

    def ended(self):
        before, self.session = self.session.get("volume"), None
        HOME.clearProperty(airplay.SENDER_PROPERTY)
        now = self.volume()
        kodi.log("AirPlay ended, the volume of Kodi is %s" % now)
        if before is not None and now != before and ADDON.getSettingBool("airplay_volume_back") \
                and kodi.setting("services.airplayvolumecontrol"):
            kodi.rpc("Application.SetVolume", volume=before)
            kodi.log("Volume of Kodi back to %s" % before)
        self.volumes = [(time.time() - 60, self.volume())]
        self.next_check = time.time() + CHECK_SOON

    # The receiver

    def check_receiver(self):
        self.next_check = time.time() + CHECK_LATER
        if not ADDON.getSettingBool("airplay_repair") or not kodi.setting("services.airplay"):
            return
        own = airplay.own_addresses()
        if own is None:
            # Not Linux: nothing to compare with.
            self.next_check = float("inf")
            return
        if not own:
            # The network is not up yet.
            self.next_check = time.time() + CHECK_SOON
            return
        if airplay.sender_address():
            return
        signed = airplay.signed_address()
        if not airplay.receiver_needs_restart(signed, own):
            self.restarts = 0
            return
        if self.restarts >= MAX_RESTARTS:
            self.restarts = 0
            return
        self.restarts += 1
        kodi.log("The AirPlay receiver of Kodi signs with %s, not an address of this device (%s): starting it again"
                 % (signed, ", ".join(sorted(own))))
        kodi.set_setting("services.airplay", False)
        if self.waitForAbort(1):
            return
        kodi.set_setting("services.airplay", True)
        self.next_check = time.time() + CHECK_AFTER_RESTART


def run():
    Service().run()
