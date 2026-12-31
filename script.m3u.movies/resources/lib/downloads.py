"""What Downloads does to its downloads, without its window: adding the sources of the catalog, pausing, resuming and
taking downloads off the list, also the files picked from torrents, and changing the order in which they download.

The Downloads window and the AI assistant of the background service both use it, so a download added by either shows
and behaves the same in the other. Dialogs, as the choice of another folder, are left to the caller. The background
service follows the order, see priority.py: a change here asks it to at once.
"""

import os
import re
import threading
import time

import xbmc
import xbmcgui

from resources.lib import direct, drives, folders, priority, storage, torrents


# Direct links waiting for the background service, which downloads them. See direct.py.
DIRECT_JOBS = os.path.join(storage.PROFILE, "direct")
# Files picked from torrents, as episodes chosen one by one from a season pack. See torrents.read_picks.
PICKS_FILE = os.path.join(storage.PROFILE, "picks.json")
# The order of the downloads, and the torrents the user paused. See priority.py.
PRIORITY_FILE = os.path.join(storage.PROFILE, "priority.json")
# Below this many free bytes, a download folder counts as full.
LOW_SPACE = priority.LOW_SPACE


def engine():
    return torrents.Engine(storage.ADDON.getAddonInfo("path"), os.path.join(storage.PROFILE, "torrest"),
                           android=xbmc.getCondVisibility("System.Platform.Android"))


def slots():
    """How many downloads download at the same time, from the settings."""
    return min(max(storage.ADDON.getSettingInt(priority.SLOTS_SETTING), priority.MIN_SLOTS), priority.MAX_SLOTS)


def engine_settings():
    """Torrest settings from the add-on settings. libtorrent may start as many torrents as the order resumes."""
    return {"max_upload_rate": max(storage.ADDON.getSettingInt("upload_limit"), 0) * 1024,
            "active_downloads_limit": slots() + priority.SLOW_EXTRA}


def size_bytes(size):
    """Bytes of a size written as an addon writes it, as in "8.69 GB", or 0 when it cannot be read."""
    match = re.match(r"([\d.,]+)\s*([KMGT])i?B", size or "", re.IGNORECASE)
    if not match:
        return 0
    return int(float(match.group(1).replace(",", ".")) * 1024 ** " KMGT".index(match.group(2).upper()))


def free_space(folder):
    """Free bytes in a local folder, or None for a network folder, whose space Kodi cannot tell."""
    return drives.free_space(folder)


def follow_order():
    """Have the background service follow the order of the downloads at once, rather than at its next check, as after a
    download was added, paused, resumed or moved."""
    xbmcgui.Window(10000).setProperty(priority.QUEUE_PROPERTY, "%.3f" % time.time())


def change_order(how):
    """Change the saved order with how, see priority.change, and have the service follow it."""
    saved = priority.change(PRIORITY_FILE, how)
    follow_order()
    return saved


def pause_torrent(downloads, info_hash, pause):
    """Pause a torrent, which then stays paused until it is resumed, or resume it: it downloads when its turn comes."""
    change_order(lambda saved: priority.stop(saved, info_hash, pause))
    if pause:
        downloads.pause(info_hash)


def remove_torrent(downloads, info_hash, delete=False):
    """Take a torrent off the list, deleting its files when delete."""
    downloads.remove(info_hash, delete)
    drop_pick(info_hash)
    change_order(lambda saved: priority.forget(saved, info_hash))


def request_direct(job_id, action):
    """Ask the service to pause, resume or remove a direct link, see direct.request. One taken off the list leaves the
    order."""
    direct.request(DIRECT_JOBS, job_id, action)
    if action in ("remove", "remove_files"):
        change_order(lambda saved: priority.forget(saved, "direct:" + job_id))
    else:
        follow_order()


def add_torrent(source, folder, origin=None):
    """Send a torrent source of the catalog to Downloads, into folder, which can take files. A file of a pack, as an
    episode of a season, downloads alone, with the other files picked from the pack. origin is the catalog title it is
    for. Returns the info hash and whether the file was picked, or False when the torrent downloads all of its files.
    Raises torrents.EngineError."""
    file_index = source.get("file_idx")
    downloads = engine()
    downloads.start(folder, engine_settings())
    added_before = {torrent["info_hash"] for torrent in downloads.torrents()}
    info_hash = downloads.add_magnet(source["magnet"], folder, download=file_index is None)
    picked = file_index is not None and pick_file(downloads, info_hash, file_index, folder, info_hash in added_before)
    if picked:
        threading.Thread(target=apply_picks_when_ready, args=(downloads, info_hash), daemon=True).start()
    if origin and origin.get("id"):
        threading.Thread(target=remember_origin, args=(downloads, info_hash, folder, file_index, origin),
                         daemon=True).start()
    # It downloads when its turn comes, after those added before.
    follow_order()
    return info_hash, picked


def add_direct(source, folder, title, origin=None):
    """Queue a direct link of the catalog for the background service, into folder, as "Series S01E02.mkv" for an
    episode of origin, the catalog title it is for. A name already taken gets a number. Returns the id of the job and
    the path of the file."""
    subfolder, name = direct.target_name(origin, source["url"], title)
    path = os.path.join(folder, subfolder, name) if subfolder else os.path.join(folder, name)
    stem, extension = os.path.splitext(path)
    copy = 2
    while os.path.exists(path) or os.path.exists(path + ".part"):
        path, copy = "%s (%d)%s" % (stem, copy, extension), copy + 1
    job_id = direct.add(DIRECT_JOBS, source["url"], source.get("headers"), path, os.path.splitext(os.path.basename(path))[0])
    if origin and origin.get("id"):
        storage.save_origins({path: origin})
    follow_order()
    return job_id, path


def pick_file(downloads, info_hash, file_index, folder, added_before):
    """Add a file to the picks of a torrent, as an episode chosen from a season pack. Returns False when the torrent
    already downloads all of its files, as one added whole before."""
    picks = torrents.read_picks(PICKS_FILE)
    pick = picks.get(info_hash)
    if pick is None and added_before:
        pick = adopted_pick(downloads, info_hash, folder)
        if pick is None:
            return False
    pick = pick or {"files": [], "paused": [], "folder": folder}
    if file_index not in pick["files"]:
        pick["files"].append(file_index)
    # Picking a paused file again resumes it.
    pick["paused"] = [paused for paused in pick.get("paused", []) if paused != file_index]
    picks[info_hash] = pick
    torrents.write_picks(PICKS_FILE, picks)
    return True


def adopted_pick(downloads, info_hash, folder):
    """Picks for a torrent that has none, as one whose files were picked before picks were kept: the files it
    downloads, and those downloaded for titles of the catalog, whose paths are in the origins. None when it downloads
    all of its files, or its files are not known yet."""
    try:
        files = downloads.files_status(info_hash)
    except torrents.EngineError:
        files = []
    downloading = [item["id"] for item in files if (item.get("status") or {}).get("priority", 0) > 0]
    if not files or len(downloading) == len(files):
        return None
    origins = storage.get_origins()
    downloaded_for_titles = [item["id"] for item in files if item["id"] not in downloading
                             and file_path(folder, item) in origins]
    return {"files": downloading + downloaded_for_titles, "paused": [], "folder": folder}


def apply_picks_when_ready(downloads, info_hash, timeout=600):
    """Apply the picks of a torrent once its metadata arrives. Runs on a thread. The picks are read each time, so the
    latest apply when several files were picked at once."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        pick = torrents.read_picks(PICKS_FILE).get(info_hash)
        if pick is None:
            return
        try:
            if downloads.apply_picks(info_hash, pick):
                return
        except torrents.EngineError:
            pass
        time.sleep(2)


def file_path(folder, item):
    """Where a file of a torrent is saved, from the folder of the torrent and the path Torrest gives."""
    return folder.rstrip("/") + "/" + item["path"].lstrip("/")


def picked_label(item, folder, origins):
    """The name of a file picked from a torrent: its title of the catalog with its episode, as the direct links
    show it, or its file name."""
    origin = origins.get(file_path(folder, item)) or {}
    if origin.get("kind") == "series" and origin.get("episode"):
        return "%s S%02dE%02d" % (origin["name"], origin.get("season") or 1, origin["episode"])
    return os.path.splitext(item.get("name") or os.path.basename(item["path"]))[0]


def remember_origin(downloads, info_hash, folder, file_index, origin, timeout=600):
    """Keep the catalog title of a download with the paths of its videos, once Torrest knows its files.

    A single file, as an episode chosen from a season pack, takes the whole origin. Several videos, as a season
    downloaded at once, keep only the series, so each episode takes its number from its file."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            files = downloads.files(info_hash)
        except torrents.EngineError:
            files = []
        if files:
            break
        time.sleep(3)
    else:
        return
    chosen = [item for item in files if item.get("id") == file_index] if file_index is not None else \
        [item for item in files if folders.is_video(item.get("path", ""))]
    whole = dict(origin) if len(chosen) == 1 else {key: value for key, value in origin.items() if key not in ("season", "episode")}
    storage.save_origins({file_path(folder, item): whole for item in chosen if item.get("path")})


def pause_files(downloads, info_hash, file_ids, pause):
    """Pause files picked from a torrent, or resume them, and the torrent with them when it was paused. The service then
    pauses it again at once when it is not its turn."""
    picks = torrents.read_picks(PICKS_FILE)
    pick = picks.get(info_hash)
    if pick is None:
        return
    paused = set(pick.get("paused", []))
    pick["paused"] = sorted(paused | set(file_ids)) if pause else sorted(paused - set(file_ids))
    downloads.apply_picks(info_hash, pick)
    if not pause:
        downloads.resume(info_hash)
    torrents.write_picks(PICKS_FILE, picks)
    if pause:
        follow_order()
    else:
        change_order(lambda saved: priority.stop(saved, info_hash, False))


def forget_files(downloads, info_hash, file_ids, folder, delete=False):
    """Take files picked from a torrent off the list, deleting them when delete. The torrent goes with its last
    picked file. folder is the download folder, for a pick that does not name its own."""
    picks = torrents.read_picks(PICKS_FILE)
    pick = picks.get(info_hash)
    if pick is None:
        return
    pick["files"] = [file_id for file_id in pick["files"] if file_id not in file_ids]
    pick["paused"] = [file_id for file_id in pick.get("paused", []) if file_id not in file_ids]
    if not pick["files"]:
        downloads.remove(info_hash, delete)
        del picks[info_hash]
        torrents.write_picks(PICKS_FILE, picks)
        change_order(lambda saved: priority.forget(saved, info_hash))
        return
    paths = []
    if delete:
        folder = pick.get("folder", folder)
        paths = [file_path(folder, item) for item in downloads.files_status(info_hash) if item["id"] in file_ids]
    downloads.apply_picks(info_hash, pick)
    torrents.write_picks(PICKS_FILE, picks)
    for path in paths:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        except OSError as error:
            raise torrents.EngineError(str(error))


def forget_held(downloads, info_hash):
    """Take a download that the engine has not loaded off the list, keeping its files. The engine takes it off itself
    when it loaded it since."""
    if downloads.running() and info_hash not in downloads.held():
        downloads.remove(info_hash, False)
    else:
        downloads.forget(info_hash)
    drop_pick(info_hash)
    change_order(lambda saved: priority.forget(saved, info_hash))


def drop_pick(info_hash):
    picks = torrents.read_picks(PICKS_FILE)
    if picks.pop(info_hash, None) is not None:
        torrents.write_picks(PICKS_FILE, picks)
