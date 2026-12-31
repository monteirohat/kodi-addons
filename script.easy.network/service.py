"""Looks at the network in the background, every 5, 10 or 30 minutes as set, and tells when a new device joins it.

While something plays, the scans are light, without trying the ports of the devices. A notice that is due while a video
plays waits until it stops. The devices of the very first scan get no notice: they show as new in the list, for the
user to review. The scans wait while the window of Easy Network is open, which scans itself.

Keeps the number of devices online for the home screen of the Monteiro skin, in the window property EasyNetwork.Online
of the home screen. It starts a while after Kodi, and a failure only waits for the next try."""

import time

import xbmc

from resources.lib import discovery, kodi, navigation, store

# Kodi and the network start first.
START_SECONDS = 90
TICK_SECONDS = 10
# A scan that failed, as without a network, is tried again after this.
RETRY_SECONDS = 120
# Names in one notice, at most.
NOTICE_NAMES = 3


def due(data, minutes, now):
    return bool(minutes) and now - (data.get("last_scan") or 0) >= minutes * 60


def scan(monitor):
    kodi.run_scan(stop=monitor.abortRequested, announce=kodi.notices_on())


def deliver():
    """Give the notices that are due, unless a video plays. With the notices off, they are only marked as given, so
    turning them on does not bring the old ones."""
    data = store.load(kodi.PROFILE)
    keys = store.due_notices(data)
    if not keys:
        return
    if kodi.notices_on():
        if kodi.video_playing():
            return
        names = [kodi.name_of(data["devices"][key]) for key in keys]
        if len(names) == 1:
            kodi.notify(kodi.text(30110, names[0]), 8)
        else:
            shown = ", ".join(names[:NOTICE_NAMES]) + (", …" if len(names) > NOTICE_NAMES else "")
            kodi.notify(kodi.text(30111, len(names), shown), 8)
    store.update(kodi.PROFILE, lambda data: store.mark_notified(data, keys))


def main():
    monitor = xbmc.Monitor()
    if monitor.waitForAbort(START_SECONDS):
        return
    failed = 0
    kodi.publish(store.load(kodi.PROFILE) if kodi.interval() else None)
    while not monitor.abortRequested():
        try:
            minutes = kodi.interval()
            data = store.load(kodi.PROFILE)
            now = time.time()
            if not minutes:
                kodi.publish(None)
            elif due(data, minutes, now) and now - failed >= RETRY_SECONDS and navigation.state() == "closed":
                # Until it works: any failure waits for the next try.
                failed = now
                try:
                    scan(monitor)
                    failed = 0
                except discovery.ScanError as error:
                    kodi.log("no search now: %s" % error)
            deliver()
        except Exception as error:
            kodi.log("service: %s" % error, xbmc.LOGWARNING)
        if monitor.waitForAbort(TICK_SECONDS):
            break
    kodi.publish(None)


main()
