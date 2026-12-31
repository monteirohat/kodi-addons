"""Playback controls over the video: play and pause, back and forward 10 seconds, subtitles, audio and the speed.

The window stays open while a movie plays, so it gets the keys of the remote. Keys it does not use, such as
volume, play and stop, go on to Kodi.
"""

import json
import os
import shutil
import threading
import time
from xml.etree import ElementTree

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import cinemeta, subtitles


ADDON = xbmcaddon.Addon()
PATH = ADDON.getAddonInfo("path")
# The controls are a dialog, kept open while a video of Easy Movie plays: Kodi opens no window meanwhile.
XML = "script-m3u-movies-player.xml"
# Subtitles downloaded from OpenSubtitles, for the movie playing.
SUBTITLES_FOLDER = os.path.join(xbmcvfs.translatePath(ADDON.getAddonInfo("profile")), "subtitles")
# Online subtitles listed in the subtitles panel.
MAX_ONLINE = 15
# Seconds before searching again when the search of online subtitles fails, as the network may not be up yet just
# after the device is turned on.
SEARCH_RETRY_SECONDS = (5, 15, 30, 60)

ACTION_LEFT, ACTION_RIGHT, ACTION_UP, ACTION_DOWN, ACTION_SELECT = 1, 2, 3, 4, 7
ACTION_BACK = (10, 92)
# Keys that show the controls: info, the OSD key, the menu key, and play and pause, fast forward and rewind, which
# Kodi handles itself.
ACTION_SHOW = (11, 12, 24, 68, 77, 78, 117, 229)
SUBTITLES, BACK, PLAY, FORWARD, AUDIO, NEXT = 201, 202, 203, 204, 205, 206
# The time bar takes the focus while the arrows skip, so they do not move between the buttons. It is drawn thicker then.
TIME_BAR = 207
SPEED = 208
PROGRESS, PROGRESS_FOCUSED, TRACKS = 300, 301, 400
SKIP = 10
# Seconds without keys before the controls hide, and before the time bar of a skip hides.
HIDE_AFTER, BAR_HIDE_AFTER = 5, 3
# Skips pressed within this many seconds add up to one seek, as the player is slow to seek over and over.
SEEK_DELAY = 0.6
# Seconds the target of a seek is shown, while the player gets there.
SEEK_SETTLE = 2
# The next episode is offered in the last minute of an episode, or in its last tenth when it is short.
NEXT_BEFORE, NEXT_SHARE = 60, 0.1
# The speeds of the speed button, with their labels. Kodi keeps the sound at speeds above 0.75 and below 1.55, or below
# the maxtempo of advancedsettings.xml, from 1.5 to 2.1, so 2x is offered only with a maxtempo above 2. See
# CProcessInfo::IsTempoAllowed and CAdvancedSettings in the source of Kodi.
SPEEDS = ((1.0, 30394), (1.25, 30395), (1.5, 30396), (2.0, 30397))
MAX_TEMPO, MAX_TEMPO_RANGE = 1.55, (1.5, 2.1)
# Kodi changes the speed only with Sync playback to display on, and takes the setting when it opens an audio track.
SYNC_SETTING = "videoplayer.usedisplayasclock"
# Marks that Easy Movie turned the setting on, so it turns it off again when the playback ends, or when Kodi or Easy
# Movie start after that end was missed, as after a crash. A setting that was on before is left on.
SYNC_MARKER = os.path.join(xbmcvfs.translatePath(ADDON.getAddonInfo("profile")), "sync_display_on")
# Presses of the speed button within this many seconds go on to the next speed without playing the ones between.
SPEED_DELAY = 0.8
LANGUAGES = {"por": 30330, "pt": 30330, "pob": 30331, "pb": 30331, "pt-br": 30331, "eng": 30332, "en": 30332,
             "spa": 30333, "es": 30333, "fre": 30334, "fra": 30334, "fr": 30334, "ita": 30335, "it": 30335,
             "ger": 30336, "deu": 30336, "de": 30336, "jpn": 30337, "ja": 30337, "kor": 30338, "ko": 30338,
             "chi": 30339, "zho": 30339, "zh": 30339, "rus": 30340, "ru": 30340}
# Language codes of Kodi and of subtitle files, as the codes of OpenSubtitles.
CODES = {"pt": "por", "pt-br": "pob", "pb": "pob", "en": "eng", "es": "spa", "fr": "fre", "fra": "fre", "it": "ita",
         "de": "ger", "deu": "ger", "ja": "jpn", "ko": "kor", "zh": "chi", "zho": "chi", "ru": "rus"}
CHANNELS = {1: "Mono", 2: "2.0", 6: "5.1", 8: "7.1"}


def text(string_id, *values):
    value = ADDON.getLocalizedString(string_id)
    return value.format(*values) if values else value


def enabled():
    return ADDON.getSettingBool("player_controls")


def autoplay():
    """Whether the next episode plays when one ends."""
    return ADDON.getSettingBool("autoplay_next")


def clock(seconds):
    seconds = max(int(seconds), 0)
    hours, rest = divmod(seconds, 3600)
    return "%d:%02d:%02d" % (hours, rest // 60, rest % 60) if hours else "%d:%02d" % (rest // 60, rest % 60)


def rpc(method, **params):
    request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    return json.loads(xbmc.executeJSONRPC(json.dumps(request))).get("result")


def video_player():
    players = rpc("Player.GetActivePlayers") or []
    return next((player["playerid"] for player in players if player.get("type") == "video"), 1)


def language_name(code, number):
    code = (code or "").strip().lower()
    if code in LANGUAGES:
        return text(LANGUAGES[code])
    if code and code not in ("und", "unk"):
        return xbmc.convertLanguage(code, xbmc.ENGLISH_NAME) or code.upper()
    return text(30323, number)


def normalized_code(code):
    code = (code or "").strip().lower()
    return CODES.get(code, code)


def subtitle_code(stream):
    """Language of a subtitle track, as an OpenSubtitles code.

    Kodi names a subtitle file such as Movie.pt-BR.srt "pt (External)" and takes BR for Breton, so a language
    code at the end of the name, before the parentheses, comes first."""
    code = name_parts(stream)[1]
    if code not in LANGUAGES:
        return normalized_code(stream.get("language"))
    if code in ("pt", "por") and stream.get("language") in ("bre", "pob"):
        return "pob"
    return normalized_code(code)


def name_parts(stream):
    """The name of a subtitle track in three parts, as ("OpenSubtitles", "pt", "External") for
    "OpenSubtitles pt (External)"."""
    head, _, rest = (stream.get("name") or "").partition(" (")
    words = head.split()
    return " ".join(words[:-1]), words[-1].lower() if words else "", rest.rstrip(")")


def subtitle_name(stream, number):
    """Language and detail of a subtitle track."""
    prefix, code, rest = name_parts(stream)
    if code not in LANGUAGES:
        return language_name(stream.get("language"), number), stream.get("name") or ""
    return text(LANGUAGES[subtitle_code(stream)]), "  ·  ".join(part for part in (prefix, rest) if part)


def notify(message, heading=None):
    xbmcgui.Dialog().notification(heading or ADDON.getAddonInfo("name"), message, os.path.join(PATH, "resources", "icon.png"), 4000)


def wanted_languages():
    orders = subtitles.LANGUAGE_ORDERS
    return orders[min(max(ADDON.getSettingInt("subtitle_language"), 0), len(orders) - 1)]


# Speed

def max_tempo():
    """The speed Kodi plays below with sound: 1.55, or the maxtempo of advancedsettings.xml, which Kodi reads when it
    starts, when it is higher."""
    try:
        root = ElementTree.parse(xbmcvfs.translatePath("special://userdata/advancedsettings.xml")).getroot()
        low, high = MAX_TEMPO_RANGE
        return max(MAX_TEMPO, min(max(float(root.findtext("video/maxtempo")), low), high))
    except (OSError, ElementTree.ParseError, TypeError, ValueError):
        return MAX_TEMPO


def next_speed(speed):
    """The speed after speed on the speed button, and 1x after the last one."""
    top = max_tempo()
    choices = [value for value, _ in SPEEDS if value < top]
    position = next((index for index, value in enumerate(choices) if abs(value - speed) < 0.01), -1)
    return choices[(position + 1) % len(choices)]


def speed_label(speed):
    """The speed as the button shows it, as 1.5x. Never empty, which would hide the button."""
    string_id = next((string_id for value, string_id in SPEEDS if abs(value - speed) < 0.01), None)
    return (text(string_id) if string_id else "") or "%gx" % speed


def playing_tempo():
    """The speed Kodi plays at, or None while paused, forwarding or rewinding."""
    if not xbmc.getCondVisibility("Player.Playing"):
        return None
    try:
        return float(xbmc.getInfoLabel("Player.PlaySpeed"))
    except ValueError:
        return None


def tempo_enabled(monitor, seconds):
    """Whether Kodi can change the speed of the video playing, waiting up to seconds for it."""
    end = time.time() + seconds
    while not xbmc.getCondVisibility("Player.TempoEnabled"):
        if time.time() >= end or monitor.waitForAbort(0.1):
            return False
    return True


def allow_tempo(monitor):
    """Turn on Sync playback to display, which Kodi needs to change the speed, until the playback ends, see
    restore_sync. Then open the audio track again, since Kodi takes the setting when it opens a track. The video goes on
    from where it is. Returns whether Kodi can then change the speed of the video."""
    # The mark comes first, so the setting is turned off again even when Easy Movie stops right after.
    try:
        os.makedirs(os.path.dirname(SYNC_MARKER), exist_ok=True)
        with open(SYNC_MARKER, "w") as marker:
            marker.write(time.strftime("%Y-%m-%d %H:%M:%S"))
    except OSError as error:
        xbmc.log("Easy Movie: the speed is not changed, as its mark could not be saved: %s" % error, xbmc.LOGWARNING)
        return False
    if rpc("Settings.SetSettingValue", setting=SYNC_SETTING, value=True) is None:
        forget_sync()
        return False
    xbmc.log("Easy Movie: Sync playback to display turned on while the speed is changed", xbmc.LOGINFO)
    player_id = video_player()
    audio = (rpc("Player.GetProperties", playerid=player_id, properties=["currentaudiostream"]) or {}).get("currentaudiostream")
    if audio and "index" in audio:
        rpc("Player.SetAudioStream", playerid=player_id, stream=audio["index"])
    return tempo_enabled(monitor, 4)


def forget_sync():
    try:
        os.remove(SYNC_MARKER)
    except OSError:
        pass


def restore_sync():
    """Turn Sync playback to display off again at the end of a playback, when Easy Movie turned it on. It stays on
    through a return to 1x and the next episodes that follow, so the audio track is opened again only once."""
    if not os.path.exists(SYNC_MARKER):
        return
    rpc("Settings.SetSettingValue", setting=SYNC_SETTING, value=False)
    forget_sync()
    xbmc.log("Easy Movie: Sync playback to display turned off again", xbmc.LOGINFO)


def restore_leftover():
    """Turn off Sync playback to display left on by a playback whose end was missed, as when Kodi or Easy Movie stopped
    meanwhile. Not while a video plays, which may be one of Easy Movie at another speed."""
    if os.path.exists(SYNC_MARKER) and not xbmc.getCondVisibility("Player.HasVideo"):
        restore_sync()


def set_tempo(speed, monitor):
    """Play the video at speed, keeping its sound. Returns the speed Kodi plays at, or None when it was paused
    meanwhile, to try again."""
    if (rpc("Settings.GetSettingValue", setting=SYNC_SETTING) or {}).get("value"):
        # Kodi does not change the speed of a live stream, nor of a video it does not know the length of.
        allowed = tempo_enabled(monitor, 3)
    else:
        allowed = allow_tempo(monitor)
    if not allowed:
        return 1.0
    # The tempo must go as a decimal number, which Kodi takes for a speed, as in 1.0.
    if rpc("Player.SetTempo", playerid=video_player(), tempo=float(speed)) is None:
        return playing_tempo()
    tempo = None
    for _ in range(20):
        tempo = playing_tempo()
        if tempo is not None and abs(tempo - speed) < 0.01:
            return speed
        if monitor.waitForAbort(0.1):
            break
    return tempo


class OnlineSubtitles:
    """Subtitles of the movie playing, from OpenSubtitles.

    They are looked up when the movie starts, and again a few times when the search fails, then when the viewer
    asks. With the setting on, a subtitle in the chosen language is turned on when the audio is in another
    language: one of the video, or else the best one online. target has kind, imdb, title, year, path, and season
    and episode for an episode."""

    def __init__(self, player, target):
        self.player, self.target = player, target
        self.languages = wanted_languages()
        # None while searching.
        self.results = None
        # Whether the last search failed, rather than found nothing.
        self.failed = False
        self.downloaded = {}
        self.closed = False
        self.monitor = xbmc.Monitor()

    def start(self):
        # Subtitles of the previous movie are not needed any more.
        if os.path.isdir(SUBTITLES_FOLDER):
            shutil.rmtree(SUBTITLES_FOLDER, ignore_errors=True)
        threading.Thread(target=self.run, args=(SEARCH_RETRY_SECONDS,), daemon=True).start()

    def search_again(self):
        """Search once more, after the searches failed."""
        if self.results is None:
            return
        self.results, self.failed = None, False
        threading.Thread(target=self.run, args=((),), daemon=True).start()

    def run(self, waits):
        for attempt in range(len(waits) + 1):
            try:
                self.results = self.find()
                break
            except Exception as error:
                xbmc.log("Easy Movie: online subtitles failed: %s" % error, xbmc.LOGWARNING)
            if attempt == len(waits) or self.monitor.waitForAbort(waits[attempt]) or self.closed:
                # failed first, so the panel never takes the failure for a search that found nothing.
                self.failed = True
                self.results = []
                return
        if ADDON.getSettingBool("subtitles_auto") and not self.closed:
            self.choose_automatically()

    def find(self):
        target = self.target
        imdb_id = target.get("imdb") or ""
        if not imdb_id.startswith("tt"):
            # A movie of a web list: its IMDb id comes from a Cinemeta search by name and year.
            meta = cinemeta.best(cinemeta.search(target["kind"], target["title"]), target["title"], target.get("year") or 0)
            imdb_id = (meta or {}).get("imdb_id") or (meta or {}).get("id") or ""
            if not imdb_id.startswith("tt"):
                return []
        path = target.get("path") or ""
        file_hash = None
        if path.startswith("/") and os.path.isfile(path):
            try:
                file_hash = subtitles.file_hash(path)
            except OSError:
                pass
        filename = os.path.basename(path)
        found = subtitles.search(target["kind"], subtitles.video_id(imdb_id, target.get("season"), target.get("episode")),
                                 file_hash, filename or None)
        return subtitles.ranked(found, self.languages, filename)[:MAX_ONLINE]

    def choose_automatically(self):
        player_id = video_player()
        properties = rpc("Player.GetProperties", playerid=player_id,
                         properties=["subtitles", "currentsubtitle", "subtitleenabled", "currentaudiostream"]) or {}
        first = self.languages[0]
        audio = normalized_code((properties.get("currentaudiostream") or {}).get("language"))
        if audio in subtitles.FAMILIES.get(first, {first}):
            return
        current = properties.get("currentsubtitle") if properties.get("subtitleenabled") else None
        tracks = {}
        for stream in properties.get("subtitles") or []:
            tracks.setdefault(subtitle_code(stream), stream["index"])
        # The best language first, from the video itself before online.
        for language in self.languages:
            if current and subtitle_code(current) == language:
                return
            if language in tracks:
                rpc("Player.SetSubtitle", playerid=player_id, subtitle=tracks[language], enable=True)
                return
            index = next((index for index, subtitle in enumerate(self.results) if subtitle["lang"] == language), None)
            if index is not None:
                if self.apply(index):
                    notify(text(30345, language_name(language, 1)), "OpenSubtitles")
                return

    def apply(self, index):
        """Download an online subtitle and turn it on."""
        subtitle = self.results[index]
        path = self.downloaded.get(subtitle["id"])
        if not path:
            try:
                path = self.downloaded[subtitle["id"]] = subtitles.download(subtitle, SUBTITLES_FOLDER)
            except Exception as error:
                xbmc.log("Easy Movie: subtitle download failed: %s" % error, xbmc.LOGWARNING)
                notify(text(30346))
                return False
        if self.closed or not self.player.isPlayingVideo():
            return False
        self.player.setSubtitles(path)
        return True


class PlayerControls(xbmcgui.WindowXMLDialog):
    """Opened with open_controls when a movie starts, closed with shutdown when it ends."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args)
        self.player = kwargs["player"]
        self.title, self.detail = kwargs.get("title", ""), kwargs.get("detail", "")
        self.online = kwargs.get("online")
        # The (season, number) of the next episode, and what plays it, when there is one.
        self.following, self.on_next = kwargs.get("following"), kwargs.get("on_next")
        # The speed chosen with the speed button, which on_speed is told of, and the speed Kodi plays at. Kodi starts
        # each video at 1x, and the speed chosen is set once the presses stop.
        self.speed, self.applied = kwargs.get("speed") or 1.0, 1.0
        self.on_speed = kwargs.get("on_speed")
        self.speed_at = 0
        self.applying = False
        # Whether the next episode is offered. It shows with the controls.
        self.offering = False
        # Whether the subtitles panel shows the online search still running.
        self.online_waiting = False
        self.mode = ""
        self.panel = None
        self.tracks = []
        self.last_key = time.time()
        self.seek_target = None
        self.seek_at = 0
        self.shown_target = None
        self.shown_until = 0
        self.shown_at = 0
        self.closed = False
        self.lock = threading.Lock()
        self.monitor = xbmc.Monitor()

    def onInit(self):
        if self.closed:
            self.close()
            return
        self.setProperty("title", self.title)
        self.setProperty("detail", self.detail)
        # The seconds counted down on the next episode button, when the next episode plays by itself at the end.
        self.counted = None
        self.progress = self.getControl(PROGRESS)
        self.progress_focused = self.getControl(PROGRESS_FOCUSED)
        self.track_list = self.getControl(TRACKS)
        threading.Thread(target=self.loop, daemon=True).start()

    def shutdown(self):
        self.closed = True
        self.close()

    # Showing and hiding

    def set_mode(self, mode):
        if mode == self.mode:
            return
        self.mode = mode
        self.update_time()
        self.setProperty("mode", mode)
        if mode == "full":
            # Near the end of an episode, the next episode button is the one to press.
            self.focus(NEXT if self.offering else PLAY)

    def focus(self, control_id):
        # A control shown by a property can take the focus only once Kodi has drawn it.
        for _ in range(20):
            if xbmc.getCondVisibility("Control.IsVisible(%d)" % control_id):
                break
            self.monitor.waitForAbort(0.02)
        self.setFocusId(control_id)

    def loop(self):
        playing_seen = time.time()
        while not self.closed and not self.monitor.waitForAbort(0.25):
            now = time.time()
            # The watcher closes the controls when playback ends. This also closes them if that report is lost.
            if self.player.isPlayingVideo():
                playing_seen = now
            elif now - playing_seen > 3:
                self.shutdown()
                return
            with self.lock:
                target = self.seek_target if self.seek_target is not None and now - self.seek_at > SEEK_DELAY else None
                if target is not None:
                    self.seek_target = None
                    self.shown_target, self.shown_until = target, now + SEEK_SETTLE
            if target is not None:
                try:
                    self.player.seekTime(target)
                except RuntimeError:
                    pass
            if self.panel == "subtitles" and self.online_waiting and self.online.results is not None:
                self.open_panel("subtitles", self.track_list.getSelectedPosition())
            if not self.applying and abs(self.speed - self.applied) >= 0.01 and now - self.speed_at > SPEED_DELAY \
                    and not xbmc.getCondVisibility("Player.Paused"):
                # Kodi takes the speed only while it plays, and keeps it through pauses and skips.
                self.applying = True
                threading.Thread(target=self.apply_speed, daemon=True).start()
            if self.on_next:
                self.offer_next()
            if not self.mode:
                continue
            self.update_time()
            idle = now - self.last_key
            if self.mode == "bar" and idle > BAR_HIDE_AFTER and self.seek_target is None:
                # After a skip near the end, the controls stay, with the next episode button to press.
                self.set_mode("full" if self.offering else "")
            elif self.mode == "full" and idle > HIDE_AFTER and not self.panel and not self.offering \
                    and not xbmc.getCondVisibility("Player.Paused"):
                self.set_mode("")

    def offer_next(self):
        """Show the next episode button near the end of the episode, and hide it again after a seek back."""
        try:
            position, total = self.player.getTime(), self.player.getTotalTime()
        except RuntimeError:
            return
        offering = total > 0 and 0 < total - position <= min(NEXT_BEFORE, total * NEXT_SHARE)
        if offering:
            # The seconds left, which go faster at a higher speed.
            self.label_next(int((total - position) / max(self.applied, 0.5)) + 1 if autoplay() else None)
        if offering == self.offering:
            return
        self.offering = offering
        self.setProperty("next", "true" if offering else "")
        if offering and not self.panel:
            # The controls show with the button once, and stay while it is offered until Back hides them.
            if self.mode == "full":
                self.focus(NEXT)
            else:
                self.set_mode("full")
        elif not offering and self.getFocusId() == NEXT:
            self.focus(PLAY)

    def label_next(self, seconds):
        """Name the next episode on its button, and count down the seconds before it plays by itself."""
        if seconds == self.counted and self.getProperty("next_label"):
            return
        self.counted = seconds
        episode = text(30133, *self.following)
        self.setProperty("next_label", text(30382, episode, seconds) if seconds else text(30373, episode))

    def update_time(self):
        try:
            position, total = self.player.getTime(), self.player.getTotalTime()
        except RuntimeError:
            return
        with self.lock:
            if self.seek_target is not None:
                position = self.seek_target
            elif self.shown_target is not None and time.time() < self.shown_until:
                position = self.shown_target
        self.setProperty("elapsed", clock(position))
        self.setProperty("duration", clock(total) if total else "")
        # A live stream, which has no length, plays only at 1x, without the speed button.
        self.setProperty("speed", speed_label(self.speed) if total else "")
        for control in (self.progress, self.progress_focused):
            control.setPercent(100.0 * position / total if total else 0)

    # Keys

    def onAction(self, action):
        action_id = action.getId()
        if action_id >= 100 and action_id not in (117, 229):
            # Mouse and other pointer actions.
            return
        self.last_key = time.time()
        if self.panel:
            if action_id in ACTION_BACK or action_id == ACTION_LEFT:
                self.close_panel()
            return
        if self.mode == "full":
            if action_id in ACTION_BACK:
                self.set_mode("")
            return
        if action_id in (ACTION_LEFT, ACTION_RIGHT):
            # The controls show while skipping, with the time bar focused, and the arrows keep skipping.
            self.skip(-SKIP if action_id == ACTION_LEFT else SKIP)
            self.set_mode("bar")
            if self.getFocusId() != TIME_BAR:
                self.focus(TIME_BAR)
        elif action_id in ACTION_BACK:
            # Back leaves the movie, as in streaming apps. The watcher keeps how far it was watched.
            self.player.stop()
        elif action_id in (ACTION_SELECT, ACTION_UP, ACTION_DOWN) + ACTION_SHOW:
            self.shown_at = time.time()
            self.set_mode("full")

    def onClick(self, control_id):
        # Kodi also clicks the focused button with the OK that shows the controls, which only shows them.
        if control_id == TRACKS:
            self.choose_track(self.track_list.getSelectedPosition())
        elif control_id == NEXT:
            # Not with the OK that only showed the controls.
            if self.offering and self.mode == "full" and time.time() - self.shown_at >= 0.5:
                self.offering = False
                self.setProperty("next", "")
                self.on_next()
        elif self.mode != "full" or self.panel or time.time() - self.shown_at < 0.5:
            return
        elif control_id == PLAY:
            self.player.pause()
        elif control_id in (BACK, FORWARD):
            self.skip(-SKIP if control_id == BACK else SKIP)
        elif control_id == SPEED:
            self.choose_speed(next_speed(self.speed))
        elif control_id in (SUBTITLES, AUDIO):
            self.open_panel("subtitles" if control_id == SUBTITLES else "audio")

    def skip(self, seconds):
        try:
            position, total = self.player.getTime(), self.player.getTotalTime()
        except RuntimeError:
            return
        with self.lock:
            if self.seek_target is not None:
                position = self.seek_target
            elif self.shown_target is not None and time.time() < self.shown_until:
                position = self.shown_target
            self.seek_target = min(max(position + seconds, 0), max(total - 1, 0))
            self.seek_at = time.time()
        self.update_time()

    # Speed

    def choose_speed(self, speed):
        """Show the speed on the button at once. The loop sets it once the presses stop."""
        self.speed, self.speed_at = speed, time.time()
        self.setProperty("speed", speed_label(speed))
        if self.on_speed:
            self.on_speed(speed)

    def apply_speed(self):
        speed = self.speed
        try:
            tempo = set_tempo(speed, self.monitor)
            if tempo is None or self.closed:
                return
            self.applied = tempo
            # When Kodi did not take the speed, the button shows the one it plays at, unless another was chosen
            # meanwhile.
            if abs(tempo - speed) >= 0.01 and self.speed == speed:
                notify(text(30398))
                self.choose_speed(tempo)
        finally:
            self.applying = False

    # Subtitles and audio

    def open_panel(self, kind, position=None):
        """Open the subtitles or audio panel, or show it again at position."""
        player_id = video_player()
        properties = rpc("Player.GetProperties", playerid=player_id,
                         properties=["subtitles", "currentsubtitle", "subtitleenabled", "audiostreams", "currentaudiostream"]) or {}
        items = []
        if kind == "subtitles":
            current = (properties.get("currentsubtitle") or {}).get("index") if properties.get("subtitleenabled") else None
            self.tracks = ["off"] + [stream["index"] for stream in properties.get("subtitles") or []]
            items.append(self.track_item(text(30322), "" if properties.get("subtitles") else text(30325), current is None))
            for number, stream in enumerate(properties.get("subtitles") or [], 1):
                name, detail = subtitle_name(stream, number)
                if stream.get("isforced"):
                    name += "  ·  " + text(30324)
                items.append(self.track_item(name, detail, stream["index"] == current))
            items += self.online_items()
        else:
            current = (properties.get("currentaudiostream") or {}).get("index")
            self.tracks = [stream["index"] for stream in properties.get("audiostreams") or []]
            for number, stream in enumerate(properties.get("audiostreams") or [], 1):
                # The name of a track often already gives its format, as in "AAC-LC stereo".
                details = [stream["name"]] if stream.get("name") else \
                    [(stream.get("codec") or "").upper(), CHANNELS.get(stream.get("channels"), "")]
                items.append(self.track_item(language_name(stream.get("language"), number),
                                             "  ·  ".join(detail for detail in details if detail), stream["index"] == current))
        self.panel = kind
        self.track_list.reset()
        self.track_list.addItems(items)
        selected = next((index for index, item in enumerate(items) if item.getProperty("current") == "true"), 0)
        self.track_list.selectItem(selected if position is None else min(position, len(items) - 1))
        if position is not None:
            return
        self.setProperty("panel_title", text(30320 if kind == "subtitles" else 30321))
        self.setProperty("panel", kind)
        self.focus(TRACKS)

    def online_items(self):
        """Subtitles from OpenSubtitles, after the ones of the video. Tracks are ("online", index), "search" to
        search again after a failure, or None for a line that only informs."""
        online = self.online
        self.online_waiting = online is not None and online.results is None
        if online is None:
            return []
        if online.failed:
            self.tracks.append("search")
            return [self.track_item(text(30393), "OpenSubtitles", False)]
        if online.results is None or not online.results:
            self.tracks.append(None)
            return [self.track_item(text(30342 if online.results is None else 30343), "OpenSubtitles", False)]
        items = []
        for index, subtitle in enumerate(online.results):
            details = ["OpenSubtitles", subtitles.release_name(subtitle)]
            if subtitle.get("m") == "h":
                details.append(text(30344))
            self.tracks.append(("online", index))
            items.append(self.track_item(language_name(subtitle["lang"], index + 1), "  ·  ".join(d for d in details if d), False))
        return items

    def track_item(self, name, detail, current):
        item = xbmcgui.ListItem(name, detail)
        item.setProperty("current", "true" if current else "false")
        return item

    def choose_track(self, position):
        if not self.panel or not 0 <= position < len(self.tracks):
            return
        player_id, track = video_player(), self.tracks[position]
        if self.panel == "subtitles":
            if track is None:
                # A line that only informs.
                return
            if track == "search":
                # The panel stays open, and shows the subtitles when they are found.
                self.online.search_again()
                self.open_panel("subtitles", position)
                return
            if isinstance(track, tuple):
                self.online.apply(track[1])
            elif track == "off":
                rpc("Player.SetSubtitle", playerid=player_id, subtitle="off")
            else:
                rpc("Player.SetSubtitle", playerid=player_id, subtitle=track, enable=True)
        else:
            rpc("Player.SetAudioStream", playerid=player_id, stream=track)
        self.close_panel()

    def close_panel(self):
        kind, self.panel = self.panel, None
        self.setProperty("panel", "")
        self.last_key = time.time()
        self.focus(SUBTITLES if kind == "subtitles" else AUDIO)


def open_controls(player, title, detail="", online=None, following=None, on_next=None, speed=1.0, on_speed=None):
    """Show the controls over the video that just started. Returns the window, to close with shutdown. following is
    the (season, number) of the next episode, which on_next plays, offered near the end of an episode. The video plays
    at speed, and on_speed is told of the speeds chosen."""
    window = PlayerControls(XML, PATH, "default", "1080i", player=player, title=title, detail=detail,
                            online=online, following=following, on_next=on_next, speed=speed, on_speed=on_speed)
    threading.Thread(target=window.doModal, daemon=True).start()
    return window
