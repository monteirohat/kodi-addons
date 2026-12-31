"""Background service that opens Easy Movie from the Movies and TV shows entries of the main menu.

It also runs the torrent engine: unfinished downloads resume when Kodi starts, and the engine stops with Kodi. When the
drive of a download folder goes away, the downloads there wait for it, and go on when it returns. It keeps the files
picked from torrents, as episodes of a season pack, downloading alone once their metadata arrives. It downloads the
direct links of the catalog, so they go on after Easy Movie closes. And it follows the order of the downloads: the first
ones download, as many at the same time as the setting says, and the others wait their turn, see priority.py.

While Easy Channel is open, the torrents pause, since their many connections can leave a live channel waiting for its
video on a home router. They go on when it closes. And it turns off Sync playback to display when the speed button of
Easy Movie left it on, see sync_display.
"""

import os
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib import direct, drives, priority, torrents


ADDON_ID = "script.m3u.movies"
RUNNING_PROPERTY = ADDON_ID + ".running"
# The id of the full window of Easy Movie that is on top, so a second start shows it again rather than opening another.
WINDOW_PROPERTY = ADDON_ID + ".window"
# The screen a second start asks Easy Movie to open while it is open, as for the AI assistant. See gui.run.
OPEN_PROPERTY = ADDON_ID + ".open"
# When Easy Movie, opening, last waited for a dialog to close or asked Kodi for its main window, by time.monotonic, so a
# second start tells one still opening from one whose window Kodi never showed. See gui.show_again.
OPENING_PROPERTY = ADDON_ID + ".opening"
# Estuary's main menu is container 9000. Its Movies and TV shows entries have the ids movies and tvshows.
MENU_ENTRY = "Container(9000).ListItem.Property(id)"
# With an empty library, these entries open the video sources. Kodi's own library is left alone.
ENTRIES = {
    "movies": ("movies_menu", "Window.IsActive(videos) + !Library.HasContent(movies)", "RunAddon(" + ADDON_ID + ")"),
    "tvshows": ("series_menu", "Window.IsActive(videos) + !Library.HasContent(tvshows)", "RunScript(" + ADDON_ID + ",series)"),
}
POLL_SECONDS = 0.2
# The videos screen counts as opened from the menu only when it appears this soon after leaving it.
MENU_SECONDS = 3
# Seconds between checks of the drives of the download folders. The files picked from torrents are checked every few
# of them.
CHECK_SECONDS = 5
PICKS_EVERY = 3
# Easy Channel sets this property of the home window to "open" while it is on screen. See its tv_menu.py.
TV_PROPERTY = "script.m3u.channels.running"
# Seconds between checks for Sync playback to display left on by the speed button, and the seconds without video after
# which it is turned off. See sync_display.
SYNC_CHECK_SECONDS, SYNC_IDLE_SECONDS = 10, 60


class Monitor(xbmc.Monitor):
    def __init__(self):
        super().__init__()
        self.read_settings()

    def onSettingsChanged(self):
        self.read_settings()

    def read_settings(self):
        addon = xbmcaddon.Addon(ADDON_ID)
        self.enabled = {setting: addon.getSettingBool(setting) for setting, _, _ in ENTRIES.values()}


def downloads_engine():
    addon = xbmcaddon.Addon(ADDON_ID)
    return torrents.Engine(addon.getAddonInfo("path"),
                           os.path.join(xbmcvfs.translatePath(addon.getAddonInfo("profile")), "torrest"),
                           android=xbmc.getCondVisibility("System.Platform.Android"))


def notify(addon, string_id, *arguments):
    xbmcgui.Dialog().notification("Easy Movie", addon.getLocalizedString(string_id).format(*arguments),
                                  addon.getAddonInfo("icon"), 6000)


def stop_downloads():
    """Stop the engine, whoever started it, so the downloads are saved before Kodi quits."""
    downloads_engine().stop()


def tv_open():
    """Whether Easy Channel is on screen."""
    return xbmcgui.Window(10000).getProperty(TV_PROPERTY) == "open"


def pause_for_tv(engine, pause):
    """Hold all of the torrents while Easy Channel is open, and let them go on when it closes. The engine is asked
    each time, so one started meanwhile is held too, and one left held, as by a service that was restarted, goes on."""
    if engine.all_paused() != pause:
        engine.pause_all(pause)


def slots(addon):
    """How many downloads download at the same time, from the settings."""
    return min(max(addon.getSettingInt(priority.SLOTS_SETTING), priority.MIN_SLOTS), priority.MAX_SLOTS)


def engine_settings(addon):
    """Torrest settings from the add-on settings, as downloads.engine_settings gives them."""
    return {"max_upload_rate": max(addon.getSettingInt("upload_limit"), 0) * 1024,
            "active_downloads_limit": slots(addon) + priority.SLOW_EXTRA}


def follow_order(queue, engine, running, watching_tv):
    """Pause and resume the torrents by the order of the downloads, and choose the direct link whose turn it is. While
    Easy Channel holds the torrents, they are left as they are."""
    addon = xbmcaddon.Addon(ADDON_ID)
    folder = addon.getSetting("download_folder")
    free = drives.free_space(folder) if folder and drives.available(folder) else None
    try:
        queue.step(engine, running, slots(addon), free, all_paused=watching_tv)
    except torrents.EngineError as error:
        xbmc.log("Easy Movie: could not follow the order of the downloads: %s" % error, xbmc.LOGINFO)


def downloads(queue):
    """Run the torrent engine along with Kodi.

    Unfinished downloads resume when Kodi starts. When the drive of a download folder goes away, the engine starts
    again without the downloads there, which Torrest would otherwise go on with in the memory of the device, and when it
    returns, again with them. Easy Movie may have started the engine on another folder meanwhile. The files picked from
    torrents download alone as their metadata arrives, after Easy Movie closed. See torrents.read_picks. The order of the
    downloads is followed at each check, and at once when Easy Movie asks for it with QUEUE_PROPERTY."""
    addon = xbmcaddon.Addon(ADDON_ID)
    picks_path = os.path.join(xbmcvfs.translatePath(addon.getAddonInfo("profile")), "picks.json")
    engine = downloads_engine()
    monitor = xbmc.Monitor()
    home = xbmcgui.Window(10000)
    # The engine should run as soon as the download folder can take files.
    wanted = addon.getSettingBool("resume_downloads") and bool(engine.saved(engine.torrents_path) or engine.held())
    # Downloads whose files could not be moved, which do not start the engine again.
    stuck = set()
    # The folder that a notification said is gone, until the downloads go on.
    told = None
    checks = 0
    while not monitor.abortRequested():
        watching_tv = tv_open()
        asked = home.getProperty(priority.QUEUE_PROPERTY)
        try:
            running = engine.running()
            if running:
                wanted = False
            lost, ready = engine.lost(), engine.ready()
            if running and (set(lost) - stuck or set(ready) - stuck):
                # Started again, the engine loads the downloads whose folder is there, and only those.
                engine.stop()
                running, wanted = False, True
                if set(lost) - stuck:
                    told = sorted(set(lost.values()))[0]
                    notify(addon, 30389, told)
            if wanted and not running:
                addon = xbmcaddon.Addon(ADDON_ID)
                folder = addon.getSetting("download_folder")
                if not folder:
                    wanted = False
                elif not drives.available(folder):
                    if told != folder:
                        told = folder
                        notify(addon, 30389, folder)
                else:
                    wanted = False
                    try:
                        engine.start(folder, engine_settings(addon))
                    except torrents.FolderUnavailable:
                        wanted = True
                    except torrents.EngineError as error:
                        xbmc.log("Easy Movie: could not start the downloads: %s" % error, xbmc.LOGWARNING)
                    else:
                        running = True
                        stuck = set(engine.lost()) | set(engine.ready())
                        # Said once all of the downloads that waited go on.
                        if (told or set(ready) - stuck) and not engine.held():
                            notify(addon, 30390)
                        told = None
            if running:
                pause_for_tv(engine, watching_tv)
            if running and checks % PICKS_EVERY == 0:
                apply_picks(engine, picks_path)
            follow_order(queue, engine, running, watching_tv)
        except Exception as error:
            xbmc.log("Easy Movie: downloads check failed: %s" % error, xbmc.LOGWARNING)
        checks += 1
        # Easy Channel opening or closing, and a change of the order, are acted on within a second, not at the next check.
        waited = 0
        while waited < CHECK_SECONDS and tv_open() == watching_tv and home.getProperty(priority.QUEUE_PROPERTY) == asked:
            if monitor.waitForAbort(1):
                return
            waited += 1


def apply_picks(engine, path):
    """Download the files picked from torrents and stop the others."""
    for info_hash, pick in torrents.read_picks(path).items():
        try:
            engine.apply_picks(info_hash, pick)
        except torrents.EngineError as error:
            xbmc.log("Easy Movie: could not apply the files picked from %s: %s" % (info_hash, error), xbmc.LOGWARNING)


def direct_downloads(queue):
    """Download the queued direct links, one at a time, each when its turn comes in the order, until Kodi quits."""
    addon = xbmcaddon.Addon(ADDON_ID)
    monitor = xbmc.Monitor()
    runner = direct.Runner(os.path.join(xbmcvfs.translatePath(addon.getAddonInfo("profile")), "direct"), monitor.abortRequested,
                           queue.chosen)
    while not monitor.abortRequested():
        try:
            busy = runner.step()
        except Exception as error:
            xbmc.log("Easy Movie: direct download failed: %s" % error, xbmc.LOGWARNING)
            busy = False
        if not busy and monitor.waitForAbort(2):
            break


def sync_display():
    """Turn off Sync playback to display when the speed button of Easy Movie left it on, as when Kodi or Easy Movie
    stopped before the end of the playback: when Kodi starts, and after a minute without video."""
    # Not at the top, as the playback controls are not needed for the rest of the service.
    from resources.lib import controls
    monitor = xbmc.Monitor()
    controls.restore_leftover()
    idle = 0
    while not monitor.waitForAbort(SYNC_CHECK_SECONDS):
        idle = 0 if xbmc.getCondVisibility("Player.HasVideo") else idle + SYNC_CHECK_SECONDS
        if idle >= SYNC_IDLE_SECONDS:
            controls.restore_leftover()


def run():
    profile = xbmcvfs.translatePath(xbmcaddon.Addon(ADDON_ID).getAddonInfo("profile"))
    # Shared by the threads of the torrents and of the direct links, which take turns in the same order.
    queue = priority.Queue(os.path.join(profile, "priority.json"), os.path.join(profile, "direct"))
    threading.Thread(target=downloads, args=(queue,), daemon=True).start()
    threading.Thread(target=direct_downloads, args=(queue,), daemon=True).start()
    threading.Thread(target=sync_display, daemon=True).start()
    try:
        watch_menu()
    finally:
        stop_downloads()


def watch_menu():
    monitor = Monitor()
    home = xbmcgui.Window(10000)
    menu_entry, seen = "", 0
    while not monitor.waitForAbort(POLL_SECONDS):
        if home.getProperty(RUNNING_PROPERTY):
            continue
        if xbmc.getCondVisibility("Window.IsActive(home) + !System.HasActiveModalDialog"):
            menu_entry, seen = xbmc.getInfoLabel(MENU_ENTRY), time.time()
            continue
        if menu_entry not in ENTRIES or time.time() - seen > MENU_SECONDS:
            continue
        setting, screen, command = ENTRIES[menu_entry]
        if not monitor.enabled[setting] or not xbmc.getCondVisibility(screen):
            continue
        menu_entry = ""
        xbmc.executebuiltin("ActivateWindow(home)")
        home.setProperty(RUNNING_PROPERTY, "starting")
        xbmc.executebuiltin(command)
        # Wait until the add-on has taken over, so the same screen is not handled twice.
        for _ in range(50):
            if monitor.waitForAbort(0.2) or home.getProperty(RUNNING_PROPERTY) == "open":
                break
        if home.getProperty(RUNNING_PROPERTY) == "starting":
            home.clearProperty(RUNNING_PROPERTY)
