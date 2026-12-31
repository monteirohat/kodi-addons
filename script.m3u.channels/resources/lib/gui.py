"""TV guide style screen and the modal list manager. The screen also shows what the AI assistant asks for, see
navigation.py."""

import itertools
import os
import re
import threading
from urllib.parse import urlsplit

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import github, m3u, navigation, probe, renderer, storage, tv_menu
from resources.lib.watcher import Watcher


ADDON = storage.ADDON
TITLE = ADDON.getAddonInfo("name")
PATH = ADDON.getAddonInfo("path")
MEDIA = os.path.join(PATH, "resources", "skins", "default", "media")
ACTION_LEFT, ACTION_RIGHT, ACTION_UP, ACTION_DOWN = 1, 2, 3, 4
ACTION_BACK = (10, 92)
ACTION_STOP = 13
ACTION_CONTEXT_MENU = 117
ACTION_CHANNEL_UP, ACTION_CHANNEL_DOWN = 184, 185
# Keys that show the channel bar of the TV player: OK and Info. Right also moves to its favorite button.
# Other actions, such as the ones Kodi sends for built-in commands, leave the bar as it is.
BAR_ACTIONS = (7, 11)
# Buttons reached with Right on a channel row. An empty value means the row itself.
ROW_ACTIONS = ["", "favorite", "remove"]
TOOLBAR, GROUPS, CHANNELS, PREVIEW = 100, 200, 300, 500
# Positions of the groups made by Easy Channel at the top of the group list, in the order reload builds them, and
# of the first group of the lists, which come after them.
RECENT, FAVORITES, ALL_CHANNELS, LIST_GROUPS = 0, 1, 2, 3
PLAYER_KEYS, PLAYER_FAVORITE = 100, 101
GROUP_TITLE, GROUP_COUNT, CHANNELS_EMPTY = 401, 402, 403
MANAGER_LISTS, MANAGER_EMPTY = 100, 300
MANAGER_ADD, MANAGER_SETTINGS, MANAGER_CLOSE, MANAGER_GITHUB = 201, 202, 203, 204
# Above this many lists, a repository search first asks for a filter such as a country code.
FILTER_ABOVE = 30
# Delay before the channel column follows the highlighted group, so fast scrolling stays smooth.
FOLLOW_DELAY = 0.3
# TV player: seconds the channel bar stays on screen, and the pause after Up or Down before the channel opens,
# so holding the key skims through channels without opening each one.
BAR_SECONDS = 5
ZAP_DELAY = 0.8
# Requests the TV player shows itself, rather than the list, and the channel each of them moves to.
PLAYER_STEPS = {"next": 1, "previous": -1, "info": 0, "player": 0}
# Groups made by Easy Channel, as a request names them.
SPECIAL_GROUPS = {"recent": RECENT, "favorites": FAVORITES, "all": ALL_CHANNELS}

# Toolbar above the groups: icon, label and the MainWindow method it runs. Add new tools here.
TOOLS = [
    ("gear.png", 30061, "open_manager"),
    ("search.png", 30002, "search"),
    ("check.png", 30016, "check_group"),
    ("trash.png", 30001, "show_removed"),
]


def text(string_id, *arguments):
    return ADDON.getLocalizedString(string_id).format(*arguments)


def notify(message):
    xbmcgui.Dialog().notification(TITLE, message, ADDON.getAddonInfo("icon"), 4000)


def shown_groups(channel, names):
    """Groups of a channel as shown, with the names given to them, without repeats. An empty name is the group
    of channels without one."""
    shown = []
    for group in m3u.groups_of(channel):
        name = names.get(group, group)
        if name not in shown:
            shown.append(name)
    return shown


def busy(active):
    xbmc.executebuiltin("ActivateWindow(busydialognocancel)" if active else "Dialog.Close(busydialognocancel)")


def suggested_name(source):
    if source.lower().startswith(("http://", "https://")):
        parts = urlsplit(source)
        stem = os.path.splitext(os.path.basename(parts.path))[0]
        return parts.hostname + (" - " + stem if stem and stem.lower() not in ("get", "playlist", "index") else "")
    return os.path.splitext(os.path.basename(source.rstrip("/")))[0] or source


def add_list():
    """Ask for a list and add it. Returns True when a list was added."""
    dialog = xbmcgui.Dialog()
    choice = dialog.select(text(30006), [text(30004), text(30005)])
    if choice == 0:
        source = dialog.input(text(30007), "http://").strip()
        if not source.lower().startswith(("http://", "https://")) or len(source) < 12:
            return False
    elif choice == 1:
        source = dialog.browseSingle(1, text(30008), "files", ".m3u|.m3u8|.txt")
        if not source:
            return False
    else:
        return False
    default_name = suggested_name(source)
    name = dialog.input(text(30009), default_name).strip() or default_name
    busy(True)
    try:
        item, channels = storage.add_list(name, source)
    except Exception as error:
        busy(False)
        dialog.ok(TITLE, text(30011, error))
        return False
    busy(False)
    storage.update_list(item["id"], count=len(channels))
    notify(text(30010, name, len(channels)))
    return True


def export_list(item):
    removed = storage.get_removed()
    try:
        channels = storage.load_channels(item, ADDON.getSettingInt("refresh_hours"))
    except Exception as error:
        xbmcgui.Dialog().ok(TITLE, text(30011, error))
        return
    folder = xbmcgui.Dialog().browseSingle(3, text(30034), "files")
    if not folder:
        return
    file_name = re.sub(r'[\\/:*?"<>|]+', "_", item["name"]).strip() + ".m3u"
    path = folder.rstrip("/\\") + "/" + file_name
    output = xbmcvfs.File(path, "w")
    try:
        written = output.write(bytearray(m3u.write(
            [channel for channel in channels if channel["id"] not in removed]).encode("utf-8")))
    finally:
        output.close()
    xbmcgui.Dialog().ok(TITLE, text(30035 if written else 30047, path))


class MainWindow(xbmcgui.WindowXML):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.loaded = False
        self.all_entries = []
        self.groups = []
        self.group_names = {}
        self.entries = []
        self.shown_index = -1
        self.shown_name = None
        self.follow_timer = None
        # A group is built by one call at a time. A newer request stops an older one, see follow_group.
        self.show_lock = threading.Lock()
        self.follow_requests = itertools.count()
        self.follow_request = 0
        self.watcher = Watcher(self.on_failure, self.on_started)
        # TV player window while it is open.
        self.player = None
        # What to show once the lists are loaded, as the AI assistant asks. See run and handle.
        self.start_request = None
        # The windows of Easy Channel open over this one, the last on top, and a request to show once they closed.
        self.stack = []
        self.pending = None
        self.window_id = None

    def onInit(self):
        if self.window_id is None:
            self.window_id = xbmcgui.getCurrentWindowId()
        navigation.on_top(self.window_id)
        # Also called when returning from full screen video. Keep the current state then.
        if self.loaded:
            return
        self.loaded = True
        self.toolbar = self.getControl(TOOLBAR)
        self.group_list = self.getControl(GROUPS)
        self.channel_list = self.getControl(CHANNELS)
        tools = []
        for icon, label, _ in TOOLS:
            item = xbmcgui.ListItem(text(label))
            item.setArt({"icon": os.path.join(MEDIA, icon)})
            tools.append(item)
        self.toolbar.addItems(tools)
        self.reload()
        request, self.start_request = self.start_request, None
        if not storage.get_lists() and (request or {}).get("action") not in ("lists", "repositories"):
            self.open_manager()
        self.setFocusId(GROUPS)
        if request:
            self.handle(request, starting=True)
        # A request sent while Easy Channel was opening.
        self.take_request()

    # Data

    def reload(self):
        """Load every list again and rebuild the groups, keeping the current position."""
        position = self.channel_list.getSelectedPosition()
        removed = storage.get_removed()
        hours = ADDON.getSettingInt("refresh_hours")
        entries, failed = [], []
        busy(True)
        try:
            for item in storage.get_lists():
                try:
                    channels = storage.load_channels(item, hours)
                except Exception:
                    failed.append(item["name"])
                    continue
                visible = [channel for channel in channels if channel["id"] not in removed]
                if item.get("count") != len(visible):
                    storage.update_list(item["id"], count=len(visible))
                entries += [{"channel": channel, "list": item["id"], "list_name": item["name"]} for channel in visible]
        finally:
            busy(False)
        if failed:
            notify(text(30064, ", ".join(failed)))
        self.group_names = storage.get_group_names()
        groups = {}
        for entry in entries:
            for name in shown_groups(entry["channel"], self.group_names):
                groups.setdefault(name, []).append(entry)
        self.all_entries = entries
        # In the order of RECENT, FAVORITES and ALL_CHANNELS.
        self.groups = [(text(30118), self.recent_entries()), (text(30065), self.favorite_entries()), (text(30003), entries)]
        self.groups += [(name, members) for name, members in groups.items() if name]
        if "" in groups:
            self.groups.append((text(30043), groups[""]))
        self.group_list.reset()
        self.group_list.addItems([xbmcgui.ListItem(name, str(len(members))) for name, members in self.groups])
        names = [name for name, _ in self.groups]
        if self.shown_name in names:
            index = names.index(self.shown_name)
        else:
            index = FAVORITES if self.groups[FAVORITES][1] else ALL_CHANNELS
        self.group_list.selectItem(index)
        with self.show_lock:
            self.show_group(index, max(position, 0))

    # Requests of the AI assistant, and of a start while Easy Channel is open

    def take_request(self):
        """Show the request that waits. When another window of Easy Channel is over the list, the TV player shows the
        requests of the player itself; for the others, the windows over the list close, and the request shows once the
        list is back on top, see modal. Called by the Listener of navigation.py."""
        if not self.loaded:
            # onInit takes it once the lists are loaded.
            return
        request = navigation.take() or self.pending
        self.pending = None
        if not request:
            return
        if not self.stack:
            self.handle(request)
            return
        if self.stack[-1] is self.player and self.player.takes(request):
            self.player.handle(request)
            return
        # Kodi closes a full window by going back from the window on top, so the TV player has to be on top, and not
        # Kodi's own full screen player opened from it.
        if self.player and not navigation.to_front():
            xbmc.log("Easy Channel: a request was dropped, as the TV player cannot be shown", xbmc.LOGWARNING)
            return
        self.pending = request
        for window in reversed(self.stack):
            if window is self.player:
                window.leave(False)
            else:
                window.close()

    def modal(self, window):
        """Show a window of Easy Channel over the list until it closes. A request that comes meanwhile closes it, and
        shows once the list is on top again."""
        self.stack.append(window)
        try:
            window.doModal()
        finally:
            self.stack.remove(window)
        if self.pending and not self.stack:
            # Taken once what opened the window ends, as selecting the channel watched last.
            navigation.ring()

    def handle(self, request, starting=False):
        """Show what a request asks for, with no other window of Easy Channel open over the list. Its action is one of:
        show, to bring Easy Channel to the front; channels, with a group (its name), or special (recent, favorites,
        all or other), and a channel (its key in navigation.py) to select; search, with a query; lists; repositories;
        removed; settings; play, with a channel; and player, info, next or previous, for the channel that plays, in the
        TV player."""
        if not starting:
            navigation.to_front()
        action = request.get("action")
        if action == "channels":
            self.show_request(request.get("group"), request.get("special"), request.get("channel"))
        elif action == "search":
            self.show_search(request.get("query") or "")
        elif action == "lists":
            self.open_manager()
        elif action == "repositories":
            self.open_manager(repositories=True)
        elif action == "removed":
            self.show_removed()
        elif action == "settings":
            ADDON.openSettings()
        elif action == "play":
            self.play_request(request.get("channel"), starting)
        elif action in PLAYER_STEPS:
            entry = self.playing_entry()
            if entry is not None:
                self.open_player(entry, PLAYER_STEPS[action])

    def entry_of(self, key):
        """The channel with a key of navigation.py, or None."""
        return next((entry for entry in self.all_entries if navigation.channel_key(entry["channel"]["id"]) == key), None)

    @staticmethod
    def row_of(entries, entry):
        """The position of a channel among entries: the same entry, or else the same channel. None when absent."""
        found = next((number for number, shown in enumerate(entries) if shown is entry), None)
        if found is None:
            found = next((number for number, shown in enumerate(entries)
                          if shown["channel"]["id"] == entry["channel"]["id"]), None)
        return found

    def group_index(self, group=None, special=None):
        """The position of a group in the groups: one of SPECIAL_GROUPS, or other, or a group of the lists by its name,
        accents and case ignored. None when there is no such group."""
        if special in SPECIAL_GROUPS:
            return SPECIAL_GROUPS[special]
        names = [name for name, _ in self.groups]
        if special == "other":
            other = text(30043)
            return next((index for index in range(len(names) - 1, LIST_GROUPS - 1, -1) if names[index] == other), None)
        if not group:
            return None
        for same in (lambda name: name == group, lambda name: navigation.normalized(name) == navigation.normalized(group)):
            found = next((index for index in range(LIST_GROUPS, len(names)) if same(names[index])), None)
            if found is not None:
                return found
        return None

    def home_group(self, entry):
        """Where a channel shows when no group is asked for: the group on screen when it has it, else its first group,
        else All channels."""
        if 0 <= self.shown_index < len(self.groups) and self.row_of(self.groups[self.shown_index][1], entry) is not None:
            return self.shown_index
        for name in shown_groups(entry["channel"], self.group_names):
            index = self.group_index(name) if name else self.group_index(special="other")
            if index is not None:
                return index
        return ALL_CHANNELS

    def show_group_now(self, index):
        """Show a group at once, stopping a group the highlight is about to show."""
        if self.follow_timer:
            self.follow_timer.cancel()
        self.follow_request = next(self.follow_requests)
        with self.show_lock:
            self.group_list.selectItem(index)
            self.show_group(index)

    def show_request(self, group=None, special=None, key=None):
        """Show a group with the focus on its channels, and select a channel in it. Without a group, the channel shows
        where home_group puts it; without either, the list stays as it is."""
        index = self.group_index(group, special)
        entry = self.entry_of(key) if key else None
        if index is None and entry is not None:
            index = self.home_group(entry)
        if index is not None:
            self.show_group_now(index)
        row = self.row_of(self.entries, entry) if entry is not None else None
        if row is not None:
            self.channel_list.selectItem(row)
        if index is not None or row is not None:
            if self.entries:
                self.focus_channels()
            else:
                self.setFocusId(GROUPS)

    def play_request(self, key, starting=False):
        """Open the TV player on a channel, in the group on screen when it has it, else among all channels, so Up and
        Down go through them. When Easy Channel opens on it, among all channels."""
        entry = self.entry_of(key)
        if entry is None:
            return
        on_screen = 0 <= self.shown_index < len(self.groups) and self.row_of(self.groups[self.shown_index][1], entry) is not None
        index = self.shown_index if on_screen and not starting else ALL_CHANNELS
        self.show_group_now(index)
        row = self.row_of(self.entries, entry)
        if row is not None:
            self.focus_channels()
            self.channel_list.selectItem(row)
            self.play(self.entries[row])

    def playing_entry(self):
        """The channel of Easy Channel that plays, also one opened by another Easy Channel, or None."""
        current = self.watcher.current
        if current is not None and self.watcher.is_playing(current):
            return current
        try:
            playing = self.watcher.isPlaying() and m3u.base_url(self.watcher.getPlayingFile())
        except RuntimeError:
            return None
        if not playing:
            return None
        return next((entry for entry in self.all_entries if m3u.base_url(entry["channel"]["url"]) == playing), None)

    def entries_of(self, channel_ids):
        """Channels with these identities, in their order. The ones in no list, or removed, are left out."""
        by_id = {}
        for entry in self.all_entries:
            by_id.setdefault(entry["channel"]["id"], entry)
        return [by_id[channel_id] for channel_id in channel_ids if channel_id in by_id]

    def favorite_entries(self):
        return self.entries_of(storage.get_favorites())

    def recent_entries(self):
        return self.entries_of(storage.get_recents())

    def show_group(self, index, position=0, stale=None):
        name, members = self.groups[index]
        if self.show_entries(name, members, position, stale):
            self.shown_index, self.shown_name = index, name

    def show_entries(self, title, entries, position=0, stale=None):
        """Show channels in the middle column. Returns False when stale() stopped it before anything changed."""
        favorites = set(storage.get_favorites())
        items = []
        for number, entry in enumerate(entries, 1):
            # Building thousands of rows takes a while, so a newer group can stop it.
            if stale and number % 200 == 0 and stale():
                return False
            channel = entry["channel"]
            item = xbmcgui.ListItem(channel["name"], entry["list_name"])
            if channel["logo"]:
                item.setArt({"icon": channel["logo"], "thumb": channel["logo"]})
            item.setProperty("number", str(number))
            item.setProperty("favorite", "true" if channel["id"] in favorites else "false")
            item.setProperty("group", "  ·  ".join(name for name in shown_groups(channel, self.group_names) if name) or text(30043))
            items.append(item)
        if stale and stale():
            return False
        self.entries = entries
        self.getControl(GROUP_TITLE).setLabel(title)
        # Name the group on the check tool, so it is clear which channels it will test.
        check_tool = [method for _, _, method in TOOLS].index("check_group")
        self.toolbar.getListItem(check_tool).setLabel(text(30095, title))
        self.getControl(GROUP_COUNT).setLabel(text(30036, len(entries)))
        self.channel_list.reset()
        self.channel_list.addItems(items)
        if entries:
            self.channel_list.selectItem(min(position, len(entries) - 1))
            self.getControl(CHANNELS_EMPTY).setLabel("")
        elif not storage.get_lists():
            self.getControl(CHANNELS_EMPTY).setLabel(text(30048))
        else:
            self.getControl(CHANNELS_EMPTY).setLabel(text(30066 if entries is self.groups[FAVORITES][1] else 30046))
        return True

    def selected_entry(self):
        position = self.channel_list.getSelectedPosition()
        return self.entries[position] if 0 <= position < len(self.entries) else None

    # Navigation

    def focus_channels(self):
        self.setProperty("row_action", "")
        if self.entries:
            self.setFocusId(CHANNELS)

    def onAction(self, action):
        action_id = action.getId()
        focus = self.getFocusId()
        row_action = ROW_ACTIONS.index(self.getProperty("row_action"))
        if focus == PREVIEW:
            # The preview is reached with Right after the last row button, and only while a channel plays.
            if action_id in ACTION_BACK or action_id == ACTION_LEFT or not xbmc.getCondVisibility("Player.HasVideo"):
                self.focus_channels()
        elif action_id in ACTION_BACK:
            if focus == CHANNELS:
                self.setFocusId(GROUPS)
            else:
                self.shutdown()
        elif focus == CHANNELS and action_id == ACTION_RIGHT:
            if row_action < len(ROW_ACTIONS) - 1:
                self.setProperty("row_action", ROW_ACTIONS[row_action + 1])
            elif xbmc.getCondVisibility("Player.HasVideo"):
                self.setFocusId(PREVIEW)
        elif focus == CHANNELS and action_id == ACTION_LEFT:
            if row_action:
                self.setProperty("row_action", ROW_ACTIONS[row_action - 1])
            else:
                self.setFocusId(GROUPS)
        elif action_id == ACTION_CONTEXT_MENU and focus == CHANNELS:
            self.channel_menu()
        elif action_id == ACTION_CONTEXT_MENU and focus == GROUPS:
            # Holding OK on a remote, or the menu key, on a group.
            self.group_menu()
        elif focus == GROUPS and action_id == ACTION_LEFT:
            # Reach the toolbar without scrolling through the groups above, which would change the group.
            if self.follow_timer:
                self.follow_timer.cancel()
            self.follow_group()
            self.setFocusId(TOOLBAR)
        elif focus in (GROUPS, TOOLBAR) and action_id == ACTION_RIGHT:
            if focus == GROUPS:
                self.follow_group()
                self.focus_channels()
        elif focus == GROUPS:
            if self.follow_timer:
                self.follow_timer.cancel()
            self.follow_timer = threading.Timer(FOLLOW_DELAY, self.follow_group)
            self.follow_timer.start()

    def follow_group(self):
        """Show the highlighted group. Runs on timer threads too, so a group still being built is stopped by
        a newer request instead of replacing the group shown after it."""
        request = self.follow_request = next(self.follow_requests)
        with self.show_lock:
            index = self.group_list.getSelectedPosition()
            if 0 <= index < len(self.groups) and index != self.shown_index:
                self.show_group(index, stale=lambda: self.follow_request != request)

    def onClick(self, control_id):
        if control_id == PREVIEW:
            current = self.watcher.current
            if current and self.watcher.is_playing(current):
                self.open_player(current)
            else:
                xbmc.executebuiltin("ActivateWindow(fullscreenvideo)")
        elif control_id == TOOLBAR:
            getattr(self, TOOLS[self.toolbar.getSelectedPosition()][2])()
        elif control_id == GROUPS:
            self.follow_group()
            self.focus_channels()
        elif control_id == CHANNELS:
            entry = self.selected_entry()
            row_action = self.getProperty("row_action")
            if entry is None:
                return
            if row_action == "favorite":
                self.toggle_favorite(entry)
            elif row_action == "remove":
                if xbmcgui.Dialog().yesno(TITLE, text(30067, entry["channel"]["name"]),
                                          nolabel=text(30040), yeslabel=text(30022)):
                    self.remove([entry])
            else:
                self.play(entry)

    def shutdown(self):
        if self.follow_timer:
            self.follow_timer.cancel()
        self.watcher.shutdown()
        self.close()

    # Channels

    def play(self, entry):
        if entry is None:
            return
        # The channel already playing is shown in the TV player instead of opening it again.
        if self.watcher.is_playing(entry):
            self.open_player(entry)
            return
        channel = entry["channel"]
        if ADDON.getSettingBool("check_before_play"):
            busy(True)
            reason = probe.check(channel["url"], ADDON.getSettingInt("check_timeout"))
            busy(False)
            if reason:
                answer = xbmcgui.Dialog().yesnocustom(
                    TITLE, text(30038, channel["name"], reason), customlabel=text(30039),
                    nolabel=text(30040), yeslabel=text(30022))
                if answer == 1:
                    self.remove([entry])
                if answer != 2:
                    return
        self.open_player(entry)

    def open_player(self, entry, step=0):
        """Show a channel in the TV player. Up and Down there move through the shown group, or else All channels.
        step, 1 or -1, moves to the next or the previous channel at once, as the AI assistant asks."""
        entries = self.entries
        index = self.row_of(entries, entry)
        if index is None:
            entries = self.groups[ALL_CHANNELS][1] if len(self.groups) > ALL_CHANNELS else []
            index = self.row_of(entries, entry)
        if index is None:
            entries, index = [entry], 0
        player = TvPlayer("script-m3u-channels-player.xml", PATH, "default", "1080i")
        player.setup(self, entries, index, step)
        self.player = player
        self.modal(player)
        self.player = None
        navigation.on_top(self.window_id)
        # Back on the list, the channel last watched is selected. It is looked for, as Recent changed its order
        # if it was the shown group.
        watched = entries[player.index]
        row = next((number for number, shown in enumerate(self.entries) if shown is watched), None)
        if row is not None:
            self.channel_list.selectItem(row)
        del player

    def on_started(self, entry):
        """Called by the watcher when the video of a channel starts."""
        if self.player:
            self.player.on_started(entry)
        try:
            self.add_recent(entry)
        except Exception as error:
            # This runs on the thread of the watcher, which has to go on reporting the channels that fail.
            xbmc.log("Easy Channel: Recent was not updated: %s" % error, xbmc.LOGWARNING)

    def add_recent(self, entry):
        """Put a channel at the top of Recent, and update the group on screen."""
        storage.add_recent(entry["channel"]["id"])
        with self.show_lock:
            recent = self.recent_entries()
            self.groups[RECENT] = (self.groups[RECENT][0], recent)
            self.group_list.getListItem(RECENT).setLabel2(str(len(recent)))
            # Another group on screen stays as it is. In Recent, the selected channel stays selected where it went.
            if self.shown_index == RECENT:
                selected = self.selected_entry()
                position = next((number for number, shown in enumerate(recent) if shown is selected),
                                self.channel_list.getSelectedPosition())
                self.show_entries(self.groups[RECENT][0], recent, position)

    def on_failure(self, entry):
        """Called by the watcher when a channel did not play."""
        # In the TV player the channel bar reports it, so changing channel is not interrupted by a dialog.
        if self.player:
            self.player.on_failure(entry)
            return
        if not ADDON.getSettingBool("offer_remove"):
            return
        answer = xbmcgui.Dialog().yesnocustom(
            TITLE, text(30021, entry["channel"]["name"]), customlabel=text(30024),
            nolabel=text(30023), yeslabel=text(30022))
        if answer == 1:
            self.remove([entry])
        elif answer == 2:
            self.watcher.play_channel(entry)

    def toggle_favorite(self, entry):
        """Add or remove a favorite, also from the TV player. Returns True when the channel is now a favorite."""
        added = storage.toggle_favorite(entry["channel"]["id"])
        notify(text(30068 if added else 30069))
        favorites = self.favorite_entries()
        self.groups[FAVORITES] = (self.groups[FAVORITES][0], favorites)
        self.group_list.getListItem(FAVORITES).setLabel2(str(len(favorites)))
        if self.shown_index == FAVORITES:
            self.show_entries(self.groups[FAVORITES][0], favorites, self.channel_list.getSelectedPosition())
            if not favorites and not self.player:
                self.setFocusId(GROUPS)
        else:
            # The TV player may show another channel than the selected row.
            row = next((number for number, shown in enumerate(self.entries) if shown is entry), None)
            if row is not None:
                self.channel_list.getListItem(row).setProperty("favorite", "true" if added else "false")
        return added

    def remove(self, entries):
        by_list = {}
        for entry in entries:
            by_list.setdefault(entry["list"], []).append(entry["channel"])
        for list_id, channels in by_list.items():
            storage.remove_channels(channels, list_id)
        notify(text(30030) if len(entries) == 1 else text(30029, len(entries)))
        self.reload()

    def channel_menu(self):
        entry = self.selected_entry()
        if entry is None:
            return
        favorite = entry["channel"]["id"] in storage.get_favorites()
        choice = xbmcgui.Dialog().contextmenu([text(30071 if favorite else 30070), text(30018), text(30019)])
        if choice == 0:
            self.toggle_favorite(entry)
        elif choice == 1:
            self.remove([entry])
        elif choice == 2:
            busy(True)
            reason = probe.check(entry["channel"]["url"], ADDON.getSettingInt("check_timeout"))
            busy(False)
            notify(text(30033, reason) if reason else text(30032))

    def group_menu(self):
        index = self.group_list.getSelectedPosition()
        if not 0 <= index < len(self.groups):
            return
        name, members = self.groups[index]
        # Recent, Favorites, All channels and Other are made by Easy Channel, not groups of the lists.
        if index < LIST_GROUPS or name == text(30043):
            notify(text(30117))
            return
        dialog = xbmcgui.Dialog()
        choice = dialog.contextmenu([text(30112), text(30113)])
        if choice == 0:
            new = dialog.input(text(30114), name).strip()
            if new and new != name:
                storage.rename_group(name, new)
                self.shown_name = new
                notify(text(30116))
                self.reload()
        elif choice == 1 and dialog.yesno(TITLE, text(30115, name, len(members)), nolabel=text(30040), yeslabel=text(30113)):
            # The group that takes its place stays selected, rather than going back to the top.
            neighbour = index + 1 if index + 1 < len(self.groups) else index - 1
            self.shown_name = self.groups[neighbour][0]
            self.remove(members)

    # Tools

    def open_manager(self, repositories=False):
        """Open the list manager, and the repository manager over it when repositories is True."""
        manager = ListManager("script-m3u-channels-manager.xml", PATH, "default", "1080i")
        manager.on_change = self.reload
        manager.main = self
        manager.start_repositories = repositories
        self.modal(manager)
        del manager

    def search(self):
        query = xbmcgui.Dialog().input(text(30044)).strip()
        if query:
            self.show_search(query)

    def show_search(self, query):
        """Show the channels whose name holds query, accents and case ignored."""
        needle = navigation.normalized(query)
        results = [entry for entry in self.all_entries if needle and needle in navigation.normalized(entry["channel"]["name"])]
        self.shown_index, self.shown_name = -1, None
        self.show_entries(text(30042, query), results)
        if results:
            self.setFocusId(CHANNELS)
        else:
            notify(text(30045))

    def check_group(self):
        entries = list(self.entries)
        if not entries:
            return
        progress = xbmcgui.DialogProgress()
        progress.create(text(30025), "")

        def report(done, failed):
            progress.update(done * 100 // len(entries), text(30026, done, len(entries), failed))
            # A request of the AI assistant stops the check, as Cancel does.
            return not progress.iscanceled() and not navigation.waiting()

        by_channel = {id(entry["channel"]): entry for entry in entries}
        failed = probe.check_many([entry["channel"] for entry in entries], ADDON.getSettingInt("check_timeout"),
                                  ADDON.getSettingInt("check_workers"), report)
        progress.close()
        if navigation.waiting():
            return
        if not failed:
            xbmcgui.Dialog().ok(TITLE, text(30027))
            return
        answer = xbmcgui.Dialog().yesnocustom(
            TITLE, text(30072, len(failed), len(entries)), customlabel=text(30073),
            nolabel=text(30023), yeslabel=text(30074))
        if answer == 1:
            selected = range(len(failed))
        elif answer == 2:
            labels = [channel["name"] + "  [COLOR grey]" + reason + "[/COLOR]" for channel, reason in failed]
            selected = xbmcgui.Dialog().multiselect(text(30028), labels, preselect=list(range(len(failed)))) or []
        else:
            return
        if selected:
            self.remove([by_channel[id(failed[index][0])] for index in selected])

    def show_removed(self):
        removed = storage.get_removed()
        if not removed:
            notify(text(30037))
            return
        names = {item["id"]: item["name"] for item in storage.get_lists()}
        channel_ids = sorted(removed, key=lambda channel_id: removed[channel_id]["name"].casefold())
        labels = []
        for channel_id in channel_ids:
            details = removed[channel_id]
            list_name = names.get(details.get("list"))
            labels.append(details["name"] + ("  [COLOR grey]" + list_name + "[/COLOR]" if list_name else ""))
        selected = xbmcgui.Dialog().multiselect(text(30020), labels)
        if selected:
            storage.restore_channels([channel_ids[index] for index in selected])
            notify(text(30031, len(selected)))
            self.reload()


class TvPlayer(xbmcgui.WindowXML):
    """Full screen video with a TV box style channel bar. Up and Down change channel, Back returns to the list."""

    def setup(self, main, entries, index, step=0):
        """step, 1 or -1, moves to the next or the previous channel as soon as the player shows."""
        self.main, self.entries, self.index, self.step = main, entries, index, step
        self.ready = False
        self.left = False
        self.window_id = None
        self.tuned = None
        self.zap_timer = self.bar_timer = None

    def onInit(self):
        # Kodi may still call it after a request closed the player.
        if self.left:
            return
        if self.window_id is None:
            self.window_id = xbmcgui.getCurrentWindowId()
        navigation.on_top(self.window_id)
        # Also called when returning from Kodi's own full screen player, opened with Menu.
        if self.ready:
            self.show_bar()
            return
        self.ready = True
        if self.step:
            self.zap(self.step)
        else:
            threading.Thread(target=self.tune, daemon=True).start()

    # Requests of the AI assistant

    def index_of(self, key):
        """The position of a channel with a key of navigation.py among the channels of the player, or None."""
        return next((number for number, entry in enumerate(self.entries)
                     if navigation.channel_key(entry["channel"]["id"]) == key), None)

    def takes(self, request):
        """Whether the player shows a request itself: changing channel, among its channels, or showing the bar."""
        action = request.get("action")
        if action == "play":
            return self.index_of(request.get("channel")) is not None
        return action in PLAYER_STEPS

    def handle(self, request):
        navigation.to_front()
        action = request.get("action")
        if action == "play":
            self.zap_to(self.index_of(request.get("channel")))
        elif PLAYER_STEPS.get(action):
            self.zap(PLAYER_STEPS[action])
        else:
            self.show_bar()

    def onAction(self, action):
        action_id = action.getId()
        on_favorite = self.getFocusId() == PLAYER_FAVORITE
        if on_favorite and (action_id in ACTION_BACK or action_id == ACTION_LEFT):
            self.setFocusId(PLAYER_KEYS)
            self.show_bar()
        elif action_id in ACTION_BACK or action_id == ACTION_STOP:
            self.leave(action_id == ACTION_STOP)
        elif action_id == ACTION_RIGHT:
            self.show_bar()
            self.setFocusId(PLAYER_FAVORITE)
        elif action_id == ACTION_LEFT:
            self.show_bar()
        elif action_id in (ACTION_UP, ACTION_CHANNEL_DOWN):
            self.zap(-1)
        elif action_id in (ACTION_DOWN, ACTION_CHANNEL_UP):
            self.zap(1)
        elif action_id == ACTION_CONTEXT_MENU:
            xbmc.executebuiltin("ActivateWindow(fullscreenvideo)")
        elif action_id in BAR_ACTIONS:
            self.show_bar()

    def onClick(self, control_id):
        if control_id == PLAYER_FAVORITE:
            added = self.main.toggle_favorite(self.entries[self.index])
            self.setProperty("favorite", "true" if added else "false")
            self.show_bar()

    # Channel bar

    def show_channel(self, status):
        entry = self.entries[self.index]
        channel = entry["channel"]
        self.setProperty("number", str(self.index + 1))
        self.setProperty("name", channel["name"])
        self.setProperty("logo", channel["logo"])
        self.setProperty("favorite", "true" if channel["id"] in storage.get_favorites() else "false")
        self.setProperty("group", "  ·  ".join([name for name in shown_groups(channel, self.main.group_names) if name] + [entry["list_name"]]))
        if len(self.entries) > 1:
            around = [(self.index + step) % len(self.entries) for step in (-1, 1)]
            self.setProperty("around", text(30108, *["%d  %s" % (number + 1, self.entries[number]["channel"]["name"])
                                                     for number in around]))
        self.set_status(status)

    def set_status(self, status):
        """connecting, failed, or empty while the channel plays."""
        self.setProperty("status", status)
        self.show_bar()

    def show_bar(self):
        self.setProperty("bar", "true")
        if self.bar_timer:
            self.bar_timer.cancel()
        # The bar stays while a channel is opening or failed, so its state is not missed, and while its
        # favorite button has the focus. The skin also keeps it visible then.
        if not self.getProperty("status") and self.getFocusId() != PLAYER_FAVORITE:
            self.bar_timer = threading.Timer(BAR_SECONDS, self.setProperty, ("bar", "false"))
            self.bar_timer.start()

    # Channels

    def zap(self, step):
        if len(self.entries) < 2:
            self.show_bar()
            return
        self.zap_to((self.index + step) % len(self.entries))

    def zap_to(self, index):
        """Show a channel on the bar at once, and open it after a pause."""
        self.index = index
        self.show_channel("connecting")
        if self.zap_timer:
            self.zap_timer.cancel()
        self.zap_timer = threading.Timer(ZAP_DELAY, self.tune)
        self.zap_timer.start()

    def tune(self):
        """Open the channel shown on the bar. Runs on a thread, so the remote keeps working meanwhile."""
        entry = self.entries[self.index]
        channel_id = self.tuned = entry["channel"]["id"]
        watcher = self.main.watcher
        if watcher.is_playing(entry):
            self.show_channel("")
            return
        self.show_channel("connecting")
        if watcher.isPlaying():
            watcher.stop()
        # Kodi ignores the remote while it opens a stream, which takes long on a slow or dead server. Checking
        # the server first keeps that time short, and a dead one never reaches Kodi.
        reason = probe.check(entry["channel"]["url"], ADDON.getSettingInt("check_timeout"))
        if self.tuned != channel_id:
            return
        if reason:
            self.set_status("failed")
        else:
            watcher.play_channel(entry, windowed=True)

    def on_started(self, entry):
        if entry["channel"]["id"] == self.tuned:
            self.set_status("")

    def on_failure(self, entry):
        if entry["channel"]["id"] == self.tuned:
            self.set_status("failed")

    def leave(self, stop):
        self.left = True
        for timer in (self.zap_timer, self.bar_timer):
            if timer:
                timer.cancel()
        if stop:
            self.main.watcher.stop()
        self.close()


class ListManager(xbmcgui.WindowXMLDialog):
    """Modal window for adding and managing M3U lists. Calls on_change after every change. main is the list, and
    start_repositories opens the repository manager over it at once, as the AI assistant asks."""
    main = None
    start_repositories = False

    def onInit(self):
        self.list_control = self.getControl(MANAGER_LISTS)
        self.populate()
        if self.start_repositories:
            self.start_repositories = False
            self.open_repositories()

    def open_repositories(self):
        repos = RepoManager("script-m3u-channels-repos.xml", PATH, "default", "1080i")
        repos.on_change = self.changed
        if self.main:
            self.main.modal(repos)
        else:
            repos.doModal()
        del repos

    def populate(self):
        self.lists = storage.get_lists()
        position = self.list_control.getSelectedPosition()
        self.list_control.reset()
        for item in self.lists:
            detail = text(30036, item["count"]) + "  ·  " if "count" in item else ""
            self.list_control.addItem(xbmcgui.ListItem(item["name"], detail + item["source"]))
        self.getControl(MANAGER_EMPTY).setLabel("" if self.lists else text(30049))
        if self.lists:
            self.list_control.selectItem(min(max(position, 0), len(self.lists) - 1))
        else:
            self.setFocusId(MANAGER_ADD)

    def changed(self):
        self.populate()
        self.on_change()

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.close()

    def onClick(self, control_id):
        if control_id == MANAGER_ADD:
            if add_list():
                self.changed()
                self.setFocusId(MANAGER_LISTS)
        elif control_id == MANAGER_SETTINGS:
            ADDON.openSettings()
        elif control_id == MANAGER_GITHUB:
            self.open_repositories()
        elif control_id == MANAGER_CLOSE:
            self.close()
        elif control_id == MANAGER_LISTS:
            position = self.list_control.getSelectedPosition()
            if 0 <= position < len(self.lists):
                self.list_menu(self.lists[position])

    def list_menu(self, item):
        dialog = xbmcgui.Dialog()
        choice = dialog.contextmenu([text(30012), text(30013), text(30017), text(30014)])
        if choice == 0:
            busy(True)
            try:
                channels = storage.refresh(item)
            except Exception as error:
                busy(False)
                dialog.ok(TITLE, text(30011, error))
                return
            busy(False)
            notify(text(30041, len(channels)))
            self.changed()
        elif choice == 1:
            name = dialog.input(text(30009), item["name"]).strip()
            if name:
                storage.update_list(item["id"], name=name)
                self.changed()
        elif choice == 2:
            export_list(item)
        elif choice == 3 and dialog.yesno(TITLE, text(30015, item["name"])):
            storage.delete_list(item["id"])
            self.changed()


class RepoManager(xbmcgui.WindowXMLDialog):
    """Modal window for GitHub repositories. Searching one adds the lists it contains."""

    def onInit(self):
        self.list_control = self.getControl(MANAGER_LISTS)
        self.populate()

    def populate(self):
        self.repos = storage.get_repos()
        position = self.list_control.getSelectedPosition()
        self.list_control.reset()
        for repo in self.repos:
            detail = "github.com/" + repo["owner"] + "/" + repo["repo"]
            if repo.get("branch"):
                detail += "  ·  " + repo["branch"]
            self.list_control.addItem(xbmcgui.ListItem(github.label(repo), detail))
        self.getControl(MANAGER_EMPTY).setLabel("" if self.repos else text(30094))
        if self.repos:
            self.list_control.selectItem(min(max(position, 0), len(self.repos) - 1))
        else:
            self.setFocusId(MANAGER_ADD)

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.close()

    def onClick(self, control_id):
        if control_id == MANAGER_ADD:
            self.add_repo()
        elif control_id == MANAGER_CLOSE:
            self.close()
        elif control_id == MANAGER_LISTS:
            position = self.list_control.getSelectedPosition()
            if 0 <= position < len(self.repos):
                self.repo_menu(self.repos[position])

    def repo_menu(self, repo):
        choice = xbmcgui.Dialog().contextmenu([text(30078), text(30079)])
        if choice == 0:
            self.search(repo)
        elif choice == 1 and xbmcgui.Dialog().yesno(TITLE, text(30080, github.label(repo)),
                                                    nolabel=text(30040), yeslabel=text(30022)):
            storage.save_repos([item for item in self.repos if item is not repo])
            self.populate()

    def add_repo(self):
        answer = xbmcgui.Dialog().input(text(30077)).strip()
        if not answer:
            return
        repo = github.parse_repo(answer)
        if repo is None:
            xbmcgui.Dialog().ok(TITLE, text(30088))
            return
        if any(github.label(item).casefold() == github.label(repo).casefold() for item in self.repos):
            notify(text(30092))
        else:
            storage.save_repos(self.repos + [repo])
            self.populate()
            self.list_control.selectItem(len(self.repos) - 1)
        self.search(repo)

    def search(self, repo):
        name = github.label(repo)
        busy(True)
        try:
            found = github.find_lists(repo)
        except github.RateLimited:
            busy(False)
            xbmcgui.Dialog().ok(TITLE, text(30090))
            return
        except Exception as error:
            busy(False)
            xbmcgui.Dialog().ok(TITLE, text(30087, error))
            return
        busy(False)
        existing = {item["source"] for item in storage.get_lists()}
        candidates = [item for item in found if item["url"] not in existing]
        if not candidates:
            xbmcgui.Dialog().ok(TITLE, text(30082, name))
            return
        if len(candidates) > FILTER_ABOVE:
            query = xbmcgui.Dialog().input(text(30084, len(candidates))).strip().casefold()
            if query:
                candidates = [item for item in candidates if query in item["path"].casefold()]
                if not candidates:
                    notify(text(30091, query))
                    return
        labels = ["%s  [COLOR grey]%d KB[/COLOR]" % (item["path"], max(item["size"] // 1024, 1)) for item in candidates]
        selected = xbmcgui.Dialog().multiselect(text(30083, name), labels)
        if not selected:
            return
        progress = xbmcgui.DialogProgress()
        progress.create(text(30085), "")
        added = ignored = 0
        for done, index in enumerate(selected):
            # A request of the AI assistant stops adding lists, as Cancel does.
            if progress.iscanceled() or navigation.waiting():
                break
            item = candidates[index]
            progress.update(done * 100 // len(selected), item["path"])
            list_name = repo["owner"] + " - " + os.path.splitext(os.path.basename(item["path"]))[0]
            try:
                added_list, channels = storage.add_list(list_name, item["url"])
            except Exception:
                # Empty lists, single stream playlists and unreachable files are skipped.
                ignored += 1
                continue
            storage.update_list(added_list["id"], count=len(channels))
            added += 1
        progress.close()
        if not navigation.waiting():
            xbmcgui.Dialog().ok(TITLE, text(30086, added, ignored))
        if added:
            self.on_change()


def run(arguments=()):
    """Open Easy Channel. arguments are the ones of RunScript, as "play" and the id of a channel, which open it playing
    that channel, or screen=lists, see navigation.from_arguments; or a request of the AI assistant, see
    MainWindow.handle. When Easy Channel is already open, the one on screen shows the request instead, and no other
    opens over it."""
    request = arguments if isinstance(arguments, dict) else navigation.from_arguments(arguments)
    home = xbmcgui.Window(10000)
    state = navigation.state()
    if state == "open":
        navigation.send(request or {"action": "show"})
        return
    if state == "starting" and home.getProperty(tv_menu.RUNNING_PROPERTY) == "open":
        # Another start is opening it, as when OK was pressed twice. It takes the request once its window shows.
        if request:
            navigation.send(request)
        return
    # Tells the TV menu service that Easy Channel is already on screen.
    home.setProperty(tv_menu.RUNNING_PROPERTY, "open")
    home.clearProperty(navigation.WINDOW_PROPERTY)
    try:
        try:
            renderer.prepare()
        except OSError as error:
            xbmc.log("Easy Channel: the preview was not prepared: %s" % error, xbmc.LOGWARNING)
        window = MainWindow("script-m3u-channels-main.xml", PATH, "default", "1080i")
        window.start_request = request
        # Made here, on the thread of the windows, which Kodi calls it on.
        listener = navigation.Listener(window.take_request)
        window.doModal()
        del listener
        del window
    finally:
        try:
            renderer.restore()
        except OSError as error:
            xbmc.log("Easy Channel: the video setting was not put back: %s" % error, xbmc.LOGWARNING)
        home.clearProperty(tv_menu.RUNNING_PROPERTY)
        navigation.clear()
