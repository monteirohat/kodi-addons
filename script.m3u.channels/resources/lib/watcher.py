"""Plays channels, reports the ones that fail to open or stop right after starting, and opens again the ones that
stand still.

Kodi's own reader stops for the whole of a break when the stream changes to another program and back, as channels
with advertising spliced in do. A channel that stands still is opened again, which joins it where it is now.

InputStream Adaptive plays through most of those breaks and opens a channel sooner, so it reads the HLS channels when
it is installed. At some breaks it loses the picture for good, and the channel is opened again. A channel that it
does not play is tried with it once more, and then opened with Kodi's own reader, which takes long to open a channel.

Some servers end the stream of a channel every now and then. A live channel that ends by itself is opened again.
"""

import threading
import time
from urllib.parse import quote

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib import m3u, probe


OPEN_TIMEOUT = 120
# A live channel that ends on its own this soon after starting is treated as broken.
EARLY_END = 60
# A channel still opening after this many seconds is checked, so a dead server does not keep Kodi waiting.
CHECK_AFTER = 15
CHECK_TIMEOUT = 8
# Seconds Kodi waits to connect to a stream server. Kodi's default keeps a dead server busy for over a minute.
CONNECT_TIMEOUT = 8
# Name given to the servers of HLS channels, unless the list gives one. Some servers of Pluto TV refuse the audio, and
# only the audio, to a player that calls itself Kodi, and the channel plays without sound.
USER_AGENT = "EasyChannel/1.3"
ADAPTIVE = "inputstream.adaptive"
# Properties with which a list chooses the reader of a channel itself, in its #KODIPROP lines.
READER_PROPERTIES = ("inputstream", "inputstreamaddon")
# Seconds to wait for Kodi's notice of a channel that failed, to close it before the channel is opened again.
NOTICE_SECONDS = 1.5
# A channel whose picture stands still for this many seconds is opened again. Shorter stops are Kodi filling its
# buffer on a slow connection, which it gets over by itself.
STALL_SECONDS = 10
# Seconds before a channel that was opened again is opened again once more, so one that does not get better is not
# opened over and over.
REOPEN_INTERVAL = 30
# Times that a channel is opened with InputStream Adaptive before Kodi's own reader is used, and the seconds between.
ADAPTIVE_TRIES = 2
RETRY_WAIT = 1
# A channel that its server ends is opened again. After this many times in a row in which it played for less than
# SHORT_PLAY seconds, it is reported as not working.
SHORT_PLAY = 10
SHORT_PLAYS = 3
# A recording, as a film in a list, is over when it ends this close to its length, and is not opened again. A live
# channel has no length, or a short one, of the part that its server keeps.
RECORDING = 300
NEAR_END = 60


def playable_url(url):
    """Stream address with a short connection timeout for HTTP streams."""
    if not url.lower().startswith(("http://", "https://")) or "connection-timeout=" in url:
        return url
    return url + ("&" if "|" in url else "|") + "connection-timeout=" + str(CONNECT_TIMEOUT)


def is_hls(channel):
    """Whether a channel is an HLS stream over HTTP whose list does not choose a reader. InputStream Adaptive can
    read these."""
    address = m3u.base_url(channel["url"]).lower()
    return (address.startswith(("http://", "https://")) and ".m3u8" in address
            and not any(channel["properties"].get(name) for name in READER_PROPERTIES))


def with_user_agent(url):
    """Stream address with Easy Channel's name among its headers, unless the list gives another."""
    address, _, headers = url.partition("|")
    if any(header.lower().startswith("user-agent=") for header in headers.split("&")):
        return url
    return address.strip() + "|" + (headers + "&" if headers else "") + "User-Agent=" + quote(USER_AGENT, safe="")


def adaptive_enabled():
    """Whether the setting asks for InputStream Adaptive and it is installed and enabled."""
    return (xbmcaddon.Addon().getSettingBool("adaptive_player")
            and xbmc.getCondVisibility("System.AddonIsEnabled(%s)" % ADAPTIVE))


class Watcher(xbmc.Player):
    def __init__(self, on_failure, on_started=None):
        super().__init__()
        self.on_failure = on_failure
        # Called with the entry when its video starts, used by the TV player to update its channel bar.
        self.on_started = on_started
        self.current = None
        self.monitor = xbmc.Monitor()
        self.lock = threading.Lock()
        self.events = []
        self.watched = None
        # Set when Kodi reports that playback stopped, ended or failed.
        self.stop_seen = threading.Event()
        # Whether Easy Channel asked for the last stop, which then is not the reader giving up on the channel.
        self.stop_asked = False
        # The channel that started and plays, watched for standing still: its entry, how it was opened, the
        # position of the player and when it last moved.
        self.playing = None
        self.reopened = 0
        self.closed = False
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def onAVStarted(self):
        self.push("started")

    def onPlayBackError(self):
        self.push("error")

    def onPlayBackEnded(self):
        self.push("ended")

    def onPlayBackStopped(self):
        self.push("stopped")

    def push(self, event):
        if event != "started":
            self.stop_seen.set()
        with self.lock:
            self.events.append(event)

    def stop(self):
        self.stop_asked = True
        super().stop()

    def play_channel(self, entry, windowed=False, adaptive=None, over=False, tries=1, short_plays=0):
        """Play a channel. windowed keeps Kodi from switching to its own full screen player. adaptive tells whether
        InputStream Adaptive reads it. When None, it does for the HLS channels, while it is enabled. over opens the
        channel over the one that plays, without stopping it first, since a player that lost its picture may not
        stop when asked. tries counts the times InputStream Adaptive was given the channel, and short_plays the
        times in a row that its server ended it soon after it started."""
        channel = entry["channel"]
        if adaptive is None:
            adaptive = is_hls(channel) and adaptive_enabled()
        self.current = entry
        # A channel replaced while still opening did not fail, so it is no longer watched.
        with self.lock:
            self.watched = None
            self.playing = None
        # Stop the current channel first so its events are not mistaken for the new one. Kodi reports the stop
        # a moment after the player closes, so wait for that report. Taken for the new channel, it stopped it.
        if self.isPlaying() and not over:
            self.stop_seen.clear()
            self.stop()
            for _ in range(30):
                if self.stop_seen.is_set() or self.monitor.waitForAbort(0.1):
                    break
            self.monitor.waitForAbort(0.2)
        # InputStream Adaptive takes the address alone, and the HTTP headers of the channel in its own properties.
        named = with_user_agent(channel["url"]) if is_hls(channel) else channel["url"]
        address, _, headers = named.partition("|")
        url = address.strip() if adaptive else playable_url(named)
        with self.lock:
            self.events = []
            self.stop_asked = False
            self.watched = dict(entry, entry=entry, opened=time.time(), started=None, windowed=windowed,
                                adaptive=adaptive, over=over, tries=tries, short_plays=short_plays)
        item = xbmcgui.ListItem(channel["name"], path=url)
        item.getVideoInfoTag().setTitle(channel["name"])
        if channel["logo"]:
            item.setArt({"icon": channel["logo"], "thumb": channel["logo"]})
        if adaptive:
            item.setProperty("inputstream", ADAPTIVE)
            # The best quality, as Kodi's own reader plays. Left to adapt, a live channel whose list holds only a
            # few seconds stays at the lowest one.
            item.setProperty(ADAPTIVE + ".stream_selection_type", "fixed-res")
            if headers:
                item.setProperty(ADAPTIVE + ".manifest_headers", headers)
                item.setProperty(ADAPTIVE + ".stream_headers", headers)
        for key, value in channel["properties"].items():
            item.setProperty(key, value)
        # Skip Kodi's extra request to detect the stream type, which blocks for a long time on dead servers.
        item.setContentLookup(False)
        if ".m3u8" in m3u.base_url(channel["url"]).lower():
            item.setMimeType("application/vnd.apple.mpegurl")
        self.play(url, item, windowed)

    def is_playing(self, entry):
        """Whether this channel is the one playing now, or still opening."""
        try:
            playing = self.isPlaying() and m3u.base_url(self.getPlayingFile())
        except RuntimeError:
            return False
        return playing == m3u.base_url(entry["channel"]["url"])

    def loop(self):
        while not self.closed and not self.monitor.waitForAbort(0.5):
            with self.lock:
                events, self.events = self.events, []
                watched = self.watched
                # A channel that stopped is no longer watched for standing still.
                playing = self.playing
                if any(event != "started" for event in events):
                    self.playing = None
            if playing and "ended" in events and self.reopen_ended(playing):
                continue
            self.check_stall()
            if watched is None:
                continue
            # gave_up tells that the reader could not play the channel, and not that its server does not answer.
            failed = finished = started = gave_up = False
            for event in events:
                if event == "started":
                    watched["started"] = time.time()
                    started = True
                elif event != "error" and watched["over"] and watched["started"] is None and not self.stop_asked:
                    # The end of the player that this channel was opened over.
                    continue
                elif event == "stopped":
                    # Stopping a channel that never started usually means it was not working.
                    failed = watched["started"] is None
                    finished = True
                    # In the TV player every stop is asked by Easy Channel, so another one is Kodi giving up.
                    gave_up = failed and watched["windowed"] and not self.stop_asked
                elif event == "error":
                    failed = gave_up = True
                elif event == "ended":
                    failed = gave_up = watched["started"] is None or time.time() - watched["started"] < EARLY_END
                if failed or finished:
                    break
            if started:
                with self.lock:
                    if self.watched is watched:
                        self.playing = {"entry": watched["entry"], "windowed": watched["windowed"],
                                        "adaptive": watched["adaptive"], "position": None, "moved": time.time(),
                                        "started": time.time(), "length": 0, "short_plays": watched["short_plays"]}
            if started and self.on_started:
                self.on_started(watched)
            if watched["started"]:
                finished = finished or time.time() - watched["started"] > EARLY_END
            elif not (failed or finished):
                finished = time.time() - watched["opened"] > OPEN_TIMEOUT
                if not watched.get("checked") and time.time() - watched["opened"] > CHECK_AFTER:
                    watched["checked"] = True
                    failed = probe.check(watched["channel"]["url"], CHECK_TIMEOUT) is not None
            if failed or finished:
                with self.lock:
                    # A channel requested meanwhile replaces this one.
                    if self.watched is not watched:
                        continue
                    self.watched = None
            if failed and gave_up and watched["adaptive"] and not self.closed:
                self.fall_back(watched)
                continue
            if failed and not self.closed:
                if self.isPlaying() and watched["started"] is None:
                    self.stop()
                self.monitor.waitForAbort(1)
                if watched["windowed"]:
                    # The TV player reports the failure on its channel bar, so Kodi's own error notice is closed.
                    for _ in range(10):
                        if xbmc.getCondVisibility("Window.IsActive(okdialog)"):
                            xbmc.executebuiltin("Dialog.Close(okdialog,true)")
                            break
                        if self.closed or self.monitor.waitForAbort(0.3):
                            return
                else:
                    # Ask only after Kodi gave up opening the channel and closed its own error notice.
                    for _ in range(240):
                        if self.closed or self.monitor.waitForAbort(0.5):
                            return
                        if not self.isPlaying() and not xbmc.getCondVisibility("System.HasActiveModalDialog"):
                            break
                self.on_failure(watched)

    def check_stall(self):
        """Open again the channel that plays when its picture stands still for too long."""
        playing = self.playing
        if playing is None or self.closed:
            return
        entry = playing["entry"]
        now = time.time()
        try:
            # Something else that started playing meanwhile is left alone.
            if not self.is_playing(entry):
                self.playing = None
                return
            position = self.getTime()
            playing["length"] = self.getTotalTime()
        except RuntimeError:
            return
        # Paused by the user, and not by Kodi while it waits for the stream.
        paused = xbmc.getCondVisibility("Player.Paused") and not xbmc.getCondVisibility("Player.Caching")
        if paused or playing["position"] is None or abs(position - playing["position"]) >= 0.1:
            playing["position"], playing["moved"] = position, now
            return
        if now - playing["moved"] < STALL_SECONDS or now - self.reopened < REOPEN_INTERVAL:
            return
        # A server that does not answer is left to Kodi, which goes on when the connection is back.
        self.reopened = now
        if probe.check(entry["channel"]["url"], CHECK_TIMEOUT) is not None:
            return
        try:
            still = self.is_playing(entry) and abs(self.getTime() - position) < 0.1
        except RuntimeError:
            still = False
        # A channel that went on or was changed meanwhile is left alone.
        if not still or self.playing is not playing or self.current is not entry or self.closed:
            return
        xbmc.log("Easy Channel: %s stood still for %d seconds, opening it again"
                 % (entry["channel"]["name"], time.time() - playing["moved"]), xbmc.LOGINFO)
        self.play_channel(entry, playing["windowed"], adaptive=playing["adaptive"], over=True)

    def reopen_ended(self, playing):
        """Open again a live channel that its server ended. Returns whether it was handled here."""
        entry = playing["entry"]
        length, position = playing["length"], playing["position"] or 0
        if self.closed or self.stop_asked or self.current is not entry:
            return False
        if length > RECORDING and position > length - NEAR_END:
            return False
        short_plays = playing["short_plays"] + 1 if time.time() - playing["started"] < SHORT_PLAY else 0
        if short_plays >= SHORT_PLAYS:
            return False
        with self.lock:
            self.watched = None
        self.monitor.waitForAbort(RETRY_WAIT)
        # Another channel, or something else, that started meanwhile is left alone.
        if self.closed or self.current is not entry or self.stop_asked or self.isPlaying():
            return True
        xbmc.log("Easy Channel: the server ended %s, opening it again" % entry["channel"]["name"], xbmc.LOGINFO)
        self.play_channel(entry, playing["windowed"], adaptive=playing["adaptive"], short_plays=short_plays)
        return True

    def fall_back(self, watched):
        """Open again a channel that InputStream Adaptive could not play: with it once more, and then with Kodi's own
        reader."""
        again = watched["tries"] < ADAPTIVE_TRIES
        xbmc.log("Easy Channel: InputStream Adaptive could not play %s, opening it %s"
                 % (watched["channel"]["name"], "once more" if again else "with Kodi's own reader"), xbmc.LOGINFO)
        if self.isPlaying():
            # Something else that started playing meanwhile is left alone.
            if not self.is_playing(watched["entry"]):
                return
            self.stop()
        # Kodi's notice of the failure is closed, since the channel is opened again.
        waited = 0
        while waited < NOTICE_SECONDS:
            if xbmc.getCondVisibility("Window.IsActive(okdialog)"):
                xbmc.executebuiltin("Dialog.Close(okdialog,true)")
                break
            if self.closed or self.monitor.waitForAbort(0.3):
                return
            waited += 0.3
        # A channel requested meanwhile is left alone.
        if self.current is watched["entry"] and not self.closed:
            if again and self.monitor.waitForAbort(RETRY_WAIT) or self.current is not watched["entry"]:
                return
            self.play_channel(watched["entry"], watched["windowed"], adaptive=again, tries=watched["tries"] + 1)

    def shutdown(self):
        self.closed = True
        self.thread.join(2)
