"""Movie and series catalog, movie and series details, and the modal list and repository managers."""

from concurrent.futures import ThreadPoolExecutor
import functools
import hashlib
import itertools
import json
import os
import posixpath
import re
import threading
import time
import uuid
from urllib.parse import quote, unquote, urlencode, urlsplit

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import (cinemeta, community, controls, direct, downloads, drives, folders, github, m3u, movies_menu,
                           phonelink, priority, probe, search, series, sourcelist, storage, stremio, torrents)
from resources.lib.downloads import (DIRECT_JOBS, LOW_SPACE, PICKS_FILE, adopted_pick, engine, engine_settings, free_space,
                                     picked_label, size_bytes)
from resources.lib.watcher import Watcher


ADDON = storage.ADDON
TITLE = ADDON.getAddonInfo("name")
PATH = ADDON.getAddonInfo("path")
MEDIA = os.path.join(PATH, "resources", "skins", "default", "media")
ACTION_LEFT, ACTION_RIGHT, ACTION_UP, ACTION_DOWN = 1, 2, 3, 4
ACTION_BACK = (10, 92)
ACTION_CONTEXT_MENU = 117
TOOLBAR, GROUPS, CHANNELS = 100, 200, 300
DETAILS_PLAY, DETAILS_FAVORITE, DETAILS_REMOVE = 201, 202, 203
SERIES_SEASONS, SERIES_EPISODES = 300, 400
# Fixed groups at the top of the list, in this order.
CONTINUE_GROUP, FAVORITES_GROUP, MOVIES_GROUP, SERIES_GROUP = 0, 1, 2, 3
# A movie stopped before this many seconds starts from the beginning next time.
RESUME_AFTER = 60
GROUP_TITLE, GROUP_COUNT, CHANNELS_EMPTY = 401, 402, 403
MANAGER_LISTS, MANAGER_EMPTY = 100, 300
MANAGER_ADD, MANAGER_SETTINGS, MANAGER_CLOSE, MANAGER_GITHUB, MANAGER_REMOVED = 201, 202, 203, 204, 205
CATALOG_WATCH, CATALOG_MY_LIST, CATALOG_SOURCES = 201, 202, 203
SOURCES_ORDER, SOURCES_FILTERS, SOURCES_LIST = 202, 300, 500
# The order of the sources chosen last.
SOURCES_FILE = os.path.join(storage.PROFILE, "sources.json")
# Seconds after which the addons that have not answered are named as late. They can still answer until their request
# times out.
SOURCES_LATE = 8
# Seconds the sources wait to show what arrived, so the answers of addons that come together show at once, and seconds
# they wait after the last key in the list, so the list does not change while the user moves in it.
SOURCES_PAINT, SOURCES_KEYS = 0.25, 1.0
# Rows of the list on the screen, and the flags of a row.
SOURCES_ROWS, SOURCES_FLAGS = 7, 4
ORDER_NAMES = {"best": 30701, "quality": 30702, "size": 30703, "seeds": 30704, "addon": 30705}
SOURCE_GROUPS = {"quality": 30702, "kind": 30706, "language": 30707, "addon": 30705}
LANGUAGE_NAMES = {"PT-BR": 30711, "PT": 30712, "EN": 30713, "ES": 30714, "FR": 30715, "IT": 30716, "DE": 30717,
                  "JA": 30718, "KO": 30719, "ZH": 30720, "RU": 30721, "MULTI": 30722, "DUAL": 30723, "SUBS": 30724}
# The flag of each language, drawn by tools/generate_easy_movie_flags.py. Other languages show their code over
# flag-other.png.
FLAGS = {"PT-BR": "flag-br.png", "PT": "flag-pt.png", "EN": "flag-gb.png", "ES": "flag-es.png", "FR": "flag-fr.png",
         "IT": "flag-it.png", "DE": "flag-de.png", "JA": "flag-jp.png", "KO": "flag-kr.png", "ZH": "flag-cn.png",
         "RU": "flag-ru.png", "MULTI": "flag-multi.png", "DUAL": "flag-dual.png", "SUBS": "flag-subs.png"}
ADDONS_LIST, ADDONS_ADD, ADDONS_DISCOVER, ADDONS_CLOSE = 100, 201, 202, 203
DISCOVER_LIST, DISCOVER_EMPTY, DISCOVER_SEARCH, DISCOVER_SHOW, DISCOVER_CLOSE = 100, 300, 201, 202, 203
PHONE_CANCEL = 201
SEARCH_BOX, SEARCH_CLEAR, SEARCH_FILTERS, SEARCH_RESULTS = 201, 202, 300, 500
# Names of the filters of a search before those of its sources, which are named after them.
FILTER_NAMES = {"all": 30442, "movie": 30201, "series": 30117}
# The addons of stremio-addons.net, saved for a day.
COMMUNITY_FILE = os.path.join(storage.PROFILE, "community.json")
# What Show lists of the addons of stremio-addons.net, in the order OK goes through: what they give, and its name.
SHOW_FILTERS = [("", 30404), ("stream", 30285), ("catalog", 30284)]
# Seconds the QR code stays on the screen after its addon was added, so the TV says so.
PHONE_DONE_SECONDS = 2
# Types of the addon catalogs that are shown.
CATALOG_TYPES = ("movie", "series", "anime")
RESOURCE_NAMES = {"catalog": 30284, "meta": 30287, "stream": 30285, "subtitles": 30286}
TYPE_NAMES = {"movie": 30201, "series": 30117, "channel": 30288, "tv": 30409}
# The catalog loads its next page when the selection gets this close to the last poster.
LOAD_MORE_BEFORE = 12
DOWNLOADS_LIST, DOWNLOADS_FILTERS, DOWNLOADS_ORDER, DOWNLOADS_AT_ONCE = 500, 300, 310, 311
DOWNLOADS_MAGNET, DOWNLOADS_FILE, DOWNLOADS_FOLDER, DOWNLOADS_CLEAR = 201, 202, 203, 205
DOWNLOADS_BUTTONS = (DOWNLOADS_MAGNET, DOWNLOADS_FILE, DOWNLOADS_FOLDER, DOWNLOADS_CLEAR)
# Seconds between updates of the download list.
DOWNLOADS_REFRESH = 2
# The orders of the list of Downloads and their names. Priority, the order in which they download, comes first.
DOWNLOAD_ORDERS = [("priority", 30468), ("name", 30469), ("progress", 30470), ("size", 30471), ("added", 30472),
                   ("status", 30473), ("speed", 30474)]
# The filters of the list of Downloads and their names.
DOWNLOAD_FILTERS = [("all", 30461), ("active", 30183), ("queued", 30351), ("paused", 30464), ("finished", 30465),
                    ("waiting", 30466)]
# The filters in the order by status: what downloads first.
GROUP_RANK = {"active": 0, "queued": 1, "paused": 2, "waiting": 3, "finished": 4}
# The order of the list of Downloads, kept when Easy Movie closes.
DOWNLOADS_VIEW_FILE = os.path.join(storage.PROFILE, "downloads.json")
# Above this many lists, a repository search first asks for a filter such as a country code.
FILTER_ABOVE = 30
# Delay before the catalog follows the highlighted group, so fast scrolling stays smooth.
FOLLOW_DELAY = 0.3
# Cinemeta lookups made at the same time for the videos of folders.
LOOKUP_WORKERS = 4
# The screens Easy Movie opens when asked, as by the AI assistant: the argument of RunScript, see screen_request.
SCREEN_NAMES = ("home", "series", "downloads", "search", "details", "sources")
# The message of NotifyAll that tells Easy Movie, while it is open, to do what it was asked, see ScreenMonitor.
OPEN_MESSAGE = "open"
# A screen asked for that waited longer than this, as behind a dialog of Kodi left open, is not opened.
REQUEST_SECONDS = 30
# Seconds a screen asked for waits for the dialogs over the main window to close, and for the main window to show.
FORWARD_SECONDS = 3
# Seconds Easy Movie, starting, waits for a dialog over the screen to close, as Kodi opens no window while one is open.
OPEN_SECONDS = 30
# An Easy Movie whose main window has not shown this long after it asked Kodi for it never will, see show_again.
STUCK_SECONDS = 10
# The main window, and the ids Kodi gives the windows of scripts, where a second start looks for it, see stuck_windows.
MAIN_XML = "script-m3u-movies-main.xml"
PYTHON_WINDOWS = range(13000, 13100)

# Toolbar above the groups: icon, label and the MainWindow method it runs. Add new tools here.
TOOLS = [
    ("search.png", 30002, "search"),
    ("check.png", 30016, "check_group"),
    ("puzzle.png", 30270, "open_addons"),
    ("gear.png", 30061, "open_manager"),
    ("download.png", 30160, "open_downloads"),
]

# Genres of Cinemeta and their names. Series also have the last three.
GENRES = {"Action": 30230, "Adventure": 30231, "Animation": 30232, "Biography": 30233, "Comedy": 30234,
          "Crime": 30235, "Documentary": 30236, "Drama": 30237, "Family": 30238, "Fantasy": 30239,
          "History": 30240, "Horror": 30241, "Mystery": 30242, "Romance": 30243, "Sci-Fi": 30244, "Sport": 30245,
          "Thriller": 30246, "War": 30247, "Western": 30248, "Reality-TV": 30249, "Talk-Show": 30250,
          "Game-Show": 30251}
SERIES_ONLY_GENRES = ("Reality-TV", "Talk-Show", "Game-Show")
# Other genres Cinemeta gives titles, which have no category.
OTHER_GENRES = {"Short": 30252, "Music": 30253, "Musical": 30254, "News": 30255, "TV Movie": 30256,
                "Action & Adventure": 30257, "Sci-Fi & Fantasy": 30258, "Talk": 30259, "Film-Noir": 30260}


def text(string_id, *arguments):
    return ADDON.getLocalizedString(string_id).format(*arguments)


def notify(message):
    xbmcgui.Dialog().notification(TITLE, message, ADDON.getAddonInfo("icon"), 4000)


def busy(active):
    xbmc.executebuiltin("ActivateWindow(busydialognocancel)" if active else "Dialog.Close(busydialognocancel)")


def suggested_name(source):
    if source.lower().startswith(("http://", "https://")):
        parts = urlsplit(source)
        stem = os.path.splitext(os.path.basename(parts.path))[0]
        return parts.hostname + (" - " + stem if stem and stem.lower() not in ("get", "playlist", "index") else "")
    return os.path.splitext(os.path.basename(source.rstrip("/")))[0] or source


def add_list():
    """Ask for a list and add it. Returns True when a list was added."""
    dialog = xbmcgui.Dialog()
    choice = dialog.select(text(30006), [text(30004), text(30005), text(30138)])
    kind = "m3u"
    if choice == 0:
        source = dialog.input(text(30007), "http://").strip()
        if not source.lower().startswith(("http://", "https://")) or len(source) < 12:
            return False
    elif choice == 1:
        source = dialog.browseSingle(1, text(30008), "files", ".m3u|.m3u8|.txt")
        if not source:
            return False
    elif choice == 2:
        source = dialog.browseSingle(0, text(30139), "files").rstrip("/")
        if not source:
            return False
        kind = "folder"
    else:
        return False
    default_name = suggested_name(source)
    name = dialog.input(text(30009), default_name).strip() or default_name
    busy(True)
    try:
        item, channels = storage.add_list(name, source, kind)
    except Exception as error:
        busy(False)
        dialog.ok(TITLE, text(30011, error))
        return False
    busy(False)
    storage.update_list(item["id"], count=len(channels))
    notify(text(30010, name, len(channels)))
    return True


def item_id(item):
    """Identity of a catalog item for favorites: the stream of a movie or the key of a series."""
    return "series:" + item["key"] if item.get("series") else item["channel"]["id"]


def short_id(prefix, key):
    """The id the AI assistant knows an entry ("v") or a series ("s") of the lists by, as their own ids are the
    addresses of their streams. See assistant.py and MainWindow.library_item."""
    return prefix + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def is_title(item):
    """Whether an item is a title of the catalog, which has no list, and not an entry of the lists."""
    return "list" not in item


def favorite_key(item):
    return item["id"] if is_title(item) else item_id(item)


def type_name(kind):
    return text(TYPE_NAMES[kind]) if kind in TYPE_NAMES else kind.capitalize()


def item_name(item):
    return item["name"] if item.get("series") else item["channel"]["name"]


def item_aliases(item):
    """Other identities of a series joined from several, which its favorites may have been saved under."""
    return ["series:" + key for key in item.get("aliases", [])]


def is_favorite(item, favorites):
    return any(key in favorites for key in [item_id(item), *item_aliases(item)])


def merge_series(shows):
    """Join the series of the lists that are one title of the catalog, by their Cinemeta id, as a series downloaded
    from two addons that name it differently. The one with the most episodes keeps its name and poster, and the keys
    of the others stay as its aliases."""
    by_id, merged = {}, []
    for show in shows:
        meta_id = (show.get("meta") or {}).get("id")
        if not meta_id:
            merged.append(show)
        elif meta_id not in by_id:
            by_id[meta_id] = [show]
            merged.append(by_id[meta_id])
        else:
            by_id[meta_id].append(show)
    for index, members in enumerate(merged):
        if not isinstance(members, list):
            continue
        if len(members) == 1:
            merged[index] = members[0]
            continue
        members.sort(key=lambda show: -len(show["episodes"]))
        show = dict(members[0])
        show["episodes"] = sorted((entry for member in members for entry in member["episodes"]),
                                  key=lambda entry: (entry["episode"]["season"], entry["episode"]["number"]))
        show["seasons"] = sorted({entry["episode"]["season"] for entry in show["episodes"]})
        show["groups"] = list(dict.fromkeys(group for member in members for group in member["groups"]))
        show["aliases"] = [key for member in members[1:] for key in [member["key"], *member.get("aliases", [])]]
        merged[index] = show
    return merged


def item_entries(item):
    """Playable entries of a catalog item: the movie itself or the episodes of a series."""
    return item["episodes"] if item.get("series") else [item]


def time_text(seconds):
    hours, rest = divmod(int(seconds), 3600)
    return "%d:%02d:%02d" % (hours, rest // 60, rest % 60) if hours else "%d:%02d" % (rest // 60, rest % 60)


def resumable(state):
    return bool(state) and not state.get("watched") and state.get("position", 0) >= RESUME_AFTER


def next_episode(show, progress):
    """Episode to continue with: the one stopped midway, or the first unwatched after the last watched one."""
    episodes = show["episodes"]
    states = [progress.get(entry["channel"]["id"], {}) for entry in episodes]
    touched = [(state["time"], index) for index, state in enumerate(states)
               if state.get("watched") or resumable(state)]
    if not touched:
        return episodes[0], False
    last = max(touched)[1]
    if not states[last].get("watched"):
        return episodes[last], True
    for index in list(range(last + 1, len(episodes))) + list(range(last)):
        if not states[index].get("watched"):
            return episodes[index], True
    return episodes[0], True


def play_source(source, watcher):
    """Play a direct link of the sources of a title, with its title and poster, and the controls of the watcher."""
    url = source["url"]
    if source.get("headers"):
        # Kodi takes the request headers of a stream after a | in its address.
        url += "|" + urlencode(source["headers"])
    item = xbmcgui.ListItem(source["title"])
    item.setArt({"poster": source.get("poster", ""), "thumb": source.get("poster", "")})
    if ".m3u8" in source["url"]:
        item.setMimeType("application/vnd.apple.mpegurl")
        item.setContentLookup(False)
    watcher.play_link(url, item, source["title"])


CANCELLED = object()


def display_name(entry):
    """Name shown in messages: the movie name, or the series and episode code for an episode."""
    if "episode" in entry:
        return entry["episode"]["show"] + " " + episode_code(entry)
    return entry["channel"]["name"]


def is_local(entry):
    """Whether an entry is a video file of a folder list, which can be renamed and deleted."""
    return entry.get("folder", False)


def subtitle_target(entry, show=None):
    """What a movie or an episode of show is, to look up its subtitles online: its IMDb id when Cinemeta gave one,
    or its name and year, and the path of a video file."""
    channel = entry["channel"]
    path = m3u.base_url(channel["url"]) if is_local(entry) else ""
    episode = entry.get("episode")
    if episode:
        meta = (show or {}).get("meta") or {}
        return {"kind": "series", "imdb": meta.get("id") or "", "title": episode["show"], "year": meta.get("year") or 0,
                "season": episode["season"], "episode": episode["number"], "path": path}
    meta = entry.get("meta") or {}
    title, year = (meta["name"], meta.get("year") or 0) if meta.get("name") else folders.title_and_year(channel["name"])
    return {"kind": "movie", "imdb": meta.get("id") or "", "title": title, "year": year, "path": path}


def local_paths(item):
    return [m3u.base_url(entry["channel"]["url"]) for entry in item_entries(item)]


def video_thumbnail(path):
    """A frame of the video, extracted by Kodi the first time it is shown."""
    return "image://video@" + quote(path, safe="") + "/"


def genre_name(genre):
    string_id = GENRES.get(genre) or OTHER_GENRES.get(genre)
    return text(string_id) if string_id else genre


def meta_line(meta, duration=""):
    """Year, IMDb rating, genres and duration of a movie or series, as one line."""
    parts = [duration] if duration else []
    if meta.get("year"):
        parts.append(str(meta["year"]))
    if meta.get("rating"):
        parts.append(text(30155, meta["rating"]))
    if meta.get("genres"):
        parts.append(", ".join(genre_name(genre) for genre in meta["genres"][:3]))
    return "  ·  ".join(parts)


def reason_text(reason):
    """Short reason in the interface language. Network errors are reported as no answer."""
    return reason if reason.startswith("HTTP") else text(30137)


def check_with_progress(channel, name):
    """Check a stream while showing a dialog that can be cancelled. Returns None, a reason, or CANCELLED."""
    result = []
    worker = threading.Thread(target=lambda: result.append(probe.check(channel["url"], ADDON.getSettingInt("check_timeout"))),
                              daemon=True)
    worker.start()
    # Most streams answer at once, so the dialog only appears for slow ones.
    worker.join(0.7)
    if result:
        return result[0]
    progress = xbmcgui.DialogProgress()
    progress.create(TITLE, text(30136, name))
    monitor = xbmc.Monitor()
    while worker.is_alive():
        if progress.iscanceled() or monitor.waitForAbort(0.1):
            progress.close()
            return CANCELLED
    progress.close()
    return result[0] if result else None


def episode_code(entry):
    return text(30133, entry["episode"]["season"], entry["episode"]["number"])


def duration_text(seconds):
    if seconds < 60:
        return ""
    hours, minutes = divmod(seconds // 60, 60)
    return text(30112, hours, minutes) if hours else text(30113, minutes)


def season_name(season):
    # Old cartoons are numbered by year, as in 1940, which is clearer alone.
    if season == 0:
        return text(30218)
    return str(season) if season > 1000 else text(30120, season)


def downloaded_text(episodes, downloaded):
    """What is on the device, for a movie, with episodes None, or for a series. Empty when nothing is."""
    if not downloaded:
        return ""
    if episodes is None:
        return text(30370)
    return text(30372) if episodes == 1 else text(30371, episodes)


def show_downloaded(window, downloaded, line, name="library"):
    """Set the line of a details window that names where a title is. With what is downloaded, it moves to the
    property downloaded, which the window shows in green after a check."""
    window.setProperty("downloaded", "  ·  ".join(part for part in (downloaded, line) if part) if downloaded else "")
    window.setProperty(name, "" if downloaded else line)


def export_list(item):
    removed = storage.get_removed()
    try:
        channels = storage.load_channels(item, ADDON.getSettingInt("refresh_hours"))
    except Exception as error:
        xbmcgui.Dialog().ok(TITLE, text(30011, error))
        return
    folder = xbmcgui.Dialog().browseSingle(3, text(30034), "files")
    if not folder:
        return
    file_name = re.sub(r'[\\/:*?"<>|]+', "_", item["name"]).strip() + ".m3u"
    path = folder.rstrip("/\\") + "/" + file_name
    output = xbmcvfs.File(path, "w")
    try:
        written = output.write(bytearray(m3u.write(
            [channel for channel in channels if channel["id"] not in removed]).encode("utf-8")))
    finally:
        output.close()
    xbmcgui.Dialog().ok(TITLE, text(30035 if written else 30047, path))


class MainWindow(xbmcgui.WindowXML):
    """The toolbar and the groups on the left, posters on the right.

    The first groups hold the movies and series of the lists and folders. After them come the catalogs of Cinemeta
    and of the addons, which load page by page, and the genres of Cinemeta, with movies and series together. Favorites
    holds both: entries of the lists and titles of the catalog. Titles of the catalog that are also in the lists can be
    played from their details. Search and Downloads open screens of their own, see SearchWindow and DownloadsWindow.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.loaded = False
        self.all_entries = []
        # Each group has its name and either its members, for the lists, or the sources of a catalog.
        self.groups = []
        # The posters shown: entries of the lists and titles of the catalog.
        self.items = []
        self.shown_index = -1
        self.shown_name = None
        # What the posters show: ("group", name) for a group of the lists, or the sources of a catalog.
        self.shown_key = None
        # Loaded pages of the catalogs by their sources, so returning to a catalog is instant. page is the one shown.
        self.pages, self.page = {}, None
        self.manifests = {}
        self.follow_timer = None
        # A group is built by one call at a time. A newer request stops an older one, see follow_group.
        self.show_lock = threading.Lock()
        self.requests = itertools.count()
        self.request = 0
        self.grid_position = -1
        self.start_group = None
        # The screen to open over the main window once it shows, see run.
        self.start_screen = None
        self.movies, self.shows, self.catalog, self.progress = [], [], [], {}
        # The search screen and the Downloads screen as they were left, see searches and downloads_screen.
        self.search_state = None
        self.downloads_state = None
        self.watcher = Watcher(self.on_failure, self.on_progress, self.following)
        # Made on the thread of the windows, which runs what it is told, see ScreenMonitor.
        self.screen_monitor = ScreenMonitor()
        self.screen_monitor.follow = self.follow_request

    def onInit(self):
        self.window_id = xbmcgui.getCurrentWindowId()
        on_top(self.window_id)
        # Also called when returning from full screen video. Keep the current state then.
        if self.loaded:
            return
        self.loaded = True
        self.toolbar = self.getControl(TOOLBAR)
        self.group_list = self.getControl(GROUPS)
        self.channel_list = self.getControl(CHANNELS)
        tools = []
        for icon, label, _ in TOOLS:
            item = xbmcgui.ListItem(text(label))
            item.setArt({"icon": os.path.join(MEDIA, icon)})
            tools.append(item)
        self.toolbar.addItems(tools)
        self.reload()
        self.setFocusId(GROUPS)
        # The screen Easy Movie was started on, or asked for while it opened, opens over the main window from its loop,
        # once this returns. One asked for later is newer: STACK.wanted, taken before the window showed, see
        # follow_request, and the one still waiting in the property.
        if STACK.wanted is None:
            STACK.wanted = self.start_screen
        self.start_screen = None
        if STACK.wanted is not None or xbmcgui.Window(10000).getProperty(movies_menu.OPEN_PROPERTY):
            wake()

    # Data

    def reload(self):
        """Load every list again and rebuild the groups, keeping the current position."""
        position = self.channel_list.getSelectedPosition()
        removed = storage.get_removed()
        hours = ADDON.getSettingInt("refresh_hours")
        entries, failed = [], []
        busy(True)
        try:
            for item in storage.get_lists():
                folder = storage.is_folder(item)
                try:
                    channels = storage.load_channels(item, hours)
                except Exception:
                    failed.append(item["name"])
                    continue
                visible = [channel for channel in channels if channel["id"] not in removed]
                if item.get("count") != len(visible):
                    storage.update_list(item["id"], count=len(visible))
                entries += [{"channel": channel, "list": item["id"], "list_name": item["name"], "folder": folder}
                            for channel in visible]
        finally:
            busy(False)
        if failed:
            notify(text(30064, ", ".join(failed)))
        self.all_entries = entries
        self.movies, self.shows = series.build(entries)
        # Newest movies first, such as a finished download. Movies added together keep the order of their lists.
        added = storage.added_times([(movie["channel"]["id"], movie["folder"]) for movie in self.movies])
        self.movies.sort(key=lambda movie: -added.get(movie["channel"]["id"], 0))
        for show in self.shows:
            show["folder"] = show["episodes"][0]["folder"]
            show["list"] = show["episodes"][0]["list"]
        self.catalog = self.movies + self.shows
        self.apply_metadata()
        self.build_groups(position)
        self.start_lookup()
        if self.search_state:
            # A movie removed from the results of a search leaves them too.
            self.search_state.library_changed()

    # Details of the videos of folders, from Cinemeta

    def apply_metadata(self):
        """Give the videos of folders their Cinemeta details, and a poster when the folder has none."""
        metadata = storage.get_metadata()
        for item in self.catalog:
            if not is_local(item):
                continue
            meta = item["meta"] = metadata.get(item_id(item)) or {}
            art = item if item.get("series") else item["channel"]
            local = art.setdefault("local_logo", art["logo"])
            art["logo"] = local or meta.get("poster") or ("" if item.get("series") else video_thumbnail(local_paths(item)[0]))
        self.shows = merge_series(self.shows)
        self.catalog = self.movies + self.shows

    def lookup_query(self, item):
        if item.get("series"):
            return "series", item["name"], 0
        title, year = folders.movie_query(item["channel"])
        return "movie", title, year

    def start_lookup(self):
        """Look up the folder videos that have no details yet, then show them. Runs on a thread."""
        if not ADDON.getSettingBool("folder_metadata"):
            return
        known = storage.get_metadata()
        origins = storage.get_origins()

        def origin_of(item):
            return next((origins[path] for path in local_paths(item) if origins.get(path, {}).get("id")), None)

        def missing(item):
            """Whether an item has no details yet. One that had no match is looked up again once its videos are
            known to be of a title of the catalog, as a torrent whose files arrive after the folder was read."""
            details = known.get(item_id(item))
            if details is None:
                return True
            origin = None if details.get("id") else origin_of(item)
            return bool(origin) and details.get("tried") != origin["id"]

        pending = [item for item in self.catalog if is_local(item) and missing(item)]
        if not pending or getattr(self, "lookup_running", False):
            return
        self.lookup_running = True

        def lookup(item):
            try:
                # A video downloaded from Cinemeta has the details of its title, without a search by its name. One
                # downloaded from an addon, whose ids Cinemeta does not know, is searched by the name of its title.
                # Without a match, the id of the title is kept as tried, so it is not looked up every time.
                origin = origin_of(item)
                if origin and origin["id"].startswith("tt"):
                    return item_id(item), cinemeta.details(origin["kind"], origin["id"]) or {"tried": origin["id"]}
                if origin and origin.get("name"):
                    year = origin.get("year") or self.addon_year(origin)
                    return item_id(item), cinemeta.lookup(origin["kind"], origin["name"], year) or {"tried": origin["id"]}
                # An empty result marks a video with no match, so it is not looked up every time.
                return item_id(item), cinemeta.lookup(*self.lookup_query(item)) or {}
            except Exception:
                return item_id(item), None

        def run():
            try:
                with ThreadPoolExecutor(max_workers=LOOKUP_WORKERS) as executor:
                    found = dict(executor.map(lookup, pending))
                found = {key: value for key, value in found.items() if value is not None}
                if found:
                    storage.save_metadata(found)
                    self.apply_metadata()
                    self.build_groups()
            finally:
                self.lookup_running = False

        threading.Thread(target=run, daemon=True).start()

    def addon_year(self, origin):
        """The year of a title of an addon, from its details, for the downloads whose catalog page had none. 0 when
        no addon gives it."""
        base = next((base for base, manifest in self.manifests.items()
                     if stremio.has_meta(manifest, origin["kind"], origin["id"])), None)
        if not base:
            return 0
        meta = stremio.meta(base, origin["kind"], origin["id"])
        return cinemeta.first_year(meta.get("releaseInfo") or meta.get("year")) or 0

    def build_groups(self, position=None):
        """Rebuild the groups from the loaded lists, for example after playback changed the progress."""
        if position is None:
            position = self.channel_list.getSelectedPosition()
        groups = {}
        for movie in self.movies:
            for name in series.movie_groups(movie["channel"]):
                groups.setdefault(name, []).append(movie)
        for show in self.shows:
            for name in show["groups"]:
                groups.setdefault(name, []).append(show)
        self.progress = storage.get_progress()
        lists = [(text(30116), self.continue_items()), (text(30065), self.favorite_entries()),
                 (text(30003), self.movies), (text(30361), self.shows)]
        lists += [(name, members) for name, members in groups.items() if name]
        if "" in groups:
            lists.append((text(30043), groups[""]))
        self.groups = [{"name": name, "members": members} for name, members in lists] + self.catalog_groups()
        self.group_list.reset()
        self.group_list.addItems([xbmcgui.ListItem(group["name"], "" if group.get("sources") else str(len(group["members"])))
                                  for group in self.groups])
        names = [group["name"] for group in self.groups]
        if self.shown_name in names:
            index = names.index(self.shown_name)
        elif self.start_group == "series":
            index = SERIES_GROUP
        else:
            # What is in progress, the favorites or the movies of the lists, else the popular movies of the catalog.
            index = next((index for index in (CONTINUE_GROUP, FAVORITES_GROUP, MOVIES_GROUP) if self.groups[index]["members"]),
                         len(lists))
        self.group_list.selectItem(index)
        with self.show_lock:
            self.show_group(index, max(position, 0))

    def catalog_groups(self):
        """The catalogs of Cinemeta, those of the addons, in the order of each addon, and the genres of Cinemeta."""
        year = str(time.localtime().tm_year)
        groups = []
        for string_id, key in ((30362, ("top", None)), (30364, ("imdbRating", None)), (30366, ("year", year))):
            groups += [{"name": text(string_id, year), "sources": [("movie", key)]},
                       {"name": text(string_id + 1, year), "sources": [("series", key)]}]
        self.manifests = {}
        for addon in storage.get_addons():
            manifest, base = addon["manifest"], stremio.base_url(addon["url"])
            self.manifests[base] = manifest
            order = {(catalog.get("type"), catalog.get("id")): index for index, catalog in enumerate(manifest.get("catalogs") or [])}
            found = sorted((order.get((kind, catalog_id), 0), kind, catalog_id, name, pages, named)
                           for kind in CATALOG_TYPES
                           for catalog_id, name, named, pages in stremio.browsable_catalogs(manifest, kind))
            names = [name for _, _, _, name, _, _ in found]
            for _, kind, catalog_id, name, pages, named in found:
                # Catalogs of movies and series often share a name, as Netflix, so their type tells them apart.
                if names.count(name) > 1:
                    name = "%s  ·  %s" % (name, type_name(kind))
                # The header names the addon when the group does not, to keep the groups short.
                groups.append({"name": name, "header": name if named else "%s  ·  %s" % (name, manifest["name"]),
                               "sources": [(kind, ("addon", base, kind, catalog_id, pages))]})
        for genre in sorted(GENRES, key=lambda genre: genre_name(genre).casefold()):
            kinds = ("series",) if genre in SERIES_ONLY_GENRES else ("movie", "series")
            groups.append({"name": genre_name(genre), "sources": [(kind, ("top", genre)) for kind in kinds]})
        return groups

    def favorite_entries(self):
        """Favorites of the lists, then the titles saved from the catalog, newest first.

        A title of the catalog that is also in the lists becomes a favorite of the lists, so it shows once, and plays
        with its progress."""
        titles = []
        for title in storage.get_watchlist():
            entry = self.library_entry(title["kind"], title)
            if entry is None:
                titles.append(title)
                continue
            storage.toggle_watchlist(title["kind"], title)
            if not is_favorite(entry, storage.get_favorites()):
                storage.toggle_favorite(item_id(entry))
        by_id = {}
        for item in self.catalog:
            for key in [item_id(item), *item_aliases(item)]:
                by_id[key] = item
        found = []
        for favorite in storage.get_favorites():
            if favorite in by_id and not any(item is by_id[favorite] for item in found):
                found.append(by_id[favorite])
        return found + titles

    def continue_items(self):
        """Movies stopped midway and series with watched episodes left to watch, most recent first."""
        started = []
        for movie in self.movies:
            state = self.progress.get(movie["channel"]["id"])
            if resumable(state):
                started.append((state["time"], movie))
        for show in self.shows:
            states = [self.progress.get(entry["channel"]["id"], {}) for entry in show["episodes"]]
            if all(state.get("watched") for state in states):
                continue
            times = [state["time"] for state in states if state.get("watched") or resumable(state)]
            if times:
                started.append((max(times), show))
        return [item for _, item in sorted(started, key=lambda pair: -pair[0])]

    def show_group(self, index, position=0, stale=None):
        group = self.groups[index]
        if group.get("sources"):
            self.shown_index, self.shown_name = index, group["name"]
            self.open_category(group.get("header", group["name"]), group["sources"], position=position)
            return
        if not storage.get_lists() and index in (MOVIES_GROUP, SERIES_GROUP):
            empty = 30048
        else:
            empty = {CONTINUE_GROUP: 30130, FAVORITES_GROUP: 30066}.get(index, 30046)
        if self.show_items(group["name"], group["members"], position, stale, text(empty)):
            self.shown_index, self.shown_name = index, group["name"]
            self.shown_key, self.page = ("group", group["name"]), None

    def show_items(self, title, items, position=0, stale=None, empty=""):
        """Show posters. Returns False when stale() stopped it before anything changed. empty is the message shown
        when there are none."""
        favorites = set(storage.get_favorites())
        watchlist = {item["id"] for item in storage.get_watchlist()}
        cards = []
        for number, item in enumerate(items, 1):
            # Building thousands of cards takes a while, so a newer group can stop it.
            if stale and number % 200 == 0 and stale():
                return False
            cards.append(self.card(item, favorites, watchlist))
        if stale and stale():
            return False
        self.items = items
        self.getControl(GROUP_TITLE).setLabel(title)
        # Name the group on the check tool, so it is clear which movies it will test.
        check_tool = [method for _, _, method in TOOLS].index("check_group")
        self.toolbar.getListItem(check_tool).setLabel(text(30095, title))
        self.update_count()
        self.channel_list.reset()
        self.channel_list.addItems(cards)
        if items:
            self.channel_list.selectItem(min(position, len(items) - 1))
        self.getControl(CHANNELS_EMPTY).setLabel("" if items else empty)
        return True

    def update_count(self):
        count = len(self.items)
        self.getControl(GROUP_COUNT).setLabel("" if not count else text(30135) if count == 1 else text(30132, count))

    def card(self, item, favorites, watchlist):
        """Poster of a movie or a series, with its detail line and badges."""
        if is_title(item):
            return self.title_card(item, watchlist)
        card = xbmcgui.ListItem(item_name(item), item["list_name"])
        logo = item["logo"] if item.get("series") else item["channel"]["logo"]
        if logo:
            card.setArt({"icon": logo, "thumb": logo, "poster": logo})
        if item.get("series"):
            episode, started = next_episode(item, self.progress)
            count = len(item["episodes"])
            detail = episode_code(episode) if started else (text(30134) if count == 1 else text(30127, count))
            watched = all(self.progress.get(each["channel"]["id"], {}).get("watched") for each in item["episodes"])
        else:
            state = self.progress.get(item["channel"]["id"], {})
            detail = text(30126, time_text(state["position"])) if resumable(state) else duration_text(item["channel"]["duration"])
            watched = state.get("watched", False)
        card.setProperty("duration", detail)
        card.setProperty("favorite", "true" if is_favorite(item, favorites) else "false")
        card.setProperty("watched", "true" if watched else "false")
        return card

    def title_card(self, item, watchlist):
        card = xbmcgui.ListItem(item["name"])
        if item.get("poster"):
            card.setArt({"icon": item["poster"], "thumb": item["poster"], "poster": item["poster"]})
        parts = [str(item["year"])] if item.get("year") else []
        if item.get("rating"):
            parts.append(text(30155, item["rating"]))
        # One space around the dot, so the rating fits under the poster.
        card.setProperty("duration", " · ".join(parts))
        card.setProperty("favorite", "true" if item["id"] in watchlist else "false")
        return card

    def selected_item(self):
        position = self.channel_list.getSelectedPosition()
        return self.items[position] if 0 <= position < len(self.items) else None

    # Catalogs

    def open_category(self, title, sources, position=0):
        """Show a catalog: at once when its first page is loaded, otherwise once it loads on a thread. sources are
        the (kind, key) its titles come from."""
        key = tuple(sources)
        self.shown_key = key
        page = self.pages.get(key)
        if page and not page["loading"]:
            self.page = page
            self.show_items(title, page["items"], position, empty=text(30209))
            return
        self.page = None
        self.show_items(title, [], empty=text(30207))
        if page:
            # Its first page is still loading, and shows when it arrives.
            return
        page = self.pages[key] = {"items": [], "skips": [0] * len(sources), "more": [True] * len(sources),
                                  "loading": True}

        def run():
            try:
                found = self.fetch_next(sources, page)
            except Exception as error:
                del self.pages[key]
                if self.shown_key == key:
                    self.getControl(CHANNELS_EMPTY).setLabel(text(30208, error))
                return
            with self.show_lock:
                page["items"] += found
                page["loading"] = False
                if self.shown_key == key:
                    self.page = page
                    self.show_items(title, page["items"], empty=text(30209))

        threading.Thread(target=run, daemon=True).start()

    def fetch_next(self, sources, page):
        """The next titles of a catalog: the next page of each of its sources that has more, taken in turns. Raises
        the error of the first source when none could be loaded."""
        wanted = [index for index, more in enumerate(page["more"]) if more]

        def get(index):
            kind, key = sources[index]
            try:
                return self.fetch(kind, key, page["skips"][index]), None
            except Exception as error:
                return [], error

        if not wanted:
            return []
        with ThreadPoolExecutor(max_workers=len(wanted)) as executor:
            results = list(executor.map(get, wanted))
        if all(error for _, error in results):
            raise results[0][1]
        known = {item["id"] for item in page["items"] if is_title(item)}
        found = []
        for index, (metas, error) in zip(wanted, results):
            kind, key = sources[index]
            new = self.unique(metas, known, kind, key)
            page["skips"][index] += len(metas)
            page["more"][index] = not error and bool(new) and self.pages_more(key, metas)
            found.append(new)
        return [item for row in itertools.zip_longest(*found) for item in row if item]

    def fetch(self, kind, key, skip):
        """A page of titles. key is ("search", words) for a search of Cinemeta, ("addon", address, type, id, pages)
        for a catalog of an addon, with the words after them for a search of the addon, or a catalog of Cinemeta."""
        if key[0] == "search":
            return cinemeta.search(kind, key[1])
        if key[0] == "addon":
            return stremio.catalog(key[1], key[2], key[3], skip, key[5] if len(key) > 5 else "")
        return cinemeta.catalog(kind, key[0], key[1], skip)

    def pages_more(self, key, metas):
        """Whether a catalog may have another page after these titles. Searches and addon catalogs without skip have
        one page."""
        return bool(metas) and key[0] != "search" and (key[0] != "addon" or key[4])

    def unique(self, metas, known, kind, key):
        """Catalog titles whose id is not in known, which they are added to, with the fields kept for them and their
        kind, movie or series.

        Titles of an addon also keep their type and, when the addon gives details, its address, since their ids
        may not be IMDb ids that Cinemeta knows."""
        found = []
        for meta in metas:
            item = cinemeta.summary(meta)
            if key[0] == "addon":
                # The id of the addon itself. An IMDb id it also gives may be the one of a whole franchise.
                item["id"] = meta.get("id") or item["id"]
            if not item["id"] or item["id"] in known:
                continue
            known.add(item["id"])
            # Anime catalogs list mostly series.
            item["kind"] = "movie" if kind == "movie" else "series"
            if key[0] == "addon":
                item["type"] = meta.get("type") or kind
                if stremio.has_meta(self.manifests.get(key[1], {"resources": []}), item["type"], item["id"]):
                    item["addon"] = key[1]
            found.append(item)
        return found

    def load_more(self):
        """Load the next page of the catalog shown when the selection nears its end. Runs on a thread."""
        page = self.page
        if not page or not any(page["more"]) or page.get("more_loading") or \
                self.channel_list.getSelectedPosition() < len(self.items) - LOAD_MORE_BEFORE:
            return
        page["more_loading"] = True
        sources = self.shown_key

        def run():
            try:
                new = self.fetch_next(sources, page)
            except Exception:
                new = []
                page["more"] = [False] * len(sources)
            with self.show_lock:
                page["items"] += new
                page["more_loading"] = False
                if self.page is page and new:
                    favorites = set(storage.get_favorites())
                    watchlist = {item["id"] for item in storage.get_watchlist()}
                    # Kodi selects the first poster when items are added, so the selection is put back.
                    position = self.channel_list.getSelectedPosition()
                    self.channel_list.addItems([self.card(item, favorites, watchlist) for item in new])
                    self.channel_list.selectItem(position)
                    self.update_count()

        threading.Thread(target=run, daemon=True).start()

    # Navigation

    def focus_channels(self):
        if self.items:
            self.setFocusId(CHANNELS)
            self.grid_position = self.channel_list.getSelectedPosition()

    def onAction(self, action):
        action_id = action.getId()
        focus = self.getFocusId()
        if focus == CHANNELS:
            # Left in the first column does not move the selection, so it leads back to the groups.
            previous, self.grid_position = self.grid_position, self.channel_list.getSelectedPosition()
            if action_id == ACTION_LEFT and self.grid_position == previous:
                self.setFocusId(GROUPS)
                return
            self.load_more()
        if action_id in ACTION_BACK:
            if focus == CHANNELS:
                self.setFocusId(GROUPS)
            else:
                self.shutdown()
        elif action_id == ACTION_CONTEXT_MENU and focus == CHANNELS:
            self.channel_menu()
        elif focus == GROUPS and action_id == ACTION_LEFT:
            # Reach the toolbar without scrolling through the groups above, which would change the group.
            self.follow_now()
            self.setFocusId(TOOLBAR)
        elif focus == GROUPS and action_id == ACTION_RIGHT:
            self.follow_now()
            self.focus_channels()
        elif focus == GROUPS:
            if self.follow_timer:
                self.follow_timer.cancel()
            self.follow_timer = threading.Timer(FOLLOW_DELAY, self.follow_group)
            self.follow_timer.start()

    def follow_now(self):
        if self.follow_timer:
            self.follow_timer.cancel()
        self.follow_group()

    def follow_group(self):
        """Show the highlighted group. Runs on timer threads too, so a group still being built is stopped by
        a newer request instead of replacing the group shown after it."""
        request = self.request = next(self.requests)
        with self.show_lock:
            index = self.group_list.getSelectedPosition()
            if 0 <= index < len(self.groups) and index != self.shown_index:
                self.show_group(index, stale=lambda: self.request != request)

    def onClick(self, control_id):
        if control_id == TOOLBAR:
            getattr(self, TOOLS[self.toolbar.getSelectedPosition()][2])()
        elif control_id == GROUPS:
            self.follow_now()
            self.focus_channels()
        elif control_id == CHANNELS:
            item = self.selected_item()
            if item is None:
                pass
            elif is_title(item):
                self.open_title(item)
            else:
                self.open_details(item)

    def open_details(self, entry):
        if entry.get("series"):
            details = SeriesDetails("script-m3u-movies-series.xml", PATH, "default", "1080i")
        else:
            details = MovieDetails("script-m3u-movies-details.xml", PATH, "default", "1080i")
        details.window, details.entry, details.choice, details.episode, details.start = self, entry, None, None, 0
        modal(details)
        choice, episode, start, source = details.choice, details.episode, details.start, getattr(details, "source", None)
        del details
        if choice == "play":
            self.watcher.play_channel(episode or entry, start, subtitle_target(episode, entry) if episode else subtitle_target(entry))
        elif choice == "direct":
            self.play(source)
        elif choice == "remove":
            self.remove([entry])

    def open_title(self, item):
        """The details of a title of the catalog. Watch opens the details of the same title in the lists."""
        details = CatalogDetails("script-m3u-movies-catalog-details.xml", PATH, "default", "1080i")
        details.catalog, details.kind, details.item = self, item["kind"], item
        details.entry, details.choice = self.library_entry(item["kind"], item), None
        modal(details)
        choice, entry, source = details.choice, details.entry, details.source
        del details
        if choice == "watch":
            self.open_details(entry)
        elif choice == "play":
            self.play(source)

    def shutdown(self):
        if self.follow_timer:
            self.follow_timer.cancel()
        self.watcher.shutdown()
        self.close()

    # Movies

    def prepare(self, entry):
        """Ask where to start and check the stream. Returns the start position, or None to stay.

        Kodi waits for an unreachable server on its interface thread before it plays, which freezes the
        screen. Checking the stream first, with a dialog that can be cancelled, avoids that.
        """
        channel = entry["channel"]
        if entry.get("folder") and not xbmcvfs.exists(m3u.base_url(channel["url"])):
            xbmcgui.Dialog().ok(TITLE, text(30146, display_name(entry)))
            return None
        start = 0
        state = storage.get_progress().get(channel["id"])
        if resumable(state):
            choice = xbmcgui.Dialog().contextmenu([text(30124, time_text(state["position"])), text(30125)])
            if choice < 0:
                return None
            start = state["position"] if choice == 0 else 0
        name = display_name(entry)
        reason = check_with_progress(channel, name)
        if reason is CANCELLED:
            return None
        if reason:
            answer = xbmcgui.Dialog().yesnocustom(
                TITLE, text(30038, name, reason_text(reason)), customlabel=text(30039),
                nolabel=text(30040), yeslabel=text(30022))
            if answer == 1:
                self.remove([entry])
            if answer != 2:
                return None
        return start

    def on_progress(self, entry, position, total, finished):
        """Called by the watcher while a movie plays and when it stops."""
        if total <= 0:
            return
        storage.save_progress(entry["channel"]["id"], position, total)
        if finished:
            self.build_groups()

    def show_of(self, episode):
        """The series of the lists an episode is part of, or None."""
        channel_id = episode["channel"]["id"]
        return next((show for show in self.shows if any(entry["channel"]["id"] == channel_id for entry in show["episodes"])), None)

    def next_after(self, episode):
        """The episode of the lists after one, offered near its end, or None after the last one. Episodes of the
        catalog that are not in the lists are skipped, since they play from their sources."""
        show = self.show_of(episode)
        if show is None:
            return None
        current = (episode["episode"]["season"], episode["episode"]["number"])
        return next((entry for entry in show["episodes"] if (entry["episode"]["season"], entry["episode"]["number"]) > current), None)

    def following(self, episode):
        """What plays after an episode: the next episode of the lists, the second where it starts, which is where it
        stopped when it was started before, and what it is for its subtitles, as (entry, start, subtitles). None
        after the last one."""
        entry = self.next_after(episode)
        if entry is None:
            return None
        state = storage.get_progress().get(entry["channel"]["id"])
        return entry, state["position"] if resumable(state) else 0, subtitle_target(entry, self.show_of(entry))

    def on_failure(self, entry):
        """Called by the watcher when a channel did not play."""
        if not ADDON.getSettingBool("offer_remove"):
            return
        # A video file of a folder that stops early is usually cut short, as by a copy or a download that stopped.
        message = text(30374 if is_local(entry) else 30021, display_name(entry))
        answer = xbmcgui.Dialog().yesnocustom(TITLE, message, customlabel=text(30024), nolabel=text(30023), yeslabel=text(30022))
        if answer == 1:
            self.remove([entry])
        elif answer == 2:
            self.watcher.play_channel(entry)

    def toggle_favorite(self, item):
        """Add an entry of the lists or a title of the catalog to Favorites, or remove it. A title that is also in
        the lists is a favorite of the lists."""
        entry = self.library_entry(item["kind"], item) if is_title(item) else item
        if entry is None:
            added = storage.toggle_watchlist(item["kind"], item)
        else:
            added = storage.toggle_favorite(item_id(entry), item_aliases(entry))
        notify(text(30068 if added else 30069))
        group = self.groups[FAVORITES_GROUP]
        group["members"] = self.favorite_entries()
        self.group_list.getListItem(FAVORITES_GROUP).setLabel2(str(len(group["members"])))
        if self.shown_index == FAVORITES_GROUP:
            position = self.channel_list.getSelectedPosition()
            self.show_group(FAVORITES_GROUP, max(position, 0))
            if not group["members"]:
                self.setFocusId(GROUPS)
            return
        # Compared by identity, since the details window of a title keeps a copy with the full record.
        wanted = favorite_key(item)
        for position, shown in enumerate(self.items):
            if favorite_key(shown) == wanted:
                self.channel_list.getListItem(position).setProperty("favorite", "true" if added else "false")

    def remove(self, items):
        entries = [entry for item in items for entry in item_entries(item)]
        by_list = {}
        for entry in entries:
            by_list.setdefault(entry["list"], []).append(entry["channel"])
        for list_id, channels in by_list.items():
            storage.remove_channels(channels, list_id)
        notify(text(30030) if len(entries) == 1 else text(30029, len(entries)))
        self.reload()

    def channel_menu(self, entry=None):
        """The menu of a poster: the highlighted one, or entry, as a result of the search."""
        entry = self.selected_item() if entry is None else entry
        if entry is None:
            return
        if is_title(entry):
            library = self.library_entry(entry["kind"], entry)
            if library:
                in_list = is_favorite(library, storage.get_favorites())
            else:
                in_list = entry["id"] in {saved["id"] for saved in storage.get_watchlist()}
            if xbmcgui.Dialog().contextmenu([text(30071 if in_list else 30070)]) == 0:
                self.toggle_favorite(entry)
            return
        favorite = is_favorite(entry, storage.get_favorites())
        remove_label = text(30122 if entry.get("series") else 30018)
        options = [(text(30071 if favorite else 30070), self.toggle_favorite), (remove_label, lambda item: self.remove([item]))]
        if is_local(entry):
            options.append((text(30140), self.choose_info))
            if not entry.get("series"):
                options.append((text(30141), self.rename_file))
            options.append((text(30143 if entry.get("series") else 30142), self.delete_files))
        else:
            options.append((text(30019), self.check_item))
        choice = xbmcgui.Dialog().contextmenu([label for label, _ in options])
        if choice >= 0:
            options[choice][1](entry)

    def check_item(self, entry):
        if entry.get("series"):
            self.check_entries(entry["episodes"])
            return
        busy(True)
        reason = probe.check(entry["channel"]["url"], ADDON.getSettingInt("check_timeout"))
        busy(False)
        notify(text(30033, reason) if reason else text(30032))

    # Files of folders

    def choose_info(self, entry):
        """Search Cinemeta with a title the user can correct, and keep the chosen result."""
        kind, title, year = self.lookup_query(entry)
        query = xbmcgui.Dialog().input(text(30149), title).strip()
        if not query:
            return
        busy(True)
        try:
            candidates = cinemeta.search(kind, query)
        except Exception as error:
            busy(False)
            xbmcgui.Dialog().ok(TITLE, text(30011, error))
            return
        busy(False)
        if not candidates:
            notify(text(30151, query))
            return
        items = []
        for meta in candidates[:25]:
            item = xbmcgui.ListItem(meta.get("name", ""), meta.get("releaseInfo", ""))
            item.setArt({"icon": meta.get("poster", ""), "thumb": meta.get("poster", "")})
            items.append(item)
        items.append(xbmcgui.ListItem(text(30150)))
        choice = xbmcgui.Dialog().select(text(30140), items, useDetails=True)
        if choice < 0:
            return
        if choice == len(items) - 1:
            storage.save_metadata({item_id(entry): {}})
        else:
            busy(True)
            try:
                storage.save_metadata({item_id(entry): cinemeta.details(kind, candidates[choice]["id"])})
            except Exception as error:
                busy(False)
                xbmcgui.Dialog().ok(TITLE, text(30011, error))
                return
            busy(False)
        self.apply_metadata()
        self.build_groups()

    def refresh_list(self, list_id):
        item = storage.get_list(list_id)
        if item:
            try:
                storage.refresh(item)
            except Exception:
                pass
        self.reload()

    def rename_file(self, entry):
        old = m3u.base_url(entry["channel"]["url"])
        folder, name = posixpath.split(old)
        stem, extension = posixpath.splitext(name)
        new_stem = xbmcgui.Dialog().input(text(30153), stem).strip()
        if not new_stem or new_stem == stem or "/" in new_stem:
            return
        _, files = xbmcvfs.listdir(folder + "/")
        moves = [(name, new_stem + extension)]
        moves += [(other, new_stem + other[len(stem):]) for other in folders.sidecars(files, stem)]
        # The hidden "._" file the Mac writes next to each file follows it.
        moves += [("._" + source, "._" + target) for source, target in list(moves) if "._" + source in files]
        for source, target in moves:
            if not xbmcvfs.rename(folder + "/" + source, folder + "/" + target):
                xbmcgui.Dialog().ok(TITLE, text(30152, source))
                break
        else:
            storage.move_item(old, folder + "/" + new_stem + extension)
        self.refresh_list(entry["list"])

    def delete_files(self, entry):
        paths = local_paths(entry)
        name = item_name(entry)
        question = text(30145, len(paths), name) if entry.get("series") else text(30144, name)
        if not xbmcgui.Dialog().yesno(TITLE, question, nolabel=text(30040), yeslabel=text(30142)):
            return
        failed = 0
        listings = {}
        for path in paths:
            folder, file_name = posixpath.split(path)
            if folder not in listings:
                listings[folder] = xbmcvfs.listdir(folder + "/")[1]
            stem = posixpath.splitext(file_name)[0]
            targets = [file_name] + folders.sidecars(listings[folder], stem)
            targets += ["._" + target for target in targets if "._" + target in listings[folder]]
            for target in targets:
                if not xbmcvfs.delete(folder + "/" + target) and target == file_name:
                    failed += 1
        if failed:
            xbmcgui.Dialog().ok(TITLE, text(30154))
        else:
            notify(text(30156) if len(paths) == 1 else text(30157, len(paths)))
        self.refresh_list(entry["list"])

    # Tools

    def downloads_screen(self):
        """The Downloads screen as it was left, kept while Easy Movie is open."""
        if self.downloads_state is None:
            self.downloads_state = DownloadsState()
        return self.downloads_state

    def open_downloads(self):
        """Open the Downloads screen as it was left. The lists are read again after it, as finished downloads may be in
        a video folder, and the groups and posters stay where they were."""
        window = DownloadsWindow("script-m3u-movies-downloads.xml", PATH, "default", "1080i")
        window.main = self
        modal(window)
        del window
        on_top(self.window_id)
        self.reload()

    def library_entry(self, kind, meta):
        """The movie or series of the lists that is a catalog title, found by its IMDb id or its name."""
        wanted = cinemeta.normalized(meta["name"])
        if kind == "series":
            return next((show for show in self.shows if (show.get("meta") or {}).get("id") == meta["id"]
                         or cinemeta.normalized(show["name"]) == wanted), None)
        found = next((movie for movie in self.movies if (movie.get("meta") or {}).get("id") == meta["id"]), None)
        if found:
            return found
        for movie in self.movies:
            title, year = folders.title_and_year(movie["channel"]["name"])
            if cinemeta.normalized(title) == wanted and (not year or not meta.get("year") or abs(year - meta["year"]) <= 1):
                return movie
        return None

    def downloaded(self, kind, item, entry):
        """What of a catalog title is on the device: whether a movie is, or the (season, episode) of the episodes
        of a series. entry is the title in the lists, whose videos are on the device when it is in a folder. The
        downloads made from the catalog are also found by their title, in whichever folder they are."""
        found = bool(entry) and is_local(entry)
        episodes = set()
        if found and kind == "series":
            episodes = {(each["episode"]["season"], each["episode"]["number"]) for each in entry["episodes"]}
        for path, origin in storage.get_origins().items():
            if origin.get("id") != item["id"] or not xbmcvfs.exists(path):
                continue
            found = True
            if kind != "series":
                continue
            if origin.get("episode"):
                episodes.add((origin["season"], origin["episode"]))
                continue
            # A season downloaded at once keeps only the series, and each episode is named by its file.
            parsed = series.parse_episode({"name": os.path.splitext(os.path.basename(path))[0],
                                           "subgroup": origin.get("name", "")})
            if parsed:
                episodes.add((parsed[1], parsed[2]))
        return episodes if kind == "series" else found

    def catalog_series(self, show):
        """The title of the catalog a series of the lists is: {"id", "name", "poster", "year", "kind"} and "addon",
        the address of the addon that gives its episodes, or None for Cinemeta. None when the catalog does not know
        it. A download from the catalog keeps its title, and the Cinemeta details of a folder name the others. When
        the addon a series was downloaded from is no longer installed, its Cinemeta details name it instead."""
        origins = storage.get_origins()
        origin = next((origins[path] for path in local_paths(show) if origins.get(path, {}).get("id")), None) or {}
        meta = show.get("meta") or {}
        title = {"kind": "series", "name": origin.get("name") or show["name"],
                 "poster": origin.get("poster") or meta.get("poster") or show["logo"],
                 "year": origin.get("year") or meta.get("year") or 0}
        for title_id in (origin.get("id"), meta.get("id")):
            if not title_id:
                continue
            if title_id.startswith("tt"):
                return dict(title, id=title_id, addon=None)
            addon = next((base for base, manifest in self.manifests.items() if stremio.has_meta(manifest, "series", title_id)), None)
            if addon:
                return dict(title, id=title_id, addon=addon)
        return None

    def open_manager(self):
        manager = ListManager("script-m3u-movies-manager.xml", PATH, "default", "1080i")
        manager.on_change = self.reload
        manager.show_removed = self.show_removed
        modal(manager)
        del manager

    def searches(self):
        """The search screen as it was left, kept while Easy Movie is open."""
        if self.search_state is None:
            self.search_state = SearchState(self)
        return self.search_state

    def search(self):
        """Open the search screen as it was left. The groups and posters stay as they are."""
        window = SearchWindow("script-m3u-movies-search.xml", PATH, "default", "1080i")
        window.main = self
        modal(window)
        del window
        on_top(self.window_id)

    def check_group(self):
        entries = [entry for item in self.items if not is_title(item) for entry in item_entries(item)]
        if self.items and not entries:
            # Titles of the catalog are checked when their sources are listed.
            xbmcgui.Dialog().ok(TITLE, text(30369))
            return
        self.check_entries(entries)

    def check_entries(self, entries):
        if not entries:
            return
        progress = xbmcgui.DialogProgress()
        progress.create(text(30025), "")

        def report(done, failed):
            progress.update(done * 100 // len(entries), text(30026, done, len(entries), failed))
            return not progress.iscanceled()

        by_channel = {id(entry["channel"]): entry for entry in entries}
        failed = probe.check_many([entry["channel"] for entry in entries], ADDON.getSettingInt("check_timeout"),
                                  ADDON.getSettingInt("check_workers"), report)
        progress.close()
        if not failed:
            xbmcgui.Dialog().ok(TITLE, text(30027))
            return
        answer = xbmcgui.Dialog().yesnocustom(
            TITLE, text(30072, len(failed), len(entries)), customlabel=text(30073),
            nolabel=text(30023), yeslabel=text(30074))
        if answer == 1:
            selected = range(len(failed))
        elif answer == 2:
            labels = [channel["name"] + "  [COLOR grey]" + reason + "[/COLOR]" for channel, reason in failed]
            selected = xbmcgui.Dialog().multiselect(text(30028), labels, preselect=list(range(len(failed)))) or []
        else:
            return
        if selected:
            self.remove([by_channel[id(failed[index][0])] for index in selected])

    def show_removed(self):
        removed = storage.get_removed()
        if not removed:
            notify(text(30037))
            return
        names = {item["id"]: item["name"] for item in storage.get_lists()}
        channel_ids = sorted(removed, key=lambda channel_id: removed[channel_id]["name"].casefold())
        labels = []
        for channel_id in channel_ids:
            details = removed[channel_id]
            list_name = names.get(details.get("list"))
            labels.append(details["name"] + ("  [COLOR grey]" + list_name + "[/COLOR]" if list_name else ""))
        selected = xbmcgui.Dialog().multiselect(text(30020), labels)
        if selected:
            storage.restore_channels([channel_ids[index] for index in selected])
            notify(text(30031, len(selected)))
            self.reload()

    def open_addons(self):
        addons = AddonsWindow("script-m3u-movies-addons.xml", PATH, "default", "1080i")
        modal(addons)
        changed = addons.changed
        del addons
        if changed:
            # Catalogs of removed addons are dropped, and those of new ones are listed.
            self.pages = {key: page for key, page in self.pages.items() if all(source[0] != "addon" for _, source in key)}
            self.build_groups()

    def stream_addons(self, kind, item_id):
        """Installed addons that give sources for an item, as (name, address), in the order they were added."""
        return [(addon["manifest"]["name"], stremio.base_url(addon["url"])) for addon in storage.get_addons()
                if stremio.supports(addon["manifest"], "stream", kind, item_id)]

    def open_sources(self, title, kind, item_id, poster, origin=None, name=None, info=""):
        """Show the sources of a movie or an episode over its details. title names what a direct link plays or
        downloads, and name and info show at the top of the screen, see sources_info. Returns the direct link chosen
        to play, or None."""
        addons = self.stream_addons(kind, item_id)
        if not addons:
            xbmcgui.Dialog().ok(TITLE, text(30310))
            return None
        window = SourcesWindow("script-m3u-movies-sources.xml", PATH, "default", "1080i")
        window.catalog, window.title, window.kind, window.item_id, window.addons = self, title, kind, item_id, addons
        window.poster, window.choice, window.origin = poster, None, origin
        window.name, window.info = name or title, info
        modal(window)
        choice = window.choice
        del window
        return choice

    def download(self, source, origin=None):
        """Send a torrent to Downloads. Returns True when it was added. origin is the catalog title it is for."""
        folder = ADDON.getSetting("download_folder") or choose_download_folder()
        folder = folder and usable_folder(folder, size_bytes(source["size"]), source["size"] or "?")
        if not folder:
            return False
        busy(True)
        try:
            # A file of a pack, as an episode of a season, downloads alone, with the other files picked from the pack.
            downloads.add_torrent(source, folder, origin)
        except torrents.EngineError as error:
            busy(False)
            xbmcgui.Dialog().ok(TITLE, text(30173, error))
            return False
        busy(False)
        notify(text(30308, source["label"]))
        return True

    def download_direct(self, source, title, origin=None):
        """Queue a direct link for the background service. Returns True when it was queued."""
        if not direct.can_download(source["url"]):
            xbmcgui.Dialog().ok(TITLE, text(30353))
            return False
        folder = ADDON.getSetting("download_folder") or choose_download_folder()
        folder = folder and usable_folder(folder)
        if not folder:
            return False
        _, path = downloads.add_direct(source, folder, title, origin)
        notify(text(30308, os.path.basename(path)))
        return True

    def play(self, source):
        play_source(source, self.watcher)

    # Screens asked for, as by the AI assistant

    def follow_request(self):
        """Do what Easy Movie was asked while open, see run: close what is over the main window, the top first, then
        open the screen asked for over it, so that Back from that screen returns here. It runs on the thread of the
        windows, when ScreenMonitor wakes it, from the loop of the window on top. Each window that closes wakes it
        again, see modal, so the next step runs from the loop of the window below, and the screen opens from the loop
        of the main window. A newer request replaces one that waits."""
        asked = take_request()
        if asked:
            STACK.wanted = asked
        if STACK.wanted is None or not self.loaded:
            return
        if STACK.opened:
            top = STACK.opened[-1]
            if top[1]:
                close_screen(top[0])
            else:
                # Kodi runs the onInit of a window after the calls queued before it opened, as this one may be. So the
                # window closes at the next call, after its onInit.
                top[1] = True
                wake()
            return
        wanted, STACK.wanted = STACK.wanted, None
        if not self.bring_forward():
            xbmc.log("Easy Movie: %s was not opened, as a dialog stayed over the screen" % wanted["screen"], xbmc.LOGINFO)
            return
        self.open_screen(wanted)

    def bring_forward(self):
        """Show the main window with no dialog over it, as when it waits behind the home screen or a video, for a
        screen to open over it: Kodi opens no window while a dialog is open, and Back from a window returns to the one
        below it. False when that does not happen within FORWARD_SECONDS, as when Kodi keeps a dialog open."""
        deadline = time.monotonic() + FORWARD_SECONDS
        asked = False
        while True:
            free = not xbmc.getCondVisibility("System.HasActiveModalDialog")
            if free and xbmcgui.getCurrentWindowId() == self.window_id:
                return True
            if free and not asked:
                xbmc.executebuiltin("ActivateWindow(%d)" % self.window_id)
                asked = True
            if time.monotonic() > deadline:
                return False
            # Not xbmc.sleep, which would run the keys and calls that wait meanwhile.
            time.sleep(0.1)

    def open_screen(self, request):
        """Open a screen asked for over the main window. See screen_request."""
        screen = request["screen"]
        if screen == "series":
            self.group_list.selectItem(SERIES_GROUP)
            self.follow_now()
            self.setFocusId(GROUPS)
        elif screen == "downloads":
            self.open_downloads()
        elif screen == "search":
            self.search_for(request.get("query", ""))
        elif screen == "details":
            self.open_asked_details(request["id"], request.get("kind"))
        elif screen == "sources":
            self.open_asked_sources(request["id"], request.get("kind"), request.get("season"), request.get("episode"))

    def search_for(self, query):
        """Open the search searching query, as when it is typed in the box, or as it was left without one."""
        state = self.searches()
        if query and (query != state.query or state.search.failed()):
            state.start(query)
            # Its first results take the focus.
            state.waiting = True
        self.search()

    def library_item(self, key):
        """The movie or series of the lists that the AI assistant knows by key, see short_id. An episode gives its
        series, whose details list it. None when there is none."""
        for movie in self.movies:
            if short_id("v", movie["channel"]["id"]) == key:
                return movie
        for show in self.shows:
            if short_id("s", item_id(show)) == key or \
                    any(short_id("v", entry["channel"]["id"]) == key for entry in show["episodes"]):
                return show
        return None

    def catalog_title(self, imdb_id, kind=None):
        """A title of the catalog by its IMDb id, as the posters have them, with its details from Cinemeta, which list
        the episodes of a series. kind tries only movies or series. (None, None) when Cinemeta does not have it or does
        not answer."""
        failed = False
        busy(True)
        try:
            for each in (kind,) if kind else ("movie", "series"):
                try:
                    meta = cinemeta.meta(each, imdb_id)
                except Exception as error:
                    xbmc.log("Easy Movie: Cinemeta did not answer for %s: %s" % (imdb_id, error.__class__.__name__),
                             xbmc.LOGINFO)
                    failed, meta = True, None
                if meta:
                    return dict(cinemeta.summary(meta), id=imdb_id, kind=each), meta
        finally:
            busy(False)
        if failed:
            notify(text(30309, "Cinemeta"))
        else:
            xbmc.log("Easy Movie: Cinemeta has no title %s" % imdb_id, xbmc.LOGINFO)
        return None, None

    def open_asked_details(self, key, kind=None):
        """The details of a title of the catalog by its IMDb id, or of a movie or series of the lists by the id the AI
        assistant knows it by."""
        if re.match(r"^tt\d+$", key):
            item, _ = self.catalog_title(key, kind)
            if item:
                self.open_title(item)
            return
        entry = self.library_item(key)
        if entry is None:
            xbmc.log("Easy Movie: nothing in the lists has the id %s" % key, xbmc.LOGINFO)
            return
        self.open_details(entry)

    def open_asked_sources(self, imdb_id, kind=None, season=None, number=None):
        """The sources of a movie, or of an episode of a series, by its IMDb id, as its details open them, but over
        the main window, where Back returns. A direct link chosen there plays. A series without an episode opens its
        details, where each episode has its sources."""
        series = kind == "series" or season is not None
        item, meta = self.catalog_title(imdb_id, "series" if series else kind or "movie")
        if item is None:
            return
        origin = {key: item[key] for key in ("kind", "id", "name", "poster", "year")}
        if item["kind"] != "series":
            source = self.open_sources(item["name"], "movie", imdb_id, item["poster"], origin, item["name"],
                                       sources_info(item["year"]))
        elif season is None or number is None:
            self.open_title(item)
            return
        else:
            video_id, title, aired = "%s:%d:%d" % (imdb_id, season, number), "", ""
            for each_season, each_number, name, released, _, each_id in cinemeta.episodes(meta):
                if (each_season, each_number) == (season, number):
                    video_id, title, aired = each_id, name, released
                    break
            origin.update(season=season, episode=number)
            source = self.open_sources("%s  ·  %s" % (item["name"], text(30133, season, number)), "series", video_id,
                                       item["poster"], origin, item["name"],
                                       sources_info(aired_year(aired, item["year"]), season, number, title))
        if source:
            self.play(source)


class SearchState:
    """The search screen as it was left: the search and its results, the filter, the result highlighted in each
    filter, where the focus was, and the recent searches. It lives as long as the main window, so the screen opens
    again as it was, and the results that arrive while it is closed are kept. The last search is saved, and runs
    again the first time the screen opens after Easy Movie opens again."""

    def __init__(self, main):
        self.main = main
        saved = storage.get_searches()
        self.recent = saved["recent"]
        self.search = None
        self.filter = "all"
        # The key of the result highlighted in each filter, and the recent search highlighted.
        self.selected, self.recent_position = {}, 0
        self.focus = SEARCH_BOX
        # Set when a search starts, until the user moves: the focus goes to the results once they show.
        self.waiting = False
        # Called when a source answers, on its thread, while the screen is open.
        self.listener = None
        if saved["last"]:
            self.start(saved["last"])

    @property
    def query(self):
        return self.search.query if self.search else ""

    def start(self, query):
        """Search the lists, Cinemeta and the addons that can search, each on a thread, and remember the search."""
        main = self.main
        sources = []
        if main.movies or main.shows:
            sources.append(("lists", text(30443), None))
        sources.append(("cinemeta", "Cinemeta", [(kind, ("search", query)) for kind in ("movie", "series")]))
        for addon in storage.get_addons():
            base = stremio.base_url(addon["url"])
            found = [] if base == cinemeta.BASE else stremio.search_catalogs(addon["manifest"], CATALOG_TYPES)
            if found:
                sources.append(("addon:" + base, addon["manifest"]["name"],
                                [(kind, ("addon", base, kind, catalog_id, False, query)) for kind, catalog_id in found]))
        current = self.search = search.Search(query, [(key, name) for key, name, _ in sources])
        self.filter, self.selected = "all", {}
        self.recent = search.remember(self.recent, query)
        storage.save_searches(query, self.recent)
        movies, shows = list(main.movies), list(main.shows)
        for key, name, requests in sources:
            if requests is None:
                work = functools.partial(search.local_matches, movies, shows, query)
            else:
                work = functools.partial(self.ask, requests)
            threading.Thread(target=self.run, args=(current, key, name, work), daemon=True).start()

    def ask(self, requests):
        """The titles a source finds, for each of its (kind, key), taken in turns."""
        return self.main.fetch_next(requests, {"items": [], "skips": [0] * len(requests), "more": [True] * len(requests)})

    def run(self, current, key, name, work):
        try:
            items, failed = work(), False
        except Exception as error:
            # The class of the error only: the address of an addon may hold a key.
            xbmc.log("Easy Movie: %s did not answer the search: %s" % (name, error.__class__.__name__), xbmc.LOGINFO)
            items, failed = [], True
        current.arrived(key, items, failed)
        if current is self.search:
            self.changed()

    def changed(self):
        listener = self.listener
        if listener is not None:
            listener()

    def clear(self):
        """Empty the box. The recent searches stay."""
        self.search, self.filter, self.selected, self.waiting = None, "all", {}, False
        storage.save_searches("", self.recent)

    def forget(self, words=None):
        """Take a recent search off the list, or all of them without words."""
        self.recent = [item for item in self.recent if words is not None and item != words]
        storage.save_searches(self.query, self.recent)

    def library_changed(self):
        """Match the lists again once they changed, as after a movie was removed from the details of a result."""
        current = self.search
        if current is None or not any(source["key"] == "lists" for source in current.sources):
            return
        current.arrived("lists", search.local_matches(self.main.movies, self.main.shows, current.query))
        self.changed()


class SearchWindow(xbmcgui.WindowXML):
    """The search screen: the box with the words searched and Clear at the top, the filters of the results on the
    left, with how many titles each has, or the recent searches while the box is empty, and the posters of the results
    on the right. It shows the SearchState of the main window, so it opens again as it was left, and the results show
    as each source answers. A result opens as a poster of the main window does, over this screen, and a title played
    from it comes back to it. Back closes the screen, with the main window as it was.

    It is a full window, not a dialog, since Kodi does not go to full screen video while a dialog is open."""

    def onInit(self):
        on_top(xbmcgui.getCurrentWindowId())
        if getattr(self, "loaded", False):
            # Back from full screen video: as it was, with the watched marks of what played.
            self.render(force=True)
            self.restore_focus()
            return
        self.loaded = True
        self.lock = threading.RLock()
        self.state = self.main.searches()
        self.filter_list = self.getControl(SEARCH_FILTERS)
        self.result_list = self.getControl(SEARCH_RESULTS)
        # The left column, ("filters", keys) or ("recent", words), and the results shown with their keys.
        self.column, self.items, self.keys = (None, []), [], []
        self.grid_position = -1
        self.state.listener = self.changed
        self.render(force=True)
        self.restore_focus()
        if self.state.search is None and not self.state.recent:
            # Nothing to show yet: the keyboard opens at once.
            self.edit()

    def changed(self):
        """A source answered, on its thread."""
        self.render()

    # Showing the state

    def render(self, force=False):
        """Show the state: the box, the left column and the results. force builds the posters again, as after their
        favorites or watched marks changed."""
        with self.lock:
            try:
                current = self.state.search
                self.setProperty("query", current.query if current else "")
                self.setProperty("mode", "results" if current else "recent")
                if current is None:
                    self.show_recent(force)
                else:
                    self.show_results(current, force)
            except RuntimeError:
                # The screen closed meanwhile.
                pass

    def show_recent(self, force):
        recent = list(self.state.recent)
        if force or self.column != ("recent", recent):
            self.fill_column(("recent", recent), [xbmcgui.ListItem(words) for words in recent], self.state.recent_position)
        self.show_cards([], force)
        self.setProperty("searching", "false")
        self.setProperty("status", text(30444) if recent else "")
        self.setProperty("message", text(30451 if recent else 30450))

    def show_results(self, current, force):
        # What has not answered first: a source that answers meanwhile is then in the results, never left out of them
        # while the search shows as done.
        pending, failed = current.pending(), current.failed()
        results = current.results()
        keys = current.filters()
        if self.state.filter not in keys:
            self.state.filter = "all"
        if force or self.column != ("filters", keys):
            self.fill_column(("filters", keys), [xbmcgui.ListItem(self.filter_name(current, key)) for key in keys],
                             keys.index(self.state.filter))
        for index, key in enumerate(keys):
            self.filter_list.getListItem(index).setLabel2(self.filter_count(current, key, results))
        shown = current.shown(self.state.filter, results)
        self.show_cards(shown, force)
        self.setProperty("searching", "true" if pending else "false")
        if pending:
            status = text(30445, ", ".join(pending))
        else:
            status = "  ·  ".join(part for part in (
                "" if not results else text(30135) if len(results) == 1 else text(30132, len(results)),
                text(30309, ", ".join(failed)) if failed else "") if part)
        self.setProperty("status", status)
        self.setProperty("message", "" if shown else self.empty_message(current, results, pending, failed))
        if self.state.waiting and self.items and self.getFocusId() != SEARCH_RESULTS:
            # The first results of a new search take the focus, unless the user moved meanwhile.
            self.state.waiting = False
            self.focus_results()

    def filter_name(self, current, key):
        return text(FILTER_NAMES[key]) if key in FILTER_NAMES else current.source(key)["name"]

    def filter_count(self, current, key, results):
        """The count of a filter: … while its source has not answered, or any source for the filters of kinds, and –
        when its source did not answer."""
        count = current.count(key, results)
        if key in search.KIND_FILTERS:
            return "…" if not count and current.pending() else str(count)
        state = current.source(key)["state"]
        return "…" if state == search.PENDING else "–" if state == search.FAILED else str(count)

    def empty_message(self, current, results, pending, failed):
        """Why the filter shows nothing: its source did not answer or has not yet, the search goes on, the other
        filters have the results, or nothing was found."""
        filter_key = self.state.filter
        if filter_key not in search.KIND_FILTERS:
            source = current.source(filter_key)
            if source["state"] == search.FAILED:
                return text(30449, source["name"])
            return text(30446) if source["state"] == search.PENDING else text(30448, source["name"])
        if pending:
            return text(30446)
        if results:
            return text(30448, self.filter_name(current, filter_key))
        return text(30447, current.query) + ("[CR]" + text(30309, ", ".join(failed)) if failed else "")

    def fill_column(self, column, items, position):
        self.filter_list.reset()
        self.filter_list.addItems(items)
        if items:
            self.filter_list.selectItem(min(max(position, 0), len(items) - 1))
        self.column = column
        if not items and self.getFocusId() == SEARCH_FILTERS:
            self.setFocusId(SEARCH_BOX)

    def show_cards(self, items, force):
        """Show the posters of the results, keeping the one highlighted in the filter."""
        keys = [favorite_key(item) for item in items]
        if not force and keys == self.keys:
            return
        favorites = set(storage.get_favorites())
        watchlist = {item["id"] for item in storage.get_watchlist()}
        cards = [self.main.card(item, favorites, watchlist) for item in items]
        self.result_list.reset()
        self.result_list.addItems(cards)
        self.items, self.keys = items, keys
        if items:
            wanted = self.state.selected.get(self.state.filter)
            self.grid_position = keys.index(wanted) if wanted in keys else 0
            self.result_list.selectItem(self.grid_position)
        elif self.getFocusId() == SEARCH_RESULTS:
            if not self.focus_column():
                self.setFocusId(SEARCH_BOX)

    # Focus

    def focus_results(self):
        if not self.items:
            return False
        self.setFocusId(SEARCH_RESULTS)
        self.grid_position = self.result_list.getSelectedPosition()
        self.state.focus = SEARCH_RESULTS
        return True

    def focus_column(self):
        if not self.column[1]:
            return False
        self.setFocusId(SEARCH_FILTERS)
        self.state.focus = SEARCH_FILTERS
        return True

    def restore_focus(self):
        focus = self.state.focus
        if not (focus == SEARCH_RESULTS and self.focus_results()) and not (focus == SEARCH_FILTERS and self.focus_column()):
            self.setFocusId(SEARCH_BOX)
            self.state.focus = SEARCH_BOX

    def keep_selection(self):
        """Remember the highlighted result of the filter, which stays highlighted as more results arrive."""
        position = self.result_list.getSelectedPosition()
        if 0 <= position < len(self.keys):
            self.state.selected[self.state.filter] = self.keys[position]

    # Keys

    def onAction(self, action):
        action_id = action.getId()
        focus = self.getFocusId()
        if action_id in (ACTION_LEFT, ACTION_RIGHT, ACTION_UP, ACTION_DOWN) + ACTION_BACK:
            # The user moved: the first results of a search no longer take the focus.
            self.state.waiting = False
            self.state.focus = focus
        if focus == SEARCH_RESULTS:
            # Left in the first column does not move the selection, so it leads back to the filters.
            previous, self.grid_position = self.grid_position, self.result_list.getSelectedPosition()
            self.keep_selection()
            if action_id == ACTION_LEFT and self.grid_position == previous:
                self.focus_column()
                return
        if action_id in ACTION_BACK:
            if focus != SEARCH_RESULTS:
                self.leave()
            elif not self.focus_column():
                self.setFocusId(SEARCH_BOX)
                self.state.focus = SEARCH_BOX
        elif action_id == ACTION_CONTEXT_MENU:
            if focus == SEARCH_RESULTS:
                self.result_menu()
            elif focus == SEARCH_FILTERS and self.state.search is None:
                self.recent_menu()
        elif focus == SEARCH_FILTERS and action_id in (ACTION_UP, ACTION_DOWN):
            self.follow_column()
        elif focus == SEARCH_FILTERS and action_id == ACTION_RIGHT:
            self.focus_results()
        elif focus in (SEARCH_BOX, SEARCH_CLEAR) and action_id == ACTION_DOWN:
            if not self.focus_results():
                self.focus_column()

    def follow_column(self):
        """Show the results of the highlighted filter, or keep the highlighted recent search."""
        position = self.filter_list.getSelectedPosition()
        kind, keys = self.column
        if kind == "recent":
            self.state.recent_position = max(position, 0)
        elif 0 <= position < len(keys) and keys[position] != self.state.filter:
            self.state.filter = keys[position]
            self.render()

    def onClick(self, control_id):
        if control_id == SEARCH_BOX:
            self.edit()
        elif control_id == SEARCH_CLEAR:
            self.clear()
        elif control_id == SEARCH_FILTERS:
            kind, keys = self.column
            position = self.filter_list.getSelectedPosition()
            if kind == "recent" and 0 <= position < len(keys):
                self.run(keys[position])
            elif kind == "filters":
                self.follow_column()
                self.focus_results()
        elif control_id == SEARCH_RESULTS:
            self.open_result()

    # Actions

    def edit(self):
        """Type the words to search, starting from those searched. The same words search again only when a source
        did not answer."""
        current = self.state.query
        words = xbmcgui.Dialog().input(text(30044), current).strip()
        if not words:
            return
        if words != current or self.state.search.failed():
            self.run(words)
        else:
            self.focus_results()

    def run(self, words):
        self.state.start(words)
        self.state.waiting = True
        self.render(force=True)

    def clear(self):
        if self.state.search is not None:
            self.state.clear()
            self.render(force=True)
        self.setFocusId(SEARCH_BOX)
        self.state.focus = SEARCH_BOX

    def selected_result(self):
        position = self.result_list.getSelectedPosition()
        return self.items[position] if 0 <= position < len(self.items) else None

    def open_result(self):
        """Open a result as the main window does: the details of a title, with its sources, or of a movie or series
        of the lists. Back from them comes back here, and so does a title played from them, once it stops."""
        item = self.selected_result()
        if item is None:
            return
        self.keep_selection()
        self.state.focus = SEARCH_RESULTS
        if is_title(item):
            self.main.open_title(item)
        else:
            self.main.open_details(item)
        self.render(force=True)

    def result_menu(self):
        item = self.selected_result()
        if item is None:
            return
        self.keep_selection()
        self.main.channel_menu(item)
        if not is_title(item):
            # A video renamed or given other details of Cinemeta is matched again.
            self.state.library_changed()
        self.render(force=True)

    def recent_menu(self):
        kind, keys = self.column
        position = self.filter_list.getSelectedPosition()
        if kind != "recent" or not 0 <= position < len(keys):
            return
        choice = xbmcgui.Dialog().contextmenu([text(30452), text(30453)])
        if choice < 0:
            return
        self.state.forget(keys[position] if choice == 0 else None)
        self.state.recent_position = min(position, max(len(self.state.recent) - 1, 0))
        self.render(force=True)

    def leave(self):
        """Close the screen. It opens again on the results, when there are any."""
        self.state.listener = None
        self.state.focus = SEARCH_RESULTS if self.items else SEARCH_BOX
        self.close()


class MovieDetails(xbmcgui.WindowXMLDialog):
    """Poster and details of a movie, with play, favorite and remove buttons. Sets choice for the catalog."""

    def onInit(self):
        movie = self.entry["channel"]
        groups = "  ·  ".join(name for name in series.movie_groups(movie) if name) or text(30043)
        self.setProperty("title", movie["name"])
        self.setProperty("poster", movie["logo"])
        self.setProperty("group", groups)
        show_downloaded(self, downloaded_text(None, is_local(self.entry)), self.entry["list_name"], "list")
        meta = self.entry.get("meta") or {}
        self.setProperty("duration", meta_line(meta, duration_text(movie["duration"]) or meta.get("runtime", "")))
        self.setProperty("plot", meta.get("plot", ""))
        self.update_favorite()
        self.setFocusId(DETAILS_PLAY)

    def update_favorite(self):
        favorite = self.entry["channel"]["id"] in storage.get_favorites()
        self.setProperty("favorite", "true" if favorite else "false")
        self.getControl(DETAILS_FAVORITE).setLabel(text(30115 if favorite else 30114))

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.close()

    def onClick(self, control_id):
        if control_id == DETAILS_PLAY:
            start = self.window.prepare(self.entry)
            if start is not None:
                self.choice, self.start = "play", start
                self.close()
            elif self.entry["channel"]["id"] in storage.get_removed():
                self.close()
        elif control_id == DETAILS_FAVORITE:
            self.window.toggle_favorite(self.entry)
            self.update_favorite()
        elif control_id == DETAILS_REMOVE:
            if xbmcgui.Dialog().yesno(TITLE, text(30067, self.entry["channel"]["name"]),
                                      nolabel=text(30040), yeslabel=text(30022)):
                self.choice = "remove"
                self.close()


class SeriesDetails(xbmcgui.WindowXMLDialog):
    """Poster, seasons and episodes of a series. Sets choice and the episode to play for the catalog, or the direct
    link chosen in the sources of an episode.

    When the series is known to the catalog, its full list of episodes loads on a thread and joins the episodes of
    the lists: those in the lists play, and the others open their sources, to download or play them."""

    def onInit(self):
        show = self.entry
        self.progress = storage.get_progress()
        self.next, started = next_episode(show, self.progress)
        self.source = None
        self.setProperty("title", show["name"])
        self.setProperty("poster", show["logo"])
        self.meta = show.get("meta") or {}
        self.setProperty("plot", self.meta.get("plot", ""))
        show_downloaded(self, downloaded_text(len(show["episodes"]), is_local(show)),
                        "  ·  ".join(group for group in show["groups"] if group) or show["list_name"], "group")
        self.getControl(DETAILS_PLAY).setLabel(text(30118 if started else 30119, self.next["episode"]["season"],
                                                    self.next["episode"]["number"]))
        self.update_favorite()
        self.catalog_episodes = []
        self.build_rows()
        self.season = self.seasons.index(self.next["episode"]["season"])
        self.show_seasons()
        self.show_season(select=self.next)
        self.setFocusId(DETAILS_PLAY)
        self.catalog_title = self.window.catalog_series(show)
        if self.catalog_title:
            threading.Thread(target=self.load, daemon=True).start()

    def build_rows(self):
        """The episodes of the series: those the catalog lists, each with its entry when it is in the lists, then the
        entries the catalog does not list."""
        local = {}
        for entry in self.entry["episodes"]:
            local.setdefault((entry["episode"]["season"], entry["episode"]["number"]), []).append(entry)
        rows = []
        for season, number, title, aired, _, video_id in self.catalog_episodes:
            entries = local.pop((season, number), [None])
            rows += [{"season": season, "number": number, "title": (entry or {}).get("episode", {}).get("title") or title,
                      "aired": aired, "video_id": video_id, "entry": entry} for entry in entries]
        rows += [{"season": entry["episode"]["season"], "number": entry["episode"]["number"],
                  "title": entry["episode"]["title"], "aired": "", "video_id": None, "entry": entry}
                 for entries in local.values() for entry in entries]
        self.rows = sorted(rows, key=lambda row: (row["season"], row["number"]))
        # Specials last.
        self.seasons = sorted({row["season"] for row in rows}, key=lambda season: (season == 0, season))
        count = len({(row["season"], row["number"]) for row in rows})
        info = text(30121, len([season for season in self.seasons if season]) or 1, count)
        self.setProperty("info", info + ("  ·  " + meta_line(self.meta) if meta_line(self.meta) else ""))

    def load(self):
        """Load the episodes of the series from the catalog, and show them with those of the lists."""
        addon, title_id = self.catalog_title["addon"], self.catalog_title["id"]
        try:
            meta = stremio.meta(addon, "series", title_id) if addon else cinemeta.meta("series", title_id)
            found = cinemeta.episodes(meta)
        except Exception:
            return
        if not found:
            return
        try:
            position = self.getControl(SERIES_EPISODES).getSelectedPosition()
            selected = self.episodes[position] if 0 <= position < len(self.episodes) else None
            season = self.seasons[self.season]
            self.catalog_episodes = found
            self.build_rows()
            self.season = self.seasons.index(season) if season in self.seasons else 0
            self.show_seasons()
            self.show_season(select=selected and (selected["entry"] or (selected["season"], selected["number"])))
        except RuntimeError:
            # The details closed while the episodes loaded.
            pass

    def show_seasons(self):
        seasons = self.getControl(SERIES_SEASONS)
        seasons.reset()
        seasons.addItems([xbmcgui.ListItem(season_name(season)) for season in self.seasons])
        seasons.selectItem(self.season)

    def show_season(self, select=None):
        """Show the episodes of the season. select is the entry, or the (season, number), to highlight."""
        season = self.seasons[self.season]
        self.episodes = [row for row in self.rows if row["season"] == season]
        items = []
        for row in self.episodes:
            title, number, entry = row["title"], row["number"], row["entry"]
            # Specials have no episode number, only their title.
            label = title if number == 0 and title else "E%02d" % number + ("  ·  " + title if title else "")
            item = xbmcgui.ListItem(label)
            aired = "/".join(reversed(row["aired"].split("-"))) if re.match(r"\d{4}-\d{2}-\d{2}$", row["aired"]) else ""
            if entry:
                state = self.progress.get(entry["channel"]["id"], {})
                if resumable(state):
                    item.setLabel2(text(30126, time_text(state["position"])))
                else:
                    # Video files have no duration in the lists, so they show the date the catalog gives.
                    item.setLabel2(duration_text(entry["channel"]["duration"]) or aired)
                item.setProperty("watched", "true" if state.get("watched") else "false")
                item.setProperty("downloaded", "true" if is_local(entry) else "false")
            else:
                item.setLabel2(aired)
            items.append(item)
        episodes = self.getControl(SERIES_EPISODES)
        episodes.reset()
        episodes.addItems(items)
        for index, row in enumerate(self.episodes):
            if select is not None and (row["entry"] is select or (row["season"], row["number"]) == select):
                episodes.selectItem(index)
                break

    def update_favorite(self):
        favorite = is_favorite(self.entry, storage.get_favorites())
        self.setProperty("favorite", "true" if favorite else "false")
        self.getControl(DETAILS_FAVORITE).setLabel(text(30115 if favorite else 30114))

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.close()
        elif self.getFocusId() == SERIES_SEASONS:
            season = self.getControl(SERIES_SEASONS).getSelectedPosition()
            if season != self.season and 0 <= season < len(self.seasons):
                self.season = season
                self.show_season()

    def onClick(self, control_id):
        if control_id == DETAILS_PLAY:
            self.play(self.next)
        elif control_id == DETAILS_FAVORITE:
            self.window.toggle_favorite(self.entry)
            self.update_favorite()
        elif control_id == DETAILS_REMOVE:
            if xbmcgui.Dialog().yesno(TITLE, text(30123, self.entry["name"], len(self.entry["episodes"])),
                                      nolabel=text(30040), yeslabel=text(30022)):
                self.choice = "remove"
                self.close()
        elif control_id == SERIES_SEASONS:
            self.setFocusId(SERIES_EPISODES)
        elif control_id == SERIES_EPISODES:
            position = self.getControl(SERIES_EPISODES).getSelectedPosition()
            if not 0 <= position < len(self.episodes):
                return
            row = self.episodes[position]
            if row["entry"]:
                self.play(row["entry"])
            else:
                self.sources(row)

    def sources(self, row):
        """Open the sources of an episode that is not in the lists. A direct link chosen there plays once the
        details close, and a download goes to Downloads, kept with the title of the series."""
        name = "%s  ·  %s" % (self.entry["name"], text(30133, row["season"], row["number"]))
        origin = dict(self.catalog_title, season=row["season"], episode=row["number"])
        origin.pop("addon", None)
        info = sources_info(aired_year(row["aired"], origin.get("year") or 0), row["season"], row["number"], row["title"])
        source = self.window.open_sources(name, "series", row["video_id"], origin["poster"], origin, self.entry["name"], info)
        if source:
            self.choice, self.source = "direct", source
            self.close()

    def play(self, episode):
        """Close and play the episode once its stream answers. Otherwise stay, to pick another episode."""
        start = self.window.prepare(episode)
        if start is not None:
            self.choice, self.episode, self.start = "play", episode, start
            self.close()
            return
        if episode["channel"]["id"] in storage.get_removed():
            self.entry["episodes"] = [entry for entry in self.entry["episodes"] if entry is not episode]
            if not self.entry["episodes"]:
                self.close()
                return
            self.entry["seasons"] = sorted({entry["episode"]["season"] for entry in self.entry["episodes"]})
            season = self.seasons[self.season]
            self.build_rows()
            self.season = self.seasons.index(season) if season in self.seasons else 0
            self.show_seasons()
            self.show_season()


class CatalogDetails(xbmcgui.WindowXMLDialog):
    """Details of a catalog title, with the seasons and episodes of a series. Watch is offered when the title is
    in the lists, and sets choice for the catalog."""

    def onInit(self):
        item = self.item
        self.series = self.kind == "series"
        self.setProperty("series", "true" if self.series else "false")
        self.setProperty("title", item["name"])
        self.setProperty("poster", item.get("poster", ""))
        self.show_info(item)
        # The episodes downloaded of a series, or whether a movie is, shown with a green check.
        self.downloaded = self.catalog.downloaded(self.kind, item, self.entry)
        progress = storage.get_progress()
        self.watched = {(each["episode"]["season"], each["episode"]["number"]) for each in (self.entry or {}).get("episodes", [])
                        if progress.get(each["channel"]["id"], {}).get("watched")}
        library = text(30222, self.entry["list_name"]) if self.entry else ""
        show_downloaded(self, downloaded_text(len(self.downloaded) if self.series else None, self.downloaded), library)
        self.setProperty("playable", "true" if self.entry else "false")
        self.plot = item.get("plot", "")
        self.setProperty("plot", self.plot)
        self.update_watchlist()
        self.source = None
        self.all_episodes, self.episodes, self.seasons, self.season = [], [], [], 0
        # Movies show their sources from a button, series from each episode.
        has_sources = not self.series and bool(self.catalog.stream_addons(self.stream_type(), item["id"]))
        self.setProperty("sources", "true" if has_sources else "false")
        target = CATALOG_SOURCES if has_sources else CATALOG_WATCH if self.entry else CATALOG_MY_LIST
        # The buttons are shown by window properties, which Kodi applies on the next frame. A hidden button
        # cannot take the focus.
        for _ in range(20):
            if xbmc.getCondVisibility("Control.IsVisible(%d)" % target):
                break
            xbmc.sleep(25)
        self.setFocusId(target)
        # A spinner shows where the seasons go until they arrive.
        self.setProperty("loading", "true" if self.series else "false")
        self.setProperty("episodes_error", "")
        threading.Thread(target=self.load, daemon=True).start()

    def origin(self, item_id):
        """The title a download is for, kept with the downloaded file so the folder shows it as this title.
        An episode has an id such as "tt0123:1:2", with its season and number."""
        item = self.item
        origin = {"kind": "series" if self.series else "movie", "id": item.get("id", ""), "name": item.get("name", ""),
                  "poster": item.get("poster", ""), "year": cinemeta.first_year(item.get("releaseInfo", "")) or 0}
        parts = str(item_id).split(":")
        if self.series and len(parts) >= 3 and parts[-2].isdigit() and parts[-1].isdigit():
            origin["season"], origin["episode"] = int(parts[-2]), int(parts[-1])
        return origin

    def stream_type(self):
        """The type addons know the title by: the one of its catalog for titles of addons, as anime."""
        return self.item.get("type") or self.kind

    def show_info(self, item):
        self.setProperty("info", meta_line(item, "" if self.series else item.get("runtime", "")))
        people = []
        if item.get("director"):
            people.append(text(30219, ", ".join(item["director"])))
        if item.get("cast"):
            people.append(text(30220, ", ".join(item["cast"])))
        self.setProperty("people", "  ·  ".join(people))

    def load(self):
        """Load the details while the spinner turns, then show the episodes, or why there are none."""
        try:
            found = self.fetch()
        except Exception:
            found = None
        if self.series:
            if found:
                self.show_episodes(found)
            self.setProperty("episodes_error", "" if found else text(30356 if found is None else 30357))
        self.setProperty("loading", "false")

    def fetch(self):
        """Load the full description and, for a series, return its episodes. Search results also lack the year,
        genres and people, which this fills in. Returns None when the details could not be loaded."""
        item = self.item
        if item.get("addon"):
            meta = stremio.meta(item["addon"], item.get("type", self.kind), item["id"])
        elif item["id"].startswith("tt"):
            meta = cinemeta.meta(self.kind, item["id"])
        else:
            return None
        full = cinemeta.summary(meta)
        self.item = dict(self.item, **{key: value for key, value in full.items() if value and key != "id"})
        self.show_info(self.item)
        self.plot = full["plot"] or self.plot
        self.setProperty("plot", self.plot)
        return cinemeta.episodes(meta) if self.series else []

    def show_episodes(self, found):
        # Specials last.
        seasons = sorted({episode[0] for episode in found}, key=lambda season: (season == 0, season))
        if not seasons:
            return
        self.all_episodes, self.seasons = found, seasons
        info = text(30121, len([season for season in seasons if season]), len(found))
        self.setProperty("info", info + ("  ·  " + meta_line(self.item) if meta_line(self.item) else ""))
        control = self.getControl(SERIES_SEASONS)
        control.reset()
        control.addItems([xbmcgui.ListItem(season_name(season)) for season in seasons])
        self.show_season()

    def show_season(self):
        season = self.seasons[self.season]
        self.episodes = [episode for episode in self.all_episodes if episode[0] == season]
        items = []
        for _, number, title, aired, plot, _ in self.episodes:
            item = xbmcgui.ListItem("E%02d" % number + ("  ·  " + title if title else ""))
            if re.match(r"\d{4}-\d{2}-\d{2}$", aired):
                item.setLabel2("/".join(reversed(aired.split("-"))))
            # Shown below the poster while the episode is highlighted.
            item.setProperty("plot", plot or self.plot)
            item.setProperty("downloaded", "true" if (season, number) in self.downloaded else "false")
            item.setProperty("watched", "true" if (season, number) in self.watched else "false")
            items.append(item)
        control = self.getControl(SERIES_EPISODES)
        control.reset()
        control.addItems(items)

    def update_watchlist(self):
        if self.entry:
            in_list = is_favorite(self.entry, storage.get_favorites())
        else:
            in_list = self.item["id"] in {item["id"] for item in storage.get_watchlist()}
        self.setProperty("favorite", "true" if in_list else "false")
        self.getControl(CATALOG_MY_LIST).setLabel(text(30071 if in_list else 30070))

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.close()
            return
        if self.getFocusId() == SERIES_SEASONS and self.seasons:
            season = self.getControl(SERIES_SEASONS).getSelectedPosition()
            if season != self.season and 0 <= season < len(self.seasons):
                self.season = season
                self.show_season()

    def onClick(self, control_id):
        if control_id == CATALOG_WATCH:
            self.choice = "watch"
            self.close()
        elif control_id == CATALOG_MY_LIST:
            self.catalog.toggle_favorite(self.item)
            self.update_watchlist()
        elif control_id == CATALOG_SOURCES:
            self.sources(self.item["name"], self.item["id"], sources_info(self.year()))
        elif control_id == SERIES_SEASONS:
            self.setFocusId(SERIES_EPISODES)
        elif control_id == SERIES_EPISODES:
            position = self.getControl(SERIES_EPISODES).getSelectedPosition()
            if 0 <= position < len(self.episodes):
                season, number, title, aired, _, video_id = self.episodes[position]
                self.sources("%s  ·  %s" % (self.item["name"], text(30133, season, number)), video_id,
                             sources_info(aired_year(aired, self.year()), season, number, title))

    def year(self):
        return cinemeta.first_year(self.item.get("releaseInfo", ""))

    def sources(self, title, item_id, info=""):
        """Open the sources. A direct link chosen there is played once the details close."""
        source = self.catalog.open_sources(title, self.stream_type(), item_id, self.item.get("poster", ""), self.origin(item_id),
                                           self.item["name"], info)
        if source:
            self.choice, self.source = "play", source
            self.close()


def sources_info(year=0, season=None, number=None, title=""):
    """The line under the name of a title on the sources screen: the year of a movie, or the season, number and title
    of an episode, with the year it aired."""
    parts = [text(30133, season, number)] if season is not None else []
    return "  ·  ".join(parts + [part for part in (title, str(year) if year else "") if part])


def aired_year(aired, default=0):
    return int(aired[:4]) if re.match(r"\d{4}", aired or "") else default


def saved_order():
    """The order of the sources chosen last, best first until one is chosen."""
    saved = storage.read_json(SOURCES_FILE, {})
    order = saved.get("order") if isinstance(saved, dict) else None
    return order if order in sourcelist.ORDERS else "best"


def flag_of(language):
    """The image of the flag of a language, and the code to write over it when it has no flag of its own."""
    if language in FLAGS:
        return os.path.join(MEDIA, FLAGS[language]), ""
    return os.path.join(MEDIA, "flag-other.png"), language


def flag_slots(languages):
    """The flags of the places of a row, from the left, as (image, code): the languages fill the places from the right,
    and past SOURCES_FLAGS, the last place counts the others, as +2."""
    shown = list(languages)
    if len(shown) > SOURCES_FLAGS:
        shown = shown[:SOURCES_FLAGS - 1] + ["+%d" % (len(shown) - SOURCES_FLAGS + 1)]
    return [("", "")] * (SOURCES_FLAGS - len(shown)) + [flag_of(language) for language in shown]


class SourcesWindow(xbmcgui.WindowXMLDialog):
    """The sources of a movie or an episode from the installed addons, over the whole screen: the poster and name of
    the title at the top, with what the addons are doing and the order of the sources, the filters on the left, with
    how many sources each one shows, and the sources on the right, see sourcelist.py.

    Each addon is asked at the same time, and its sources are listed as they arrive. Those that have not answered after
    SOURCES_LATE seconds are named as late, and their sources still join the list when they answer. Until the user
    moves in the list, it shows its first source. After that, the highlighted source stays highlighted as more
    arrive, in the same row of the screen when the list has room for it, and the list waits for the user to stop
    moving before it changes. Filters of different groups combine: OK turns a filter on, or off when it is on, and
    replaces the one of its group. The order chosen is kept for the next time.

    A torrent is sent to Downloads, and a direct link is set as choice to be played, as by the side panel before.

    It is a dialog that covers the screen, not a full window like the search, since Kodi does not open a full window
    while a dialog is open, as the details it opens from are. Back returns to them as they were.
    """

    def onInit(self):
        self.lock = threading.RLock()
        self.found = sourcelist.Sources([name for name, _ in self.addons])
        self.order = saved_order()
        self.filters = {}
        # The row of the list of each source, made once, and the sources shown, in their order, with their keys.
        self.items, self.rows, self.keys = {}, [], []
        # The rows of the left column, as ("all", ""), ("header", group) or (group, value), with their counts and state.
        self.column, self.column_state = [], {}
        # Set once the user moves in the list: the highlighted source then stays highlighted.
        self.moved, self.touched, self.last_key, self.last_focus = False, False, 0.0, SOURCES_ORDER
        self.screen_row = 0
        self.closed = False
        self.started = time.monotonic()
        self.dirty = threading.Event()
        self.filter_list = self.getControl(SOURCES_FILTERS)
        self.source_list = self.getControl(SOURCES_LIST)
        self.setProperty("title", self.name)
        self.setProperty("info", self.info)
        self.setProperty("poster", self.poster or "")
        self.show_order()
        self.render()
        self.setFocusId(SOURCES_ORDER)
        for index, (name, base) in enumerate(self.addons):
            threading.Thread(target=self.ask, args=(index, name, base), daemon=True).start()
        threading.Thread(target=self.paint, daemon=True).start()

    def ask(self, index, name, base):
        try:
            found = [source for source in map(stremio.describe, stremio.streams(base, self.kind, self.item_id)) if source]
        except Exception as error:
            # The class of the error only: the address of an addon may hold a key.
            xbmc.log("Easy Movie: %s did not answer with sources: %s" % (name, error.__class__.__name__), xbmc.LOGINFO)
            found = None
        self.found.arrived(index, found or [], failed=found is None)
        self.dirty.set()

    def paint(self):
        """Show what arrived, a moment after it arrived so that addons that answer together show at once, but not while
        the user moves in the list. Name the addons that are late once they are."""
        late = False
        while not self.closed:
            if not self.dirty.wait(SOURCES_PAINT):
                if not late and time.monotonic() - self.started >= SOURCES_LATE and self.found.pending():
                    late = True
                    self.render()
                continue
            time.sleep(SOURCES_PAINT)
            if time.monotonic() - self.last_key < SOURCES_KEYS:
                continue
            self.dirty.clear()
            self.render()

    # Showing the sources

    def render(self):
        with self.lock:
            if self.closed:
                return
            try:
                self.show()
            except RuntimeError:
                # The screen closed meanwhile.
                pass

    def show(self):
        # What has not answered first: an addon that answers meanwhile is then in the list, never left out of it while
        # it shows as done.
        pending, failed = self.found.pending(), self.found.failed()
        rows = self.found.rows()
        self.show_column(sourcelist.facets(rows, self.filters), len(rows))
        self.show_rows(sourcelist.shown(rows, self.filters, self.order))
        late = time.monotonic() - self.started >= SOURCES_LATE
        if self.filters:
            count = text(30725, len(self.rows), len(rows))
        else:
            count = text(30303) if len(rows) == 1 else text(30302, len(rows)) if rows else ""
        status = [count]
        if pending:
            status.append(text(30726 if late else 30445, ", ".join(pending)))
        if failed:
            status.append(text(30309, ", ".join(failed)))
        self.setProperty("status", "  ·  ".join(part for part in status if part))
        self.setProperty("searching", "true" if pending else "false")
        if self.rows:
            message = ""
        elif rows:
            message = text(30731)
        elif pending:
            message = text(30301)
        else:
            message = text(30304) + ("[CR]" + text(30309, ", ".join(failed)) if failed else "")
        self.setProperty("message", message)
        if self.rows and not self.touched and self.getFocusId() != SOURCES_LIST:
            # The first sources take the focus, unless the user moved meanwhile.
            self.setFocusId(SOURCES_LIST)
            self.last_focus = SOURCES_LIST

    def show_order(self):
        self.setProperty("order", text(30700, text(ORDER_NAMES[self.order])))

    def show_column(self, facets, total):
        """The filters of the groups that have more than one value, each with its count, keeping the one highlighted."""
        column = [("all", "")]
        counts = {("all", ""): total}
        for group, found in facets:
            column.append(("header", group))
            for value, count in found:
                column.append((group, value))
                counts[(group, value)] = count
        if column != self.column:
            position = self.filter_list.getSelectedPosition()
            selected = self.column[position] if 0 <= position < len(self.column) else None
            self.filter_list.reset()
            self.filter_list.addItems([self.column_item(entry) for entry in column])
            self.filter_list.selectItem(column.index(selected) if selected in column else 0)
            self.column, self.column_state = column, {}
        for index, entry in enumerate(column):
            if entry[0] == "header":
                continue
            state = (counts[entry], self.is_on(entry))
            if self.column_state.get(entry) != state:
                item = self.filter_list.getListItem(index)
                item.setLabel2(str(state[0]))
                item.setProperty("active", "true" if state[1] else "false")
                self.column_state[entry] = state

    def column_item(self, entry):
        group, value = entry
        if group == "header":
            item = xbmcgui.ListItem(text(SOURCE_GROUPS[value]))
            item.setProperty("kind", "header")
            return item
        item = xbmcgui.ListItem(text(30708) if group == "all" else self.value_name(group, value))
        if group == "language" and value:
            flag, code = flag_of(value)
            item.setProperty("flag", flag)
            item.setProperty("code", code)
        return item

    def value_name(self, group, value):
        if group == "quality":
            return value or text(30709)
        if group == "kind":
            return text(30305 if value == "torrent" else 30306)
        if group == "language":
            return text(LANGUAGE_NAMES[value]) if value in LANGUAGE_NAMES else value or text(30710)
        return self.found.name(value)

    def is_on(self, entry):
        group, value = entry
        return not self.filters if group == "all" else self.filters.get(group) == value

    def show_rows(self, rows):
        """List the sources, keeping the highlighted one once the user moved in the list."""
        keys = [row["key"] for row in rows]
        if keys == self.keys:
            return
        position = self.source_list.getSelectedPosition()
        focused = self.keys[position] if self.moved and 0 <= position < len(self.keys) else None
        screen_row = self.cursor_row() if focused else 0
        for row in rows:
            if row["key"] not in self.items:
                self.items[row["key"]] = self.source_item(row)
        self.source_list.reset()
        self.source_list.addItems([self.items[key] for key in keys])
        self.rows, self.keys = rows, keys
        if not rows:
            if self.getFocusId() == SOURCES_LIST:
                self.setFocusId(SOURCES_FILTERS)
            return
        if focused in keys:
            self.place(keys.index(focused), screen_row)
        else:
            self.moved = False
            self.source_list.selectItem(0)

    def cursor_row(self):
        """The row of the screen the highlighted source is in. Kodi reads it from the dialog on top, so while another
        one is over this screen, as the choice of the order, it keeps the row read last."""
        try:
            self.screen_row = int(xbmc.getInfoLabel("Container(%d).Position" % SOURCES_LIST))
        except ValueError:
            pass
        return self.screen_row

    def place(self, index, screen_row):
        """Highlight the source at index in the row of the screen where it was. Kodi scrolls a list only as far as the
        item it selects, so the list first selects the source to show at the top, then the one to show at the bottom."""
        top = max(index - min(max(screen_row, 0), SOURCES_ROWS - 1), 0)
        self.source_list.selectItem(top)
        self.source_list.selectItem(min(top + SOURCES_ROWS - 1, len(self.keys) - 1))
        self.source_list.selectItem(index)

    def source_item(self, row):
        source = row["source"]
        # Made off the screen, without waiting for Kodi at each property: a title can have hundreds of sources.
        item = xbmcgui.ListItem(source["label"], self.detail(row), offscreen=True)
        item.setProperty("kind", row["kind"])
        item.setProperty("quality", row["quality"])
        for slot, (flag, code) in enumerate(flag_slots(row["languages"]), 1):
            item.setProperty("flag%d" % slot, flag)
            item.setProperty("code%d" % slot, code)
        return item

    def detail(self, row):
        """Torrent or Direct link, what the quality says besides the resolution, the size, the seeds and the addon."""
        source = row["source"]
        parts = [text(30305 if row["kind"] == "torrent" else 30306)]
        parts += [part for part in (sourcelist.extras(source["quality"]), source["size"]) if part]
        if source["seeds"] is not None:
            parts.append(text(30307, source["seeds"]))
        parts.append(source["addon"])
        return "  ·  ".join(parts)

    # Keys

    def onAction(self, action):
        action_id = action.getId()
        focus = self.getFocusId()
        if action_id in ACTION_BACK:
            self.leave()
            return
        if action_id in (ACTION_LEFT, ACTION_RIGHT, ACTION_UP, ACTION_DOWN):
            self.touched = True
        if focus == SOURCES_LIST:
            self.last_key = time.monotonic()
            if action_id in (ACTION_UP, ACTION_DOWN) and self.last_focus == SOURCES_LIST:
                self.moved = True
                # Kodi moved before calling onAction: the row is read now, while this screen is the one on top.
                self.cursor_row()
        elif focus == SOURCES_FILTERS and action_id in (ACTION_UP, ACTION_DOWN):
            self.skip_header(action_id)
        elif focus == SOURCES_FILTERS and action_id == ACTION_RIGHT:
            self.focus_list()
        elif focus == SOURCES_ORDER and action_id == ACTION_DOWN and not self.keys:
            # The list is empty, so Kodi did not go down to it.
            self.setFocusId(SOURCES_FILTERS)
        self.last_focus = self.getFocusId()

    def skip_header(self, action_id):
        """Go past the name of a group, which is not a filter."""
        with self.lock:
            position = self.filter_list.getSelectedPosition()
            if 0 <= position < len(self.column) and self.column[position][0] == "header":
                target = position + (1 if action_id == ACTION_DOWN else -1)
                if 0 <= target < len(self.column):
                    self.filter_list.selectItem(target)

    def focus_list(self):
        if self.keys:
            self.setFocusId(SOURCES_LIST)

    def onClick(self, control_id):
        self.touched = True
        if control_id == SOURCES_ORDER:
            self.choose_order()
        elif control_id == SOURCES_FILTERS:
            self.toggle_filter()
        elif control_id == SOURCES_LIST:
            self.open_source()

    def choose_order(self):
        orders = list(sourcelist.ORDERS)
        choice = xbmcgui.Dialog().select(text(30727), [text(ORDER_NAMES[order]) for order in orders],
                                         preselect=orders.index(self.order))
        if choice < 0 or orders[choice] == self.order:
            return
        self.order = orders[choice]
        storage.write_json(SOURCES_FILE, {"order": self.order})
        self.show_order()
        with self.lock:
            # The list starts again at its first source.
            self.moved = False
            self.keys = None
            self.render()

    def toggle_filter(self):
        """Turn the highlighted filter on, or off when it is on. All sources turns every filter off."""
        with self.lock:
            position = self.filter_list.getSelectedPosition()
            if not 0 <= position < len(self.column):
                return
            group, value = self.column[position]
            if group == "header":
                return
            if group == "all":
                self.filters.clear()
            elif self.filters.get(group) == value:
                del self.filters[group]
            else:
                self.filters[group] = value
            # The list starts again at its first source.
            self.moved = False
            self.keys = None
            self.render()

    def open_source(self):
        """A torrent goes to Downloads. A direct link plays while it downloads, or is saved to the download folder to
        watch later. The screen closes once one of them is done, back to the details."""
        with self.lock:
            position = self.source_list.getSelectedPosition()
            if not 0 <= position < len(self.rows):
                return
            source = self.rows[position]["source"]
        if source["kind"] == "torrent":
            if self.catalog.download(source, self.origin):
                self.leave()
            return
        choice = xbmcgui.Dialog().contextmenu([text(30349), text(30350)])
        if choice == 0:
            self.choice = dict(source, title=self.title, poster=self.poster)
            self.leave()
        elif choice == 1 and self.catalog.download_direct(source, self.title, self.origin):
            self.leave()

    def leave(self):
        """Close the screen, back to the details. The addons that have not answered are no longer waited for."""
        with self.lock:
            self.closed = True
        self.dirty.set()
        self.close()


def load_addon(url, configured=True):
    """The manifest of an addon, read from its address, or None after telling why it cannot be used. An addon that
    must be configured first is refused with the address of its configuration page, unless configured is False, for
    the caller to offer its configuration."""
    busy(True)
    try:
        manifest = stremio.load_manifest(url)
    except stremio.AddonError:
        busy(False)
        xbmcgui.Dialog().ok(TITLE, text(30276))
        return None
    except Exception as error:
        busy(False)
        xbmcgui.Dialog().ok(TITLE, text(30275, error))
        return None
    busy(False)
    if configured and stremio.needs_configuration(manifest):
        xbmcgui.Dialog().ok(TITLE, text(30277, manifest["name"], stremio.base_url(url) + "/configure"))
        return None
    return manifest


def manage_addon(addon):
    """Update or remove an installed addon. Returns True when it changed."""
    choice = xbmcgui.Dialog().contextmenu([text(30279), text(30280)])
    if choice == 0:
        manifest = load_addon(addon["url"])
        if manifest:
            storage.save_addon(addon["url"], manifest)
            notify(text(30282))
            return True
    elif choice == 1 and xbmcgui.Dialog().yesno(TITLE, text(30281, addon["manifest"]["name"]),
                                                nolabel=text(30040), yeslabel=text(30280)):
        storage.remove_addon(addon["url"])
        notify(text(30289))
        return True
    return False


def page_language():
    """The language of Kodi as a code for the page of the phone, as pt-BR."""
    code = xbmc.getLanguage(xbmc.ISO_639_1, True) or "en"
    # Kodi names Brazilian Portuguese pb, which browsers do not know.
    if code.split("-")[0] == "pb":
        code = "pt-" + (code.split("-")[1] if "-" in code else "BR")
    return code


def configure_on_phone(name, configure):
    """Show the QR code of a page where the phone opens the configuration page of an addon and sends back the install
    link it gives, which is read and added as Add addon does. Returns the manifest of the addon added, or None."""
    ip = phonelink.network_ip(xbmc.getInfoLabel("Network.IPAddress"))
    if not ip:
        xbmcgui.Dialog().ok(TITLE, text(30433))
        return None
    words = {"title": text(30419, name), "open_step": text(30424, name), "open": text(30425),
             "paste_step": text(30426), "placeholder": "https://…/manifest.json", "send": text(30427),
             "private": text(30428), "gone": text(30429), "not_addon": text(30276), "not_configured": text(30431),
             "busy": text(30432), "failed": ADDON.getLocalizedString(30275)}
    link = phonelink.LinkPage(words, page_language(), configure, lambda url: phonelink.check_link(url, words),
                              storage.save_addon, ADDON.getLocalizedString(30430))
    try:
        link.start()
    except OSError as error:
        xbmcgui.Dialog().ok(TITLE, text(30434, error))
        return None
    # A new name each time, as Kodi keeps the images it loaded by their path.
    qr = os.path.join(storage.PROFILE, "qr-%s.png" % uuid.uuid4().hex[:8])
    try:
        phonelink.qr_png(link.address(ip), qr)
        window = PhoneWindow("script-m3u-movies-phone.xml", PATH, "default", "1080i")
        window.link, window.qr, window.name, window.address = link, qr, name, link.address(ip)
        modal(window)
        del window
    except OSError as error:
        xbmcgui.Dialog().ok(TITLE, text(30434, error))
    finally:
        link.stop()
        try:
            os.remove(qr)
        except OSError:
            pass
    if link.manifest:
        notify(text(30274, link.manifest["name"]))
    return link.manifest


class AddonsWindow(xbmcgui.WindowXMLDialog):
    """Stremio addons: Cinemeta, which is built in, and the addons added by their address or from Discover addons.
    Sets changed when an addon was added, updated or removed."""

    def onInit(self):
        self.changed = False
        self.list_control = self.getControl(ADDONS_LIST)
        self.populate()
        self.setFocusId(ADDONS_LIST)

    def populate(self):
        self.addons = storage.get_addons()
        position = self.list_control.getSelectedPosition()
        self.list_control.reset()
        self.list_control.addItem(xbmcgui.ListItem("Cinemeta", text(30278)))
        for addon in self.addons:
            manifest = addon["manifest"]
            item = xbmcgui.ListItem("%s  [COLOR grey]%s[/COLOR]" % (manifest["name"], manifest.get("version", "")),
                                    self.describe(addon))
            if manifest.get("logo"):
                item.setProperty("logo", manifest["logo"])
            self.list_control.addItem(item)
        self.list_control.selectItem(min(max(position, 0), len(self.addons)))

    def describe(self, addon):
        """What an addon gives, for which types, and where it is."""
        manifest = addon["manifest"]
        resources = [text(RESOURCE_NAMES[name]) for name in stremio.resource_names(manifest) if name in RESOURCE_NAMES]
        types = [type_name(kind) for kind in manifest.get("types") or []]
        parts = [", ".join(resources), ", ".join(types), urlsplit(addon["url"]).hostname or ""]
        return "  ·  ".join(part for part in parts if part)

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.close()

    def onClick(self, control_id):
        if control_id == ADDONS_ADD:
            self.add()
        elif control_id == ADDONS_DISCOVER:
            self.discover()
        elif control_id == ADDONS_CLOSE:
            self.close()
        elif control_id == ADDONS_LIST:
            position = self.list_control.getSelectedPosition()
            if position == 0:
                xbmcgui.Dialog().ok(TITLE, text(30283))
            elif 0 < position <= len(self.addons) and manage_addon(self.addons[position - 1]):
                self.changed = True
                self.populate()

    def add(self):
        address = xbmcgui.Dialog().input(text(30273), "https://").strip()
        if len(address) < 12:
            return
        url = stremio.manifest_url(address)
        manifest = load_addon(url)
        if manifest:
            storage.save_addon(url, manifest)
            notify(text(30274, manifest["name"]))
            self.changed = True
            self.populate()
            self.list_control.selectItem(1 + next(index for index, addon in enumerate(self.addons)
                                                  if addon["manifest"]["id"] == manifest["id"]))
            self.setFocusId(ADDONS_LIST)

    def discover(self):
        window = DiscoverWindow("script-m3u-movies-discover.xml", PATH, "default", "1080i")
        modal(window)
        changed = window.changed
        del window
        if changed:
            self.changed = True
            self.populate()


class DiscoverWindow(xbmcgui.WindowXMLDialog):
    """The addons of stremio-addons.net whose catalogs or sources Easy Movie uses, the most starred first, read from
    its API and saved for a day (see community.py). OK on one installs it as Add addon does, or shows the QR code of
    the page where the phone configures it, for one that must be configured on its site first. An installed addon
    shows a green check, and OK updates or removes it. Sets changed when an addon was added, updated or removed."""

    def onInit(self):
        self.changed = self.closed = False
        self.lock = threading.Lock()
        self.saved, self.error, self.search_words, self.show = None, None, "", 0
        self.shown = []
        self.list_control = self.getControl(DISCOVER_LIST)
        self.update_buttons()
        self.getControl(DISCOVER_EMPTY).setLabel(text(30405))
        self.setProperty("status", text(30435))
        threading.Thread(target=self.load, daemon=True).start()

    def load(self):
        try:
            saved, error = community.load(COMMUNITY_FILE)
        except Exception as failure:
            saved, error = None, str(failure) or failure.__class__.__name__
        if self.closed:
            return
        self.saved, self.error = saved, error
        try:
            # Once the addons show, they take the focus from Search and Show, where it waited.
            moved = self.focus() not in (DISCOVER_SEARCH, DISCOVER_SHOW, 0)
            self.populate()
            if self.shown and not moved:
                self.setFocusId(DISCOVER_LIST)
        except RuntimeError:
            # The window closed meanwhile.
            pass

    def focus(self):
        try:
            return self.getFocusId()
        except RuntimeError:
            return 0

    def update_buttons(self):
        self.getControl(DISCOVER_SEARCH).setLabel(text(30402, self.search_words) if self.search_words else text(30401))
        self.getControl(DISCOVER_SHOW).setLabel(text(30403, text(SHOW_FILTERS[self.show][1])))

    def populate(self, keep=False):
        """List the addons that match the search and Show. keep keeps the one highlighted."""
        with self.lock:
            kind = SHOW_FILTERS[self.show][0]
            addons = self.saved["addons"] if self.saved else []
            selected = self.list_control.getSelectedPosition() if keep else 0
            self.shown = [item for item in addons if (not kind or kind in item["gives"])
                          and community.matches(item, self.search_words)]
            installed = storage.get_addons()
            self.list_control.reset()
            self.list_control.addItems([self.list_item(item, installed) for item in self.shown])
            if self.shown:
                self.list_control.selectItem(min(max(selected, 0), len(self.shown) - 1))
            if self.saved:
                empty = "" if self.shown else text(30413)
            else:
                empty = text(30406, self.error) if self.error else text(30405)
            self.getControl(DISCOVER_EMPTY).setLabel(empty)
            self.setProperty("summary", text(30407, len(self.shown)) if self.saved else "")
            if self.saved and self.error:
                day = time.strftime(xbmc.getRegion("dateshort") or "%d/%m/%Y", time.localtime(self.saved["time"]))
                self.setProperty("status", text(30414, self.error, day))
            if not self.shown and self.focus() == DISCOVER_LIST:
                self.setFocusId(DISCOVER_SEARCH)

    def list_item(self, item, installed):
        resources = [text(RESOURCE_NAMES[name]) for name in item["resources"] if name in RESOURCE_NAMES]
        types = [type_name(kind) for kind in item["types"]]
        entry = xbmcgui.ListItem(item["name"], item["description"])
        entry.setProperty("logo", item["logo"])
        entry.setProperty("stars", str(item["stars"]))
        entry.setProperty("gives", "  ·  ".join(part for part in (", ".join(resources), ", ".join(types)) if part))
        state = "installed" if community.installed(item, installed) else \
            "required" if item["required"] else "configurable" if item["configure"] else ""
        entry.setProperty("state", state)
        entry.setProperty("status", text({"installed": 30410, "required": 30411, "configurable": 30412}[state]) if state else "")
        return entry

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.closed = True
            self.close()

    def onClick(self, control_id):
        if control_id == DISCOVER_LIST:
            position = self.list_control.getSelectedPosition()
            if 0 <= position < len(self.shown):
                self.choose(self.shown[position])
        elif control_id == DISCOVER_SEARCH:
            words = xbmcgui.Dialog().input(text(30401), self.search_words).strip()
            if words != self.search_words:
                self.search_words = words
                self.update_buttons()
                self.populate()
        elif control_id == DISCOVER_SHOW:
            self.show = (self.show + 1) % len(SHOW_FILTERS)
            self.update_buttons()
            self.populate()
        elif control_id == DISCOVER_CLOSE:
            self.closed = True
            self.close()

    def choose(self, item):
        addon = community.installed(item, storage.get_addons())
        if addon:
            if manage_addon(addon):
                self.changed = True
                self.populate(keep=True)
            return
        dialog = xbmcgui.Dialog()
        about = community.short(item["description"]) or item["name"]
        if item["required"]:
            if dialog.yesno(item["name"], about + "[CR][CR]" + text(30417), nolabel=text(30040), yeslabel=text(30416)):
                self.configure(item)
        elif item["configure"]:
            answer = dialog.yesnocustom(item["name"], about + "[CR][CR]" + text(30418), customlabel=text(30416),
                                        nolabel=text(30040), yeslabel=text(30415))
            if answer == 1:
                self.install(item)
            elif answer == 2:
                self.configure(item)
        elif dialog.yesno(item["name"], about, nolabel=text(30040), yeslabel=text(30415)):
            self.install(item)

    def install(self, item):
        """Add an addon by its address, as Add addon does."""
        url = stremio.manifest_url(item["url"])
        manifest = load_addon(url, configured=False)
        if not manifest:
            return
        if stremio.needs_configuration(manifest):
            # It asks for a configuration since the site read it.
            if item["configure"] and xbmcgui.Dialog().yesno(item["name"], text(30417), nolabel=text(30040),
                                                            yeslabel=text(30416)):
                self.configure(item)
            elif not item["configure"]:
                xbmcgui.Dialog().ok(TITLE, text(30277, manifest["name"], stremio.base_url(url) + "/configure"))
            return
        storage.save_addon(url, manifest)
        notify(text(30274, manifest["name"]))
        self.changed = True
        self.populate(keep=True)

    def configure(self, item):
        if configure_on_phone(item["name"], item["configure"]):
            self.changed = True
            self.populate(keep=True)


class PhoneWindow(xbmcgui.WindowXMLDialog):
    """The QR code of the page where the phone sends the install link of an addon, with the steps and what the phone
    did. Closes by itself a moment after the addon was added."""

    def onInit(self):
        self.closed = False
        self.setProperty("title", text(30419, self.name))
        self.setProperty("qr", self.qr)
        self.setProperty("steps", text(30420, self.name))
        self.setProperty("address", self.address)
        self.show_state()
        self.setFocusId(PHONE_CANCEL)
        threading.Thread(target=self.follow, daemon=True).start()

    def follow(self):
        monitor = xbmc.Monitor()
        while not self.closed and not monitor.abortRequested():
            if not self.link.changed.wait(0.5):
                continue
            self.link.changed.clear()
            if self.show_state():
                monitor.waitForAbort(PHONE_DONE_SECONDS)
                if not self.closed:
                    self.closed = True
                    self.close()
                return

    def show_state(self):
        """Show what the phone did. Returns True once the addon was added."""
        with self.link.lock:
            state, reason, manifest = self.link.state, self.link.reason, self.link.manifest
        if state == "added" and manifest:
            status = text(30274, manifest["name"])
        elif state == "failed":
            status = reason
        else:
            status = text({"opened": 30422, "checking": 30423}.get(state, 30421))
        self.setProperty("state", state)
        self.setProperty("status", status)
        return state == "added"

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.closed = True
            self.close()

    def onClick(self, control_id):
        if control_id == PHONE_CANCEL:
            self.closed = True
            self.close()


class ListManager(xbmcgui.WindowXMLDialog):
    """Modal window for adding and managing M3U lists. Calls on_change after every change."""

    def onInit(self):
        self.list_control = self.getControl(MANAGER_LISTS)
        self.populate()

    def populate(self):
        self.lists = storage.get_lists()
        position = self.list_control.getSelectedPosition()
        self.list_control.reset()
        for item in self.lists:
            detail = text(30036, item["count"]) + "  ·  " if "count" in item else ""
            if storage.is_folder(item):
                detail = text(30147) + "  ·  " + detail
            self.list_control.addItem(xbmcgui.ListItem(item["name"], detail + item["source"]))
        self.getControl(MANAGER_EMPTY).setLabel("" if self.lists else text(30049))
        if self.lists:
            self.list_control.selectItem(min(max(position, 0), len(self.lists) - 1))
        else:
            self.setFocusId(MANAGER_ADD)

    def changed(self):
        self.populate()
        self.on_change()

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.close()

    def onClick(self, control_id):
        if control_id == MANAGER_ADD:
            if add_list():
                self.changed()
                self.setFocusId(MANAGER_LISTS)
        elif control_id == MANAGER_SETTINGS:
            ADDON.openSettings()
        elif control_id == MANAGER_GITHUB:
            repos = RepoManager("script-m3u-movies-repos.xml", PATH, "default", "1080i")
            repos.on_change = self.changed
            modal(repos)
            del repos
        elif control_id == MANAGER_REMOVED:
            self.show_removed()
            self.populate()
        elif control_id == MANAGER_CLOSE:
            self.close()
        elif control_id == MANAGER_LISTS:
            position = self.list_control.getSelectedPosition()
            if 0 <= position < len(self.lists):
                self.list_menu(self.lists[position])

    def list_menu(self, item):
        dialog = xbmcgui.Dialog()
        choice = dialog.contextmenu([text(30012), text(30013), text(30017), text(30014)])
        if choice == 0:
            busy(True)
            try:
                channels = storage.refresh(item)
            except Exception as error:
                busy(False)
                dialog.ok(TITLE, text(30011, error))
                return
            busy(False)
            notify(text(30041, len(channels)))
            self.changed()
        elif choice == 1:
            name = dialog.input(text(30009), item["name"]).strip()
            if name:
                storage.update_list(item["id"], name=name)
                self.changed()
        elif choice == 2:
            export_list(item)
        elif choice == 3 and dialog.yesno(TITLE, text(30015, item["name"])):
            storage.delete_list(item["id"])
            self.changed()


def size_text(size):
    for unit, factor in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if size >= factor:
            return "%.1f %s" % (size / factor, unit)
    return "%d B" % size


def rate_text(rate):
    return size_text(rate) + "/s"


def on_sd_card(path):
    """Whether a folder is on the card that holds the system of LibreELEC, which heavy writes wear out."""
    return xbmc.getCondVisibility("System.HasAddon(service.libreelec.settings)") and path.startswith("/storage")


# Names of the states of a download.
STATE_NAMES = {"metadata": 30179, "checking": 30180, "paused": 30181, "finished": 30182, "downloading": 30183,
               "queued": 30351}


def paused_why(torrent, free, stopped):
    """Why a paused torrent is paused: "full" when its folder has no room for it, which the engine pauses it for,
    "stopped" when the user paused it, or "queued" when it waits its turn, see priority.py. stopped are the torrents the
    user paused, and free the free bytes of the folder, or None."""
    status = torrent.get("status") or {}
    if torrent["info_hash"] in stopped:
        left = status.get("total_wanted", 0) - status.get("total_wanted_done", 0)
        return "full" if free is not None and free < min(left, LOW_SPACE) else "stopped"
    return "queued" if priority.has_room(status, free) else "full"


def picked_status(torrent, item, pick, free=None, stopped=()):
    """Detail line, progress and state of a file picked from a torrent, for the list of downloads. The torrent
    downloads its picked files together, so their speed shows in the header only. stopped are the torrents the user
    paused."""
    torrent_state = torrents.state_of(torrent.get("status") or {})
    status = item.get("status") or {}
    total = status.get("total") or item.get("length", 0)
    done = status.get("total_done", 0)
    why = None
    if total and done >= total:
        state = "finished"
    elif item["id"] in pick.get("paused", []):
        state = "paused"
    elif torrent_state == "paused":
        why = paused_why(torrent, free, stopped)
        state = "queued" if why == "queued" else "paused"
    elif torrent_state in ("metadata", "checking", "queued"):
        state = torrent_state
    else:
        state = "downloading"
    parts = [text(30312) if why == "full" else text(STATE_NAMES[state])]
    if total:
        parts.append(size_text(total) if state == "finished" else text(30185, size_text(done), size_text(total)))
    return "  ·  ".join(parts), int(done * 100 / total) if total else 0, state


def choose_download_folder(current=""):
    """Ask for the download folder and save it. Returns the folder, or None when none was chosen."""
    folder = xbmcgui.Dialog().browseSingle(3, text(30168), "files", defaultt=current)
    if not folder:
        return None
    folder = folder.rstrip("/\\") or folder
    if on_sd_card(folder) and not xbmcgui.Dialog().yesno(TITLE, text(30187)):
        return None
    ADDON.setSetting("download_folder", folder)
    return folder


def usable_folder(folder, needed=None, size="?"):
    """The download folder, or another one chosen in its place when it cannot take files, as when its drive is
    unplugged, or when it lacks the space for a download of needed bytes, whose size is written in size. None when no
    folder is chosen."""
    while True:
        available = drives.available(folder)
        if not available:
            message, change = text(30384, folder), text(30163)
        else:
            free = free_space(folder) if needed is not None else None
            if free is None or free >= max(needed, LOW_SPACE):
                return folder
            # Too little space: name the folder and what the download needs.
            message, change = text(30314, folder, size_text(free), size), text(30163)
        if not xbmcgui.Dialog().yesno(TITLE, message, nolabel=text(30040), yeslabel=change):
            return None
        current = folder if available else ""
        chosen = choose_download_folder(current)
        # Kodi gives back the current folder when the browser is cancelled.
        if not chosen or chosen == current:
            return None
        folder = chosen


def direct_status(job):
    """Detail line, progress and state of a direct link for the list of downloads."""
    state = {"queued": "downloading", "downloading": "downloading", "paused": "paused", "finished": "finished",
             "failed": "paused"}.get(job["state"], "downloading")
    done, total = job["done"], job["total"]
    progress = int(done * 100 / total) if total else (100 if job["state"] == "finished" else 0)
    parts = [text(30306), direct_label(job)]
    if job["state"] == "downloading" and job["rate"]:
        parts.append(rate_text(job["rate"]))
    if total:
        parts.append(size_text(total) if job["state"] == "finished" else text(30185, size_text(done), size_text(total)))
    elif done:
        parts.append(size_text(done))
    if job["state"] == "downloading" and job["rate"] and total:
        left = (total - done) / job["rate"]
        if left >= 60:
            parts.append(text(30186, duration_text(left)))
    return "  ·  ".join(parts), progress, state


def direct_label(job):
    """The state of a direct link, in words."""
    if job["state"] in ("queued", "downloading") and not drives.mounted(job["path"]):
        # The service waits for the drive of its folder.
        return text(30387, os.path.dirname(job["path"]))
    if job["state"] == "queued" and job.get("tries"):
        # The server did not answer or the connection dropped, and the service tries again.
        return text(30392, job["tries"], len(direct.RETRY_SECONDS))
    return {"queued": text(30351), "downloading": text(30183), "paused": text(30181), "finished": text(30182),
            "failed": text(30352, job.get("error") or "?")}.get(job["state"], text(30351))


def download_status(torrent, free=None, stopped=()):
    """Detail line, progress and state of a download for the list. stopped are the torrents the user paused: another
    paused torrent waits its turn, or has no room in its folder.

    The engine pauses a download when the folder is full, which is shown as no space left instead of paused."""
    status = torrent.get("status") or {}
    state = torrents.state_of(status)
    total = status.get("total_wanted") or torrent.get("size", 0)
    why = paused_why(torrent, free, stopped) if state == "paused" else None
    if why == "queued":
        state = "queued"
    parts = [text(30312) if why == "full" else text(STATE_NAMES[state])]
    if state == "downloading":
        parts.append(rate_text(status.get("download_rate", 0)))
        parts.append(text(30184, status.get("peers", 0)))
    if total:
        done = status.get("total_wanted_done", 0)
        parts.append(size_text(total) if state == "finished" else text(30185, size_text(done), size_text(total)))
    left = torrents.remaining_seconds(status) if state == "downloading" else 0
    if left >= 60:
        parts.append(text(30186, duration_text(left)))
    return "  ·  ".join(parts), int(status.get("progress", 0)), state


def held_status(saved, folder):
    """Detail line, progress and state of a saved download that the engine has not loaded, for the list: one waiting
    for its folder, as on a drive that is unplugged, or any while the engine is stopped. The progress is None when it
    cannot be told."""
    state = "finished" if saved["progress"] == 100 else "paused"
    parts = [text(30182 if state == "finished" else 30181) if drives.available(folder) else text(30387, folder)]
    if saved["size"]:
        parts.append(size_text(saved["size"]))
    return "  ·  ".join(parts), saved["progress"], state


# Rows of the Downloads screen: dicts with the key of the row, the key of its download in the order, "unit", its
# kind (torrent or direct), name, state, group (active, queued, paused, waiting or finished, for the filters), status
# line, progress in percent or None, size and bytes done, speed and seconds left when they are known, and the poster of
# its title. "pace" is the speed it is ordered by: that of its torrent for a file picked from one.

def torrent_row(torrent, free, stopped, poster=""):
    status = torrent.get("status") or {}
    state = torrents.state_of(status)
    why = paused_why(torrent, free, stopped) if state == "paused" else None
    if why == "queued":
        state = "queued"
    rate = status.get("download_rate", 0) if state == "downloading" else None
    detail = [text(30312) if why == "full" else text(STATE_NAMES[state])]
    if state == "downloading":
        detail.append(text(30184, status.get("peers", 0)))
    return {"key": torrent["info_hash"], "unit": torrent["info_hash"], "kind": "torrent",
            "name": torrent.get("name") or torrent["info_hash"], "state": state, "group": group_of(state),
            "status": "  ·  ".join(detail), "progress": int(status.get("progress", 0)),
            "size": status.get("total_wanted") or torrent.get("size", 0), "done": status.get("total_wanted_done", 0),
            "rate": rate, "pace": rate or 0, "left": torrents.remaining_seconds(status) if rate else 0, "poster": poster}


def picked_row(torrent, item, pick, free, stopped, folder, origins):
    """The row of a file picked from a torrent. Its speed is that of the torrent, which downloads its picked files
    together, so it is not shown."""
    detail, progress, state = picked_status(torrent, item, pick, free, stopped)
    status = item.get("status") or {}
    torrent_status = torrent.get("status") or {}
    path = downloads.file_path(pick.get("folder", folder), item)
    return {"key": "file:%s:%d" % (torrent["info_hash"], item["id"]), "unit": torrent["info_hash"], "kind": "torrent",
            "name": picked_label(item, pick.get("folder", folder), origins), "state": state, "group": group_of(state),
            "status": detail.split("  ·  ")[0], "progress": progress, "size": status.get("total") or item.get("length", 0),
            "done": status.get("total_done", 0), "rate": None,
            "pace": torrent_status.get("download_rate", 0) if state == "downloading" else 0, "left": 0,
            "poster": (origins.get(path) or {}).get("poster", "")}


def held_row(info_hash, saved, folder):
    """The row of a torrent the engine has not loaded, as one waiting for the drive of its folder."""
    detail, progress, state = held_status(saved, folder)
    waiting = state != "finished" and not drives.available(folder)
    status = text(30387, folder) if not drives.available(folder) else detail.split("  ·  ")[0]
    return {"key": "held:" + info_hash, "unit": info_hash, "kind": "torrent", "name": saved["name"] or info_hash,
            "state": state, "group": "waiting" if waiting else group_of(state), "status": status,
            "progress": progress, "size": saved["size"], "done": saved["size"] * (progress or 0) // 100, "rate": None,
            "pace": 0, "left": 0, "poster": ""}


def direct_row(job, origins):
    _, progress, state = direct_status(job)
    downloading = job["state"] == "downloading" and job["rate"]
    if job["state"] in ("queued", "downloading") and not drives.mounted(job["path"]):
        group = "waiting"
    else:
        group = {"queued": "queued", "downloading": "active", "finished": "finished"}.get(job["state"], "paused")
    return {"key": "direct:" + job["id"], "unit": "direct:" + job["id"], "kind": "direct", "name": job["title"],
            "state": "queued" if job["state"] == "queued" else state, "group": group, "status": direct_label(job),
            "progress": progress, "size": job["total"], "done": job["done"], "rate": job["rate"] if downloading else None,
            "pace": job["rate"] if downloading else 0,
            "left": int((job["total"] - job["done"]) / job["rate"]) if downloading and job["total"] else 0,
            "poster": (origins.get(job["path"]) or {}).get("poster", "")}


def group_of(state):
    """The filter of a download by its state."""
    return {"finished": "finished", "queued": "queued", "paused": "paused"}.get(state, "active")


def sorted_downloads(rows, sort, rank):
    """The keys of rows in the order sort, see DOWNLOAD_ORDERS. rank gives the place of each download in the order they
    download. In that order, the finished ones, which no longer download, come last, the newest first."""
    last = len(rank)

    def key(row):
        place = rank.get(row["unit"], last)
        if sort == "name":
            return row["name"].casefold(), row["index"]
        if sort == "progress":
            return -(row["progress"] if row["progress"] is not None else -1), place, row["index"]
        if sort == "size":
            return -row["size"], place, row["index"]
        if sort == "added":
            return -row["added"], row["index"]
        if sort == "status":
            return GROUP_RANK[row["group"]], place, row["index"]
        if sort == "speed":
            return -row["pace"], place, row["index"]
        finished = row["group"] == "finished"
        return finished, -row["added"] if finished else place, row["index"]

    return [row["key"] for row in sorted(rows, key=key)]


def download_matches(row, filter_key):
    return filter_key == "all" or row["group"] == filter_key


class DownloadsState:
    """The Downloads screen as it was left: the filter, the download highlighted and where the focus was. It lives as
    long as the main window, so the screen opens again as it was. The order of the list is saved, see
    DOWNLOADS_VIEW_FILE."""

    def __init__(self):
        sort = storage.read_json(DOWNLOADS_VIEW_FILE, {}).get("sort")
        self.sort = sort if sort in dict(DOWNLOAD_ORDERS) else "priority"
        self.filter, self.selected, self.focus = "all", None, DOWNLOADS_LIST

    def choose_sort(self, sort):
        self.sort = sort
        storage.write_json(DOWNLOADS_VIEW_FILE, {"sort": sort})


class DownloadsWindow(xbmcgui.WindowXML):
    """Downloads: the torrents, the files picked from them and the direct links, which download in the order of the
    list, see priority.py.

    Add magnet link, Add .torrent file, Change folder and Clear list are at the top, with the folder and its free space
    on their right, and below them how many download and how fast. On the left, the filters show only some downloads,
    with how many each has, and below them are the order of the list and how many download at the same time. Each row
    has a key: the info hash of a torrent, "file:<info hash>:<file id>" for a file picked from a torrent, as an episode
    of a season pack, "held:<info hash>" for a torrent that the engine has not loaded, as one waiting for the drive of
    its folder, or "direct:<job id>" for a direct link.

    The rows update every few seconds in place, keeping their order, so the highlighted one never moves under the user:
    the list is ordered again only when the screen opens, when an order or filter is chosen, and when the order of the
    downloads changes here. Menu on a row pauses or resumes it, takes it off the list, or changes its turn: Download
    first, Download last, or Move in the queue, where Up and Down move it until OK.

    It is a full window, as the search, and Back returns to the main window as it was."""

    def onInit(self):
        on_top(xbmcgui.getCurrentWindowId())
        if getattr(self, "loaded", False):
            # Back from a window opened over this one.
            self.render()
            self.restore_focus()
            return
        self.loaded, self.closed = True, False
        self.state = self.main.downloads_screen()
        # The updates of the thread that follows the downloads and those of the actions taken here, one at a time.
        self.updating = threading.RLock()
        self.list_control = self.getControl(DOWNLOADS_LIST)
        self.filter_list = self.getControl(DOWNLOADS_FILTERS)
        self.engine = engine()
        # The downloads by key as last read, the saved order and when each was added, and the totals of the header.
        self.rows, self.order, self.added, self.jobs = {}, [], {}, {}
        self.free, self.speeds = None, (0, 0)
        # The keys of the downloads in the order they download, but the finished ones, the rows shown, the filters of
        # the column, and the row highlighted before the last key.
        self.units, self.shown, self.filters, self.list_position = [], [], [], -1
        # While a download moves in the queue: its key in the order, the order as it is moved, until OK, and before.
        self.moving, self.pending, self.moved_from = None, None, None
        # Posters of the titles of whole torrents by info hash, found in their files on the thread of the updates.
        self.posters = {}
        self.folder = ADDON.getSetting("download_folder")
        if not self.folder and not self.choose_folder():
            self.leave()
            return
        self.show_folder()
        # Without its drive, the folder cannot take files, but the list opens all the same, with its downloads waiting.
        if not drives.available(self.folder) and xbmcgui.Dialog().yesno(
                TITLE, text(30384, self.folder), nolabel=text(30385), yeslabel=text(30163)):
            self.choose_folder()
            self.show_folder()
        if drives.available(self.folder):
            self.start_engine()
        self.update(resort=True)
        self.restore_focus()
        threading.Thread(target=self.follow, daemon=True).start()

    def start_engine(self):
        """Start the engine on the folder. Says why when it cannot, and returns False."""
        busy(True)
        try:
            self.engine.start(self.folder, engine_settings())
        except torrents.EngineError as error:
            busy(False)
            unavailable = isinstance(error, torrents.FolderUnavailable)
            xbmcgui.Dialog().ok(TITLE, text(30384, self.folder) if unavailable else text(30172, error))
            return False
        busy(False)
        return True

    def ready(self):
        """Make sure the engine runs on a folder that can take files, offering another folder when this one cannot.
        Returns True when torrents can be added."""
        folder = usable_folder(self.folder)
        if not folder:
            return False
        self.folder = folder
        self.show_folder()
        return self.engine.running() or self.start_engine()

    def show_folder(self, free=None):
        self.setProperty("folder", text(30165, self.folder))
        if not drives.available(self.folder):
            self.setProperty("free", text(30386))
        else:
            self.setProperty("free", "" if free is None else text(30313, size_text(free)))

    def follow(self):
        """Update the list every few seconds while the window is open. An update that fails is skipped, and the next
        ones go on: before, one error stopped the updates until the window was opened again."""
        monitor = xbmc.Monitor()
        while not self.closed and not monitor.waitForAbort(DOWNLOADS_REFRESH):
            if self.closed:
                break
            try:
                self.update(posters=True)
            except Exception as error:
                xbmc.log("Easy Movie: the list of downloads was not updated: %s" % error, xbmc.LOGWARNING)

    def update(self, resort=False, posters=False):
        """Read the downloads again and show them. resort orders the list again, and posters looks for the posters of
        the torrents that have none yet, which asks the engine for their files."""
        with self.updating:
            self.read_downloads(posters)
            self.render(resort)

    # Reading the downloads

    def read_downloads(self, posters=False):
        """Read the downloads: torrents, then those the engine has not loaded, then direct links. A torrent of which
        only picked files download has a row for each of them, once its files are known."""
        try:
            items = self.engine.torrents()
        except torrents.EngineError:
            items = None
        jobs = direct.jobs(DIRECT_JOBS)
        self.jobs = {job["id"]: job for job in jobs}
        picks = self.checked_picks(items)
        running, items = items is not None, items or []
        # Without its drive, the folder is in the memory of the device, whose space is not the drive's.
        free = free_space(self.folder) if drives.available(self.folder) else None
        saved = priority.read(downloads.PRIORITY_FILE)
        stopped = priority.stopped(saved, items)
        origins = storage.get_origins()
        rows, added = [], {}
        down = up = 0
        for torrent in items:
            info_hash, status = torrent["info_hash"], torrent.get("status") or {}
            added[info_hash] = self.engine.added(info_hash)
            # Torrest takes a few seconds to report no speed for a paused torrent.
            if torrents.state_of(status) != "paused":
                down += status.get("download_rate", 0)
                up += status.get("upload_rate", 0)
            pick = picks.get(info_hash)
            files = self.picked_files(info_hash, pick) if pick else []
            if not files:
                rows.append(torrent_row(torrent, free, stopped, self.poster(info_hash, posters, origins)))
                continue
            rows += [picked_row(torrent, item, pick, free, stopped, self.folder, origins) for item in files]
        loaded = {torrent["info_hash"] for torrent in items}
        for info_hash, held in self.engine.waiting(running).items():
            if info_hash not in loaded:
                added[info_hash] = self.engine.added(info_hash)
                rows.append(held_row(info_hash, held, held["folder"] or self.folder))
        for job in jobs:
            added["direct:" + job["id"]] = job.get("added", 0)
            rows.append(direct_row(job, origins))
            down += job["rate"] if job["state"] == "downloading" else 0
        for index, row in enumerate(rows):
            row["index"], row["added"] = index, added.get(row["unit"], 0)
        self.rows, self.order, self.added = {row["key"]: row for row in rows}, saved["order"], added
        self.free, self.speeds = free, (down, up)

    def poster(self, info_hash, look, origins):
        """The poster of the title of a whole torrent, from the paths of its files in the origins. With look, its files
        are asked for when it is not known yet. Empty when there is none."""
        if info_hash not in self.posters and look:
            try:
                files = self.engine.files(info_hash)
            except torrents.EngineError:
                files = []
            if files:
                found = (origins.get(downloads.file_path(self.folder, item)) or {} for item in files)
                self.posters[info_hash] = next((origin["poster"] for origin in found if origin.get("poster")), "")
        return self.posters.get(info_hash, "")

    def checked_picks(self, items):
        """The picks, with picks found again for a torrent that downloads none of its files, as one whose files were
        picked one by one before picks were kept, so all of them were stopped. items are the torrents, or None when
        the engine did not answer. Picks of a torrent that is gone stay, since Torrest lists no torrent for a moment
        after it starts. Removing a torrent here removes its picks."""
        picks = torrents.read_picks(PICKS_FILE)
        if items is None:
            return picks
        changed = False
        for torrent in items:
            status = torrent.get("status") or {}
            if torrent["info_hash"] in picks or not status.get("has_metadata") or status.get("total_wanted", 0):
                continue
            pick = adopted_pick(self.engine, torrent["info_hash"], self.folder)
            if pick and pick["files"]:
                picks[torrent["info_hash"]] = pick
                changed = True
        if changed:
            torrents.write_picks(PICKS_FILE, picks)
        return picks

    def picked_files(self, info_hash, pick):
        """The picked files of a torrent with their status, in the order of their names, which is the order of the
        episodes of a pack. Their downloads are set again from the picks, so they match them. Empty before the
        metadata."""
        try:
            files = self.engine.files_status(info_hash)
            if files:
                self.engine.apply_picks(info_hash, pick, files)
        except torrents.EngineError:
            return []
        return sorted((item for item in files if item["id"] in pick["files"]), key=lambda item: item["path"].casefold())

    # Showing them

    def render(self, resort=False):
        """Show the downloads as last read: the filters with their counts, the rows and the header. resort orders the
        rows again; otherwise they keep their places, the new ones coming last."""
        with self.updating:
            try:
                self.show_downloads(resort)
            except RuntimeError:
                # The screen closed meanwhile.
                pass

    def show_downloads(self, resort):
        rows = self.rows
        order = self.pending if self.pending is not None else self.order
        units = priority.ordered({row["unit"] for row in rows.values()}, order, self.added)
        unfinished = {row["unit"] for row in rows.values() if row["group"] != "finished"}
        self.units = [unit for unit in units if unit in unfinished]
        rank = {unit: index for index, unit in enumerate(self.units)}
        self.show_filters()
        matching = [row for row in rows.values() if download_matches(row, self.state.filter)]
        if resort:
            shown = sorted_downloads(matching, self.state.sort, rank)
        else:
            kept = [key for key in self.shown if key in rows]
            shown = kept + sorted_downloads([row for row in matching if row["key"] not in kept], self.state.sort, rank)
        self.show_rows(shown, rank)
        down, up = self.speeds
        active = sum(row["group"] == "active" for row in rows.values())
        queued = sum(row["group"] == "queued" for row in rows.values())
        parts = [text(30479) if len(rows) == 1 else text(30478, len(rows))] if rows else []
        parts += [text(30480, active)] if active else []
        parts += [text(30481, queued)] if queued else []
        parts += [text(30193, rate_text(down), rate_text(up))] if rows else []
        self.setProperty("summary", "  ·  ".join(parts))
        self.show_folder(self.free)
        self.setProperty("sort", self.state.sort)
        self.setProperty("order", text(dict(DOWNLOAD_ORDERS)[self.state.sort]))
        self.setProperty("at_once", str(downloads.slots()))
        self.setProperty("moving", "true" if self.moving is not None else "")
        if shown:
            message = ""
        elif rows:
            message = text(30488)
        else:
            message = text(30169 if drives.available(self.folder) else 30388)
        self.setProperty("message", message)

    def show_filters(self):
        """The filters with how many downloads each has. Waiting for the folder shows only while a download waits."""
        counts = {key: sum(download_matches(row, key) for row in self.rows.values()) for key, _ in DOWNLOAD_FILTERS}
        filters = [key for key, _ in DOWNLOAD_FILTERS if key != "waiting" or counts[key] or self.state.filter == key]
        if filters != self.filters:
            position = filters.index(self.state.filter) if self.state.filter in filters else 0
            self.filter_list.reset()
            self.filter_list.addItems([xbmcgui.ListItem(text(dict(DOWNLOAD_FILTERS)[key])) for key in filters])
            self.filter_list.selectItem(position)
            self.filters = filters
        for index, key in enumerate(filters):
            self.filter_list.getListItem(index).setLabel2(str(counts[key]))

    def show_rows(self, shown, rank):
        """Show the rows of the keys shown, in this order, keeping the highlighted one. When rows only left the list or
        came after the others, the list changes in place, so it does not scroll."""
        # The row that moves stays highlighted, wherever the keys took the selection meanwhile.
        selected = self.state.selected if self.moving is not None else self.selected_key() or self.state.selected
        position = max(self.list_control.getSelectedPosition(), 0)
        kept = [key for key in self.shown if key in set(shown)]
        if shown != self.shown:
            if shown[:len(kept)] == kept:
                for index in reversed(range(len(self.shown))):
                    if self.shown[index] not in kept:
                        self.list_control.removeItem(index)
                self.list_control.addItems([xbmcgui.ListItem() for _ in shown[len(kept):]])
            else:
                self.list_control.reset()
                self.list_control.addItems([xbmcgui.ListItem() for _ in shown])
            self.shown = shown
            if shown:
                index = shown.index(selected) if selected in shown else min(position, len(shown) - 1)
                self.list_control.selectItem(index)
                if self.getFocusId() == DOWNLOADS_LIST:
                    self.list_position = index
            elif self.getFocusId() == DOWNLOADS_LIST:
                self.focus_column()
        elif selected in shown and shown.index(selected) != self.list_control.getSelectedPosition():
            self.list_control.selectItem(shown.index(selected))
        for index, key in enumerate(shown):
            row, item = self.rows[key], self.list_control.getListItem(index)
            unfinished = row["group"] != "finished"
            item.setLabel(row["name"])
            item.setArt({"poster": row["poster"]})
            item.setProperty("position", str(rank[row["unit"]] + 1) if unfinished and row["unit"] in rank else "")
            item.setProperty("kind", text(30305 if row["kind"] == "torrent" else 30306))
            item.setProperty("status", text(30485) if row["unit"] == self.moving else row["status"])
            item.setProperty("size", self.size_column(row))
            item.setProperty("speed", rate_text(row["rate"]) if row["rate"] else "")
            item.setProperty("left", duration_text(row["left"]) if row["left"] >= 60 else "")
            item.setProperty("progress", str(row["progress"] or 0))
            item.setProperty("percent", "" if row["progress"] is None else "%d%%" % row["progress"])
            item.setProperty("state", row["state"])
            item.setProperty("group", row["group"])
            item.setProperty("moving", "true" if row["unit"] == self.moving else "")

    @staticmethod
    def size_column(row):
        if not row["size"]:
            return size_text(row["done"]) if row["done"] else ""
        if row["group"] == "finished":
            return size_text(row["size"])
        return text(30185, size_text(row["done"]), size_text(row["size"]))

    def selected_key(self):
        position = self.list_control.getSelectedPosition()
        return self.shown[position] if 0 <= position < len(self.shown) else None

    def keep_selection(self):
        """Remember the highlighted row, which stays highlighted as the list changes and when the screen opens again."""
        key = self.selected_key()
        if key is not None:
            self.state.selected = key

    # Focus

    def focus_list(self):
        if not self.shown:
            return False
        self.setFocusId(DOWNLOADS_LIST)
        self.list_position = self.list_control.getSelectedPosition()
        self.state.focus = DOWNLOADS_LIST
        return True

    def focus_column(self):
        self.setFocusId(DOWNLOADS_FILTERS)
        self.state.focus = DOWNLOADS_FILTERS

    def restore_focus(self):
        focus = self.state.focus
        if focus == DOWNLOADS_LIST and self.focus_list():
            return
        if focus == DOWNLOADS_LIST:
            focus = DOWNLOADS_MAGNET
        self.setFocusId(focus)
        self.state.focus = focus

    # Keys

    def onAction(self, action):
        action_id = action.getId()
        focus = self.getFocusId()
        if self.moving is not None:
            # Moving a download: Up and Down move it, Back puts it back where it was, and any other key puts it down
            # where it is. OK puts it down in onClick, which comes first.
            if focus == DOWNLOADS_LIST and action_id in (ACTION_UP, ACTION_DOWN):
                self.move_step("up" if action_id == ACTION_UP else "down")
            elif action_id in ACTION_BACK:
                self.end_move(keep=False)
            elif action_id in (ACTION_LEFT, ACTION_RIGHT, ACTION_CONTEXT_MENU) or focus != DOWNLOADS_LIST:
                self.end_move()
            return
        if action_id in (ACTION_LEFT, ACTION_RIGHT, ACTION_UP, ACTION_DOWN) + ACTION_BACK:
            self.state.focus = focus
        if focus == DOWNLOADS_LIST:
            previous, self.list_position = self.list_position, self.list_control.getSelectedPosition()
            self.keep_selection()
            if action_id == ACTION_UP and self.list_position == previous:
                # Up on the first row leads to the buttons, Left to the filters.
                self.setFocusId(DOWNLOADS_MAGNET)
                self.state.focus = DOWNLOADS_MAGNET
                return
            if action_id == ACTION_LEFT:
                self.focus_column()
                return
        if action_id in ACTION_BACK:
            if focus == DOWNLOADS_LIST:
                self.focus_column()
            else:
                self.leave()
        elif action_id == ACTION_CONTEXT_MENU and focus == DOWNLOADS_LIST:
            self.download_menu()
        elif focus == DOWNLOADS_FILTERS and action_id in (ACTION_UP, ACTION_DOWN):
            self.follow_filter()
        elif focus in (DOWNLOADS_FILTERS, DOWNLOADS_ORDER, DOWNLOADS_AT_ONCE) and action_id == ACTION_RIGHT:
            self.focus_list()
        elif focus in DOWNLOADS_BUTTONS and action_id == ACTION_DOWN:
            if not self.focus_list():
                self.focus_column()

    def onClick(self, control_id):
        if control_id == DOWNLOADS_LIST:
            if self.moving is not None:
                self.end_move()
            else:
                self.download_menu()
        elif control_id == DOWNLOADS_FILTERS:
            self.follow_filter()
            self.focus_list()
        elif control_id == DOWNLOADS_ORDER:
            self.choose_order()
        elif control_id == DOWNLOADS_AT_ONCE:
            self.change_slots()
        elif control_id == DOWNLOADS_MAGNET:
            if self.ready():
                self.add_link()
        elif control_id == DOWNLOADS_FILE:
            if self.ready():
                self.add_file()
        elif control_id == DOWNLOADS_FOLDER:
            if self.choose_folder():
                self.show_folder()
                # A folder that can take files starts the engine, when it was stopped for want of one.
                if drives.available(self.folder) and not self.engine.running():
                    self.start_engine()
                self.update()
        elif control_id == DOWNLOADS_CLEAR:
            self.clear()

    def follow_filter(self):
        """Show the downloads of the highlighted filter."""
        position = self.filter_list.getSelectedPosition()
        if 0 <= position < len(self.filters) and self.filters[position] != self.state.filter:
            self.state.filter = self.filters[position]
            self.render(resort=True)

    def choose_order(self):
        keys = [key for key, _ in DOWNLOAD_ORDERS]
        choice = xbmcgui.Dialog().select(text(30476), [text(string_id) for _, string_id in DOWNLOAD_ORDERS],
                                         preselect=keys.index(self.state.sort))
        # The order in use orders the list again, as the rows keep their places while it updates.
        if choice >= 0:
            self.state.choose_sort(keys[choice])
            self.render(resort=True)

    def change_slots(self):
        """How many download at the same time: OK goes on to the next count, and after the last back to 1."""
        ADDON.setSettingInt(priority.SLOTS_SETTING, downloads.slots() % priority.MAX_SLOTS + 1)
        downloads.follow_order()
        self.render()

    def leave(self):
        """Close the screen. It opens again on the list, when there are downloads."""
        self.closed = True
        if self.moving is not None:
            self.end_move()
        self.keep_selection()
        if self.state.focus != DOWNLOADS_FILTERS:
            self.state.focus = DOWNLOADS_LIST
        self.close()

    # Adding downloads

    def choose_folder(self):
        """Ask for the download folder and save it. Returns True when a folder was chosen."""
        folder = choose_download_folder(self.folder or "")
        if folder:
            self.folder = folder
        return bool(folder)

    def add(self, adder, source):
        busy(True)
        try:
            info_hash = adder(source, self.folder)
        except torrents.EngineError as error:
            busy(False)
            xbmcgui.Dialog().ok(TITLE, text(30173, error))
            return
        busy(False)
        notify(text(30171))
        downloads.follow_order()
        self.update()
        if self.focus_list() and info_hash in self.shown:
            # The new download is highlighted.
            self.list_control.selectItem(self.shown.index(info_hash))
            self.list_position = self.shown.index(info_hash)
            self.keep_selection()

    def add_link(self):
        link = xbmcgui.Dialog().input(text(30166)).strip()
        if not link:
            return
        if link.lower().startswith("magnet:"):
            self.add(self.engine.add_magnet, link)
        elif link.lower().startswith(("http://", "https://")):
            try:
                data = storage.download_bytes(link)
            except Exception as error:
                xbmcgui.Dialog().ok(TITLE, text(30173, error))
                return
            self.add(self.engine.add_torrent_file, data)
        else:
            xbmcgui.Dialog().ok(TITLE, text(30170))

    def add_file(self):
        path = xbmcgui.Dialog().browseSingle(1, text(30167), "files", ".torrent")
        if not path:
            return
        source = xbmcvfs.File(path)
        try:
            data = bytes(source.readBytes())
        finally:
            source.close()
        self.add(self.engine.add_torrent_file, data)

    # Changing a download

    def download_menu(self):
        """Menu on a download: pause or resume it, change its turn, or take it off the list, with or without its
        files. A download the engine has not loaded can only change its turn or be taken off the list, keeping its
        files. An episode picked from a pack acts on that episode alone, but takes its turn with the pack."""
        key = self.selected_key()
        row = self.rows.get(key)
        if row is None:
            return
        self.keep_selection()
        finished, held = row["group"] == "finished", key.startswith("held:")
        options = []
        if not finished and not held:
            paused = row["state"] == "paused"
            options.append((text(30175 if paused else 30174), "resume" if paused else "pause"))
        if not finished and len(self.units) > 1:
            place = self.units.index(row["unit"])
            options += [(text(30482), "first")] if place > 0 else []
            options.append((text(30484), "move"))
            options += [(text(30483), "last")] if place < len(self.units) - 1 else []
        options.append((text(30176), "remove"))
        if not held:
            options.append((text(30177), "delete"))
        choice = xbmcgui.Dialog().contextmenu([label for label, _ in options])
        if choice < 0:
            return
        action = options[choice][1]
        if action in ("first", "last"):
            self.save_order(priority.moved(self.units, row["unit"], action))
            self.render(resort=self.state.sort == "priority")
            return
        if action == "move":
            self.start_move(row["unit"])
            return
        if action == "delete" and not xbmcgui.Dialog().yesno(TITLE, text(30178, row["name"]), nolabel=text(30040),
                                                             yeslabel=text(30142)):
            return
        try:
            self.change(key, row, action)
        except torrents.EngineError as error:
            # Torrest deletes its own files of the torrent even when the video stays, which a read-only drive refuses.
            read_only = "read-only" in str(error).lower()
            xbmcgui.Dialog().ok(TITLE, text(30359) if read_only else text(30358, error))
        self.update()

    def change(self, key, row, action):
        """Pause, resume, remove or delete a download. Raises torrents.EngineError."""
        if key.startswith("direct:"):
            job_id = key[len("direct:"):]
            downloads.request_direct(job_id, {"delete": "remove_files"}.get(action, action))
            notify(text(30354))
        elif key.startswith("file:"):
            _, info_hash, file_id = key.split(":")
            if action in ("pause", "resume"):
                downloads.pause_files(self.engine, info_hash, [int(file_id)], action == "pause")
            else:
                downloads.forget_files(self.engine, info_hash, [int(file_id)], self.folder, action == "delete")
        elif key.startswith("held:"):
            downloads.forget_held(self.engine, key[len("held:"):])
        elif action in ("pause", "resume"):
            downloads.pause_torrent(self.engine, key, action == "pause")
        else:
            downloads.remove_torrent(self.engine, key, action == "delete")

    def save_order(self, units):
        """Save units, the downloads in the order they download, as the order, and have the service follow it."""
        self.order = downloads.change_order(lambda saved: priority.place(saved, units))["order"]

    def start_move(self, unit):
        """Move a download in the queue: Up and Down move it, in the list ordered by priority, and OK puts it down."""
        if self.state.sort != "priority":
            self.state.choose_sort("priority")
        self.moving, self.pending, self.moved_from = unit, list(self.units), list(self.units)
        self.render(resort=True)
        self.focus_list()

    def move_step(self, where):
        """Move the download one place up or down, past the download before or after it in the list."""
        shown = {self.rows[key]["unit"] for key in self.shown if key in self.rows}
        self.pending = priority.moved(self.pending, self.moving, where, shown)
        # Kodi moved the highlight to the next row already: rendering takes it back to the download that moves, also
        # when it could not move further.
        self.render(resort=True)

    def end_move(self, keep=True):
        """Put the download down where it is, and save the order when it changed. Without keep, it goes back to where
        it was."""
        pending, before = self.pending, self.moved_from
        self.moving, self.pending, self.moved_from = None, None, None
        if keep and pending is not None and pending != before:
            self.save_order(pending)
        self.render(resort=True)

    def clear(self):
        """Take every download off the list, keeping their files. Downloads that have not finished stop when taken
        off, so they are kept unless asked."""
        self.update()
        found = [(key, row["group"] == "finished") for key, row in self.rows.items()]
        if not found:
            notify(text(30169))
            return
        unfinished = len([finished for _, finished in found if not finished])
        dialog = xbmcgui.Dialog()
        if not unfinished:
            if not dialog.yesno(TITLE, text(30376, len(found)), nolabel=text(30040), yeslabel=text(30375)):
                return
            chosen = found
        else:
            answer = dialog.yesnocustom(TITLE, text(30377, unfinished, len(found)), customlabel=text(30378),
                                        nolabel=text(30040), yeslabel=text(30379))
            if answer == 2:
                chosen = [each for each in found if each[1]]
            elif answer == 1:
                chosen = found
            else:
                return
        failed = []
        # Files picked from the same torrent are taken off together.
        picked = {}
        for key, _ in chosen:
            if key.startswith("direct:"):
                downloads.request_direct(key[len("direct:"):], "remove")
            elif key.startswith("file:"):
                _, info_hash, file_id = key.split(":")
                picked.setdefault(info_hash, []).append(int(file_id))
            else:
                try:
                    if key.startswith("held:"):
                        downloads.forget_held(self.engine, key[len("held:"):])
                    else:
                        downloads.remove_torrent(self.engine, key)
                except torrents.EngineError as error:
                    failed.append(error)
        for info_hash, file_ids in picked.items():
            try:
                downloads.forget_files(self.engine, info_hash, file_ids, self.folder)
            except torrents.EngineError as error:
                failed.append(error)
        if failed:
            read_only = any("read-only" in str(error).lower() for error in failed)
            dialog.ok(TITLE, text(30359) if read_only else text(30358, failed[0]))
        if len(failed) < len(chosen):
            notify(text(30380, len(chosen) - len(failed)))
        self.update()
        if not self.shown:
            self.setFocusId(DOWNLOADS_MAGNET)
            self.state.focus = DOWNLOADS_MAGNET


class RepoManager(xbmcgui.WindowXMLDialog):
    """Modal window for GitHub repositories. Searching one adds the lists it contains."""

    def onInit(self):
        self.list_control = self.getControl(MANAGER_LISTS)
        self.populate()

    def populate(self):
        self.repos = storage.get_repos()
        position = self.list_control.getSelectedPosition()
        self.list_control.reset()
        for repo in self.repos:
            detail = "github.com/" + repo["owner"] + "/" + repo["repo"]
            if repo.get("branch"):
                detail += "  ·  " + repo["branch"]
            self.list_control.addItem(xbmcgui.ListItem(github.label(repo), detail))
        self.getControl(MANAGER_EMPTY).setLabel("" if self.repos else text(30094))
        if self.repos:
            self.list_control.selectItem(min(max(position, 0), len(self.repos) - 1))
        else:
            self.setFocusId(MANAGER_ADD)

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.close()

    def onClick(self, control_id):
        if control_id == MANAGER_ADD:
            self.add_repo()
        elif control_id == MANAGER_CLOSE:
            self.close()
        elif control_id == MANAGER_LISTS:
            position = self.list_control.getSelectedPosition()
            if 0 <= position < len(self.repos):
                self.repo_menu(self.repos[position])

    def repo_menu(self, repo):
        choice = xbmcgui.Dialog().contextmenu([text(30078), text(30079)])
        if choice == 0:
            self.search(repo)
        elif choice == 1 and xbmcgui.Dialog().yesno(TITLE, text(30080, github.label(repo)),
                                                    nolabel=text(30040), yeslabel=text(30022)):
            storage.save_repos([item for item in self.repos if item is not repo])
            self.populate()

    def add_repo(self):
        answer = xbmcgui.Dialog().input(text(30077)).strip()
        if not answer:
            return
        repo = github.parse_repo(answer)
        if repo is None:
            xbmcgui.Dialog().ok(TITLE, text(30088))
            return
        if any(github.label(item).casefold() == github.label(repo).casefold() for item in self.repos):
            notify(text(30092))
        else:
            storage.save_repos(self.repos + [repo])
            self.populate()
            self.list_control.selectItem(len(self.repos) - 1)
        self.search(repo)

    def search(self, repo):
        name = github.label(repo)
        busy(True)
        try:
            found = github.find_lists(repo)
        except github.RateLimited:
            busy(False)
            xbmcgui.Dialog().ok(TITLE, text(30090))
            return
        except Exception as error:
            busy(False)
            xbmcgui.Dialog().ok(TITLE, text(30087, error))
            return
        busy(False)
        existing = {item["source"] for item in storage.get_lists()}
        candidates = [item for item in found if item["url"] not in existing]
        if not candidates:
            xbmcgui.Dialog().ok(TITLE, text(30082, name))
            return
        if len(candidates) > FILTER_ABOVE:
            query = xbmcgui.Dialog().input(text(30084, len(candidates))).strip().casefold()
            if query:
                candidates = [item for item in candidates if query in item["path"].casefold()]
                if not candidates:
                    notify(text(30091, query))
                    return
        labels = ["%s  [COLOR grey]%d KB[/COLOR]" % (item["path"], max(item["size"] // 1024, 1)) for item in candidates]
        selected = xbmcgui.Dialog().multiselect(text(30083, name), labels)
        if not selected:
            return
        progress = xbmcgui.DialogProgress()
        progress.create(text(30085), "")
        added = ignored = 0
        for done, index in enumerate(selected):
            if progress.iscanceled():
                break
            item = candidates[index]
            progress.update(done * 100 // len(selected), item["path"])
            list_name = repo["owner"] + " - " + os.path.splitext(os.path.basename(item["path"]))[0]
            try:
                added_list, channels = storage.add_list(list_name, item["url"])
            except Exception:
                # Empty lists, single stream playlists and unreachable files are skipped.
                ignored += 1
                continue
            storage.update_list(added_list["id"], count=len(channels))
            added += 1
        progress.close()
        xbmcgui.Dialog().ok(TITLE, text(30086, added, ignored))
        if added:
            self.on_change()


def on_top(window_id):
    """Note that window_id, a full window of Easy Movie, is the one on top of the others of Easy Movie."""
    xbmcgui.Window(10000).setProperty(movies_menu.WINDOW_PROPERTY, str(window_id))


def show_again(home):
    """When Easy Movie is already open, show it rather than open a second one over it, as Kodi would. It stays open
    behind the home screen after the Home key, which leaves its windows waiting. Whether it was open."""
    if home.getProperty(movies_menu.RUNNING_PROPERTY) != "open":
        return False
    if not home.getProperty(movies_menu.WINDOW_PROPERTY):
        if stuck(home):
            return show_stuck(home)
        # Still opening, as when OK was pressed twice on its tile, or waiting for a dialog to close, see run.
        return True
    try:
        window_id = int(home.getProperty(movies_menu.WINDOW_PROPERTY))
        # Raises when no window has that id: what was left by an Easy Movie that ended without clearing it.
        xbmcgui.Window(window_id)
    except Exception:
        return False
    if xbmcgui.getCurrentWindowId() != window_id:
        xbmc.executebuiltin("ActivateWindow(%d)" % window_id)
    return True


# Opening while a dialog is open

def controls_shown():
    """Whether a video of Easy Movie plays with its controls, a dialog that stays until the video ends."""
    return xbmc.getCondVisibility("Window.IsActive(%s)" % controls.XML)


def wait_free(home):
    """Wait for no dialog to be open, as Kodi opens no window while one is, and note meanwhile that Easy Movie is still
    opening, see stuck. False when one stays open OPEN_SECONDS, when the controls of a video of Easy Movie are open, or
    when Kodi quits."""
    monitor = xbmc.Monitor()
    deadline = time.monotonic() + OPEN_SECONDS
    while xbmc.getCondVisibility("System.HasActiveModalDialog"):
        if controls_shown() or time.monotonic() > deadline or monitor.waitForAbort(0.1):
            return False
        home.setProperty(movies_menu.OPENING_PROPERTY, str(time.monotonic()))
    return True


def stuck(home):
    """Whether the Easy Movie noted as opening asked Kodi for its main window long ago and it never showed. Kodi
    refuses a window while a dialog is open, and the script then waits for it unseen, which kept every later start
    away. Easy Movie before 1.12.0 asked without waiting for the dialog, and did not note when."""
    try:
        asked = float(home.getProperty(movies_menu.OPENING_PROPERTY))
    except ValueError:
        return True
    return time.monotonic() - asked > STUCK_SECONDS


def main_window_ids():
    """The ids of the main windows of Easy Movie that Kodi has, by the XML file Kodi notes in each window."""
    found = []
    for window_id in PYTHON_WINDOWS:
        try:
            xml = xbmcgui.Window(window_id).getProperty("xmlfile")
        except Exception:
            # No window has that id.
            continue
        if os.path.basename(xml) == MAIN_XML:
            found.append(window_id)
    return found


def show_stuck(home):
    """Show the main window of an Easy Movie that is stuck opening, see stuck, once no dialog is open. Its script
    still waits for it, and goes on as if Kodi had shown it at once. False when Kodi has no such window: the properties
    were left by an Easy Movie that ended without clearing them, and a new one opens."""
    found = main_window_ids()
    if not found:
        return False
    if not wait_free(home):
        xbmc.log("Easy Movie: the window of the Easy Movie that is opening was not shown, as a dialog stayed over the "
                 "screen", xbmc.LOGINFO)
        return True
    xbmc.log("Easy Movie: showing the window of the Easy Movie that Kodi did not open", xbmc.LOGINFO)
    # A later start waits for it as for any Easy Movie opening.
    home.setProperty(movies_menu.OPENING_PROPERTY, str(time.monotonic()))
    if xbmcgui.getCurrentWindowId() != found[0]:
        xbmc.executebuiltin("ActivateWindow(%d)" % found[0])
    return True


# Screens asked for while Easy Movie is open

class Stack:
    """The windows and dialogs of Easy Movie open over its main window, the last on top, each as [window, seen], and
    the screen asked for that waits for them to close. See modal and MainWindow.follow_request."""

    def __init__(self):
        self.opened, self.wanted = [], None


STACK = Stack()


def modal(window):
    """Show a window or dialog of Easy Movie over the main window, or over another one, until it closes. It is noted
    in STACK meanwhile, so that a screen asked for closes it first, and once it closes, the screen asked for goes on
    from the loop of the window below. See MainWindow.follow_request."""
    shown = [window, False]
    STACK.opened.append(shown)
    try:
        window.doModal()
    finally:
        STACK.opened[:] = [each for each in STACK.opened if each is not shown]
        if STACK.wanted is not None:
            wake()


def close_screen(window):
    """Close a window or dialog of Easy Movie as Back does."""
    if hasattr(window, "leave"):
        window.leave()
    else:
        # Followed by the threads of some, as those of Discover addons and of the QR code.
        window.closed = True
        window.close()


def wake():
    """Have the main window of Easy Movie follow what it was asked, see ScreenMonitor."""
    xbmc.executebuiltin("NotifyAll(%s,%s)" % (movies_menu.ADDON_ID, OPEN_MESSAGE))


class ScreenMonitor(xbmc.Monitor):
    """Wakes the main window when Easy Movie is asked for a screen while it is open, see run and wake. Kodi runs the
    calls of a monitor on the thread that made it, from the loop of the window on top, between the keys of the
    remote, so the main window makes it, and the windows open and close on their own thread. follow is what it calls."""

    def onNotification(self, sender, method, data):
        follow = getattr(self, "follow", None)
        if follow and sender == movies_menu.ADDON_ID and method == "Other." + OPEN_MESSAGE:
            follow()


def take_request():
    """The screen Easy Movie was asked for while open, taken from the home window, see run. None when there is none,
    or when it waited too long, see REQUEST_SECONDS."""
    home = xbmcgui.Window(10000)
    saved = home.getProperty(movies_menu.OPEN_PROPERTY)
    if not saved:
        return None
    home.clearProperty(movies_menu.OPEN_PROPERTY)
    try:
        request = json.loads(saved)
        asked = float(request.pop("time"))
    except (ValueError, TypeError, KeyError, AttributeError):
        return None
    if request.get("screen") not in SCREEN_NAMES:
        return None
    if abs(time.time() - asked) > REQUEST_SECONDS:
        xbmc.log("Easy Movie: %s was asked too long ago to open now" % request["screen"], xbmc.LOGINFO)
        return None
    return request


def screen_request(arguments):
    """The screen that the arguments of RunScript ask for, after the id of the add-on, or None, which opens Easy Movie
    as it was. open_command makes them:

        home | series | downloads | search[,<words>] | details,<library id or IMDb id>[,<movie or series>]
        | sources,<IMDb id>[,<movie or series>[,<season>,<episode>]]

    The library ids are those of the AI assistant, see short_id. Each argument is quoted as in a web address, so that a
    comma or a quote in the words is not taken for the end of an argument."""
    arguments = [unquote(argument).strip() for argument in arguments]
    if not arguments or arguments[0] not in SCREEN_NAMES:
        return None
    screen, rest = arguments[0], arguments[1:]
    request = {"screen": screen}
    if screen == "search":
        request["query"] = rest[0] if rest else ""
    elif screen in ("details", "sources"):
        if not rest or not rest[0]:
            return None
        request["id"] = rest[0]
        if len(rest) > 1 and rest[1] in ("movie", "series"):
            request["kind"] = rest[1]
        if screen == "sources" and len(rest) > 3:
            try:
                request["season"], request["episode"] = int(rest[2]), int(rest[3])
            except ValueError:
                return None
    return request


def open_command(request):
    """The command of Kodi that opens the screen of a request, see screen_request."""
    arguments = [request["screen"]]
    if request["screen"] == "search" and request.get("query"):
        arguments.append(request["query"])
    elif request["screen"] in ("details", "sources"):
        arguments.append(request["id"])
        if request.get("season") is not None:
            arguments += ["series", request["season"], request["episode"]]
        elif request.get("kind"):
            arguments.append(request["kind"])
    return "RunScript(%s,%s)" % (movies_menu.ADDON_ID, ",".join(quote(str(argument), safe="") for argument in arguments))


def run(arguments=()):
    """Open the catalog, or the screen the arguments ask for, see screen_request. When Easy Movie is already open, it
    shows again instead, and opens the screen asked for there, see MainWindow.follow_request.

    Kodi opens no window while a dialog is open, and a script whose window it refused waits for it unseen, so Easy
    Movie first waits for the dialog to close, and gives up when it stays. While a video of Easy Movie plays with its
    controls, which stay until it ends, it does nothing."""
    home = xbmcgui.Window(10000)
    request = screen_request(arguments)
    if controls_shown():
        xbmc.log("Easy Movie: not opened, as a video plays with its controls", xbmc.LOGINFO)
        return
    if show_again(home):
        if request:
            home.setProperty(movies_menu.OPEN_PROPERTY, json.dumps(dict(request, time=time.time())))
            wake()
        return
    # What was asked of an Easy Movie that ended is not for this one. From the properties set below on, a second start
    # hands what it asks to this one, which looks for it once its main window shows.
    home.clearProperty(movies_menu.OPEN_PROPERTY)
    # Tells the Movies menu service that Easy Movie is already on screen.
    home.setProperty(movies_menu.RUNNING_PROPERTY, "open")
    home.setProperty(movies_menu.OPENING_PROPERTY, str(time.monotonic()))
    try:
        if not wait_free(home):
            xbmc.log("Easy Movie: not opened, as a dialog stayed over the screen", xbmc.LOGINFO)
            return
        # Sync playback to display left on by the speed of a playback whose end was missed.
        controls.restore_leftover()
        window = MainWindow(MAIN_XML, PATH, "default", "1080i")
        screen = request["screen"] if request else None
        window.start_group = "series" if screen == "series" else None
        window.start_screen = request if screen not in (None, "home", "series") else None
        # Kodi is asked for the window now: a later start that finds it not shown after STUCK_SECONDS shows it.
        home.setProperty(movies_menu.OPENING_PROPERTY, str(time.monotonic()))
        window.doModal()
        del window
    finally:
        for name in (movies_menu.RUNNING_PROPERTY, movies_menu.WINDOW_PROPERTY, movies_menu.OPEN_PROPERTY,
                     movies_menu.OPENING_PROPERTY):
            home.clearProperty(name)
