# Easy Network

Easy Network shows the devices on your home network in the design of Easy Channel, Easy Movie and the Monteiro skin: phones, TVs, computers, printers, cameras, speakers and the rest, each with its name, kind, maker and address. It tells when a new device joins the network, and keeps the devices that left, offline, until you forget them.

![Easy Network](resources/screenshots/screenshot-01.jpg)

## Features

- **The devices**, on the right: the ones online first, this device and the router at the top, then the offline ones by when they were last seen. Each one shows the icon of its kind, its name, its kind and maker, its IP address, and a green dot while it is online or when it was last seen, as **Seen 3 h ago**. A device that is not marked as known shows **NEW**.
- **Filters**, on the left: **All**, **Online**, **New** and **Offline**, each with its number of devices.
- **Your network**: the address of this device, the router and the time of the last search, under the filters, with **Search again**, and **Mark all as known** while there are new devices.
- **OK** on a device opens a modal with its kind, maker, model, IP and MAC addresses, when it was first and last seen, its latency and its services, as a configuration page, file sharing, AirPlay, Chromecast or a printer. Its buttons **Rename** it, **Mark as known** or unmark it, **Test again**, which looks at that device alone, **Wake up** a device that is offline, with Wake-on-LAN, and **Forget** it, which asks first.
- The first time it opens, Easy Network searches the network at once. The devices show as they answer, in a second or two, and their names, makers and kinds follow.
- A service searches the network in the background, every 10 minutes by default, and notifies when a new device joins it, as **New device on the network: Galaxy A54**. See [the search in the background](#the-search-in-the-background).
- Interface in English and Brazilian Portuguese.

![A device](resources/screenshots/screenshot-02.jpg)

## Names, kinds and makers

A device gets the first of these names that it has:

1. The name you give it with **Rename**.
2. The name it announces on the network with mDNS (Bonjour), as iPhones, Macs, printers, Chromecasts and many speakers do.
3. The name it gives over UPnP, as smart TVs and routers do.
4. Its NetBIOS name, as Windows computers and file servers have.
5. The host name it announces with mDNS.
6. The name the router knows it by, from the reverse DNS of the router.
7. Without any, its maker, and without a maker, its kind.

Its kind, as **Phone**, **TV or streaming box** or **Camera**, comes from its name, its model, the services it announces, the ports it answers on, and its maker. A name you give it counts first, so **Rename** to `Garage camera` also makes it a camera.

The maker comes from the first half of its MAC address, in the public list of the [IEEE](https://standards-oui.ieee.org/), which Easy Network carries. Phones and tablets often use a private MAC address on each Wi-Fi network, made up by the phone, which has no maker: they show **Private address** in its place. Such a device can show again as new when it changes its address, as after **Forget this network** on the phone.

## Using Easy Network

| Key | On the filters | On the devices | On the modal of a device |
| --- | --- | --- | --- |
| **Up / Down** | Move between the filters. Down after **Offline** reaches **Mark all as known** and **Search again**. | Move between the devices. | Move between the buttons. |
| **Right / OK** | Move to the devices of the filter. | **OK** opens the modal of the device. | **OK** presses the button. |
| **Left** | | Return to the filters. | |
| **Back** | Close Easy Network. | Return to the filters. | Return to the devices. |

## The search in the background

A service of Easy Network searches the network a minute and a half after Kodi starts, and then at the interval of **Settings > Search the network in the background**: every 5, 10 or 30 minutes, or **Off**. With **Notify when a new device joins the network** on, it notifies each device that joins the network for the first time. The devices of the very first search get no notice: they show as **NEW** in the list, for you to review once.

While a video or music plays, the searches are lighter: they do not try the services of the devices. A notice that is due while a video plays waits until it stops. The service does not search while Easy Network is open, which searches by itself.

## How it searches

Easy Network looks at the network of this device, up to 254 addresses, without installing anything:

- It sends a small packet to each address, so that the devices answer with their MAC address, and reads the answers from the ARP table of the system.
- It asks the devices for their names and services with mDNS, UPnP and NetBIOS, and the router for their names with reverse DNS.
- It measures the latency with a ping, and, when nothing plays, tries a few ports of each device for its services: the web, file sharing, SSH, AirPlay, printers, cameras, Chromecast and Kodi. It only opens and closes a connection; it sends nothing and logs in nowhere.

A search takes about 10 seconds. It finds the devices that are on and connected: a phone asleep may not answer, and shows as offline until it wakes up. Devices on another network, as a guest Wi-Fi, do not show.

## AI assistant

With [Easy AI](../script.easy.ai/README.md) turned on, an AI assistant such as Claude or ChatGPT can use Easy Network when you ask it to:

| Tool | What it does |
| --- | --- |
| `network_devices` | The devices on the network, all of them or only the online, new or offline ones: name, kind, maker, IP and MAC addresses, whether each one is online or when it was last seen, whether it is new, and its services. It gives the network, the router, and when it was last searched. |
| `network_scan` | Searches the network now, in about 10 seconds, and tells which devices are online and which are new since the last search. |
| `network_open` | Shows Easy Network on the TV: the list of devices, of a filter, or the modal of a device, named by its name or address. |

`network_devices` answers from the last search, which the service makes every few minutes, so the assistant does not wait; only before the first search, Easy Network searches, once. `network_open` answers at once, before the screen shows. When Easy Network is already open, the screen shows in it, and no second Easy Network opens.

The tools are declared in `resources/mcp.json`, and answered by `resources/lib/assistant.py`.

## With the Monteiro skin

**Network**, after **Speed** under the tiles of the home screen of the Monteiro skin, opens Easy Network, or offers to install it. While the search in the background is on, the number of devices online shows under its name, as **12 online**.

The service sets these properties of the home window, which other skins can show too:

| Property | Example |
| --- | --- |
| `Window(Home).Property(EasyNetwork.Online)` | `12` |
| `Window(Home).Property(EasyNetwork.New)` | `2` |

## Requirements

Easy Network is for Linux, as LibreELEC. It reads the ARP table and the routes of the system, and needs no other program.

## Development

| Path | Purpose |
| --- | --- |
| `default.py` | Opens the main window, or answers the AI assistant of Easy AI when called with `mcp`. |
| `service.py` | Searches the network in the background, gives the notices of new devices, and keeps the number of devices online for the home screen. |
| `resources/lib/gui.py` | Main window, filters, the search while it shows, and the modal of a device. |
| `resources/lib/discovery.py` | The search: the network of this device, the ARP sweep, mDNS, SSDP and UPnP, NetBIOS, reverse DNS, ping, the ports, the makers and the kinds. It does not import Kodi modules: `python3 resources/lib/discovery.py` searches and prints what it found, and `--light` leaves the ports out. |
| `resources/lib/store.py` | The devices kept in `devices.json` of the profile folder, by MAC address: merging each search, the names by source, new and known devices, and the notices. It does not import Kodi modules. |
| `resources/lib/kodi.py` | What the window, the service and the assistant share in Kodi: the strings, the names and kinds as they show, the times, the settings, whether something plays, one search at a time, and the properties of the home screen. |
| `resources/lib/assistant.py` | The tools of the AI assistant of Easy AI, declared in `resources/mcp.json`. |
| `resources/lib/navigation.py` | Requests to show a screen, passed to the Easy Network on screen, so it runs once. |
| `resources/data/oui.tsv.gz` | The makers of the MAC addresses, by their first half, with shortened names. |
| `resources/skins/default/` | Window layouts and icons. |

The window, the service and the assistant run apart, so a change of `devices.json` reads, changes and writes the file under a lock, and only one search runs at a time: a second one waits for it and uses its result. mDNS is asked from a port of its own, as a unicast query, so it works next to the Avahi of LibreELEC, which holds port 5353.

The arguments of `RunScript` open Easy Network on a filter or a device, or show it in the Easy Network already open: `RunScript(script.easy.network,filter=new)` (or `all`, `online`, `offline`), or `device=192.168.0.20`, a name or a MAC address.

The table of makers is generated by `tools/generate_easy_network_oui.py` from the MA-L list of the IEEE, `oui.csv`, which it downloads, or reads from a path. The window layouts are generated by `tools/generate_easy_network_skin.py`, with the palette and parts of the Easy Channel generator. The icon, fanart, header symbol and the icons of the kinds are drawn by `tools/generate_easy_network_art.py`, which needs Pillow and the [Inter](https://rsms.me/inter/) font. The screenshots show sample devices, names and addresses.

## License

MIT. See [LICENSE](LICENSE).
