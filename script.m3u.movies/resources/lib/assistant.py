"""Answers the AI assistant of Easy AI (script.easy.ai), which lets an assistant such as Claude or ChatGPT
control this device. resources/mcp.json declares the tools. For each call, the service writes a request file and runs
RunScript(script.m3u.movies,mcp,<request file>), and run writes the answer in the response file the request names.

Downloads are added, paused and taken off the list through the same code as the Downloads window, see downloads.py.
Nothing here opens a dialog: what needs a choice of the user, as the download folder, is done in Easy Movie. The
assistant gets names and short ids, never the addresses of lists, addons or sources, which may hold passwords, and it
cannot delete files. movies_open opens a screen of Easy Movie on the TV by starting Easy Movie with it, which gui.run
hands to the Easy Movie that is open, and answers at once.
"""

from concurrent.futures import ThreadPoolExecutor, wait
import hashlib
import json
import os
import re
import time

import xbmc
import xbmcvfs

from resources.lib import (cinemeta, direct, downloads, drives, folders, gui, m3u, priority, series, storage, stremio,
                           torrents)
from resources.lib.watcher import OPEN_TIMEOUT, Watcher


# Sources listed for the assistant, kept so that a later call, which is a new run of this script, can download or play
# one by its id. They are kept for some hours, the newest ones only.
SOURCES_FILE = os.path.join(storage.PROFILE, "assistant-sources.json")
SOURCES_SECONDS = 6 * 3600
MAX_SOURCES = 300
# Addresses, as those of lists, addons and sources, are never given to the assistant.
ADDRESS = re.compile(r"(?:\b[a-z][a-z0-9+.-]*://|\bmagnet:\?)\S*", re.IGNORECASE)
INFO_HASH = re.compile(r"^[0-9a-f]{40}$")
IMDB_ID = re.compile(r"^tt\d+$")
# Episodes listed at once by movies_details. A longer series is listed by season.
MAX_EPISODES = 60
# Seconds movies_sources waits for the addons. One that answers later is named as late, so an addon that is down
# does not hold every answer for the whole timeout of its request while the person waits.
ADDONS_SECONDS = 8


class Failure(Exception):
    """What the assistant asked cannot be done. The message says why, for the assistant to tell the user."""


class Answer:
    """A result, and what to do once it is sent, as playing a video, which takes as long as the video lasts."""

    def __init__(self, result, after=None):
        self.result, self.after = result, after


def plain(value):
    return ADDRESS.sub("[address]", str(value or ""))


def ref(prefix, key):
    """A short id for an entry or a series of the lists, whose own ids are the addresses of their streams. The main
    window finds them by it too, for movies_open."""
    return gui.short_id(prefix, key)


def log(message, level=xbmc.LOGINFO):
    xbmc.log("Easy Movie: assistant: %s" % message, level)


# The library: the movies and series of the lists

def cached_channels(item):
    """The channels of a list of addresses, from its copy on the device, so the assistant does not wait for the
    internet. Easy Movie reads the list again when it opens."""
    path = storage.cache_path(item["id"])
    if not os.path.exists(path):
        return storage.load_channels(item, storage.ADDON.getSettingInt("refresh_hours"))
    with open(path, encoding="utf-8") as source:
        return m3u.parse(source.read())


class Library:
    """The movies and series of the lists, as Easy Movie shows them, with the Cinemeta details of the videos of
    folders. A folder whose drive is unplugged is left out, as in Easy Movie."""

    def __init__(self):
        removed = storage.get_removed()
        hours = storage.ADDON.getSettingInt("refresh_hours")
        entries = []
        for item in storage.get_lists():
            folder = storage.is_folder(item)
            try:
                channels = storage.load_channels(item, hours) if folder else cached_channels(item)
            except Exception:
                continue
            entries += [{"channel": channel, "list": item["id"], "list_name": item["name"], "folder": folder}
                        for channel in channels if channel["id"] not in removed]
        self.movies, shows = series.build(entries)
        for show in shows:
            show["folder"] = show["episodes"][0]["folder"]
            show["list"] = show["episodes"][0]["list"]
        metadata = storage.get_metadata()
        for item in self.movies + shows:
            if gui.is_local(item):
                item["meta"] = metadata.get(gui.item_id(item)) or {}
        self.shows = gui.merge_series(shows)
        self.progress = storage.get_progress()
        # Each id of the assistant, with its entry or series, and the series of an episode.
        self.by_ref = {}
        for movie in self.movies:
            self.by_ref[ref("v", movie["channel"]["id"])] = (movie, None)
        for show in self.shows:
            self.by_ref[ref("s", gui.item_id(show))] = (show, None)
            for entry in show["episodes"]:
                self.by_ref[ref("v", entry["channel"]["id"])] = (entry, show)

    def get(self, key):
        """The entry or series of an id, with the series of an episode. Raises Failure for an unknown id."""
        if key in self.by_ref:
            return self.by_ref[key]
        raise Failure("Nothing in the library has the id %s. Search again with movies_search." % key)

    def find(self, kind, meta):
        """The movie or series of the lists that is a title of the catalog, by its IMDb id or its name. See
        gui.MainWindow.library_entry."""
        wanted = cinemeta.normalized(meta.get("name", ""))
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

    def matches(self, item, needle):
        names = [item["name"] if item.get("series") else item["channel"]["name"], (item.get("meta") or {}).get("name", "")]
        return any(needle in cinemeta.normalized(name) for name in names if name)

    def describe(self, item):
        """What the assistant is told of a movie, an episode or a series of the lists."""
        meta = item.get("meta") or {}
        where = {"on_device": bool(gui.is_local(item)), "list": item.get("list_name") or ""}
        if item.get("series"):
            found = {"id": ref("s", gui.item_id(item)), "type": "series", "name": item["name"]}
            if meta.get("year"):
                found["year"] = meta["year"]
            if meta.get("id"):
                found["imdb_id"] = meta["id"]
            found.update(where, seasons=item["seasons"], episodes=len(item["episodes"]))
            return found
        state = self.progress.get(item["channel"]["id"]) or {}
        episode = item.get("episode")
        if episode:
            found = {"id": ref("v", item["channel"]["id"]), "type": "episode", "name": gui.display_name(item),
                     "series": episode["show"], "season": episode["season"], "episode": episode["number"]}
            if episode["title"]:
                found["title"] = episode["title"]
        else:
            title, year = (meta["name"], meta.get("year") or 0) if meta.get("name") else \
                folders.title_and_year(item["channel"]["name"])
            found = {"id": ref("v", item["channel"]["id"]), "type": "movie", "name": title}
            if year:
                found["year"] = year
            if meta.get("id"):
                found["imdb_id"] = meta["id"]
        found.update(where, watched=bool(state.get("watched")))
        if gui.resumable(state):
            found["stopped_at"] = gui.time_text(state["position"])
            if state.get("total"):
                found["length"] = gui.time_text(state["total"])
        return found

    def on_device(self, kind, meta, entry):
        """What of a catalog title is on the device, as gui.MainWindow.downloaded: whether a movie is, or the
        (season, episode) of the episodes of a series."""
        found = bool(entry) and gui.is_local(entry)
        episodes = set()
        if found and kind == "series":
            episodes = {(each["episode"]["season"], each["episode"]["number"]) for each in entry["episodes"]}
        for path, origin in storage.get_origins().items():
            if origin.get("id") != meta["id"] or not (os.path.exists(path) if "://" not in path else xbmcvfs.exists(path)):
                continue
            found = True
            if kind != "series":
                continue
            if origin.get("episode"):
                episodes.add((origin["season"], origin["episode"]))
                continue
            parsed = series.parse_episode({"name": os.path.splitext(os.path.basename(path))[0],
                                           "subgroup": origin.get("name", "")})
            if parsed:
                episodes.add((parsed[1], parsed[2]))
        return episodes if kind == "series" else found


# Tools

def search(arguments):
    query = arguments["query"].strip()
    kind = arguments.get("kind", "any")
    limit = arguments.get("limit", 10)
    needle = cinemeta.normalized(query)
    if not needle:
        raise Failure("Say what to search for.")
    kinds = ("movie", "series") if kind == "any" else (kind,)
    library = Library()
    found = []
    if "movie" in kinds:
        found += [library.describe(movie) for movie in library.movies if library.matches(movie, needle)]
    if "series" in kinds:
        found += [library.describe(show) for show in library.shows if library.matches(show, needle)]
    result = {"library": found[:limit]}
    if len(found) > limit:
        result["library_more"] = len(found) - limit
    if not arguments.get("catalog", True):
        return result
    catalog, failed = [], []

    def ask(each):
        try:
            return each, cinemeta.search(each, query)
        except Exception:
            return each, None

    with ThreadPoolExecutor(len(kinds)) as pool:
        answers = list(pool.map(ask, kinds))
    for each, metas in answers:
        if metas is None:
            failed.append(each)
            continue
        for meta in metas[:limit]:
            if not IMDB_ID.match(meta.get("id") or ""):
                continue
            meta = dict(meta, name=cinemeta.unescaped(meta.get("name", "")),
                        year=cinemeta.first_year(meta.get("releaseInfo") or meta.get("year")))
            title = {"id": meta["id"], "type": each, "name": meta["name"]}
            if meta["year"]:
                title["year"] = meta["year"]
            entry = library.find(each, meta)
            if entry is not None:
                title["library_id"] = library.describe(entry)["id"]
            title["on_device"] = bool(library.on_device(each, meta, entry))
            catalog.append(title)
    result["catalog"] = catalog
    if failed:
        result["catalog_error"] = "Cinemeta did not answer for %s." % " and ".join(failed)
    return result


def catalog_meta(imdb_id, kind=None):
    """The kind and the Cinemeta details of a title of the catalog."""
    for each in (kind,) if kind else ("movie", "series"):
        try:
            meta = cinemeta.meta(each, imdb_id)
        except Exception:
            meta = None
        if meta:
            return each, meta
    raise Failure("Cinemeta has no %s with the id %s, or did not answer." % (kind or "title", imdb_id))


def details(arguments):
    key = arguments["id"].strip()
    season = arguments.get("season")
    if IMDB_ID.match(key):
        return catalog_details(key, arguments.get("kind"), season)
    library = Library()
    item, show = library.get(key)
    found = library.describe(item)
    meta = item.get("meta") or (show or {}).get("meta") or {}
    if meta.get("plot") and not item.get("episode"):
        found["plot"] = meta["plot"]
    if not item.get("series"):
        return found
    episodes = [entry for entry in item["episodes"] if season is None or entry["episode"]["season"] == season]
    if season is None and len(episodes) > MAX_EPISODES:
        found["episodes_by_season"] = {str(number): len([entry for entry in episodes if entry["episode"]["season"] == number])
                                       for number in item["seasons"]}
        found["note"] = "Too many episodes to list at once: ask again with a season."
    else:
        found["episode_list"] = [library.describe(entry) for entry in episodes]
    entry, started = gui.next_episode(item, library.progress)
    found["continue_with"] = library.describe(entry)["id"] if started else None
    return found


def catalog_details(imdb_id, kind, season):
    kind, meta = catalog_meta(imdb_id, kind)
    summary = cinemeta.summary(meta)
    found = {"id": imdb_id, "type": kind}
    found.update({name: summary[name] for name in ("name", "year", "plot", "rating", "genres", "runtime", "director", "cast")
                  if summary.get(name)})
    library = Library()
    entry = library.find(kind, dict(summary, id=imdb_id))
    if entry is not None:
        found["library_id"] = library.describe(entry)["id"]
    on_device = library.on_device(kind, dict(summary, id=imdb_id), entry)
    if kind != "series":
        found["on_device"] = bool(on_device)
        return found
    episodes = cinemeta.episodes(meta)
    seasons = sorted({number for number, *_ in episodes})
    found["seasons"] = {str(number): {"episodes": len([1 for each, *_ in episodes if each == number]),
                                      "on_device": len([1 for each, episode, *_ in episodes
                                                        if each == number and (each, episode) in on_device])}
                        for number in seasons}
    chosen = [episode for episode in episodes if season is None or episode[0] == season]
    if season is None and len(chosen) > MAX_EPISODES:
        found["note"] = "Too many episodes to list at once: ask again with a season."
        return found
    found["episode_list"] = [{"season": number, "episode": episode, "title": title, "released": released,
                              "on_device": (number, episode) in on_device}
                             for number, episode, title, released, _, _ in chosen]
    return found


def stream_addons(kind, item_id):
    """The installed addons that give sources for an item, as (name, address). See gui.MainWindow.stream_addons."""
    return [(addon["manifest"]["name"], stremio.base_url(addon["url"])) for addon in storage.get_addons()
            if stremio.supports(addon["manifest"], "stream", kind, item_id)]


def read_sources():
    now = time.time()
    found = storage.read_json(SOURCES_FILE, {})
    return {key: value for key, value in found.items() if isinstance(value, dict) and now - value.get("time", 0) < SOURCES_SECONDS}


def save_sources(found):
    kept = read_sources()
    kept.update(found)
    newest = sorted(kept.items(), key=lambda item: -item[1]["time"])[:MAX_SOURCES]
    storage.write_json(SOURCES_FILE, dict(newest))


def source_of(key):
    found = read_sources().get(key)
    if not found:
        raise Failure("No source has the id %s, or it is too old. List the sources again with movies_sources." % key)
    return found


def source_target(arguments):
    """The movie, or the episode of a series, whose sources are asked for: (IMDb id, kind, Cinemeta details, season,
    episode). Raises Failure when the arguments do not name one."""
    imdb_id = arguments["id"].strip()
    season, episode = arguments.get("season"), arguments.get("episode")
    if not IMDB_ID.match(imdb_id):
        raise Failure("Sources are listed for titles of the catalog, by their IMDb id, as tt0133093, which movies_search "
                      "gives.")
    if (season is None) != (episode is None):
        raise Failure("Give both the season and the episode of an episode.")
    kind = "series" if season is not None else arguments.get("kind", "movie")
    if kind == "series" and season is None:
        raise Failure("Give the season and the episode: sources are listed for one episode at a time.")
    kind, meta = catalog_meta(imdb_id, kind)
    return imdb_id, kind, meta, season, episode


def sources(arguments):
    imdb_id, kind, meta, season, episode = source_target(arguments)
    summary = cinemeta.summary(meta)
    origin = {"kind": kind, "id": imdb_id, "name": summary["name"], "poster": summary["poster"], "year": summary["year"]}
    item_id, title = imdb_id, summary["name"]
    if kind == "series":
        item_id = "%s:%d:%d" % (imdb_id, season, episode)
        origin.update(season=season, episode=episode)
        title = "%s S%02dE%02d" % (summary["name"], season, episode)
    addons = stream_addons(kind, item_id)
    if not addons:
        raise Failure("No addon of Easy Movie gives sources for this title. Addons are added in Easy Movie.")

    def ask(addon):
        name, base = addon
        try:
            return name, [source for source in map(stremio.describe, stremio.streams(base, kind, item_id)) if source]
        except Exception:
            return name, None

    pool = ThreadPoolExecutor(min(len(addons), 6))
    asked = [pool.submit(ask, addon) for addon in addons]
    wait(asked, timeout=ADDONS_SECONDS)
    # The late ones go on until their own timeout, after this answer is written.
    pool.shutdown(wait=False, cancel_futures=True)
    answers = [future.result() for future in asked if future.done() and not future.cancelled()]
    late = [addon[0] for addon, future in zip(addons, asked) if not future.done() or future.cancelled()]
    limit = arguments.get("limit", 15)
    listed, kept, failed = [], {}, []
    now = time.time()
    for name, found in answers:
        if found is None:
            failed.append(name)
            continue
        for source in found:
            source["addon"] = name
            identity = source.get("info_hash", "") + ":%s" % source.get("file_idx") if source["kind"] == "torrent" else source["url"]
            key = "src-" + hashlib.sha1((name + "\n" + identity).encode("utf-8")).hexdigest()[:10]
            kept[key] = {"source": source, "origin": origin, "title": title, "time": now}
            shown = {"id": key, "addon": name, "type": "torrent" if source["kind"] == "torrent" else "direct link",
                     "label": plain(source["label"])}
            shown.update({field: source[field] for field in ("quality", "size", "seeds", "languages")
                          if source.get(field) not in (None, "", [])})
            if source["kind"] == "torrent":
                shown["can"] = ["download"]
            else:
                shown["can"] = ["play", "download"] if direct.can_download(source["url"]) else ["play"]
            listed.append(shown)
    save_sources(kept)
    result = {"title": title, "sources": listed[:limit], "total": len(listed)}
    if failed:
        result["addons_that_failed"] = failed
    if late:
        result["addons_that_did_not_answer_in_time"] = late
    return result


def download_folder():
    """The download folder, when it can take files. Raises Failure otherwise."""
    folder = storage.ADDON.getSetting("download_folder")
    if not folder:
        raise Failure("No download folder is chosen yet. Ask the user to open Downloads in Easy Movie and choose one.")
    if not drives.available(folder):
        raise Failure("The download folder %s cannot take files now, as when its drive is unplugged." % folder)
    return folder


def check_space(folder, needed=0, size="?"):
    free = downloads.free_space(folder)
    if free is not None and free < max(needed, downloads.LOW_SPACE):
        raise Failure("The download folder %s has %s free, too little for this download (%s)." % (folder, gui.size_text(free), size))


def add_download(arguments):
    source_id, magnet = arguments.get("source_id"), arguments.get("magnet")
    if bool(source_id) == bool(magnet):
        raise Failure("Give either source_id, from movies_sources, or magnet.")
    folder = download_folder()
    try:
        if magnet:
            if not magnet.lower().startswith("magnet:?") or "xt=urn:btih:" not in magnet.lower():
                raise Failure("That is not a magnet link.")
            check_space(folder)
            engine = downloads.engine()
            engine.start(folder, downloads.engine_settings())
            info_hash = engine.add_magnet(magnet, folder)
            return {"id": info_hash, "added": True, "folder": folder}
        handle = source_of(source_id)
        source, origin, title = handle["source"], handle["origin"], handle["title"]
        if source["kind"] == "torrent":
            check_space(folder, downloads.size_bytes(source["size"]), source["size"] or "?")
            info_hash, picked = downloads.add_torrent(source, folder, origin)
            key = "file:%s:%d" % (info_hash, source["file_idx"]) if picked else info_hash
            return {"id": key, "name": plain(source["label"]), "added": True, "folder": folder}
        if not direct.can_download(source["url"]):
            raise Failure("This source is a stream that cannot be saved. It can only be played, with movies_play.")
        check_space(folder)
        job_id, path = downloads.add_direct(source, folder, title, origin)
        return {"id": "direct:" + job_id, "name": os.path.basename(path), "added": True, "folder": folder}
    except torrents.EngineError as error:
        raise Failure("The download engine could not add it: %s" % plain(error))


def picked_files(engine, info_hash, pick):
    """The picked files of a torrent with their status, as the Downloads window lists them, without changing them."""
    try:
        files = engine.files_status(info_hash)
    except torrents.EngineError:
        return []
    return sorted((item for item in files if item["id"] in pick["files"]), key=lambda item: item["path"].casefold())


def download_list(engine):
    """The downloads as the Downloads window lists them: torrents, files picked from torrents, torrents the engine has
    not loaded, and direct links, each with the id of its row, and the place of its download in the order in which they
    download, see priority.py, while it has not finished."""
    folder = storage.ADDON.getSetting("download_folder")
    try:
        items = engine.torrents()
    except torrents.EngineError:
        items = None
    running, items = items is not None, items or []
    available = bool(folder) and drives.available(folder)
    free = downloads.free_space(folder) if available else None
    picks = torrents.read_picks(downloads.PICKS_FILE)
    order = priority.read(downloads.PRIORITY_FILE)
    stopped = priority.stopped(order, items)
    origins = None
    rows = []

    def add(key, name, kind, status):
        detail, progress, state = status
        row = {"id": key, "name": plain(name), "type": kind, "state": state, "status": plain(detail)}
        if progress is not None:
            row["progress"] = progress
        rows.append(row)

    for torrent in items:
        info_hash = torrent["info_hash"]
        pick = picks.get(info_hash)
        files = picked_files(engine, info_hash, pick) if pick else []
        if not files:
            add(info_hash, torrent.get("name") or info_hash, "torrent", gui.download_status(torrent, free, stopped))
            continue
        if origins is None:
            origins = storage.get_origins()
        for item in files:
            add("file:%s:%d" % (info_hash, item["id"]), downloads.picked_label(item, pick.get("folder", folder), origins),
                "file of a torrent", gui.picked_status(torrent, item, pick, free, stopped))
    loaded = {torrent["info_hash"] for torrent in items}
    for info_hash, saved in engine.waiting(running).items():
        if info_hash not in loaded:
            add("held:" + info_hash, saved["name"] or info_hash, "torrent waiting for its folder",
                gui.held_status(saved, saved["folder"] or folder))
    for job in direct.jobs(downloads.DIRECT_JOBS):
        add("direct:" + job["id"], job["title"], "direct link", gui.direct_status(job))
    # The place in the order of the downloads that have not finished, as the Downloads window numbers them. One that is
    # not in the saved order yet, which the service adds at its next check, goes last.
    units = [priority.unit(row["id"]) for row in rows if row["state"] != "finished"]
    places = priority.ordered(set(units), order["order"], {unit: index for index, unit in enumerate(units)})
    for row in rows:
        if row["state"] != "finished":
            row["position"] = places.index(priority.unit(row["id"])) + 1
    result = {"folder": folder or None, "folder_ready": available, "engine_running": running, "downloads": rows}
    if free is not None:
        result["free_space"] = gui.size_text(free)
    return result


def list_downloads(arguments):
    result = download_list(downloads.engine())
    state = arguments.get("state")
    if state:
        result["downloads"] = [row for row in result["downloads"] if row["state"] == state]
    return result


def find_download(engine, key):
    """The row of a download by its id, and the list of the downloads. Raises Failure when there is none."""
    if not re.match(r"^(?:[0-9a-f]{40}|file:[0-9a-f]{40}:\d+|held:[0-9a-f]{40}|direct:[\w-]+)$", key):
        raise Failure("%s is not the id of a download. List them with movies_downloads." % key)
    listing = download_list(engine)
    row = next((row for row in listing["downloads"] if row["id"] == key), None)
    if row is None:
        raise Failure("No download has the id %s. List them with movies_downloads." % key)
    return row, listing


def download_row(engine, key):
    """The row of a download by its id, and the folder. Raises Failure when there is none."""
    row, listing = find_download(engine, key)
    return row, listing["folder"]


def pause_download(arguments):
    key, pause = arguments["id"].strip(), arguments.get("pause", True)
    engine = downloads.engine()
    row, _ = download_row(engine, key)
    if row["state"] == "finished":
        raise Failure("%s has finished downloading." % row["name"])
    try:
        if key.startswith("direct:"):
            downloads.request_direct(key[len("direct:"):], "pause" if pause else "resume")
        elif key.startswith("held:"):
            raise Failure("%s waits for its download folder, as when its drive is unplugged, and cannot be paused or "
                          "resumed until the folder is back." % row["name"])
        elif key.startswith("file:"):
            _, info_hash, file_id = key.split(":")
            downloads.pause_files(engine, info_hash, [int(file_id)], pause)
        else:
            downloads.pause_torrent(engine, key, pause)
    except torrents.EngineError as error:
        raise Failure("The download engine refused: %s" % plain(error))
    return {"id": key, "name": row["name"], "paused" if pause else "resumed": True}


def move_download(arguments):
    """Change the turn of a download, as Menu on a row of the Downloads window does: first, last, or one place up or
    down in the order in which the downloads download. A file picked from a torrent moves with its torrent. The
    background service then pauses and resumes downloads to follow the order, see priority.py."""
    key, where = arguments["id"].strip(), arguments.get("where", "first")
    if where not in ("first", "last", "up", "down"):
        raise Failure("where is first, last, up or down.")
    row, listing = find_download(downloads.engine(), key)
    if "position" not in row:
        raise Failure("%s has finished downloading." % row["name"])
    places = {priority.unit(each["id"]): each["position"] for each in listing["downloads"] if "position" in each}
    units = priority.moved(sorted(places, key=places.get), priority.unit(key), where)
    downloads.change_order(lambda saved: priority.place(saved, units))
    return {"id": key, "name": row["name"], "position": units.index(priority.unit(key)) + 1,
            "downloads_at_once": downloads.slots()}


def remove_download(arguments):
    key, force = arguments["id"].strip(), arguments.get("force", False)
    engine = downloads.engine()
    row, folder = download_row(engine, key)
    finished = row["state"] == "finished"
    if key.startswith("direct:") and not finished:
        raise Failure("%s has not finished. A direct link taken off the list before its end loses what was downloaded, "
                      "which the assistant does not do: pause it instead, or take it off the list in the Downloads of "
                      "Easy Movie." % row["name"])
    if not finished and not force:
        raise Failure("%s has not finished downloading: taking it off the list stops it, keeping what was downloaded. "
                      "Ask the user, and call again with force true if they agree." % row["name"])
    try:
        if key.startswith("direct:"):
            downloads.request_direct(key[len("direct:"):], "remove")
        elif key.startswith("file:"):
            _, info_hash, file_id = key.split(":")
            downloads.forget_files(engine, info_hash, [int(file_id)], folder or "")
        elif key.startswith("held:"):
            downloads.forget_held(engine, key[len("held:"):])
        else:
            downloads.remove_torrent(engine, key)
    except torrents.EngineError as error:
        raise Failure("The download engine refused: %s" % plain(error))
    return {"id": key, "name": row["name"], "removed_from_list": True, "files_kept": True}


def play(arguments):
    key = arguments["id"].strip()
    from_start = arguments.get("from_start", False)
    if key.startswith("src-"):
        handle = source_of(key)
        source = handle["source"]
        if source["kind"] != "url":
            raise Failure("A torrent plays once it is downloaded: download it with movies_download, and play it from the "
                          "library when it is done.")
        chosen = dict(source, title=handle["title"], poster=handle["origin"].get("poster", ""))
        return Answer({"playing": handle["title"], "from": source["addon"]}, lambda: watch_link(chosen))
    library = Library()
    if IMDB_ID.match(key):
        kind, meta = catalog_meta(key)
        entry = library.find(kind, dict(cinemeta.summary(meta), id=key))
        if entry is None:
            raise Failure("This title is not in the library. List its sources with movies_sources to play a direct link "
                          "or download it.")
        item, show = entry, None
    else:
        item, show = library.get(key)
    if item.get("series"):
        show = item
        item, _ = gui.next_episode(show, library.progress)
    channel = item["channel"]
    if item.get("folder") and not xbmcvfs.exists(m3u.base_url(channel["url"])):
        raise Failure("The file of %s cannot be found. Its drive may be unplugged." % gui.display_name(item))
    state = library.progress.get(channel["id"])
    start = state["position"] if gui.resumable(state) and not from_start else 0
    result = {"playing": gui.display_name(item)}
    if start:
        result["from"] = gui.time_text(start)
    return Answer(result, lambda: watch(item, show, start))


def watch(entry, show, start):
    """Play an entry as Easy Movie does, keeping how far it was watched and going on to the next episode, and stay until
    it is over, since the watcher needs this script to run."""
    def on_progress(watched, position, total, finished):
        if total > 0:
            storage.save_progress(watched["channel"]["id"], position, total)

    def on_failure(watched):
        log("%s did not play" % gui.display_name(watched))

    def following(episode):
        if show is None:
            return None
        current = (episode["episode"]["season"], episode["episode"]["number"])
        entry = next((each for each in show["episodes"] if (each["episode"]["season"], each["episode"]["number"]) > current), None)
        if entry is None:
            return None
        state = storage.get_progress().get(entry["channel"]["id"])
        return entry, state["position"] if gui.resumable(state) else 0, gui.subtitle_target(entry, show)

    subtitles = gui.subtitle_target(entry, show) if entry.get("episode") else gui.subtitle_target(entry)
    watcher = Watcher(on_failure, on_progress, following)
    monitor = xbmc.Monitor()
    try:
        watcher.play_channel(entry, start, subtitles)
        while not monitor.waitForAbort(1):
            if watcher.watched is None and not watcher.isPlaying():
                break
    finally:
        watcher.shutdown()


def watch_link(source):
    """Play a direct link with the controls of Easy Movie, and stay until it is over, since the watcher needs this
    script to run."""
    watcher = Watcher(lambda watched: None, lambda watched, position, total, finished: None)
    monitor = xbmc.Monitor()
    opened = time.time()
    try:
        gui.play_source(source, watcher)
        while not monitor.waitForAbort(1):
            # Kodi gives up on a link that does not open well before.
            if not watcher.isPlaying() and (watcher.link is None or time.time() - opened > OPEN_TIMEOUT):
                break
    finally:
        watcher.shutdown()


def open_screen(arguments):
    """Open a screen of Easy Movie on the TV, by starting Easy Movie with it, see gui.screen_request, and answer at
    once, without waiting for it to show. When Easy Movie is open, it gets the screen from the start, see gui.run. The
    ids are checked first, so that the assistant hears of a wrong one."""
    screen = arguments.get("screen", "home")
    if screen not in gui.SCREEN_NAMES:
        raise Failure("screen is one of %s." % ", ".join(gui.SCREEN_NAMES))
    # Kodi opens no window while a dialog is open, as the controls of Easy Movie, which stay over its videos.
    if xbmc.getCondVisibility("Window.IsActive(fullscreenvideo) + System.HasActiveModalDialog"):
        raise Failure("A video plays on the TV with its controls over it, and Kodi opens no screen over them. Opening a "
                      "screen does not stop the video: ask the user whether to stop it first, or open the screen once "
                      "it ends.")
    request, result = {"screen": screen}, {"screen": screen, "opening": True}
    if screen == "search":
        query = (arguments.get("query") or "").strip()
        if query:
            request["query"] = result["query"] = query
    elif screen == "details":
        key = (arguments.get("id") or "").strip()
        if not key:
            raise Failure("Give the id of the title: its library id or its IMDb id, as movies_search gives them.")
        if IMDB_ID.match(key):
            kind, meta = catalog_meta(key, arguments.get("kind"))
            request.update(id=key, kind=kind)
            result.update(title=cinemeta.summary(meta)["name"], type=kind)
        else:
            library = Library()
            item, show = library.get(key)
            # An episode opens the details of its series, which list it.
            described = library.describe(show or item)
            request["id"] = key
            result.update(title=described["name"], type=described["type"])
    elif screen == "sources":
        if not (arguments.get("id") or "").strip():
            raise Failure("Give the IMDb id of the title, as movies_search gives it.")
        imdb_id, kind, meta, season, episode = source_target(arguments)
        name = cinemeta.summary(meta)["name"]
        if kind == "series":
            episodes = cinemeta.episodes(meta)
            if episodes and (season, episode) not in {(each[0], each[1]) for each in episodes}:
                raise Failure("%s has no episode %d in season %d in the catalog." % (name, episode, season))
        if not stream_addons(kind, "%s:%d:%d" % (imdb_id, season, episode) if kind == "series" else imdb_id):
            raise Failure("No addon of Easy Movie gives sources for this title. Addons are added in Easy Movie.")
        request.update(id=imdb_id, kind=kind)
        result.update(title=name, type=kind)
        if kind == "series":
            request.update(season=season, episode=episode)
            result.update(season=season, episode=episode)
    xbmc.executebuiltin(gui.open_command(request))
    return result


TOOLS = {
    "movies_downloads": list_downloads,
    "movies_search": search,
    "movies_details": details,
    "movies_sources": sources,
    "movies_download": add_download,
    "movies_pause_download": pause_download,
    "movies_move_download": move_download,
    "movies_remove_download": remove_download,
    "movies_play": play,
    "movies_open": open_screen,
}


def write(path, value):
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as target:
        json.dump(value, target, ensure_ascii=False)
    os.replace(temporary, path)


def run(request_path):
    """Answer a request of Easy AI: read it, run its tool, and write the response file it names, next to it."""
    try:
        with open(request_path, encoding="utf-8") as source:
            request = json.load(source)
        response = request["response"]
        # The response goes next to the request, and nowhere else.
        if os.path.dirname(os.path.abspath(response)) != os.path.dirname(os.path.abspath(request_path)) \
                or not response.endswith(".response.json"):
            raise ValueError("unexpected response path")
    except (OSError, ValueError, KeyError, TypeError) as error:
        log("a request could not be read: %s" % error, xbmc.LOGWARNING)
        return
    tool, after = request.get("tool"), None
    try:
        if request.get("version") != 1:
            raise Failure("This version of Easy Movie does not understand the request. Update Easy Movie.")
        if tool not in TOOLS:
            raise Failure("Easy Movie has no tool %s. Update Easy Movie." % tool)
        value = TOOLS[tool](request.get("arguments") or {})
        if isinstance(value, Answer):
            value, after = value.result, value.after
        answer = {"result": value}
    except Failure as error:
        answer = {"error": str(error)}
    except Exception as error:
        log("%s failed: %s" % (tool, plain(error)), xbmc.LOGWARNING)
        answer = {"error": "Easy Movie could not do it: %s" % plain(error)}
    try:
        write(response, answer)
    except OSError as error:
        log("the answer could not be written: %s" % error, xbmc.LOGWARNING)
        return
    if after:
        after()
