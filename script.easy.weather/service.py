"""Keeps the weather of the home screen of the Monteiro skin: fetches the forecast of the place every 30 minutes, tries
again soon when the internet fails, and every minute shows the weather of the hour from the last forecast, even one
that could not be updated. The skin reads it from the window properties EasyWeather.* of the home screen."""

import time

import xbmc

from resources.lib import kodi, store, weather

TICK_SECONDS = 60
# Kodi starts the services before the network is up.
START_SECONDS = 10


def main():
    monitor = xbmc.Monitor()
    if monitor.waitForAbort(START_SECONDS):
        return
    failures, last_try, last_place = 0, 0, None
    while not monitor.abortRequested():
        place, _ = kodi.current_place()
        unit_set = kodi.units()
        if not store.same_coordinates(place, last_place):
            # A new place is fetched at once.
            failures, last_place = 0, place
        saved = store.saved_forecast(kodi.PROFILE, place, unit_set) if place else None
        due = last_try + weather.retry_delay(failures) if failures else 0
        # A forecast kept by an older version, without the details of the days, is fetched again at once.
        fresh = store.is_fresh(saved) and weather.is_complete(saved["data"])
        if place and not fresh and time.time() >= due:
            last_try = time.time()
            try:
                saved = kodi.update(place, unit_set, monitor.waitForAbort)
                failures = 0
            except weather.FetchError as error:
                failures += 1
                kodi.log("could not update the weather (%d in a row): %s" % (failures, error), xbmc.LOGWARNING)
        kodi.publish(saved)
        wait = TICK_SECONDS
        if place and failures:
            wait = max(5, min(wait, last_try + weather.retry_delay(failures) - time.time()))
        if monitor.waitForAbort(wait):
            break
    kodi.publish(None)


main()
