"""The devices Easy Network knows, in devices.json of its profile folder, shared by the window, the service and the AI
assistant:

    {"version": 1, "scans": number of scans of the whole network, "first_scan": time, "last_scan": time,
     "network": the network of the last scan, see discovery.network,
     "devices": {key: device}}

A device is kept by its hardware address, or by "ip:<address>" when it has none, with the time it was first and last
seen, its last address, its names by source, the name the user gave, its maker, kind, model, services and what told
them, whether the user knows it, and whether its notice was given. A device that leaves the network stays, offline,
until the user forgets it.

A change reads the file, changes it and writes it back while holding a lock, so the window, the service and the
assistant, which run apart, do not undo each other's changes. The file is written next to its place and then moved
over it in one step.

Does not import Kodi modules, so it can be tested with a regular Python 3 interpreter.
"""

import contextlib
import copy
import json
import os
import threading
import time

from resources.lib import discovery

try:
    import fcntl
except ImportError:
    fcntl = None

FILE = "devices.json"
LOCK = "devices.lock"
# Held while a scan runs, so a second one waits for it instead.
SCAN_LOCK = "scan.lock"
VERSION = 1
FILTERS = ("all", "online", "new", "offline")
_thread_lock = threading.RLock()


def empty():
    return {"version": VERSION, "scans": 0, "first_scan": None, "last_scan": None, "network": {}, "devices": {}}


def load(folder):
    try:
        with open(os.path.join(folder, FILE), encoding="utf-8") as source:
            data = json.load(source)
    except (OSError, ValueError):
        return empty()
    if not isinstance(data, dict) or not isinstance(data.get("devices"), dict):
        return empty()
    base = empty()
    base.update(data)
    base["devices"] = {key: device for key, device in data["devices"].items() if isinstance(device, dict)}
    return base


def save(folder, data):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, FILE)
    temporary = "%s.%d.%d.tmp" % (path, os.getpid(), threading.get_ident())
    with open(temporary, "w", encoding="utf-8") as output:
        json.dump(data, output, ensure_ascii=False, separators=(",", ":"))
    os.replace(temporary, path)


@contextlib.contextmanager
def locked(folder, name=LOCK, wait=True):
    """Hold a lock of the profile folder, shared with the other processes of Easy Network. With wait False, yields
    False at once when another holds it."""
    os.makedirs(folder, exist_ok=True)
    with _thread_lock if wait else contextlib.nullcontext():
        if fcntl is None:
            yield True
            return
        with open(os.path.join(folder, name), "a") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            except OSError:
                yield False
                return
            try:
                yield True
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)


def update(folder, change):
    """Read the data, change(data) it, and write it back, under the lock. Returns (data, what change returned)."""
    with locked(folder):
        data = load(folder)
        value = change(data)
        save(folder, data)
        return data, value


# Devices ----------------------------------------------------------------------------------------------------------------

def key_of(device):
    return device["mac"] if device.get("mac") else "ip:" + device["ip"]


def new_device(found, now):
    return {"mac": found.get("mac"), "ip": found["ip"], "first_seen": now, "last_seen": now, "online": True,
            "names": {}, "user_name": None, "vendor": None, "private": False, "kind": "unknown", "model": None,
            "mdns_types": [], "ssdp": {}, "ports": [], "latency": None, "known": False, "notified": False,
            "self": False, "gateway": False}


def merge(data, result, now=None, announce=True, final=True):
    """Add a scan to the data. Returns the keys of the devices seen for the first time.

    A device seen for the first time is new until the user marks it as known, but this device and the router, which are
    known at once. Its notice is due with announce, and never for the devices of the first scan, which the user reviews
    in the list. A light scan keeps the ports found before. When the scan looked at the whole network and is final, the
    devices it did not see go offline and the scan counts; a partial result, as while a scan runs, only adds."""
    now = time.time() if now is None else now
    devices = data.setdefault("devices", {})
    first_scan = not data.get("scans")
    whole = not result.get("only")
    seen, new = set(), []
    for found in result["devices"]:
        key = key_of(found)
        by_address = "ip:" + found["ip"]
        if found.get("mac") and by_address in devices and key not in devices:
            # Kept by its address until its hardware address was known.
            devices[key] = devices.pop(by_address)
        device = devices.get(key)
        if device is None:
            device = devices[key] = new_device(found, now)
            device["known"] = bool(found.get("self") or found.get("gateway"))
            device["notified"] = device["known"] or first_scan or not announce
            new.append(key)
        for name, value in found.get("names", {}).items():
            if value:
                device["names"][name] = value
        device.update(mac=found.get("mac") or device.get("mac"), ip=found["ip"], last_seen=now, online=True,
                      self=bool(found.get("self")), gateway=bool(found.get("gateway")))
        device["private"] = bool(device["mac"]) and discovery.is_private(device["mac"])
        device["vendor"] = found.get("vendor") or device.get("vendor")
        device["model"] = found.get("model") or device.get("model")
        if found.get("mdns_types"):
            device["mdns_types"] = sorted(set(found["mdns_types"]) | set(device.get("mdns_types") or ()))
        if found.get("ssdp"):
            device["ssdp"] = found["ssdp"]
        if not result.get("light") and final:
            device["ports"] = list(found.get("ports") or [])
        if found.get("latency") is not None:
            device["latency"] = found["latency"]
        elif final:
            device["latency"] = None
        device["kind"] = discovery.classify(device)
        seen.add(key)
    if whole and final:
        for key, device in devices.items():
            if key not in seen:
                device["online"] = False
        data["scans"] = data.get("scans", 0) + 1
        data["first_scan"] = data.get("first_scan") or now
        data["last_scan"] = now
        data["light"] = bool(result.get("light"))
        data["network"] = dict(result.get("network") or {})
    return new


def preview(data, result):
    """The data with a partial result, as while a scan runs, without changing data."""
    view = copy.deepcopy(data)
    merge(view, result, announce=False, final=False)
    return view


def rename(data, key, name):
    if key in data["devices"]:
        device = data["devices"][key]
        device["user_name"] = (name or "").strip()[:60] or None
        device["kind"] = discovery.classify(device)


def set_known(data, key, known):
    if key in data["devices"]:
        data["devices"][key]["known"] = bool(known)
        data["devices"][key]["notified"] = True


def mark_all_known(data):
    for device in data["devices"].values():
        device["known"] = device["notified"] = True


def forget(data, key):
    data["devices"].pop(key, None)


def due_notices(data):
    """The keys of the devices whose notice is due, oldest first."""
    due = [(device.get("first_seen", 0), key) for key, device in data["devices"].items()
           if not device.get("known") and not device.get("notified")]
    return [key for _, key in sorted(due)]


def mark_notified(data, keys):
    for key in keys:
        if key in data["devices"]:
            data["devices"][key]["notified"] = True


# Views ------------------------------------------------------------------------------------------------------------------

def is_new(device):
    return not device.get("known")


def matches(device, which):
    if which == "online":
        return bool(device.get("online"))
    if which == "new":
        return is_new(device)
    if which == "offline":
        return not device.get("online")
    return True


def counts(data):
    devices = data["devices"].values()
    return {which: sum(1 for device in devices if matches(device, which)) for which in FILTERS}


def address_key(address):
    try:
        return tuple(int(part) for part in address.split("."))
    except (ValueError, AttributeError):
        return (999,)


def ordered(data, which="all"):
    """[(key, device)] of a filter: online first, this device and the router at the top, then by address; offline by
    the time they were last seen, the latest first."""
    found = [(key, device) for key, device in data["devices"].items() if matches(device, which)]

    def order(pair):
        device = pair[1]
        if device.get("online"):
            return (0, 0 if device.get("self") else 1 if device.get("gateway") else 2, address_key(device.get("ip")))
        return (1, -device.get("last_seen", 0), address_key(device.get("ip")))

    return sorted(found, key=order)


def find(data, wanted):
    """The keys of the devices a text names: an address, a hardware address, or a part of a name. An exact match of a
    name or address wins over a part of a name."""
    text = discovery.plain(wanted or "").strip()
    if not text:
        return []
    exact, partial = [], []
    for key, device in ordered(data):
        names = [discovery.plain(name) for name in [device.get("user_name"), discovery.best_name(device),
                                                    device.get("vendor")] if name]
        if text in (device.get("ip"), (device.get("mac") or "").lower()) or text in names:
            exact.append(key)
        elif any(text in name for name in names):
            partial.append(key)
    return exact or partial
