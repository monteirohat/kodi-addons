"""Downloads of direct links, the sources of the catalog that play without a torrent.

The background service downloads them, so they go on after Easy Movie closes. Each download is a folder of small
files in the jobs folder, each with one writer, so the window and the service never write the same file:

- job.json, written once by the window: the link, its headers, the file to save and the title of the catalog.
- status.json, written by the service: state, bytes done and total, speed and an error message.
- request.json, written by the window: pause, resume or remove, which the service reads and deletes.

Does not import Kodi modules, so it can be tested with a regular Python 3 interpreter.
"""

import errno
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.request
import uuid
from urllib.parse import unquote, urlsplit

from resources.lib import drives

CHUNK = 512 * 1024
# How often the service writes the progress of a download.
STATUS_SECONDS = 1
# Some servers take half a minute or more to send the first bytes of a video.
TIMEOUT = 90
# A download whose server does not answer, or whose connection drops, tries again from where it stopped after these
# pauses, and fails when the last one did not help either.
RETRY_SECONDS = (30, 60, 120, 240, 480)
# What Runner.chosen gives before the order of the downloads is followed: any job may download, the oldest first.
ANY = "*"
VIDEO_EXTENSIONS = (".mkv", ".mp4", ".m4v", ".avi", ".mov", ".webm", ".ts", ".wmv", ".mpg", ".mpeg")
TYPES = {"video/mp4": ".mp4", "video/x-matroska": ".mkv", "video/webm": ".webm", "video/x-msvideo": ".avi",
         "video/quicktime": ".mov", "video/mp2t": ".ts"}
INVALID = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')


def can_download(url):
    """A stream of segments, as an HLS playlist, is not one file, so it cannot be saved."""
    return not urlsplit(url).path.lower().endswith((".m3u8", ".m3u", ".mpd"))


def safe_name(name):
    return re.sub(r"\s+", " ", INVALID.sub(" ", name)).strip(" .") or "video"


def extension_of(url, content_type=""):
    path = unquote(urlsplit(url).path).lower()
    for extension in VIDEO_EXTENSIONS:
        if path.endswith(extension):
            return extension
    return TYPES.get(content_type.split(";")[0].strip().lower(), ".mp4")


def target_name(origin, url, fallback):
    """The file name of a download: "Series S01E02.mkv" for an episode, "Movie (1999).mp4" for a movie."""
    extension = extension_of(url)
    if origin and origin.get("kind") == "series" and origin.get("episode"):
        name = "%s S%02dE%02d" % (origin["name"], origin.get("season") or 1, origin["episode"])
        return safe_name(origin["name"]), safe_name(name) + extension
    if origin and origin.get("name"):
        name = "%s (%s)" % (origin["name"], origin["year"]) if origin.get("year") else origin["name"]
        return "", safe_name(name) + extension
    return "", safe_name(fallback) + extension


class Incomplete(Exception):
    """The server closed the connection before the end of the video."""

    def __str__(self):
        return "incomplete"


def may_pass(error):
    """Whether a download error may pass by itself, as no answer, a dropped connection or a busy server. A link that is
    gone or refused, and a drive that is full or read only, do not."""
    if isinstance(error, urllib.error.HTTPError):
        return error.code in (408, 425, 429) or error.code >= 500
    if isinstance(error, OSError) and error.errno in (errno.ENOSPC, errno.EROFS, errno.EACCES, errno.EPERM):
        return False
    return isinstance(error, (OSError, http.client.HTTPException, Incomplete))


def read(path, default=None):
    try:
        with open(path, encoding="utf-8") as source:
            return json.load(source)
    except (OSError, ValueError):
        return default


def write(path, value):
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as target:
        json.dump(value, target, ensure_ascii=False)
    os.replace(temporary, path)


def add(jobs_folder, url, headers, path, title):
    """Queue a download. Returns its id."""
    job_id = time.strftime("%Y%m%d%H%M%S") + "-" + uuid.uuid4().hex[:6]
    folder = os.path.join(jobs_folder, job_id)
    os.makedirs(folder, exist_ok=True)
    write(os.path.join(folder, "job.json"), {"url": url, "headers": headers or {}, "path": path, "title": title,
                                             "added": time.time()})
    return job_id


def request(jobs_folder, job_id, action):
    """Ask the service to pause, resume or remove a download. remove_files also deletes what was downloaded."""
    write(os.path.join(jobs_folder, job_id, "request.json"), {"action": action})


def jobs(jobs_folder):
    """Downloads, newest first, each with its job and status: [{"id", "title", "path", "state", "done", "total", "rate",
    "error", "tries", "retry_at"}]. tries counts the failed tries in a row of a download that tries again at retry_at."""
    found = []
    try:
        names = sorted(os.listdir(jobs_folder), reverse=True)
    except OSError:
        return found
    for name in names:
        job = read(os.path.join(jobs_folder, name, "job.json"))
        if not job:
            continue
        status = read(os.path.join(jobs_folder, name, "status.json"), {})
        found.append(dict(job, id=name, state=status.get("state", "queued"), done=status.get("done", 0),
                          total=status.get("total", 0), rate=status.get("rate", 0), error=status.get("error", ""),
                          tries=status.get("tries", 0), retry_at=status.get("retry_at", 0)))
    return found


class Runner:
    """Downloads the queued jobs one at a time. step() runs one pass; the service calls it in a loop.

    chosen gives the id of the job whose turn it is in the order of the downloads, None when no direct link may
    download now, or ANY, see priority.Queue. A download whose turn passes to another one stops and waits, and goes on
    from where it stopped when its turn comes again, unless its server cannot go on from there: it then ends first,
    since stopping it would lose what was downloaded."""

    def __init__(self, jobs_folder, should_stop, chosen=None):
        self.jobs_folder = jobs_folder
        self.should_stop = should_stop
        self.chosen = chosen or (lambda: ANY)

    def folder(self, job_id):
        return os.path.join(self.jobs_folder, job_id)

    def status(self, job_id):
        return read(os.path.join(self.folder(job_id), "status.json"), {"state": "queued", "done": 0, "total": 0})

    def set_status(self, job_id, **values):
        status = self.status(job_id)
        status.update(values)
        write(os.path.join(self.folder(job_id), "status.json"), status)

    def take_request(self, job_id):
        path = os.path.join(self.folder(job_id), "request.json")
        found = read(path)
        if found is not None:
            try:
                os.remove(path)
            except OSError:
                pass
        return (found or {}).get("action")

    def handle_requests(self, busy=None):
        """Pause, resume or remove the downloads asked for, but the one with the id busy, which is downloading and
        handles its own requests."""
        for job in jobs(self.jobs_folder):
            if job["id"] == busy:
                continue
            action = self.take_request(job["id"])
            if action:
                self.apply(job, action)

    def apply(self, job, action):
        if action == "pause" and job["state"] in ("queued", "downloading"):
            self.set_status(job["id"], state="paused", rate=0)
        elif action == "resume" and job["state"] in ("paused", "failed"):
            self.set_status(job["id"], state="queued", error="", tries=0, retry_at=0)
        elif action in ("remove", "remove_files"):
            if action == "remove_files":
                for path in (job["path"], job["path"] + ".part"):
                    try:
                        os.remove(path)
                    except OSError:
                        pass
            elif job["state"] != "finished":
                # A download removed from the list before it ends leaves no half file behind.
                try:
                    os.remove(job["path"] + ".part")
                except OSError:
                    pass
            for name in ("job.json", "status.json", "request.json"):
                try:
                    os.remove(os.path.join(self.folder(job["id"]), name))
                except OSError:
                    pass
            try:
                os.rmdir(self.folder(job["id"]))
            except OSError:
                pass

    def failed(self, job_id, error, **values):
        """Count a failed try. An error that may pass queues the download again after a pause, to go on from where it
        stopped, until it failed RETRY_SECONDS times in a row. Then, as with any other error, the download fails."""
        tries = self.status(job_id).get("tries", 0)
        if may_pass(error) and tries < len(RETRY_SECONDS):
            self.set_status(job_id, state="queued", rate=0, error=str(error), tries=tries + 1,
                            retry_at=time.time() + RETRY_SECONDS[tries], **values)
        else:
            self.set_status(job_id, state="failed", rate=0, error=str(error), tries=0, retry_at=0, **values)

    def step(self):
        """Handle the requests, then download the queued job whose turn it is, if any, or the oldest one before the
        order is followed. Returns True when one was downloaded. A job whose folder is on a drive that is gone waits for
        it, so it does not download into the memory of the device, and one that failed a moment ago waits for its next
        try while the others download."""
        self.handle_requests()
        now = time.time()
        waiting = [job for job in reversed(jobs(self.jobs_folder)) if job["state"] in ("queued", "downloading")
                   and job["retry_at"] <= now and drives.mounted(job["path"])]
        chosen = self.chosen()
        if chosen != ANY:
            waiting = [job for job in waiting if job["id"] == chosen]
        if not waiting:
            return False
        self.download(waiting[0])
        return True

    def download(self, job):
        """Download a job into its file, continuing a part file left by an earlier run."""
        part = job["path"] + ".part"
        try:
            os.makedirs(os.path.dirname(job["path"]) or ".", exist_ok=True)
        except OSError as error:
            self.set_status(job["id"], state="failed", rate=0, error=str(error))
            return
        done = os.path.getsize(part) if os.path.exists(part) else 0
        headers = dict(job.get("headers") or {})
        headers.setdefault("User-Agent", "Mozilla/5.0")
        if done:
            headers["Range"] = "bytes=%d-" % done
        try:
            response = urllib.request.urlopen(urllib.request.Request(job["url"], headers=headers), timeout=TIMEOUT)
        except Exception as error:
            if done and "416" in str(error):
                # The part file already has the whole video.
                os.replace(part, job["path"])
                self.set_status(job["id"], state="finished", rate=0, tries=0, retry_at=0)
                return
            self.failed(job["id"], error)
            return
        with response:
            if done and response.status != 206:
                # The server sends the whole file again, so it starts over.
                done = 0
            length = int(response.headers.get("Content-Length") or 0)
            total = done + length if length else 0
            # Whether the server can go on from where a download stopped, so it can wait its turn.
            resumable = response.status == 206 or "bytes" in (response.headers.get("Accept-Ranges") or "").lower()
            self.set_status(job["id"], state="downloading", done=done, total=total, error="")
            last, window_bytes, window_start = time.time(), 0, time.time()
            try:
                with open(part, "ab" if done else "wb") as target:
                    while True:
                        data = response.read(CHUNK)
                        if not data:
                            break
                        target.write(data)
                        done += len(data)
                        window_bytes += len(data)
                        now = time.time()
                        if now - last >= STATUS_SECONDS:
                            rate = window_bytes / max(now - window_start, 0.001)
                            window_bytes, window_start, last = 0, now, now
                            # Bytes came in, so the failed tries before do not count any more.
                            self.set_status(job["id"], done=done, rate=rate, tries=0, retry_at=0)
                            action = self.take_request(job["id"])
                            if action:
                                self.set_status(job["id"], rate=0)
                                self.apply(dict(job, state="downloading"), action)
                                return
                            # The requests for the other downloads, as removing a finished one, apply at once too.
                            self.handle_requests(busy=job["id"])
                            if resumable and self.chosen() not in (ANY, job["id"]):
                                # Another download comes first now. This one waits its turn, and goes on from here.
                                self.set_status(job["id"], state="queued", done=done, rate=0)
                                return
                            if self.should_stop():
                                # Kodi quits: the part file stays, and the download continues next time.
                                self.set_status(job["id"], state="queued", rate=0)
                                return
            except Exception as error:
                if drives.mounted(job["path"]):
                    self.failed(job["id"], error, done=done)
                else:
                    # A drive unplugged in the middle leaves the download waiting for it, to go on when it returns.
                    self.set_status(job["id"], state="queued", done=done, rate=0, error="")
                return
        if total and done < total:
            self.failed(job["id"], Incomplete(), done=done)
            return
        os.replace(part, job["path"])
        self.set_status(job["id"], state="finished", done=done, total=total or done, rate=0, tries=0, retry_at=0)
