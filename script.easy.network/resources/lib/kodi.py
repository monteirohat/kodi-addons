"""What the window, the service and the AI assistant of Easy Network share inside Kodi: the strings, the names, kinds
and services of the devices as they show, the formats of the times, the settings, whether something plays, running a
scan, and the number of devices online on the home screen of the Monteiro skin."""

import os
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import discovery, store

ADDON = xbmcaddon.Addon()
TITLE = ADDON.getAddonInfo("name")
PATH = ADDON.getAddonInfo("path")
MEDIA = os.path.join(PATH, "resources", "skins", "default", "media")
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
HOME_WINDOW = 10000
# The Monteiro skin shows the number of devices online next to Network on its home screen, from this property of the
# home window, as Window(Home).Property(EasyNetwork.Online). EasyNetwork.New has the number of new devices.
ONLINE_PROPERTY, NEW_PROPERTY = "EasyNetwork.Online", "EasyNetwork.New"
KIND_STRINGS = dict(zip(discovery.KINDS, range(30050, 30063)))
SERVICE_STRINGS = {"web": 30120, "files": 30121, "ssh": 30122, "airplay": 30123, "printer": 30124, "camera": 30125,
                   "cast": 30126, "kodi": 30127, "spotify": 30128, "homekit": 30129}
# A scan run elsewhere is waited for this long at most.
WAIT_SECONDS = 60


def text(string_id, *arguments):
    return ADDON.getLocalizedString(string_id).format(*arguments)


def log(message, level=xbmc.LOGINFO):
    xbmc.log("Easy Network: %s" % message, level)


# Devices as they show ---------------------------------------------------------------------------------------------------

def kind_name(kind):
    return text(KIND_STRINGS.get(kind, KIND_STRINGS["unknown"]))


def kind_icon(kind):
    return os.path.join(MEDIA, "kind-%s.png" % (kind if kind in KIND_STRINGS else "unknown"))


def maker(device):
    """The maker of a device, "Private address" for an address the device made up, or ""."""
    if device.get("private"):
        return text(30047)
    return device.get("vendor") or ""


def name_of(device):
    """The name of a device: its best name, else its maker, else its kind."""
    return discovery.best_name(device) or (device.get("vendor") if not device.get("private") else None) \
        or kind_name(device.get("kind"))


def detail(device):
    """The kind and the maker, as Camera · Intelbras."""
    return "  ·  ".join(part for part in (kind_name(device.get("kind")), maker(device)) if part)


def service_names(device):
    return [text(SERVICE_STRINGS[key]) for key in discovery.services(device) if key in SERVICE_STRINGS]


# Times --------------------------------------------------------------------------------------------------------------------

def hour_format():
    return xbmc.getRegion("time").replace(":%S", "")


def without_year(date_format):
    """A short date format of Kodi without its year, as %d/%m/%Y to %d/%m."""
    for year in ("%Y", "%y"):
        if date_format.startswith(year):
            return date_format[len(year):].lstrip(" ./-")
        if year in date_format:
            before, _, after = date_format.partition(year)
            return (before.rstrip(" ./-") + after).strip()
    return date_format


def when(seconds):
    """A moment by the clock of the device: the hour, and the date when it was not today."""
    if not seconds:
        return text(30015)
    moment = time.localtime(seconds)
    shown = time.strftime(hour_format(), moment)
    if moment[:3] != time.localtime()[:3]:
        shown = time.strftime(without_year(xbmc.getRegion("dateshort")), moment) + " " + shown
    return shown


def ago(seconds, now=None):
    """When a device was seen last, as Seen 3 h ago."""
    elapsed = max(0, (time.time() if now is None else now) - (seconds or 0))
    if elapsed < 120:
        return text(30041)
    if elapsed < 3600:
        return text(30042, int(elapsed // 60))
    if elapsed < 86400:
        return text(30043, int(elapsed // 3600))
    if elapsed < 2 * 86400:
        return text(30044)
    return text(30045, int(elapsed // 86400))


def status(device):
    return text(30040) if device.get("online") else ago(device.get("last_seen"))


# Settings and the player --------------------------------------------------------------------------------------------------

def interval():
    """Minutes between the scans of the service, 0 when it does not scan."""
    try:
        return max(0, xbmcaddon.Addon().getSettingInt("interval"))
    except (RuntimeError, TypeError, ValueError):
        return 10


def notices_on():
    try:
        return xbmcaddon.Addon().getSettingBool("notify")
    except (RuntimeError, TypeError):
        return True


def playing():
    """Whether something plays: the scans are light then, without the ports."""
    return xbmc.getCondVisibility("Player.HasMedia")


def video_playing():
    return xbmc.getCondVisibility("Player.HasVideo")


def notify(message, seconds=5):
    xbmcgui.Dialog().notification(TITLE, message, ADDON.getAddonInfo("icon"), seconds * 1000)


# Scans ------------------------------------------------------------------------------------------------------------------

def run_scan(light=None, only=None, progress=None, stop=None, announce=False, share=True):
    """Scan the network, or only the address only, add it to the devices and publish it. light is decided by what
    plays when None, and the ports are left as soon as something starts to play. Returns (data, result, keys of the new
    devices).

    Only one scan runs at a time among the window, the service and the assistant. When another runs, this waits for it:
    with share, its result is used, and (data, None, []) is returned; otherwise this scans after it."""
    stop = stop or (lambda: False)
    light = playing() if light is None else light
    deadline = time.time() + WAIT_SECONDS
    while True:
        with store.locked(PROFILE, store.SCAN_LOCK, wait=False) as mine:
            if mine:
                result = discovery.scan(light=light, only=only, progress=progress, stop=stop, quiet=playing)
                data, new = store.update(PROFILE, lambda data: store.merge(data, result, announce=announce))
                publish(data)
                return data, result, new
        if share:
            break
        if time.time() > deadline or stop():
            raise discovery.ScanError("another search is still running")
        time.sleep(0.5)
    while time.time() < deadline and not stop():
        with store.locked(PROFILE, store.SCAN_LOCK, wait=False) as free:
            if free:
                break
        time.sleep(0.5)
    data = store.load(PROFILE)
    publish(data)
    return data, None, []


def broadcast(data):
    return (data.get("network") or {}).get("broadcast")


def publish(data):
    """Show the number of devices online and new on the home screen of the Monteiro skin, or clear it without data."""
    home = xbmcgui.Window(HOME_WINDOW)
    if not data or not data.get("scans"):
        home.clearProperty(ONLINE_PROPERTY)
        home.clearProperty(NEW_PROPERTY)
        return
    counts = store.counts(data)
    home.setProperty(ONLINE_PROPERTY, str(counts["online"]))
    home.setProperty(NEW_PROPERTY, str(counts["new"]))
