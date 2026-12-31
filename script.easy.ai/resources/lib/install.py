"""Installing and updating the programs of the assistants, as their makers' installers do, by hand: those scripts need
bash, which LibreELEC has not (its bash is BusyBox). Each program is fetched from its maker, checked against the
checksum its maker publishes, and put where its maker's installer puts it, under ~/.local:

- Claude Code: the version of downloads.claude.ai/claude-code-releases/latest, its sha256 in the manifest of that
  version, run once with install from ~/.claude/downloads, which puts it in ~/.local/share/claude/versions and links
  ~/.local/bin/claude to it;
- Codex: the latest release of github.com/openai/codex, the archive of the program for this machine, with the sha256
  GitHub gives of it, as ~/.local/bin/codex, and its code mode host from the same release, through which it calls
  tools, as ~/.local/bin/codex-code-mode-host;
- Antigravity: the manifest of its updater for this machine, with the sha512 of the archive, as ~/.local/bin/agy, run
  once with install. It needs glibc, as LibreELEC has.

Free of Kodi imports.
"""

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import tarfile
import urllib.request

from resources.lib import agents


USER_AGENT = "EasyAI/1.1 (Kodi add-on)"
CLAUDE_BASE = "https://downloads.claude.ai/claude-code-releases"
CODEX_LATEST = "https://api.github.com/repos/openai/codex/releases/latest"
ANTIGRAVITY_BASE = "https://antigravity-cli-auto-updater-974169037036.us-central1.run.app"
CHUNK = 1 << 16
# Seconds a download may wait for the next piece, and the run of a program to set itself up.
NETWORK_SECONDS = 60
SETUP_SECONDS = 600
# Space a download needs, as times its size: the download, and the program where it is installed, and at least 1 GB.
SPACE_FACTOR = 2.5
MIN_SPACE = 1 << 30
DIGEST = re.compile(r"^[0-9a-f]{64,128}$")


class InstallError(Exception):
    """An install could not be done. The message is for the log; reason is a word for the TV: space, network,
    checksum, platform or setup."""

    def __init__(self, reason, detail=""):
        super().__init__("%s: %s" % (reason, detail) if detail else reason)
        self.reason = reason


class Cancelled(InstallError):
    def __init__(self):
        super().__init__("cancelled")


class Release:
    """What there is to install: a version, where it is, its checksum, its size when known, and the file to take
    from it when it is an archive."""

    def __init__(self, key, version, url, algorithm, digest, size=0, member=None):
        self.key, self.version, self.url, self.algorithm = key, version, url, algorithm
        self.digest, self.size, self.member = (digest or "").lower(), size or 0, member
        # Helpers from the same release, as (Release, name in ~/.local/bin).
        self.helpers = []


def machine():
    """The processor as the makers name it, arm64 or x64, or None for one they do not build for."""
    name = platform.machine().lower()
    if name in ("aarch64", "arm64"):
        return "arm64"
    if name in ("x86_64", "amd64"):
        return "x64"
    return None


def musl():
    """Whether the C library of the system is musl rather than glibc, as the makers' installers check it."""
    if os.path.exists("/lib/libc.musl-x86_64.so.1") or os.path.exists("/lib/libc.musl-aarch64.so.1"):
        return True
    library, _ = platform.libc_ver()
    return library not in ("glibc", "") and "musl" in library


def unsupported(key):
    """Why an assistant cannot be installed on this device, as a word, or empty."""
    if platform.system() != "Linux" or machine() is None:
        return "platform"
    if key == "antigravity" and musl():
        return "platform"
    return ""


def fetch(url, timeout=NETWORK_SECONDS):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, */*"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read(4 << 20)
    except OSError as error:
        raise InstallError("network", "%s: %s" % (url.split("?")[0], error))


def fetch_json(url):
    try:
        return json.loads(fetch(url).decode("utf-8"))
    except ValueError:
        raise InstallError("network", "%s gave no JSON" % url)


def latest(key):
    """The latest release of the program of an assistant for this device."""
    arch = machine()
    if unsupported(key):
        raise InstallError("platform", "%s %s" % (platform.system(), platform.machine()))
    if key == "claude":
        version = fetch(CLAUDE_BASE + "/latest").decode("utf-8", "replace").strip()
        if not re.match(r"^\d+\.\d+\.\d+", version) or len(version) > 40:
            raise InstallError("network", "unexpected version from downloads.claude.ai")
        manifest = fetch_json("%s/%s/manifest.json" % (CLAUDE_BASE, version))
        name = "linux-%s%s" % (arch, "-musl" if musl() else "")
        entry = agents.get(manifest, "platforms", name) or {}
        if not DIGEST.match(str(entry.get("checksum", ""))):
            raise InstallError("platform", "%s is not in the manifest" % name)
        return Release(key, version, "%s/%s/%s/claude" % (CLAUDE_BASE, version, name), "sha256", entry["checksum"],
                       entry.get("size") if isinstance(entry.get("size"), int) else 0)
    if key == "codex":
        release = fetch_json(CODEX_LATEST)
        version = agents.version_of(str(release.get("tag_name", "")))
        triple = "%s-unknown-linux-musl" % {"arm64": "aarch64", "x64": "x86_64"}[arch]
        asset = next((asset for asset in release.get("assets") or [] if asset.get("name") == "codex-%s.tar.gz" % triple), None)
        digest = str((asset or {}).get("digest") or "")
        if not version or not asset or not digest.startswith("sha256:"):
            raise InstallError("network", "no codex-%s.tar.gz with a digest in the latest release" % triple)
        found = Release(key, version, asset["browser_download_url"], "sha256", digest[len("sha256:"):],
                        asset.get("size") or 0, "codex-" + triple)
        for helper in agents.HELPERS.get(key, ()):
            name = "%s-%s" % (helper, triple)
            extra = next((asset for asset in release.get("assets") or [] if asset.get("name") == name + ".tar.gz"), None)
            digest = str((extra or {}).get("digest") or "")
            # A release without it has no code mode, as those before it.
            if extra and digest.startswith("sha256:"):
                found.helpers.append((Release(key, version, extra["browser_download_url"], "sha256",
                                              digest[len("sha256:"):], extra.get("size") or 0, name), helper))
        return found
    manifest = fetch_json("%s/manifests/linux_%s.json" % (ANTIGRAVITY_BASE, arch))
    url, digest = str(manifest.get("url", "")), str(manifest.get("sha512", "")).lower()
    if not url.startswith("https://") or not DIGEST.match(digest):
        raise InstallError("network", "the manifest of Antigravity has no address or checksum")
    return Release(key, str(manifest.get("version", "")), url, "sha512", digest, 0,
                   "antigravity" if ".tar.gz" in url else None)


def download(release, target, progress=lambda done, total: None, cancelled=lambda: False):
    """Fetch a release into target, checking its checksum as it comes. progress is told the bytes done and the
    total, 0 when unknown. A wrong checksum removes what was fetched."""
    os.makedirs(os.path.dirname(target), exist_ok=True)
    digest = hashlib.new(release.algorithm)
    request = urllib.request.Request(release.url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=NETWORK_SECONDS) as response, open(target, "wb") as output:
            total = int(response.headers.get("Content-Length") or 0) or release.size
            done = 0
            progress(0, total)
            while True:
                if cancelled():
                    raise Cancelled()
                piece = response.read(CHUNK)
                if not piece:
                    break
                output.write(piece)
                digest.update(piece)
                done += len(piece)
                progress(done, total)
    except InstallError:
        remove(target)
        raise
    except OSError as error:
        remove(target)
        raise InstallError("network", "%s: %s" % (release.url.split("?")[0], error))
    if digest.hexdigest() != release.digest:
        remove(target)
        raise InstallError("checksum", release.url.split("?")[0])


def remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def take(archive, member, target):
    """Write the one file member of a .tar.gz to target, executable, and nothing else of it."""
    temporary = target + ".new"
    try:
        with tarfile.open(archive, "r:gz") as tar:
            found = next((item for item in tar.getmembers()
                          if item.isfile() and os.path.basename(item.name) == member), None)
            if found is None:
                raise InstallError("setup", "%s is not in the archive" % member)
            source = tar.extractfile(found)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(temporary, "wb") as output:
                shutil.copyfileobj(source, output, CHUNK)
    except (OSError, tarfile.TarError) as error:
        remove(temporary)
        raise InstallError("setup", "the archive could not be read: %s" % error)
    os.chmod(temporary, 0o755)
    os.replace(temporary, target)


def setup(key, binary, folder, log):
    """Run a program once with install, as its maker's installer does: it sets itself up in ~/.local."""
    try:
        done = subprocess.run([binary, "install"], cwd=folder, env=agents.environment(key), stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=SETUP_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise InstallError("setup", "%s install: %s" % (os.path.basename(binary), error))
    if done.returncode != 0:
        last = [line for line in done.stdout.decode("utf-8", "replace").splitlines() if line.strip()][-1:]
        log("%s install ended with %d: %s" % (key, done.returncode, last[0][:200] if last else ""))
    return done.returncode


def install(key, progress=lambda phase, done, total: None, cancelled=lambda: False, log=lambda message: None,
            release=None):
    """Install, or update, the program of an assistant to its latest version. progress is told the phase
    (downloading, installing), the bytes done and the total. Returns the version installed."""
    release = release or latest(key)
    home = agents.home()
    # Codex and Antigravity are about 300 MB out of archives of 120 MB.
    needed = max((release.size + sum(helper.size for helper, _ in release.helpers)) * SPACE_FACTOR, MIN_SPACE)
    if shutil.disk_usage(home).free < needed:
        raise InstallError("space", "%d MB free" % (shutil.disk_usage(home).free >> 20))
    fetched = lambda done, total: progress("downloading", done, total)
    log("installing %s %s" % (key, release.version))
    if key == "claude":
        folder = os.path.join(home, ".claude", "downloads")
        name = release.url.rstrip("/").split("/")[-2]
        binary = os.path.join(folder, "claude-%s-%s" % (release.version, name))
        download(release, binary, fetched, cancelled)
        progress("installing", 0, 0)
        try:
            os.chmod(binary, 0o755)
            code = setup(key, binary, folder, log)
        finally:
            remove(binary)
        if code != 0:
            raise InstallError("setup", "claude install ended with %d" % code)
        keep_only(os.path.join(home, ".local", "share", "claude", "versions"), release.version)
    elif key == "codex":
        archive = os.path.join(home, ".cache", "easy-ai", "codex.tar.gz")
        download(release, archive, fetched, cancelled)
        progress("installing", 0, 0)
        try:
            take(archive, release.member, agents.program(key))
        finally:
            remove(archive)
        for helper, name in release.helpers:
            archive = os.path.join(home, ".cache", "easy-ai", name + ".tar.gz")
            download(helper, archive, fetched, cancelled)
            progress("installing", 0, 0)
            try:
                take(archive, helper.member, os.path.join(agents.bin_folder(), name))
            finally:
                remove(archive)
    else:
        staging = os.path.join(home, ".cache", "antigravity", "staging")
        archive = os.path.join(staging, "agy.tar.gz" if release.member else "agy")
        download(release, archive, fetched, cancelled)
        progress("installing", 0, 0)
        try:
            if release.member:
                take(archive, release.member, agents.program(key))
            else:
                os.chmod(archive, 0o755)
                os.replace(archive, agents.program(key))
        finally:
            remove(archive)
        # As its maker's installer, a failure to set up the shell is no failure.
        setup(key, agents.program(key), home, log)
    if not agents.installed(key):
        raise InstallError("setup", "%s is not there after the install" % agents.program(key))
    return release.version


def keep_only(folder, version):
    """Remove the versions of Claude Code other than the one installed, which take 350 MB each."""
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for name in names:
        if name != version and re.match(r"^\d+\.\d+\.\d+", name):
            path = os.path.join(folder, name)
            if os.path.isfile(path) and not os.path.islink(path):
                remove(path)


def installed_version(key, timeout=30):
    """The version of the program installed, or empty when it is not there or does not say."""
    if not agents.installed(key):
        return ""
    try:
        done = subprocess.run([agents.program(key), "--version"], env=agents.environment(key), stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, cwd=agents.home())
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return agents.version_of(done.stdout.decode("utf-8", "replace"))
