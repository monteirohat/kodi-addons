"""Torrent downloads through Torrest, a torrent engine with a REST API that runs as a separate process.

Easy Movie ships the Torrest executable of each platform in resources/bin. Running it as its own process keeps
Kodi up if the engine fails. Free of Kodi imports, so the caller passes the folders to use.

Torrest saves each download in its torrents folder, with the folder its files go to. When the drive of that folder is
gone, Torrest would create the folder again, in the memory or on the card of the device, and download there. So before
it starts, the downloads whose folder is gone are moved aside, to the held folder, and they come back when it returns.
"""

import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from resources.lib import drives


PORT = 61235
# Seconds to wait for Torrest to answer after it starts, and to stop before it is killed.
START_TIMEOUT = 15
STOP_TIMEOUT = 10
# States of Torrest in "state": queued by libtorrent, which starts only so many torrents at once, checking, getting the
# metadata, and finished or seeding.
QUEUED_STATE = 0
CHECKING_STATES = {1, 7}
METADATA_STATE = 2
FINISHED_STATES = {4, 5}


class EngineError(Exception):
    """Torrest could not start, or refused a request. The message explains why."""


class FolderUnavailable(EngineError):
    """The download folder cannot take files now, as on a drive that is unplugged."""

    def __init__(self, folder):
        super().__init__("folder not available: " + folder)
        self.folder = folder


def bdecode(data, start=0):
    """Decode bencoded data, the format of torrent files. Returns the value and where it ends. Keys and strings stay
    bytes."""
    kind = data[start:start + 1]
    if kind == b"i":
        end = data.index(b"e", start)
        return int(data[start + 1:end]), end + 1
    if kind in (b"l", b"d"):
        values, position = [], start + 1
        while data[position:position + 1] != b"e":
            if position >= len(data):
                raise ValueError("bencoded data ends early")
            value, position = bdecode(data, position)
            values.append(value)
        if kind == b"l":
            return values, position + 1
        return dict(zip(values[::2], values[1::2])), position + 1
    colon = data.index(b":", start)
    end = colon + 1 + int(data[start:colon])
    if end > len(data):
        raise ValueError("bencoded data ends early")
    return data[colon + 1:end], end


def text_of(value):
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else ""


def read_saved(path):
    """A download saved by Torrest, from one of its files: {"folder", "name", "size", "progress"}. folder is None for a
    download that goes to the current download folder, as a magnet saved before its metadata, and progress is None
    when it cannot be told. None when the file cannot be read."""
    try:
        with open(path, "rb") as source:
            data = source.read()
    except OSError:
        return None
    if path.endswith(".magnet"):
        # Torrest writes the length of the link, then the link.
        link = data[data.find(b"magnet:"):].decode("utf-8", "replace").strip()
        name = urllib.parse.parse_qs(urllib.parse.urlsplit(link).query).get("dn")
        return {"folder": None, "name": name[0] if name else "", "size": 0, "progress": None}
    try:
        value = bdecode(data)[0]
    except (ValueError, IndexError):
        return None
    if not isinstance(value, dict):
        return None
    info = value.get(b"info") if isinstance(value.get(b"info"), dict) else {}
    files = info.get(b"files") if isinstance(info.get(b"files"), list) else [{b"length": info.get(b"length", 0)}]
    lengths = [item.get(b"length", 0) if isinstance(item, dict) else 0 for item in files]
    # Files of priority 0 are not downloaded, as the episodes of a pack that were not picked.
    priorities = value.get(b"file_priority") or []
    wanted = [index for index in range(len(lengths)) if index >= len(priorities) or priorities[index] > 0]
    size = sum(lengths[index] for index in wanted)
    # The resume data has a byte for each piece of the torrent, whose lowest bit tells that the piece was downloaded.
    progress = None
    pieces, piece_length = value.get(b"pieces"), info.get(b"piece length")
    if isinstance(pieces, bytes) and pieces and piece_length:
        offsets = [0]
        for length in lengths:
            offsets.append(offsets[-1] + length)
        needed = set()
        for index in wanted:
            if lengths[index]:
                needed.update(range(offsets[index] // piece_length,
                                    min((offsets[index] + lengths[index] - 1) // piece_length + 1, len(pieces))))
        if needed:
            progress = sum(pieces[piece] & 1 for piece in needed) * 100 // len(needed)
    return {"folder": text_of(value.get(b"save_path")) or None, "name": text_of(info.get(b"name")), "size": size,
            "progress": progress}


# Picks: the files picked from torrents of which only some files download, as episodes chosen one by one from a
# season pack, by info hash: {"files": [file ids], "paused": [file ids], "folder": download folder}. A torrent without
# picks downloads all of its files. They are kept in a file, so the background service applies them too, when the
# metadata of a torrent arrives after Easy Movie closed.

def read_picks(path):
    try:
        with open(path, encoding="utf-8") as source:
            return json.load(source)
    except (OSError, ValueError):
        return {}


def write_picks(path, picks):
    """Write the picks at once, so the service never reads a file half written."""
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as target:
        json.dump(picks, target, ensure_ascii=False)
    os.replace(temporary, path)


def platform_name(android=False):
    """Folder of the Torrest executable for this device, as in "linux_arm64", or None when there is none."""
    machine = platform.machine().lower()
    if machine in ("aarch64", "arm64", "armv8l", "armv8"):
        arch = "arm64"
    elif machine.startswith("arm"):
        arch = "arm" if android else "armv7"
    elif machine in ("x86_64", "amd64"):
        arch = "x64"
    elif machine in ("i386", "i686", "x86"):
        arch = "x86"
    else:
        return None
    if android:
        system = "android"
    elif sys.platform.startswith("win"):
        system = "windows"
    elif sys.platform == "darwin":
        # Only an Intel build exists. Apple silicon Macs run it with Rosetta.
        system, arch = "darwin", "x64"
    else:
        system = "linux"
    if system == "linux" and arch == "arm":
        arch = "armv7"
    return "%s_%s" % (system, arch)


def executable_name(name):
    return "torrest.exe" if name.startswith("windows") else "torrest"


class Engine:
    """Starts, stops and talks to the Torrest process.

    addon_path is the add-on folder, which holds resources/bin. data_path is a folder of the profile that holds
    the executable copy, the settings, the log and the saved torrents.
    """

    def __init__(self, addon_path, data_path, android=False, port=PORT):
        self.addon_path, self.data_path, self.android, self.port = addon_path, data_path, android, port
        self.base = "http://127.0.0.1:%d" % port
        self.torrents_path = os.path.join(data_path, "torrents")
        self.held_path = os.path.join(data_path, "held")
        # Downloads read from their files, by path, with the time and size of the file read.
        self.read_cache = {}

    # Process

    def executable(self):
        """The executable to run. It is copied into the profile, since add-on folders may not allow running
        programs and installing from a zip drops the permission to run."""
        name = platform_name(self.android)
        if not name:
            raise EngineError("no Torrest build for this device (%s)" % platform.machine())
        source = os.path.join(self.addon_path, "resources", "bin", name, executable_name(name))
        if not os.path.exists(source):
            raise EngineError("missing Torrest build: " + name)
        target_folder = os.path.join(self.data_path, "bin")
        target = os.path.join(target_folder, executable_name(name))
        if not os.path.exists(target) or os.path.getsize(target) != os.path.getsize(source) \
                or os.path.getmtime(target) < os.path.getmtime(source):
            os.makedirs(target_folder, exist_ok=True)
            shutil.copyfile(source, target)
        mode = os.stat(target).st_mode
        os.chmod(target, mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        return target

    def running(self):
        try:
            self.request("GET", "/status", timeout=2)
            return True
        except EngineError:
            return False

    def start(self, download_path, settings=None):
        """Start Torrest unless it already runs, then apply the settings. Returns True when it was started. Raises
        FolderUnavailable when the download folder cannot take files, as when its drive is unplugged."""
        if not drives.available(download_path):
            raise FolderUnavailable(download_path)
        if self.running():
            self.configure(download_path, settings)
            return False
        os.makedirs(self.data_path, exist_ok=True)
        if self.processes():
            # A Torrest that no longer answers, as one still saving its torrents as it quits.
            self.stop()
        # Torrest creates its download folder as it starts, and quits when it cannot, so it starts on this one.
        self.preset(download_path)
        self.hold()
        command = [self.executable(), "--port", str(self.port), "--settings", os.path.join(self.data_path, "settings.json"),
                   "--log-path", os.path.join(self.data_path, "torrest.log"), "--log-level", "WARNING"]
        options = {"cwd": self.data_path, "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
                   "stderr": subprocess.DEVNULL}
        if sys.platform.startswith("win"):
            options["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
        else:
            options["start_new_session"] = True
        try:
            process = subprocess.Popen(command, **options)
        except OSError as error:
            raise EngineError("could not start Torrest: %s" % error)
        deadline = time.time() + START_TIMEOUT
        while time.time() < deadline:
            if process.poll() is not None:
                raise EngineError("Torrest stopped right after starting (code %s)" % process.returncode)
            if self.running():
                self.configure(download_path, settings)
                return True
            time.sleep(0.3)
        process.kill()
        raise EngineError("Torrest did not answer")

    def stop(self):
        """Ask Torrest to save its torrents and quit, and wait until it has. Torrest stops answering before it ends,
        while it saves its torrents, so where the processes can be listed, they are waited for, and killed when they
        take too long."""
        try:
            self.request("PUT", "/shutdown", timeout=5)
        except EngineError:
            pass
        deadline = time.time() + STOP_TIMEOUT
        while time.time() < deadline and (self.running() or self.processes()):
            time.sleep(0.3)
        for process_id in self.processes():
            try:
                os.kill(process_id, 9)
            except OSError:
                pass

    def processes(self):
        """Ids of the Torrest processes on this port, read from /proc. Empty where there is none, as on Windows."""
        found = []
        try:
            names = os.listdir("/proc")
        except OSError:
            return found
        for name in names:
            if not name.isdigit():
                continue
            try:
                with open("/proc/%s/cmdline" % name, "rb") as source:
                    parts = source.read().split(b"\0")
            except OSError:
                continue
            if os.path.basename(parts[0]).startswith(b"torrest") and b"--port" in parts \
                    and parts[parts.index(b"--port") + 1:][:1] == [str(self.port).encode()]:
                found.append(int(name))
        return found

    def preset(self, download_path):
        """Write the download folder in the settings file, which Torrest reads as it starts. Torrest writes the file
        the first time it runs."""
        path = os.path.join(self.data_path, "settings.json")
        try:
            with open(path, encoding="utf-8") as source:
                current = json.load(source)
        except (OSError, ValueError):
            return
        wanted = dict(current, download_path=download_path, torrents_path=self.torrents_path)
        if wanted != current:
            temporary = path + ".tmp"
            with open(temporary, "w", encoding="utf-8") as target:
                json.dump(wanted, target, indent=2)
            os.replace(temporary, path)

    # Downloads saved by Torrest, and those held while their folder is gone

    def saved(self, path):
        """Downloads saved in a folder of Torrest, by info hash, as read_saved gives them. A download saved with its
        resume data is read from it, since that holds its folder."""
        found = {}
        try:
            names = [os.path.splitext(name) for name in os.listdir(path)]
        except OSError:
            return found
        for extension in (".fastresume", ".torrent", ".magnet"):
            for info_hash, found_extension in names:
                if found_extension == extension and info_hash not in found:
                    saved = self.read(os.path.join(path, info_hash + extension))
                    if saved:
                        found[info_hash] = saved
        return found

    def read(self, path):
        """read_saved, kept while the file does not change, since Torrest saves its downloads every few minutes."""
        try:
            stamp = os.stat(path)
        except OSError:
            return None
        key = (stamp.st_mtime_ns, stamp.st_size)
        cached = self.read_cache.get(path)
        if cached and cached[0] == key:
            return cached[1]
        saved = read_saved(path)
        self.read_cache[path] = (key, saved)
        return saved

    def move(self, info_hash, source, target):
        os.makedirs(target, exist_ok=True)
        for extension in (".torrent", ".fastresume", ".magnet"):
            path = os.path.join(source, info_hash + extension)
            if os.path.exists(path):
                os.replace(path, os.path.join(target, info_hash + extension))

    def hold(self):
        """Move aside the saved downloads whose folder cannot take files, so Torrest does not load them, and bring
        back the held downloads whose folder can again. Only while Torrest is stopped. A download that cannot be moved
        stays where it is."""
        moves = [(info_hash, self.torrents_path, self.held_path) for info_hash in self.lost()]
        moves += [(info_hash, self.held_path, self.torrents_path) for info_hash in self.ready()]
        for info_hash, source, target in moves:
            try:
                self.move(info_hash, source, target)
            except OSError:
                pass

    def held(self):
        """The held downloads, by info hash, but those added again since."""
        try:
            current = {os.path.splitext(name)[0] for name in os.listdir(self.torrents_path)}
        except OSError:
            current = set()
        return {info_hash: saved for info_hash, saved in self.saved(self.held_path).items() if info_hash not in current}

    def ready(self):
        """Held downloads whose folder can take files again, by info hash, with their folder. Torrest loads them when
        it starts again. One whose resume data cannot be read goes to the current download folder, so it is ready."""
        return {info_hash: saved["folder"] for info_hash, saved in self.held().items()
                if not saved["folder"] or drives.available(saved["folder"])}

    def lost(self):
        """Saved downloads whose folder is gone, by info hash, with their folder. Torrest should stop before it
        downloads them in its place."""
        return {info_hash: saved["folder"] for info_hash, saved in self.saved(self.torrents_path).items()
                if saved["folder"] and not drives.available(saved["folder"])}

    def waiting(self, running):
        """Saved downloads that Torrest has not loaded, by info hash: the held ones, and all of them when Torrest is not
        running."""
        found = self.held()
        if not running:
            found.update(self.saved(self.torrents_path))
        return found

    def forget(self, info_hash):
        """Take a held download, or a saved one while Torrest is stopped, off the list. Its files stay."""
        for path in (self.held_path, self.torrents_path):
            for extension in (".torrent", ".fastresume", ".magnet"):
                try:
                    os.remove(os.path.join(path, info_hash + extension))
                except FileNotFoundError:
                    pass

    # API

    def request(self, method, path, query=None, body=None, timeout=10, content_type="application/json"):
        url = self.base + path + ("?" + urllib.parse.urlencode(query) if query else "")
        data = None
        if body is not None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(url, data=data, method=method)
        if data is not None:
            request.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                text = response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            try:
                message = json.loads(error.read().decode("utf-8")).get("error")
            except Exception:
                message = None
            raise EngineError(message or "HTTP %d" % error.code)
        except (urllib.error.URLError, OSError) as error:
            raise EngineError(str(getattr(error, "reason", error)))
        return json.loads(text) if text.strip() else None

    def configure(self, download_path, settings=None):
        """Set the download folder and other settings, keeping the rest as they are."""
        if not drives.available(download_path):
            raise FolderUnavailable(download_path)
        current = self.request("GET", "/settings")
        wanted = dict(current, download_path=download_path, torrents_path=self.torrents_path)
        wanted.update(settings or {})
        if wanted != current:
            self.request("PUT", "/settings", body=wanted)

    def add_magnet(self, uri, download_path, download=True):
        """Add a magnet link into download_path, and download all of its files unless download is False, for a torrent
        of which only picked files download. A magnet already added keeps its files as they are. Returns the info
        hash."""
        self.configure(download_path)
        return self.request("POST", "/add/magnet", {"uri": uri, "download": "true" if download else "false",
                                                    "ignore_duplicate": "true"})["info_hash"]

    def add_torrent_file(self, data, download_path):
        """Add the content of a .torrent file and download all of its files. Returns the info hash."""
        self.configure(download_path)
        boundary = "----easymovie%d" % int(time.time() * 1000)
        body = (("--%s\r\nContent-Disposition: form-data; name=\"torrent\"; filename=\"file.torrent\"\r\n"
                 "Content-Type: application/x-bittorrent\r\n\r\n" % boundary).encode("utf-8") + data +
                ("\r\n--%s--\r\n" % boundary).encode("utf-8"))
        return self.request("POST", "/add/torrent", {"download": "true", "ignore_duplicate": "true"}, body,
                            content_type="multipart/form-data; boundary=" + boundary)["info_hash"]

    def files(self, info_hash):
        """Files of a torrent, once its metadata arrived. Before that, Torrest answers with an error."""
        return self.request("GET", "/torrents/%s/files" % info_hash) or []

    def files_status(self, info_hash):
        """Files of a torrent with their status: total, total_done, progress, and priority, 0 for a stopped file.
        Empty before the metadata."""
        return self.request("GET", "/torrents/%s/files" % info_hash, {"status": "true"}) or []

    def apply_picks(self, info_hash, pick, files=None):
        """Download the picked files of a torrent that are not paused, and stop the others. files are its files with
        their status, when the caller has them. Returns False before the metadata, when there are no files yet."""
        if files is None:
            try:
                files = self.files_status(info_hash)
            except EngineError:
                files = []
        if not files:
            return False
        active = set(pick["files"]) - set(pick.get("paused", []))
        for item in files:
            wanted = item["id"] in active
            if wanted != ((item.get("status") or {}).get("priority", 0) > 0):
                self.request("PUT", "/torrents/%s/files/%s/%s" % (info_hash, item["id"], "download" if wanted else "stop"))
        return True

    def update_settings(self, values):
        """Change some settings, keeping the others as they are."""
        current = self.request("GET", "/settings")
        wanted = dict(current, **values)
        if wanted != current:
            self.request("PUT", "/settings", body=wanted)

    def added(self, info_hash):
        """When a download was added, as told by the file Torrest saved for it then: its .torrent file, or for a magnet
        link, its .magnet file until the metadata arrives. 0 when there is none."""
        for folder in (self.torrents_path, self.held_path):
            for extension in (".torrent", ".magnet"):
                try:
                    return os.stat(os.path.join(folder, info_hash + extension)).st_mtime
                except OSError:
                    pass
        return 0

    def torrents(self):
        """Torrents with their status, newest first as Torrest lists them."""
        return self.request("GET", "/torrents", {"status": "true"}) or []

    def pause(self, info_hash):
        self.request("PUT", "/torrents/%s/pause" % info_hash)

    def resume(self, info_hash):
        self.request("PUT", "/torrents/%s/resume" % info_hash)

    def all_paused(self):
        """Whether Torrest holds all of its downloads at once, as pause_all leaves it."""
        return bool((self.request("GET", "/status") or {}).get("is_paused"))

    def pause_all(self, pause):
        """Hold all of the downloads at once, closing their connections, or let them go on. A download that was
        paused by itself stays paused when the others go on."""
        self.request("PUT", "/pause" if pause else "/resume")

    def remove(self, info_hash, delete_files):
        self.request("DELETE", "/torrents/%s" % info_hash, {"delete": "true" if delete_files else "false"})


def state_of(status):
    """A short state name for a torrent status: metadata, checking, paused, finished, queued or downloading. A torrent
    paused by Easy Movie to wait its turn is paused here too, see priority.py."""
    if status.get("paused"):
        return "paused"
    state = status.get("state")
    if state == QUEUED_STATE and status.get("progress", 0) < 100:
        return "queued"
    if not status.get("has_metadata") or state == METADATA_STATE:
        return "metadata"
    if state in CHECKING_STATES:
        return "checking"
    if state in FINISHED_STATES or status.get("progress", 0) >= 100:
        return "finished"
    return "downloading"


def remaining_seconds(status):
    rate = status.get("download_rate", 0)
    left = status.get("total_wanted", 0) - status.get("total_wanted_done", 0)
    return int(left / rate) if rate > 0 and left > 0 else 0
