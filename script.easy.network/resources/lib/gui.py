"""Network window: the filters and the network of this device on the left, and the devices on the right. OK on a device
opens its modal, DeviceDialog.

The devices Easy Network knows show at once, and a scan starts as the window opens: the devices that answer show as
they are found, and their names, makers and kinds follow. Search again scans once more.

The window also shows what the AI assistant asks for, see navigation.py.
"""

import threading

import xbmc
import xbmcgui

from resources.lib import discovery, kodi, navigation, store
from resources.lib.kodi import PROFILE, TITLE, text

ACTION_LEFT, ACTION_RIGHT, ACTION_UP, ACTION_DOWN = 1, 2, 3, 4
ACTION_BACK = (10, 92)
ACTION_CONTEXT_MENU = 117
FILTER_LIST, PROGRESS, DEVICES = 200, 300, 400
SCAN_BUTTON, KNOWN_BUTTON = 210, 211
OPTIONS, RENAME_OPTION, KNOWN_OPTION, TEST_OPTION, WAKE_OPTION, FORGET_OPTION = 600, 601, 602, 603, 604, 605
# Each filter: its key, its name on the left, the title on the right, and the message without devices.
FILTERS = [("all", 30001, 30005, 30030), ("online", 30002, 30006, 30031), ("new", 30003, 30007, 30032),
           ("offline", 30004, 30008, 30033)]
FILTER_KEYS = [key for key, _, _, _ in FILTERS]
# The times of last seen are shown again this often, and the devices read again, as the assistant may scan meanwhile.
TICK_SECONDS = 30


def busy(active):
    xbmc.executebuiltin("ActivateWindow(busydialognocancel)" if active else "Dialog.Close(busydialognocancel)")


class MainWindow(xbmcgui.WindowXML):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.loaded = False
        self.closing = False
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.which = "all"
        self.data = store.load(PROFILE)
        # What shows while a scan runs: the devices known with the ones found so far.
        self.view = None
        self.keys = []
        self.shown = None
        self.scanning = False
        self.percent = 0
        self.failure = None
        self.wanted = True
        self.worker = None
        # The modal of a device while it is open, what to show once the window is ready, as the AI assistant asks, and
        # a request to show once the modal closed.
        self.dialog = None
        self.start_request = None
        self.pending = None
        self.window_id = None

    def onInit(self):
        if self.window_id is None:
            self.window_id = xbmcgui.getCurrentWindowId()
        navigation.on_top(self.window_id)
        if self.loaded:
            return
        self.loaded = True
        self.filter_list = self.getControl(FILTER_LIST)
        self.device_list = self.getControl(DEVICES)
        self.progress = self.getControl(PROGRESS)
        self.getControl(KNOWN_BUTTON).setLabel(text(30022))
        self.filter_list.addItems([xbmcgui.ListItem(text(label)) for _, label, _, _ in FILTERS])
        self.show()
        self.setFocusId(DEVICES if self.keys else FILTER_LIST)
        self.worker = threading.Thread(target=self.loop, daemon=True)
        self.worker.start()
        request, self.start_request = self.start_request, None
        if request:
            self.handle(request, starting=True)
        # A request sent while Easy Network was opening.
        self.take_request()

    # Requests of the AI assistant, and of a start while Easy Network is open

    def take_request(self):
        """Show the request that waits. The modal of a device stays for its own device; for the rest it closes, and the
        request shows once it closed, see open_device. Called by the Listener of navigation.py."""
        if not self.loaded:
            # onInit takes it.
            return
        request = navigation.take() or self.pending
        self.pending = None
        if not request:
            return
        if not self.dialog:
            self.handle(request)
            return
        if request.get("action") == "refresh":
            self.reload()
            return
        if request.get("action") == "device" and request.get("key") == self.dialog.key:
            navigation.to_front()
            self.dialog.refresh()
            return
        self.pending = request
        self.dialog.close()

    def handle(self, request, starting=False):
        """Show what a request asks for, with the modal of a device closed. Its action is show, to bring Easy Network to
        the front; main, with a filter of FILTER_KEYS; device, with the key of a device, or its address or name; or
        refresh, after the assistant scanned."""
        if not starting:
            navigation.to_front()
        action = request.get("action")
        if action == "refresh":
            self.reload()
        elif action == "main":
            if request.get("filter") in FILTER_KEYS:
                self.show_filter(request["filter"])
            self.setFocusId(DEVICES if self.keys else FILTER_LIST)
        elif action == "device":
            with self.lock:
                key = request.get("key")
                if key not in self.data["devices"]:
                    found = store.find(self.data, request.get("device") or "")
                    key = found[0] if found else None
            if key:
                if key not in self.keys:
                    self.show_filter("all")
                if key in self.keys:
                    self.device_list.selectItem(self.keys.index(key))
                    self.setFocusId(DEVICES)
                self.open_device(key)

    # Scans

    def loop(self):
        while not self.closing:
            if self.wanted:
                self.wanted = False
                self.scan()
            else:
                self.reload()
            if self.closing:
                break
            self.wake.wait(TICK_SECONDS)
            self.wake.clear()

    def scan(self):
        with self.lock:
            self.scanning, self.percent, self.failure = True, 0, None
            self.show()
        try:
            data, _, _ = kodi.run_scan(progress=self.progressed, stop=lambda: self.closing)
        except discovery.ScanError as error:
            self.failure = text(30034) if "no network" in str(error) else text(30035, error)
        except Exception as error:
            kodi.log("the search failed: %s" % error, xbmc.LOGWARNING)
            self.failure = text(30035, error)
        else:
            with self.lock:
                self.data = data
        finally:
            with self.lock:
                self.scanning, self.view = False, None
        if not self.closing:
            with self.lock:
                self.show()

    def progressed(self, percent, result):
        """The devices found so far, as a scan finds and names them."""
        if self.closing:
            return
        with self.lock:
            self.percent = percent
            self.view = store.preview(self.data, result)
            self.show()

    def reload(self):
        """Read the devices again, as another part of Easy Network may have changed them."""
        with self.lock:
            if not self.scanning:
                self.data = store.load(PROFILE)
                self.show()

    def change(self, change):
        """Change the devices on disk and show them."""
        with self.lock:
            self.data, value = store.update(PROFILE, change)
            if self.view is not None:
                change(self.view)
            self.show()
            kodi.publish(self.data)
            return value

    def rescan(self):
        if self.scanning:
            return
        self.wanted = True
        self.wake.set()

    # Showing it

    def current(self):
        return self.view if self.view is not None else self.data

    def show(self):
        data = self.current()
        counts = store.counts(data)
        for index, (key, _, _, _) in enumerate(FILTERS):
            self.filter_list.getListItem(index).setLabel2(str(counts[key]))
        self.show_network(data)
        self.show_devices(data)
        self.show_titles(data, counts)

    def show_network(self, data):
        net = data.get("network") or {}
        if net.get("address"):
            self.setProperty("address", "%s/%s" % (net["address"], net.get("prefix")))
        else:
            self.setProperty("address", "—")
        self.setProperty("router", net.get("gateway") or "—")
        self.setProperty("last_scan", text(30014, self.percent) if self.scanning else kodi.when(data.get("last_scan")))
        self.setProperty("scanning", "true" if self.scanning else "")
        self.setProperty("has_new", "true" if store.counts(data)["new"] else "")
        self.getControl(SCAN_BUTTON).setLabel(text(30021 if self.scanning else 30020))
        self.progress.setPercent(self.percent if self.scanning else 0)

    def show_titles(self, data, counts):
        _, _, title, empty = FILTERS[FILTER_KEYS.index(self.which)]
        self.setProperty("title", text(title))
        if self.scanning and not data.get("scans"):
            subtitle = text(30029)
        else:
            parts = [text(30025, counts["online"])]
            if counts["new"]:
                parts.append(text(30026) if counts["new"] == 1 else text(30027, counts["new"]))
            parts.append(text(30028, counts["all"]))
            subtitle = "  ·  ".join(parts)
        self.setProperty("subtitle", subtitle)
        if self.keys:
            message = ""
        elif self.failure:
            message = self.failure
        elif self.scanning:
            message = text(30029)
        else:
            message = text(empty)
        self.setProperty("empty", message)

    def show_devices(self, data):
        """The devices of the filter. The list is built again only when something in it changes, so the selection
        stays while the times are shown again."""
        rows = []
        for key, device in store.ordered(data, self.which):
            rows.append((key, kodi.name_of(device), kodi.detail(device), kodi.kind_icon(device.get("kind")),
                         device.get("ip") or "", kodi.status(device), bool(device.get("online")), store.is_new(device)))
        if rows == self.shown:
            return
        position = self.device_list.getSelectedPosition()
        selected = self.keys[position] if 0 <= position < len(self.keys) else None
        items = []
        for key, name, line, icon, address, seen, online, new in rows:
            item = xbmcgui.ListItem(name, line)
            item.setArt({"icon": icon})
            item.setProperty("address", address)
            item.setProperty("seen", seen)
            item.setProperty("online", "true" if online else "")
            item.setProperty("new", "true" if new else "")
            items.append(item)
        self.shown = rows
        self.keys = [row[0] for row in rows]
        self.device_list.reset()
        self.device_list.addItems(items)
        if selected in self.keys:
            self.device_list.selectItem(self.keys.index(selected))
        elif items:
            self.device_list.selectItem(min(max(position, 0), len(items) - 1))
        try:
            focus = self.getFocusId()
        except RuntimeError:
            focus = 0
        if not items and focus == DEVICES:
            self.setFocusId(FILTER_LIST)

    # Filters and keys

    def show_filter(self, which):
        with self.lock:
            self.which = which
            self.filter_list.selectItem(FILTER_KEYS.index(which))
            self.shown = None
            self.show()

    def follow_filter(self):
        index = self.filter_list.getSelectedPosition()
        if 0 <= index < len(FILTERS) and FILTER_KEYS[index] != self.which:
            self.show_filter(FILTER_KEYS[index])

    def focus_devices(self):
        self.follow_filter()
        if self.keys:
            self.setFocusId(DEVICES)

    def onAction(self, action):
        action_id = action.getId()
        try:
            focus = self.getFocusId()
        except RuntimeError:
            focus = 0
        if action_id in ACTION_BACK:
            # Without a focus, after the skin reloads, Back also closes.
            if focus in (FILTER_LIST, SCAN_BUTTON, KNOWN_BUTTON, 0):
                self.close_window()
            else:
                self.setFocusId(FILTER_LIST)
        elif focus == FILTER_LIST and action_id in (ACTION_UP, ACTION_DOWN):
            self.follow_filter()
        elif focus == FILTER_LIST and action_id == ACTION_RIGHT:
            self.focus_devices()
        elif action_id == ACTION_CONTEXT_MENU and focus == DEVICES:
            self.open_selected()

    def onClick(self, control_id):
        if control_id == FILTER_LIST:
            self.focus_devices()
        elif control_id == DEVICES:
            self.open_selected()
        elif control_id == SCAN_BUTTON:
            self.rescan()
        elif control_id == KNOWN_BUTTON:
            self.mark_all_known()

    def mark_all_known(self):
        count = store.counts(self.current())["new"]
        if count and xbmcgui.Dialog().yesno(TITLE, text(30023, count), nolabel=text(30024), yeslabel=text(30022)):
            self.change(store.mark_all_known)
            self.setFocusId(SCAN_BUTTON)

    def open_selected(self):
        position = self.device_list.getSelectedPosition()
        if 0 <= position < len(self.keys):
            self.open_device(self.keys[position])

    def open_device(self, key):
        """Open the modal of a device. Back from it returns to the list, with the same device selected when it is
        still there."""
        if key not in self.current()["devices"]:
            return
        dialog = DeviceDialog("script-easy-network-device.xml", kodi.PATH, "default", "1080i")
        dialog.main, dialog.key = self, key
        self.dialog = dialog
        try:
            dialog.doModal()
        finally:
            self.dialog = None
        with self.lock:
            self.shown = None
            self.show()
            if key in self.keys:
                self.device_list.selectItem(self.keys.index(key))
        del dialog
        if self.pending:
            # A request closed the modal: it shows once this ends.
            navigation.ring()

    def device(self, key):
        with self.lock:
            return self.current()["devices"].get(key)

    def test(self, key):
        """Look at one device again. Returns whether it answered."""
        device = self.device(key)
        if not device or not device.get("ip"):
            return False
        data, result, _ = kodi.run_scan(only=device["ip"], stop=lambda: self.closing, share=False)
        with self.lock:
            self.data = data
            if self.view is not None:
                store.merge(self.view, result, announce=False)
            self.show()
        return bool(result and result["devices"])

    def close_window(self):
        self.closing = True
        self.wake.set()
        self.close()


class DeviceDialog(xbmcgui.WindowXMLDialog):
    """A device: its name, kind, maker, addresses, when it was seen and its services, and buttons to rename it, mark it
    as known, look at it again, wake it up and forget it. main and key are set before it opens."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args)
        self.main = None
        self.key = None

    def onInit(self):
        self.getControl(RENAME_OPTION).setLabel(text(30090))
        self.getControl(TEST_OPTION).setLabel(text(30093))
        self.getControl(WAKE_OPTION).setLabel(text(30094))
        self.getControl(FORGET_OPTION).setLabel(text(30095))
        self.refresh()
        self.setFocusId(RENAME_OPTION)

    def refresh(self):
        device = self.main.device(self.key)
        if not device:
            self.close()
            return
        mac = device.get("mac") or "—"
        if device.get("private"):
            mac = text(30078, mac)
        self.setProperty("icon", kodi.kind_icon(device.get("kind")))
        self.setProperty("name", kodi.name_of(device))
        self.setProperty("detail", "  ·  ".join((kodi.detail(device), kodi.status(device))))
        self.setProperty("new", "true" if store.is_new(device) else "")
        self.setProperty("maker", text(30083) if device.get("private") else device.get("vendor") or text(30082))
        self.setProperty("model", device.get("model") or (device.get("ssdp") or {}).get("model") or "—")
        self.setProperty("address", device.get("ip") or "—")
        self.setProperty("mac", mac)
        self.setProperty("first_seen", kodi.when(device.get("first_seen")))
        self.setProperty("last_seen", text(30079) if device.get("online") else kodi.when(device.get("last_seen")))
        latency = device.get("latency")
        self.setProperty("latency", text(30080, int(round(latency))) if latency is not None and device.get("online") else "—")
        names = kodi.service_names(device)
        self.setProperty("services", "  ·  ".join(names) if names else text(30081))
        self.setProperty("can_wake", "true" if self.can_wake(device) else "")
        self.getControl(KNOWN_OPTION).setLabel(text(30092 if device.get("known") else 30091))

    @staticmethod
    def can_wake(device):
        """Wake-on-LAN, for a device that is offline with a hardware address of its maker."""
        return bool(not device.get("online") and device.get("mac") and not device.get("private")
                    and not device.get("self"))

    def onClick(self, control_id):
        device = self.main.device(self.key)
        if not device:
            self.close()
            return
        name = kodi.name_of(device)
        if control_id == RENAME_OPTION:
            typed = xbmcgui.Dialog().input(text(30100), defaultt=device.get("user_name") or name).strip()
            if typed:
                self.main.change(lambda data: store.rename(data, self.key, typed))
        elif control_id == KNOWN_OPTION:
            self.main.change(lambda data: store.set_known(data, self.key, not device.get("known")))
        elif control_id == TEST_OPTION:
            busy(True)
            try:
                answered = self.main.test(self.key)
            except discovery.ScanError as error:
                answered = None
                kodi.log("could not test %s: %s" % (device.get("ip"), error), xbmc.LOGWARNING)
            finally:
                busy(False)
            kodi.notify(text(30102 if answered else 30103, name))
        elif control_id == WAKE_OPTION:
            if self.can_wake(device):
                try:
                    discovery.wake(device["mac"], kodi.broadcast(self.main.current()))
                    kodi.notify(text(30104, name), 8)
                except OSError as error:
                    kodi.notify(text(30035, error))
        elif control_id == FORGET_OPTION:
            if xbmcgui.Dialog().yesno(TITLE, text(30101, name), nolabel=text(30024), yeslabel=text(30095)):
                self.main.change(lambda data: store.forget(data, self.key))
                self.close()
                return
        if self.main.device(self.key):
            self.refresh()
        else:
            self.close()

    def onAction(self, action):
        if action.getId() in ACTION_BACK:
            self.close()


def run(arguments=()):
    """Open Easy Network. arguments are the ones of RunScript, as filter=new or device=192.168.0.20, see
    navigation.from_arguments, or a request of the AI assistant, see MainWindow.handle. When Easy Network is already
    open, the one on screen shows the request instead, and no other opens over it."""
    request = arguments if isinstance(arguments, dict) else navigation.from_arguments(arguments)
    state = navigation.state()
    if state == "open":
        navigation.send(request or {"action": "show"})
        return
    if state == "starting":
        # Another start is opening it, as when OK was pressed twice. It takes the request once its window shows.
        if request:
            navigation.send(request)
        return
    navigation.opened()
    try:
        window = MainWindow("script-easy-network-main.xml", kodi.PATH, "default", "1080i")
        window.start_request = request
        # Made here, on the thread of the windows, which Kodi calls it on.
        listener = navigation.Listener(window.take_request)
        window.doModal()
        del listener
        # Closed: a start from now on opens it again.
        navigation.closed()
        # The scan stops when the window closes; wait for it, as it still changes the window.
        if window.worker:
            window.worker.join(20)
        del window
    finally:
        navigation.closed()
