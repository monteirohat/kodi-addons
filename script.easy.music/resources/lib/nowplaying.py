"""The screen of the music that comes from a phone by AirPlay: its cover, title, artist and album, the phone that sends
it, its progress, and buttons for previous, play and pause, next and the settings of AirPlay.

Kodi passes pause, previous and next on to the phone, through the remote control service the phone announces. What the
screen shows comes from airplay.Song. The screen closes by itself a few seconds after the phone leaves."""

import threading
import time

import xbmc
import xbmcgui

from resources.lib import airplay, kodi
from resources.lib.kodi import HOME, text

PREVIOUS, PLAY, NEXT, SETTINGS = 701, 702, 703, 704
ACTION_BACK = (10, 92)
OPEN, SENDER = airplay.SCREEN_PROPERTY, airplay.SENDER_PROPERTY
# Seconds after the phone leaves before the screen closes.
END_DELAY = 4
TICK = 0.5


def is_open():
    try:
        return time.time() - float(HOME.getProperty(OPEN) or 0) < 3
    except ValueError:
        return False


def airplay_plays():
    return airplay.is_airplay(kodi.playing_path())


class NowPlaying(xbmcgui.WindowXMLDialog):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started = False
        self.stopped = threading.Event()
        self.cover = kodi.AirPlayCover()
        self.song = airplay.Song()

    def onInit(self):
        # Also called when a dialog over the screen closes.
        if self.started:
            return
        self.started = True
        HOME.setProperty(OPEN, str(time.time()))
        self.show_song()
        threading.Thread(target=self.watch, daemon=True).start()
        self.setFocusId(PLAY)

    def show_song(self, plays=None):
        """The phone that sends the music and the song, as airplay.Song sees it."""
        plays = airplay_plays() if plays is None else plays
        label = xbmc.getInfoLabel
        values = self.song.update(plays, xbmc.getCondVisibility("Player.Paused"), label("MusicPlayer.Title"),
                                  label("MusicPlayer.Artist"), label("MusicPlayer.Album"), label("MusicPlayer.Time"),
                                  self.cover.current() if plays else "", time.time())
        name = HOME.getProperty(SENDER)
        values["source"] = text(30070, name) if name else text(30060)
        for key, value in values.items():
            if self.getProperty(key) != value:
                self.setProperty(key, value)

    def watch(self):
        monitor = xbmc.Monitor()
        gone = 0
        while not self.stopped.is_set() and not monitor.abortRequested():
            HOME.setProperty(OPEN, str(time.time()))
            plays = airplay_plays()
            # While the phone is connected the screen stays, even when the player of Kodi stops during a pause.
            gone = 0 if plays or airplay.sender_address() else gone + TICK
            if gone >= END_DELAY:
                self.close()
                break
            self.show_song(plays)
            monitor.waitForAbort(TICK)

    def onClick(self, control_id):
        if control_id == PREVIOUS:
            xbmc.executebuiltin("PlayerControl(Previous)")
        elif control_id == PLAY:
            xbmc.executebuiltin("PlayerControl(Play)")
            if self.song.stalled:
                # The phone paused by itself and the player of Kodi goes on: pausing and resuming it makes Kodi tell
                # the phone to play.
                xbmc.sleep(300)
                xbmc.executebuiltin("PlayerControl(Play)")
        elif control_id == NEXT:
            xbmc.executebuiltin("PlayerControl(Next)")
        elif control_id == SETTINGS:
            from resources.lib import airplay_settings
            airplay_settings.menu(from_screen=True)

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.close()

    def close(self):
        self.stopped.set()
        HOME.clearProperty(OPEN)
        super().close()


def show():
    """Open the screen, unless it is open already. Afterwards, leave the visualisation that Kodi opened under it."""
    if is_open():
        return
    window = NowPlaying("script-easy-music-nowplaying.xml", kodi.PATH, "default", "1080i")
    window.doModal()
    del window
    if xbmcgui.getCurrentWindowId() == kodi.VISUALISATION and airplay_plays():
        xbmc.executebuiltin("Action(Back)")
