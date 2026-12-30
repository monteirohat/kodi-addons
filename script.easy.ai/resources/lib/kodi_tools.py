"""Tools for Kodi itself, through its JSON-RPC API: what plays and the state of the device, the player, the volume,
subtitles and audio, notifications, the video library, add-ons, screens, the keys of the remote, and restarting Kodi
or the device.

Paths of what plays are reduced to a file name, and web addresses to the word stream, since they may carry passwords.
"""

import json
import os
import re
import threading
import time
import unicodedata

import xbmc
import xbmcgui

from resources.lib.mcp import Tool, ToolError


# Seconds before Kodi restarts or the device reboots, so the answer reaches the assistant first.
POWER_DELAY = 2
NO_ARGUMENTS = {"type": "object", "properties": {}, "additionalProperties": False}
FORCE = {"type": "boolean", "description": "Do it even while something plays. Only after the user confirmed."}
# Folders where drives mount: /var/media on LibreELEC, /media and /run/media on other Linux systems, /mnt.
DRIVE_FOLDERS = ("/var/media/", "/media/", "/run/media/", "/mnt/")
# Languages as people name them, with the codes Kodi gives subtitle and audio tracks.
LANGUAGES = {
    "portuguese": ("pob", "pb", "pt-br", "por", "pt"), "portugues": ("pob", "pb", "pt-br", "por", "pt"),
    "brazilian": ("pob", "pb", "pt-br", "por", "pt"), "english": ("eng", "en"), "ingles": ("eng", "en"),
    "spanish": ("spa", "es"), "espanhol": ("spa", "es"), "french": ("fre", "fra", "fr"), "frances": ("fre", "fra", "fr"),
    "italian": ("ita", "it"), "italiano": ("ita", "it"), "german": ("ger", "deu", "de"), "alemao": ("ger", "deu", "de"),
    "japanese": ("jpn", "ja"), "japones": ("jpn", "ja"),
}
# Keys of the remote, as the actions of Kodi.
BUTTONS = {"up": "up", "down": "down", "left": "left", "right": "right", "ok": "select", "back": "back",
           "menu": "contextmenu", "info": "info", "page_up": "pageup", "page_down": "pagedown",
           "player_controls": "osd", "fullscreen": "fullscreen"}
# Screens of Kodi, as the windows of ActivateWindow.
SCREENS = {"home": "home", "settings": "settings", "videos": "videos", "music": "music", "pictures": "pictures",
           "addons": "addonbrowser", "files": "filemanager", "system_info": "systeminfo", "tv_channels": "tvchannels",
           "tv_guide": "tvguide"}
STREAM_SCHEMES = ("http", "https", "rtmp", "rtmps", "rtsp", "rtp", "udp", "mms", "hls")
IP_ADDRESS = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def rpc(method, **params):
    """Call the JSON-RPC API of Kodi. Raises ToolError with the reason Kodi gives."""
    request = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params:
        request["params"] = params
    reply = json.loads(xbmc.executeJSONRPC(json.dumps(request)))
    if "error" in reply:
        error = reply["error"]
        detail = ((error.get("data") or {}).get("stack") or {}).get("message") or error.get("message") or "error"
        raise ToolError("Kodi refused %s: %s" % (method, detail))
    return reply.get("result")


def clock(seconds):
    seconds = max(int(seconds or 0), 0)
    hours, rest = divmod(seconds, 3600)
    return "%d:%02d:%02d" % (hours, rest // 60, rest % 60)


def seconds_of(value):
    """Seconds of a time as Kodi gives it: {"hours", "minutes", "seconds", "milliseconds"}."""
    value = value or {}
    return value.get("hours", 0) * 3600 + value.get("minutes", 0) * 60 + value.get("seconds", 0) + value.get("milliseconds", 0) / 1000


def time_value(seconds):
    seconds = max(int(seconds), 0)
    return {"hours": seconds // 3600, "minutes": seconds // 60 % 60, "seconds": seconds % 60, "milliseconds": 0}


def size_text(size):
    for unit, factor in (("TB", 1 << 40), ("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if size >= factor:
            return "%.1f %s" % (size / factor, unit)
    return "%d B" % size


def source_of(path):
    """What a playing path is, without the parts that may carry passwords: the file name of a file of the device or
    of a network share, "stream" for a web address, the add-on of a plugin, or live TV."""
    if not path:
        return {}
    scheme = path.split("://", 1)[0].lower() if "://" in path else ""
    if not scheme:
        return {"source": "file of the device", "file": os.path.basename(path)}
    if scheme in STREAM_SCHEMES:
        return {"source": "stream"}
    if scheme == "plugin":
        return {"source": "add-on %s" % path.split("://", 1)[1].split("/", 1)[0]}
    if scheme == "pvr":
        return {"source": "live TV"}
    name = path.split("|", 1)[0].split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1]
    return {"source": "%s share" % scheme, "file": name}


def player():
    """The active player, the video one first, or None."""
    players = rpc("Player.GetActivePlayers") or []
    order = {"video": 0, "audio": 1, "picture": 2}
    players.sort(key=lambda item: order.get(item.get("type"), 3))
    return players[0] if players else None


def playing_player():
    found = player()
    if found is None:
        raise ToolError("Nothing is playing.")
    return found


def playing():
    """What plays, where and how, or None."""
    found = player()
    if found is None:
        return None
    player_id = found["playerid"]
    item = (rpc("Player.GetItem", playerid=player_id, properties=["title", "showtitle", "season", "episode", "year",
                                                                       "file", "artist", "album", "channel"]) or {}).get("item") or {}
    state = {"kind": found.get("type"), "title": item.get("title") or item.get("label") or ""}
    for key, name in (("showtitle", "show"), ("season", "season"), ("episode", "episode"), ("year", "year"),
                      ("album", "album"), ("channel", "channel")):
        if item.get(key) not in (None, "", -1, 0, []):
            state[name] = item[key]
    if item.get("artist"):
        state["artist"] = ", ".join(item["artist"])
    state.update(source_of(item.get("file")))
    if found.get("type") == "picture":
        return state
    properties = rpc("Player.GetProperties", playerid=player_id,
                     properties=["time", "totaltime", "percentage", "speed", "subtitleenabled", "currentsubtitle",
                                 "currentaudiostream", "live"]) or {}
    position, total = seconds_of(properties.get("time")), seconds_of(properties.get("totaltime"))
    state.update(position=clock(position), duration=clock(total) if total else None,
                 percent=round(properties.get("percentage", 0), 1), paused=properties.get("speed") == 0)
    if properties.get("live"):
        state["live"] = True
    if found.get("type") == "video":
        subtitle = properties.get("currentsubtitle") or {}
        state["subtitles"] = (track_name(subtitle) if properties.get("subtitleenabled") and subtitle else "off")
        audio = properties.get("currentaudiostream") or {}
        if audio:
            state["audio"] = track_name(audio)
    return state


def plain(text):
    """Lower case letters, digits and hyphens of a text, without accents, to compare names of languages."""
    text = unicodedata.normalize("NFKD", text.strip().lower())
    return re.sub(r"[^a-z0-9-]", "", "".join(char for char in text if not unicodedata.combining(char)))


def track_code(track):
    return (track.get("language") or "").lower()


def track_name(track):
    parts = [track.get("language") or "", track.get("name") or ""]
    return " · ".join(part for part in parts if part) or "track %d" % track.get("index", 0)


def read_number(path, scale=1.0):
    try:
        with open(path) as source:
            return float(source.read().split()[0]) * scale
    except (OSError, ValueError, IndexError):
        return None


def drives():
    """Free space of the storage of the device and of the drives plugged into it."""
    found, seen = [], set()
    mounts = []
    try:
        with open("/proc/mounts") as source:
            mounts = [line.split()[1].replace("\\040", " ") for line in source]
    except OSError:
        pass
    for path in ["/storage"] + [mount for mount in mounts if mount.startswith(DRIVE_FOLDERS)]:
        if path in seen or not os.path.isdir(path):
            continue
        seen.add(path)
        try:
            stats = os.statvfs(path)
        except OSError:
            continue
        if not stats.f_blocks:
            continue
        found.append({"path": path, "free": size_text(stats.f_bavail * stats.f_frsize),
                      "total": size_text(stats.f_blocks * stats.f_frsize)})
    return found


def network_ip(tries=10):
    """The IP address of the device, or empty. Kodi answers Busy, in its language, while it reads it."""
    for attempt in range(tries):
        ip = xbmc.getInfoLabel("Network.IPAddress")
        if IP_ADDRESS.match(ip):
            return ip
        if attempt < tries - 1:
            time.sleep(0.1)
    return ""


def device():
    found = {"name": xbmc.getInfoLabel("System.FriendlyName"), "kodi": xbmc.getInfoLabel("System.BuildVersion").split(" ")[0],
             "ip": network_ip()}
    uptime = read_number("/proc/uptime")
    if uptime is not None:
        found["uptime"] = "%d d %d h %d min" % (uptime // 86400, uptime // 3600 % 24, uptime // 60 % 60)
    temperature = read_number("/sys/class/thermal/thermal_zone0/temp", 0.001)
    if temperature is not None:
        found["temperature"] = "%.1f °C" % temperature
    elif xbmc.getInfoLabel("System.CPUTemperature"):
        found["temperature"] = xbmc.getInfoLabel("System.CPUTemperature")
    found["memory_used"] = xbmc.getInfoLabel("System.Memory(used.percent)")
    return found


class KodiTools:
    """The tools of Kodi. addon_names gives the names of the add-ons whose tools are offered too."""

    def __init__(self, addon_names=lambda: [], log=lambda message: None, heading="Assistant"):
        self.addon_names = addon_names
        self.log = log
        # Title of the notifications that do not name one.
        self.heading = heading

    def tools(self):
        return [
            Tool("get_status", "What the TV shows now: what plays (title, show, season and episode, position, duration, "
                 "paused, subtitles and audio), the volume, the screen and dialog open, the device (name, Kodi version, IP, "
                 "uptime, temperature, memory) and the free space of its drives. Call it first to know the state.",
                 NO_ARGUMENTS, self.get_status, "Status of the TV", read_only=True),
            Tool("play_pause", "Pause or resume what plays. Without pause, it toggles.",
                 {"type": "object", "properties": {"pause": {"type": "boolean", "description": "true pauses, false resumes"}},
                  "additionalProperties": False}, self.play_pause, "Pause or resume"),
            Tool("stop_playback", "Stop what plays and close the player.", NO_ARGUMENTS, self.stop_playback,
                 "Stop playback", destructive=True, idempotent=True),
            Tool("seek", "Move what plays to a time. Give exactly one of position_seconds (from the start), offset_seconds "
                 "(back with a negative number, forward with a positive one) or percent.",
                 {"type": "object", "properties": {
                     "position_seconds": {"type": "integer", "minimum": 0},
                     "offset_seconds": {"type": "integer", "minimum": -36000, "maximum": 36000},
                     "percent": {"type": "number", "minimum": 0, "maximum": 100}},
                  "additionalProperties": False}, self.seek, "Seek"),
            Tool("set_volume", "Set the volume of Kodi from 0 to 100, change it by a step, or mute and unmute it.",
                 {"type": "object", "properties": {
                     "volume": {"type": "integer", "minimum": 0, "maximum": 100},
                     "change": {"type": "integer", "minimum": -100, "maximum": 100, "description": "Step, as -10 or 10"},
                     "mute": {"type": "boolean"}}, "additionalProperties": False}, self.set_volume, "Volume"),
            Tool("set_subtitles", "Turn the subtitles of the video on or off, or choose them by language, as Portuguese, "
                 "English or a code such as por or eng. Lists the subtitles the video has.",
                 {"type": "object", "properties": {
                     "enabled": {"type": "boolean"},
                     "language": {"type": "string", "maxLength": 40}}, "additionalProperties": False},
                 self.set_subtitles, "Subtitles"),
            Tool("set_audio_language", "Choose the audio track of the video by language, as Portuguese, English or a code "
                 "such as por or eng. Lists the audio tracks the video has.",
                 {"type": "object", "properties": {"language": {"type": "string", "maxLength": 40}},
                  "required": ["language"], "additionalProperties": False}, self.set_audio_language, "Audio language"),
            Tool("notify", "Show a short notification on the TV, over what is on screen.",
                 {"type": "object", "properties": {
                     "message": {"type": "string", "minLength": 1, "maxLength": 200},
                     "title": {"type": "string", "maxLength": 60},
                     "seconds": {"type": "integer", "minimum": 2, "maximum": 30}},
                  "required": ["message"], "additionalProperties": False}, self.notify, "Notification on the TV"),
            Tool("search_library", "Search the video library of Kodi by title: movies, TV shows or episodes. The ids it "
                 "gives play with play_library_item. Many users keep their videos in add-ons instead, as Easy Movie, "
                 "whose tools search them.",
                 {"type": "object", "properties": {
                     "query": {"type": "string", "minLength": 1, "maxLength": 100},
                     "kind": {"type": "string", "enum": ["movie", "tvshow", "episode", "all"]},
                     "limit": {"type": "integer", "minimum": 1, "maximum": 50}},
                  "required": ["query"], "additionalProperties": False}, self.search_library, "Search the library", read_only=True),
            Tool("play_library_item", "Play a movie or an episode of the video library of Kodi, by the id search_library "
                 "gave, where it stopped unless from_start is true. Replaces what plays.",
                 {"type": "object", "properties": {
                     "movie_id": {"type": "integer", "minimum": 1},
                     "episode_id": {"type": "integer", "minimum": 1},
                     "from_start": {"type": "boolean"}}, "additionalProperties": False},
                 self.play_library_item, "Play from the library"),
            Tool("list_addons", "The add-ons that can be opened, as video, music and program add-ons, with their ids.",
                 {"type": "object", "properties": {"kind": {"type": "string", "enum": ["video", "music", "program", "all"]}},
                  "additionalProperties": False}, self.list_addons, "List add-ons", read_only=True),
            Tool("open_addon", "Open an add-on on the TV by its id, as list_addons gives it.",
                 {"type": "object", "properties": {"addon_id": {"type": "string", "minLength": 3, "maxLength": 100}},
                  "required": ["addon_id"], "additionalProperties": False}, self.open_addon, "Open an add-on"),
            Tool("open_screen", "Open a screen of Kodi: home, settings, videos, music, pictures, addons, files, system_info, "
                 "tv_channels or tv_guide.",
                 {"type": "object", "properties": {"screen": {"type": "string", "enum": sorted(SCREENS)}},
                  "required": ["screen"], "additionalProperties": False}, self.open_screen, "Open a screen"),
            Tool("press_button", "Press a key of the remote control, as the user would, times times. Useful to move "
                 "through menus with get_status to see the screen.",
                 {"type": "object", "properties": {
                     "button": {"type": "string", "enum": sorted(BUTTONS) + ["home"]},
                     "times": {"type": "integer", "minimum": 1, "maximum": 20}},
                  "required": ["button"], "additionalProperties": False}, self.press_button, "Press a button"),
            Tool("type_text", "Type text into the keyboard that is open on the screen, as in a search. submit presses OK "
                 "after it.",
                 {"type": "object", "properties": {
                     "text": {"type": "string", "maxLength": 200},
                     "submit": {"type": "boolean"}}, "required": ["text"], "additionalProperties": False},
                 self.type_text, "Type text"),
            Tool("restart_kodi", "Restart Kodi, as after a change that needs it. Refused while something plays, unless "
                 "force is true, which needs the confirmation of the user. The tools stop answering for about a minute.",
                 {"type": "object", "properties": {"force": FORCE}, "additionalProperties": False},
                 self.restart_kodi, "Restart Kodi", destructive=True),
            Tool("reboot_device", "Restart the whole device. Refused while something plays, unless force is true, which "
                 "needs the confirmation of the user. The tools stop answering for one or two minutes.",
                 {"type": "object", "properties": {"force": FORCE}, "additionalProperties": False},
                 self.reboot_device, "Restart the device", destructive=True),
        ]

    # Status

    def get_status(self, arguments):
        application = rpc("Application.GetProperties", properties=["volume", "muted"]) or {}
        found = {"playing": playing(), "volume": application.get("volume"), "muted": application.get("muted"),
                 "screen": xbmc.getInfoLabel("System.CurrentWindow"),
                 "screensaver": xbmc.getCondVisibility("System.ScreenSaverActive")}
        if xbmc.getCondVisibility("System.HasActiveModalDialog"):
            found["dialog_open"] = True
        if xbmc.getCondVisibility("Window.IsActive(virtualkeyboard)"):
            found["keyboard_open"] = True
        found["device"] = device()
        found["drives"] = drives()
        names = self.addon_names()
        if names:
            found["addons_with_tools"] = names
        return found

    # Player

    def play_pause(self, arguments):
        player_id = playing_player()["playerid"]
        play = "toggle" if "pause" not in arguments else not arguments["pause"]
        speed = (rpc("Player.PlayPause", playerid=player_id, play=play) or {}).get("speed")
        return "Paused." if speed == 0 else "Playing."

    def stop_playback(self, arguments):
        rpc("Player.Stop", playerid=playing_player()["playerid"])
        return "Stopped."

    def seek(self, arguments):
        given = [key for key in ("position_seconds", "offset_seconds", "percent") if key in arguments]
        if len(given) != 1:
            raise ToolError("Give exactly one of position_seconds, offset_seconds or percent.")
        player_id = playing_player()["playerid"]
        if "percent" in arguments:
            value = {"percentage": float(arguments["percent"])}
        elif "offset_seconds" in arguments:
            value = {"seconds": int(arguments["offset_seconds"])}
        else:
            value = {"time": time_value(arguments["position_seconds"])}
        rpc("Player.Seek", playerid=player_id, value=value)
        properties = rpc("Player.GetProperties", playerid=player_id, properties=["time", "totaltime"]) or {}
        return "Now at %s of %s." % (clock(seconds_of(properties.get("time"))), clock(seconds_of(properties.get("totaltime"))))

    def set_volume(self, arguments):
        if not arguments:
            raise ToolError("Give volume, change or mute.")
        if "volume" in arguments:
            rpc("Application.SetVolume", volume=arguments["volume"])
        elif "change" in arguments:
            current = (rpc("Application.GetProperties", properties=["volume"]) or {}).get("volume", 0)
            rpc("Application.SetVolume", volume=min(max(current + arguments["change"], 0), 100))
        if "mute" in arguments:
            rpc("Application.SetMute", mute=arguments["mute"])
        state = rpc("Application.GetProperties", properties=["volume", "muted"]) or {}
        return "Volume %s%s." % (state.get("volume"), ", muted" if state.get("muted") else "")

    def tracks(self, kind):
        player_id = playing_player()["playerid"]
        names = {"subtitles": ["subtitles", "currentsubtitle", "subtitleenabled"],
                 "audio": ["audiostreams", "currentaudiostream"]}[kind]
        return player_id, rpc("Player.GetProperties", playerid=player_id, properties=names) or {}

    @staticmethod
    def matching(tracks, language):
        """The tracks of a language, by its name, as Portuguese or português, or its code, as por. The codes of a name
        are in order of preference, so Brazilian Portuguese comes first for Portuguese."""
        wanted = plain(language)
        codes = LANGUAGES.get(wanted, (wanted,))
        rank = lambda track: codes.index(track_code(track)) if track_code(track) in codes else len(codes)
        found = [track for track in tracks if track_code(track) in codes
                 or (len(wanted) > 3 and wanted in plain(track.get("name") or ""))]
        return sorted(found, key=rank)

    def set_subtitles(self, arguments):
        player_id, state = self.tracks("subtitles")
        tracks = state.get("subtitles") or []
        listed = [track_name(track) for track in tracks]
        if arguments.get("enabled") is False:
            rpc("Player.SetSubtitle", playerid=player_id, subtitle="off")
            return {"subtitles": "off", "available": listed}
        if arguments.get("language"):
            found = self.matching(tracks, arguments["language"])
            if not found:
                raise ToolError("No subtitles in %s. The video has: %s." % (arguments["language"], ", ".join(listed) or "none"))
            rpc("Player.SetSubtitle", playerid=player_id, subtitle=found[0]["index"], enable=True)
            return {"subtitles": track_name(found[0]), "available": listed}
        if arguments.get("enabled"):
            if not tracks:
                raise ToolError("The video has no subtitles.")
            rpc("Player.SetSubtitle", playerid=player_id, subtitle="on")
        player_id, state = self.tracks("subtitles")
        current = state.get("currentsubtitle") or {}
        return {"subtitles": track_name(current) if state.get("subtitleenabled") and current else "off", "available": listed}

    def set_audio_language(self, arguments):
        player_id, state = self.tracks("audio")
        tracks = state.get("audiostreams") or []
        listed = [track_name(track) for track in tracks]
        found = self.matching(tracks, arguments["language"])
        if not found:
            raise ToolError("No audio in %s. The video has: %s." % (arguments["language"], ", ".join(listed) or "none"))
        rpc("Player.SetAudioStream", playerid=player_id, stream=found[0]["index"])
        return {"audio": track_name(found[0]), "available": listed}

    def notify(self, arguments):
        seconds = arguments.get("seconds", 6)
        xbmcgui.Dialog().notification(arguments.get("title") or self.heading, arguments["message"],
                                      xbmcgui.NOTIFICATION_INFO, seconds * 1000)
        return "Shown on the TV."

    # Library

    def search_library(self, arguments):
        query, kind, limit = arguments["query"], arguments.get("kind", "all"), arguments.get("limit", 20)
        title_filter = {"field": "title", "operator": "contains", "value": query}
        found = {}
        if kind in ("movie", "all"):
            movies = (rpc("VideoLibrary.GetMovies", properties=["title", "year", "playcount", "resume"], filter=title_filter,
                          limits={"start": 0, "end": limit}) or {}).get("movies") or []
            found["movies"] = [{"movie_id": movie["movieid"], "title": movie["title"], "year": movie.get("year"),
                                "watched": movie.get("playcount", 0) > 0} for movie in movies]
        if kind in ("tvshow", "all"):
            shows = (rpc("VideoLibrary.GetTVShows", properties=["title", "year", "episode", "watchedepisodes"],
                         filter=title_filter, limits={"start": 0, "end": limit}) or {}).get("tvshows") or []
            found["tvshows"] = [{"tvshow_id": show["tvshowid"], "title": show["title"], "year": show.get("year"),
                                 "episodes": show.get("episode"), "watched_episodes": show.get("watchedepisodes")}
                                for show in shows]
        if kind in ("episode", "tvshow", "all"):
            episode_filter = {"or": [title_filter, {"field": "tvshow", "operator": "contains", "value": query}]}
            episodes = (rpc("VideoLibrary.GetEpisodes", properties=["title", "showtitle", "season", "episode", "playcount"],
                            filter=episode_filter, limits={"start": 0, "end": limit}) or {}).get("episodes") or []
            found["episodes"] = [{"episode_id": item["episodeid"], "show": item.get("showtitle"), "season": item.get("season"),
                                  "episode": item.get("episode"), "title": item.get("title"),
                                  "watched": item.get("playcount", 0) > 0} for item in episodes]
        if not any(found.values()):
            return {"found": 0, "note": "Nothing in the video library of Kodi matches. The videos may be in an add-on, "
                                        "as Easy Movie, whose tools search them."}
        return found

    def play_library_item(self, arguments):
        given = [key for key in ("movie_id", "episode_id") if key in arguments]
        if len(given) != 1:
            raise ToolError("Give exactly one of movie_id or episode_id.")
        item = {"movieid": arguments["movie_id"]} if "movie_id" in arguments else {"episodeid": arguments["episode_id"]}
        rpc("Player.Open", item=item, options={"resume": not arguments.get("from_start", False)})
        return "Playing."

    # Add-ons and screens

    def addons(self, kind):
        kinds = ["video", "audio", "executable"] if kind == "all" else [{"music": "audio", "program": "executable"}.get(kind, kind)]
        found = {}
        for content in kinds:
            for addon_type in ("xbmc.python.pluginsource", "xbmc.python.script"):
                try:
                    result = rpc("Addons.GetAddons", type=addon_type, content=content, enabled=True,
                                 properties=["name", "summary"]) or {}
                except ToolError:
                    continue
                for addon in result.get("addons") or []:
                    found.setdefault(addon["addonid"], {"addon_id": addon["addonid"], "name": addon.get("name", ""),
                                                        "summary": addon.get("summary", ""), "kind": content.replace("audio", "music").replace("executable", "program")})
        return sorted(found.values(), key=lambda addon: addon["name"].casefold())

    def list_addons(self, arguments):
        return {"addons": self.addons(arguments.get("kind", "all"))}

    def open_addon(self, arguments):
        addon_id = arguments["addon_id"]
        if addon_id not in {addon["addon_id"] for addon in self.addons("all")}:
            raise ToolError("No add-on with the id %s can be opened. list_addons gives the ids." % addon_id)
        rpc("Addons.ExecuteAddon", addonid=addon_id)
        return "Opened %s." % addon_id

    def open_screen(self, arguments):
        rpc("GUI.ActivateWindow", window=SCREENS[arguments["screen"]])
        return "Opened %s." % arguments["screen"]

    def press_button(self, arguments):
        for _ in range(arguments.get("times", 1)):
            if arguments["button"] == "home":
                rpc("Input.Home")
            else:
                rpc("Input.ExecuteAction", action=BUTTONS[arguments["button"]])
            time.sleep(0.15)
        return "Pressed. The screen is now: %s." % xbmc.getInfoLabel("System.CurrentWindow")

    def type_text(self, arguments):
        if not xbmc.getCondVisibility("Window.IsActive(virtualkeyboard)"):
            raise ToolError("No keyboard is open on the screen.")
        rpc("Input.SendText", text=arguments["text"], done=bool(arguments.get("submit")))
        return "Typed."

    # Power

    def power(self, arguments, command, what):
        found = player()
        if found and not arguments.get("force"):
            title = (playing() or {}).get("title") or "something"
            raise ToolError("%s is playing. Ask the user first, and call again with force true if they agree." % title)
        self.log("%s asked by the assistant" % what)
        threading.Timer(POWER_DELAY, xbmc.executebuiltin, args=(command,)).start()
        return "%s in %d seconds." % (what, POWER_DELAY)

    def restart_kodi(self, arguments):
        return self.power(arguments, "RestartApp", "Kodi restarts")

    def reboot_device(self, arguments):
        return self.power(arguments, "Reboot", "The device restarts")
