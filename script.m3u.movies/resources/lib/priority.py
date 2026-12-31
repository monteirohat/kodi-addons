"""The order of the downloads, which decides which of them download first, and how many download at the same time.

Torrest, the torrent engine, has no queue that can be changed: its API only pauses and resumes torrents, and libtorrent
starts them in the order they were added. So Easy Movie keeps the order itself, and the background service follows it:
the first downloads in the order download, as many at the same time as the setting says, and the others wait their turn,
paused. Torrents and direct links take turns in the same order. The direct links download one at a time, so a second
one waits its turn even when there is room, see direct.Runner. A download that gets almost nothing for a few minutes, as
a torrent without seeds, does not hold up the others: the next one in the order starts too.

priority.json holds {"order": [keys], "stopped": [info hashes]}: the keys of the downloads, the first to download
first, and the torrents the user paused, which the service leaves paused. The key of a torrent is its info hash, also
for the files picked from it, which download together, and the key of a direct link is "direct:" and its id. A download
that is not in the order yet goes after those that are, the oldest first.

Free of Kodi imports, so it can be tested with a regular Python 3 interpreter.
"""

import json
import os
import time

from resources.lib import direct, drives, torrents


# The property of the home window that the Downloads screen and the AI assistant change to have the service follow the
# order at once, rather than at its next check.
QUEUE_PROPERTY = "script.m3u.movies.queue"
# The setting of how many downloads download at the same time, its range and its default.
SLOTS_SETTING = "downloads_at_once"
MIN_SLOTS, MAX_SLOTS, DEFAULT_SLOTS = 1, 5, 2
# A download that got less than SLOW_BYTES in the last SLOW_SECONDS as it ran does not count against the downloads at
# the same time, so the next one starts too. At most SLOW_EXTRA of them download beyond the count.
SLOW_SECONDS = 180
SLOW_BYTES = 2 << 20
SLOW_EXTRA = 3
# Below this many free bytes, a download folder counts as full.
LOW_SPACE = 200 << 20


def read(path):
    """The saved order: {"order": [keys], "stopped": [info hashes]}, empty when there is none."""
    try:
        with open(path, encoding="utf-8") as source:
            saved = json.load(source)
    except (OSError, ValueError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    lists = {name: saved.get(name) for name in ("order", "stopped")}
    return {name: [key for key in found if isinstance(key, str)] if isinstance(found, list) else []
            for name, found in lists.items()}


def write(path, saved):
    """Write the order at once, so the service never reads a file half written."""
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as target:
        json.dump(saved, target, ensure_ascii=False)
    os.replace(temporary, path)


def change(path, how):
    """Read the order, change it with how, and write it, right away, so a change made meanwhile elsewhere is kept.
    Returns the order as written."""
    saved = read(path)
    how(saved)
    write(path, saved)
    return saved


def unit(key):
    """The key in the order of a row of Downloads: a file picked from a torrent, and a torrent waiting for its folder, go
    by their torrent."""
    if key.startswith("file:"):
        return key.split(":")[1]
    if key.startswith("held:"):
        return key[len("held:"):]
    return key


def ordered(keys, order, added):
    """keys in the order they download: those of the order as it lists them, then the others, the oldest first. added
    gives the time each one was added."""
    rank = {key: index for index, key in enumerate(order)}
    return sorted(keys, key=lambda key: (0, rank[key], "") if key in rank else (1, added.get(key, 0), key))


def moved(keys, key, where, among=None):
    """keys, in the order they download, with key moved: "first", "last", "up" or "down". Up and down move it past the
    key before or after it that is also in among, the keys the user sees, or past the next one without among."""
    if key not in keys:
        return list(keys)
    others = [each for each in keys if each != key]
    if where == "first":
        return [key] + others
    if where == "last":
        return others + [key]
    shown = [each for each in keys if among is None or each in among or each == key]
    index = shown.index(key)
    if where == "up" and index > 0:
        target = others.index(shown[index - 1])
    elif where == "down" and index < len(shown) - 1:
        target = others.index(shown[index + 1]) + 1
    else:
        return list(keys)
    return others[:target] + [key] + others[target:]


def place(saved, keys):
    """Save keys, the downloads in the order they download, as the order, keeping after them the keys of the order
    that are not among them, as those of finished downloads."""
    saved["order"] = list(keys) + [key for key in saved["order"] if key not in keys]


def stop(saved, info_hash, stopped):
    """Note that the user paused a torrent, or resumed it. A torrent resumed before it was in the order goes into it,
    last, so it is not taken for one paused before Easy Movie kept an order, see sync."""
    saved["stopped"] = [each for each in saved["stopped"] if each != info_hash] + ([info_hash] if stopped else [])
    if info_hash not in saved["order"]:
        saved["order"].append(info_hash)


def forget(saved, key):
    """Take a download that left the list off the order."""
    key = unit(key)
    saved["order"] = [each for each in saved["order"] if each != key]
    saved["stopped"] = [each for each in saved["stopped"] if each != key]


def sync(saved, seen):
    """Put the downloads that are not in the order yet after the others. seen: (key, paused) for each download, in the
    order to add them. A torrent seen paused the first time was paused before Easy Movie kept an order, or by the engine
    when its folder was full, so it is noted as paused by the user, and stays paused until resumed. Returns whether
    saved changed."""
    known = set(saved["order"])
    new = [(key, paused) for key, paused in seen if key not in known]
    for key, paused in new:
        saved["order"].append(key)
        if paused and not key.startswith("direct:") and key not in saved["stopped"]:
            saved["stopped"].append(key)
    return bool(new)


def stopped(saved, items):
    """The info hashes of the torrents paused by the user. items: the torrents of the engine. A paused torrent that is
    not in the order yet is taken as paused by the user, as sync will note it."""
    known = set(saved["order"])
    paused = {torrent["info_hash"] for torrent in items
              if (torrent.get("status") or {}).get("paused") and torrent["info_hash"] not in known}
    return set(saved["stopped"]) | paused


def has_room(status, free):
    """Whether the folder has room for a torrent to go on. Torrest pauses one whose folder has less free space than it
    still lacks, so it is not resumed then. free is None when it cannot be told, as for a network folder."""
    if free is None:
        return True
    return free >= LOW_SPACE and free >= status.get("total", 0) - status.get("total_done", 0)


def plan(items, slots):
    """The keys of the downloads that should download now. items are in the order they download, each
    {"key", "direct", "wanted", "slow"}: wanted when it can download and should, as one that has not finished, that the
    user did not pause and whose folder has room; slow when it got almost nothing for a while as it ran. Direct links
    download one at a time, so only the first one wanted takes its turn."""
    chosen, used, extra, direct_chosen = [], 0, 0, False
    for item in items:
        if used >= slots:
            break
        if not item["wanted"] or (item["direct"] and direct_chosen):
            continue
        chosen.append(item["key"])
        direct_chosen = direct_chosen or item["direct"]
        if item["slow"] and extra < SLOW_EXTRA:
            extra += 1
        else:
            used += 1
    return chosen


class Tracker:
    """Tells the downloads that got almost nothing for a while as they ran: less than SLOW_BYTES in SLOW_SECONDS. A
    download that starts again has SLOW_SECONDS before it can count as slow."""

    def __init__(self):
        # By key: the time and the bytes done when the download started, or last got SLOW_BYTES.
        self.marks = {}

    def slow(self, key, running, done, now):
        if not running:
            self.marks.pop(key, None)
            return False
        mark = self.marks.get(key)
        if mark is None or done - mark[1] >= SLOW_BYTES or done < mark[1]:
            self.marks[key] = (now, done)
            return False
        return now - mark[0] >= SLOW_SECONDS


class Queue:
    """What the service does with the order. Each step pauses and resumes the torrents by it and chooses the direct link
    that may download, which direct.Runner asks for with chosen. path is priority.json, and jobs the folder of the
    direct links."""

    def __init__(self, path, jobs):
        self.path, self.jobs = path, jobs
        self.tracker = Tracker()
        # The direct link that may download: its id, None for none, or direct.ANY before the first step.
        self.direct = direct.ANY
        # The limit of active downloads given to the engine, which must not hold back a torrent the order resumes.
        self.limit = None

    def chosen(self):
        return self.direct

    def step(self, engine, running, slots, free, all_paused=False, now=None):
        """Follow the order. running is whether the engine runs, slots how many download at the same time, and free the
        free bytes of the download folder, or None. While all_paused, as while Easy Channel holds all of the torrents,
        the torrents are neither paused nor resumed, and the direct links take their turns without them, as they do
        when the engine does not answer. Returns the keys of the downloads chosen to download. Raises
        torrents.EngineError when the engine refuses to pause or resume a torrent, after the direct link is chosen."""
        now = time.time() if now is None else now
        try:
            items = engine.torrents() if running else []
        except torrents.EngineError:
            items, running = [], False
        if not running:
            self.limit = None
        elif self.limit != slots + SLOW_EXTRA:
            # libtorrent starts at most this many torrents, which must not be fewer than the order resumes. Should the
            # engine refuse it, the order is followed all the same: libtorrent then holds back the torrents over its
            # own limit, which show as queued.
            self.limit = slots + SLOW_EXTRA
            try:
                engine.update_settings({"active_downloads_limit": self.limit})
            except torrents.EngineError:
                pass
        jobs = direct.jobs(self.jobs)
        added = {torrent["info_hash"]: engine.added(torrent["info_hash"]) for torrent in items}
        added.update(("direct:" + job["id"], job.get("added", 0)) for job in jobs)
        saved = read(self.path)
        seen = [(torrent["info_hash"], bool((torrent.get("status") or {}).get("paused"))) for torrent in items]
        seen += [("direct:" + job["id"], False) for job in jobs]
        if sync(saved, sorted(seen, key=lambda pair: (added.get(pair[0], 0), pair[0]))):
            write(self.path, saved)
        stopped = set(saved["stopped"])
        found = {}
        for torrent in items:
            info_hash, status = torrent["info_hash"], torrent.get("status") or {}
            paused, unfinished = bool(status.get("paused")), torrents.state_of(status) != "finished"
            found[info_hash] = {
                "key": info_hash, "direct": False, "paused": paused,
                # A paused torrent whose folder has no room stays paused: the engine would pause it again.
                "wanted": not all_paused and unfinished and info_hash not in stopped and (not paused or has_room(status, free)),
                "slow": self.tracker.slow(info_hash, not all_paused and unfinished and not paused,
                                          status.get("total_wanted_done", 0), now)}
        for job in jobs:
            key = "direct:" + job["id"]
            found[key] = {"key": key, "direct": True,
                          "wanted": job["state"] in ("queued", "downloading") and job["retry_at"] <= now
                          and drives.mounted(job["path"]),
                          "slow": self.tracker.slow(key, job["state"] == "downloading", job["done"], now)}
        # Downloads that left the list start again from nothing, should they come back.
        self.tracker.marks = {key: mark for key, mark in self.tracker.marks.items() if key in found}
        keys = ordered(found, saved["order"], added)
        chosen = set(plan([found[key] for key in keys], slots))
        self.direct = next((key[len("direct:"):] for key in keys if key in chosen and found[key]["direct"]), None)
        if not all_paused:
            for torrent in items:
                item = found[torrent["info_hash"]]
                if item["key"] in stopped and not item["paused"]:
                    engine.pause(item["key"])
                elif item["wanted"] and item["key"] in chosen and item["paused"]:
                    engine.resume(item["key"])
                elif item["wanted"] and item["key"] not in chosen and not item["paused"]:
                    engine.pause(item["key"])
        return [key for key in keys if key in chosen]
