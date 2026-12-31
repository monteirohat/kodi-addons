"""Finds the devices of the local network and what they are, in plain Python.

A scan sends a small UDP datagram to every address of the network, which makes the system ask each one for its
hardware address (ARP), and reads the answers in /proc/net/arp, or from arp -a where that file is missing. Then it asks
the devices found for their names, each in a language it may speak: mDNS (Apple, Google, printers, Linux), SSDP and
UPnP (TVs, routers, media servers), NetBIOS (Windows, Samba) and the reverse DNS of the router, which knows the names
the devices gave its DHCP. The maker comes from the first half of the hardware address, in resources/data/oui.tsv.gz,
made by tools/generate_easy_network_oui.py. A full scan also tries a few ports of each device, for its services; a
light one, while something plays, does not.

Everything is bounded: few sockets at a time, short timeouts, and a scan takes a few seconds. Avahi holds the mDNS port
5353, so the questions of mDNS go from a port of their own, and the devices answer to it (RFC 6762, 6.7).

Does not import Kodi modules, so it runs with a regular Python 3 interpreter:

    python3 resources/lib/discovery.py [--light] [--json]
"""

import errno
import gzip
import ipaddress
import json
import os
import re
import select
import selectors
import socket
import struct
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "oui.tsv.gz")
MDNS_GROUP = ("224.0.0.251", 5353)
SSDP_GROUP = ("239.255.255.250", 1900)
# A network larger than this is swept in the block of this size around the address of the device.
SMALLEST_PREFIX = 24
# Datagrams sent in a row before a short pause, while sweeping.
BURST, BURST_PAUSE = 16, 0.03
# The ports a full scan tries on each device, how many connections at a time, and how long each may take.
PORTS = (22, 80, 139, 443, 445, 554, 631, 7000, 8008, 8009, 8080, 9090, 9100, 62078)
PORT_LIMIT, PORT_SECONDS = 32, 0.8
# A description of SSDP is read up to this size, from the device itself only.
DESCRIPTION_BYTES, DESCRIPTION_SECONDS = 65536, 2.0

# The services a device offers, by an open port or a type of mDNS. 8080 is the web page of Kodi with 9090, see services.
SERVICES = (
    ("web", (80, 443), ("_http._tcp", "_https._tcp")),
    ("files", (445, 139), ("_smb._tcp", "_afpovertcp._tcp", "_adisk._tcp")),
    ("ssh", (22,), ("_ssh._tcp", "_sftp-ssh._tcp")),
    ("airplay", (7000,), ("_airplay._tcp", "_raop._tcp")),
    ("printer", (631, 9100), ("_ipp._tcp", "_ipps._tcp", "_printer._tcp", "_pdl-datastream._tcp")),
    ("camera", (554,), ("_rtsp._tcp",)),
    ("cast", (8008, 8009), ("_googlecast._tcp",)),
    ("kodi", (9090,), ("_xbmc-jsonrpc._tcp", "_xbmc-jsonrpc-h._tcp")),
    ("spotify", (), ("_spotify-connect._tcp",)),
    ("homekit", (), ("_hap._tcp",)),
)
# The types of mDNS asked for, besides the ones the devices list themselves.
SERVICE_TYPES = ("_airplay._tcp", "_raop._tcp", "_googlecast._tcp", "_companion-link._tcp", "_apple-mobdev2._tcp",
                 "_ipp._tcp", "_ipps._tcp", "_printer._tcp", "_pdl-datastream._tcp", "_smb._tcp", "_afpovertcp._tcp",
                 "_adisk._tcp", "_http._tcp", "_hap._tcp", "_spotify-connect._tcp", "_amzn-wplay._tcp", "_sonos._tcp",
                 "_ssh._tcp", "_sftp-ssh._tcp", "_workstation._tcp", "_xbmc-jsonrpc._tcp", "_androidtvremote2._tcp",
                 "_rtsp._tcp", "_matter._tcp", "_shelly._tcp", "_esphomelib._tcp", "_hue._tcp", "_ewelink._tcp")
# The types whose instance names name a device, the best first.
NAME_TYPES = ("_googlecast._tcp", "_airplay._tcp", "_companion-link._tcp", "_raop._tcp", "_amzn-wplay._tcp",
              "_device-info._tcp", "_spotify-connect._tcp", "_sonos._tcp", "_hap._tcp", "_ipp._tcp", "_ipps._tcp",
              "_printer._tcp", "_pdl-datastream._tcp", "_smb._tcp", "_afpovertcp._tcp", "_adisk._tcp",
              "_workstation._tcp", "_xbmc-jsonrpc._tcp", "_androidtvremote2._tcp", "_matter._tcp", "_shelly._tcp",
              "_esphomelib._tcp", "_hue._tcp", "_ewelink._tcp", "_ssh._tcp", "_sftp-ssh._tcp", "_rtsp._tcp", "_http._tcp")
# The keys of TXT that hold the model, by type.
MODEL_KEYS = (("_googlecast._tcp", "md"), ("_airplay._tcp", "model"), ("_device-info._tcp", "model"),
              ("_raop._tcp", "am"), ("_companion-link._tcp", "rpmd"), ("_hap._tcp", "md"), ("_ipp._tcp", "ty"),
              ("_ipps._tcp", "ty"), ("_printer._tcp", "ty"), ("_pdl-datastream._tcp", "ty"))
# Names of instances that name the service, not the device.
GENERIC_NAMES = {"spotifyconnect", "airplay", "googlecast", "chromecast", "printer", "http", "webserver", "ssh"}
# The order of the sources of names, the best first, after the name the user gives: the name of a service of mDNS, as
# a device shows it, the friendly name of UPnP, the NetBIOS name, the host name of mDNS, and the reverse DNS.
NAME_SOURCES = ("mdns", "ssdp", "netbios", "host", "dns", "self")

KINDS = ("router", "this", "phone", "tablet", "computer", "tv", "speaker", "printer", "camera", "console", "nas", "iot",
         "unknown")
# Words of the names and models of a device, and its kind, in the order they are checked. A word ending in * is the start
# of a word; a word with a space or a hyphen is looked for in the text without spaces, as one.
WORDS = (
    ("console", ("playstation*", "ps3", "ps4", "ps5", "xbox*", "nintendo*", "steamdeck", "steam deck")),
    ("tablet", ("ipad*", "tablet*", "tab", "kindle*", "mediapad*", "matepad*", "galaxy tab")),
    ("tv", ("chromecast*", "googletv*", "google tv", "androidtv*", "android tv", "firetv*", "fire tv", "roku*",
            "appletv*", "apple tv", "bravia*", "webos*", "lgwebostv*", "tv", "smarttv*", "smart tv", "tizen*", "mibox*",
            "mi box", "tvbox*", "tv box", "libreelec*", "coreelec*", "osmc*", "kodi*", "shield*", "aquos*", "vidaa*",
            "televisao", "televisor")),
    ("speaker", ("echo*", "alexa*", "homepod*", "sonos*", "google home", "googlehome*", "nest mini", "nest audio",
                 "nest hub", "soundbar*", "speaker*", "jbl*", "bose*", "caixa de som")),
    ("printer", ("printer*", "impressora*", "laserjet*", "deskjet*", "officejet*", "epson*", "brw*", "brn*", "npi*",
                 "canon*", "lexmark*", "kyocera*", "ricoh*", "xerox*", "ecotank*", "pixma*", "smart tank", "mfc*",
                 "dcp*")),
    ("camera", ("cam", "camera*", "ipcam*", "webcam*", "cctv", "dvr*", "nvr*", "hikvision*", "ezviz*", "imou*",
                "dahua*", "reolink*", "wyze*", "arlo*", "doorbell*", "campainha*")),
    ("nas", ("nas", "synology*", "diskstation*", "qnap*", "mycloud*", "wdmycloud*", "truenas*", "freenas*", "unraid*",
             "readynas*", "openmediavault*")),
    ("iot", ("esp", "esp32*", "esp8266*", "espressif*", "tasmota*", "shelly*", "sonoff*", "tuya*", "smartlife*", "wled*",
             "broadlink*", "ewelink*", "yeelink*", "zhimi*", "lumi*", "chuangmi*", "roborock*", "dreame*", "viomi*",
             "miio*", "smartthings*", "hue*", "wiz*", "lampada*", "lamp*", "bulb*", "tomada*", "plug*", "smartplug*",
             "interruptor*", "nodemcu*", "homeassistant*", "home assistant", "zigbee*", "airpurifier*", "termostato*",
             "thermostat*", "fechadura*", "sensor*", "aspirador*")),
    ("computer", ("macbook*", "imac*", "mac", "macmini*", "mac mini", "macpro*", "desktop*", "laptop*", "notebook*",
                  "pc", "windows*", "ubuntu*", "debian*", "fedora*", "raspberrypi*", "raspberry*",
                  "thinkpad*", "ideapad*", "vivobook*", "zenbook*", "inspiron*", "latitude*", "pavilion*", "aspire*",
                  "chromebook*", "surface*", "workstation*", "servidor*", "server*", "computador*")),
    ("phone", ("iphone*", "android*", "galaxy*", "moto*", "motorola*", "redmi*", "poco*", "pixel*", "oneplus*",
               "realme*", "zenfone*", "xiaomi*", "celular*", "smartphone*", "phone*", "telefone*")),
)
# Makers whose devices are mostly of one kind, as in the shortened names of the OUI table.
VENDORS = (
    ("console", ("nintendo", "sony interactive", "valve")),
    ("camera", ("hikvision", "ezviz", "dahua", "reolink", "axis communications", "hanwha", "uniview", "imou",
                "amcrest", "wyze", "arlo", "ring")),
    ("iot", ("espressif", "tuya", "shelly", "allterco", "itead", "broadlink", "signify", "philips lighting", "lifx",
             "wiz connected", "yeelink", "lumi united", "nanoleaf", "ecobee", "gaoshengda", "seeed", "particle")),
    ("printer", ("seiko epson", "epson", "brother", "canon", "lexmark", "kyocera", "ricoh", "xerox", "zebra")),
    ("nas", ("synology", "qnap", "western digital", "buffalo", "asustor", "terramaster")),
    ("speaker", ("sonos", "bose", "harman", "jbl", "amazon", "denon", "marantz", "bang & olufsen", "ultimate ears",
                 "libratone")),
    ("tv", ("roku", "lg innotek", "tcl", "hisense", "vizio", "tivo", "skyworth", "tp vision", "vestel", "nvidia",
            "google", "funai", "shiyuan", "cvte", "sky uk")),
    ("computer", ("raspberry pi", "intel", "liteon", "lite-on", "hon hai", "dell", "lenovo", "gigabyte", "micro-star",
                  "chicony", "quanta", "compal information", "wistron", "pegatron", "positivo", "acer", "framework")),
    ("router", ("ubiquiti", "mikrotik", "routerboard", "tenda", "mercusys", "netgear", "d-link", "zyxel", "sagemcom",
                "arcadyan", "askey", "technicolor", "mitrastar", "fiberhome", "zte", "nokia shanghai bell", "cisco",
                "linksys", "aruba", "ruckus", "cambium", "eero", "plume", "calix", "actiontec", "commscope", "arris",
                "sercomm", "compal broadband", "vantiva")),
    ("phone", ("motorola", "oneplus", "realme", "oppo", "vivo mobile", "honor device", "nothing technology",
               "fairphone")),
)


class ScanError(Exception):
    """The scan cannot be done, as without a network."""


# The network of this device -------------------------------------------------------------------------------------------

def command(arguments, timeout=5):
    """The output of a command, or "" when it cannot run."""
    try:
        return subprocess.run(arguments, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError, ValueError):
        return ""


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as source:
            return source.read()
    except OSError:
        return None


def parse_route(text):
    """(interface, gateway) of the default route in the text of /proc/net/route, or (None, None)."""
    for line in (text or "").splitlines()[1:]:
        fields = line.split()
        try:
            if len(fields) > 3 and fields[1] == "00000000" and int(fields[3], 16) & 2:
                return fields[0], socket.inet_ntoa(struct.pack("<L", int(fields[2], 16)))
        except (ValueError, struct.error, OSError):
            continue
    return None, None


def parse_addresses(text):
    """[(interface, address, prefix)] of the IPv4 addresses in the output of `ip -o -f inet addr`, but loopback."""
    found = []
    for match in re.finditer(r"^\d+:\s+(\S+)\s+inet\s+(\d{1,3}(?:\.\d{1,3}){3})/(\d{1,2})", text or "", re.M):
        interface, address, prefix = match.group(1), match.group(2), int(match.group(3))
        if not address.startswith("127.") and prefix <= 32:
            found.append((interface.split("@")[0], address, prefix))
    return found


def outgoing_address(towards="8.8.8.8"):
    """The address the device uses to reach towards. Connecting a UDP socket sends nothing."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect((towards, 53))
            return probe.getsockname()[0]
    except OSError:
        return None


def network():
    """This device on its network: {"interface", "address", "prefix", "gateway", "mac", "broadcast"}, with None for
    what is not known. The interface of the default route wins over the others."""
    interface, gateway = parse_route(read("/proc/net/route"))
    addresses = parse_addresses(command(["ip", "-o", "-f", "inet", "addr"]))
    chosen = next((entry for entry in addresses if entry[0] == interface), addresses[0] if addresses else None)
    if chosen:
        interface, address, prefix = chosen
    else:
        address, prefix = outgoing_address() or outgoing_address(gateway or "192.168.0.1"), SMALLEST_PREFIX
    if not address or address.startswith("127."):
        return {"interface": interface, "address": None, "prefix": None, "gateway": gateway, "mac": None, "broadcast": None}
    mac = normal_mac((read("/sys/class/net/%s/address" % interface) or "").strip()) if interface else None
    block = ipaddress.ip_network("%s/%d" % (address, prefix), strict=False)
    return {"interface": interface, "address": address, "prefix": prefix, "gateway": gateway, "mac": mac,
            "broadcast": str(block.broadcast_address) if prefix < 31 else None}


def sweep_hosts(address, prefix):
    """The addresses to look at: the network of the device, or the /24 around its address when the network is larger,
    without the device itself."""
    block = ipaddress.ip_network("%s/%d" % (address, max(prefix, SMALLEST_PREFIX)), strict=False)
    return [str(host) for host in block.hosts() if str(host) != address]


def in_network(address, net):
    try:
        return ipaddress.ip_address(address) in ipaddress.ip_network("%s/%d" % (net["address"], net["prefix"]), strict=False)
    except (ValueError, TypeError, KeyError):
        return False


# Hardware addresses ---------------------------------------------------------------------------------------------------

def normal_mac(text):
    """A hardware address as aa:bb:cc:dd:ee:ff, from 0:1a:2b:3:4:5, AA-BB-CC-DD-EE-FF and the like, or None. Empty,
    broadcast and multicast addresses are None."""
    parts = re.split(r"[:-]", (text or "").strip())
    if len(parts) != 6:
        return None
    try:
        values = [int(part, 16) for part in parts]
    except ValueError:
        return None
    if any(not 0 <= value <= 255 or not 1 <= len(part) <= 2 for value, part in zip(values, parts)):
        return None
    if values[0] & 1 or not any(values):
        return None
    return ":".join("%02x" % value for value in values)


def is_private(mac):
    """Whether a hardware address is made up by the device (locally administered), as the private addresses of Wi-Fi of
    phones, tablets and computers, so it tells no maker."""
    try:
        return bool(int(mac[:2], 16) & 2)
    except (ValueError, TypeError):
        return False


def parse_proc_arp(text, interface=None):
    """{address: mac} of the complete entries (flag 0x2) of /proc/net/arp, on interface when given."""
    found = {}
    for line in (text or "").splitlines()[1:]:
        fields = line.split()
        if len(fields) < 6:
            continue
        try:
            flags = int(fields[2], 16)
        except ValueError:
            continue
        mac = normal_mac(fields[3])
        if flags & 2 and mac and (not interface or fields[5] == interface):
            found[fields[0]] = mac
    return found


ARP_LINE = re.compile(r"\(?(\d{1,3}(?:\.\d{1,3}){3})\)?\s+(?:at\s+)?([0-9A-Fa-f]{1,2}(?:[:-][0-9A-Fa-f]{1,2}){5})(?![0-9A-Fa-f:-])")


def parse_arp_a(text):
    """{address: mac} of the output of arp -a: of Linux and BusyBox, macOS and BSD, and Windows."""
    found = {}
    for line in (text or "").splitlines():
        if "incomplete" in line.lower():
            continue
        match = ARP_LINE.search(line)
        if match:
            mac = normal_mac(match.group(2))
            if mac:
                found[match.group(1)] = mac
    return found


def arp_table(interface=None):
    """{address: mac} the system knows, or None when it cannot be read."""
    text = read("/proc/net/arp")
    if text is not None:
        return parse_proc_arp(text, interface)
    output = command(["arp", "-an"]) or command(["arp", "-a"])
    return parse_arp_a(output) if output else None


def poke(hosts, port=9, stop=None):
    """Send a small UDP datagram to each host, so the system asks for its hardware address. Port 9 discards it."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setblocking(False)
        for index, host in enumerate(hosts):
            try:
                sock.sendto(b"\0", (host, port))
            except OSError:
                pass
            if index % BURST == BURST - 1:
                if stop and stop():
                    return
                time.sleep(BURST_PAUSE)


def wake(mac, broadcast=None):
    """Send the magic packet of Wake-on-LAN to a hardware address, to the broadcast of the network and to all."""
    packet = b"\xff" * 6 + bytes.fromhex(mac.replace(":", "")) * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for target in dict.fromkeys(address for address in (broadcast, "255.255.255.255") if address):
            sock.sendto(packet, (target, 9))


# The maker ------------------------------------------------------------------------------------------------------------

_vendors = {}
_vendors_lock = threading.Lock()


def vendors(macs, path=DATA):
    """{mac: maker} of the addresses whose first half the OUI table knows. A private address has none. The table is read
    once for the addresses not asked before."""
    with _vendors_lock:
        wanted = {}
        for mac in macs:
            if mac and not is_private(mac) and mac[:8] not in _vendors:
                wanted[mac[:8].replace(":", "").upper()] = mac[:8]
        if wanted:
            for prefix in wanted.values():
                _vendors[prefix] = None
            try:
                with gzip.open(path, "rt", encoding="utf-8") as source:
                    for line in source:
                        prefix, _, name = line.rstrip("\n").partition("\t")
                        if prefix in wanted:
                            _vendors[wanted[prefix]] = name
            except (OSError, EOFError, ValueError):
                pass
        return {mac: _vendors.get(mac[:8]) for mac in macs if mac and _vendors.get(mac[:8])}


# DNS messages, for mDNS and the reverse DNS ---------------------------------------------------------------------------

A, PTR, TXT, AAAA, SRV, NBSTAT = 1, 12, 16, 28, 33, 33


class DNSError(ValueError):
    pass


def encode_name(name):
    """The labels of a name, as a DNS message carries them."""
    labels = name if isinstance(name, tuple) else tuple(name.rstrip(".").split("."))
    out = b""
    for label in labels:
        raw = label.encode("utf-8")
        if not 0 < len(raw) < 64:
            raise DNSError("bad label %r" % label)
        out += bytes([len(raw)]) + raw
    if len(out) > 254:
        raise DNSError("name too long")
    return out + b"\0"


def build_query(questions, ident=0, recursion=False):
    """A DNS query of [(name, type)]."""
    header = struct.pack("!HHHHHH", ident & 0xFFFF, 0x0100 if recursion else 0, len(questions), 0, 0, 0)
    return header + b"".join(encode_name(name) + struct.pack("!HH", kind, 1) for name, kind in questions)


def read_name(data, offset):
    """(labels, offset after the name) of the name at offset. Follows the pointers of compression, a bounded number of
    them, so a loop or a pointer out of the message raises DNSError."""
    labels, end, jumps, size = [], None, 0, 0
    while True:
        if offset >= len(data):
            raise DNSError("truncated name")
        length = data[offset]
        if length & 0xC0 == 0xC0:
            if offset + 1 >= len(data):
                raise DNSError("truncated pointer")
            pointer = ((length & 0x3F) << 8) | data[offset + 1]
            if end is None:
                end = offset + 2
            jumps += 1
            if jumps > 32 or pointer >= len(data):
                raise DNSError("bad pointer")
            offset = pointer
            continue
        if length & 0xC0:
            raise DNSError("bad label type")
        offset += 1
        if not length:
            break
        if offset + length > len(data):
            raise DNSError("truncated label")
        size += length + 1
        if size > 255:
            raise DNSError("name too long")
        labels.append(data[offset:offset + length].decode("utf-8", "replace"))
        offset += length
    return tuple(labels), (end if end is not None else offset)


def parse_txt(data):
    """{key: value} of the strings of a TXT record, keys in lower case. A key without = has the value ""."""
    found, offset = {}, 0
    while offset < len(data):
        length = data[offset]
        chunk = data[offset + 1:offset + 1 + length].decode("utf-8", "replace")
        offset += 1 + length
        key, _, value = chunk.partition("=")
        if key and key.lower() not in found:
            found[key.lower()] = value
    return found


def parse_rdata(data, offset, length, kind):
    end = offset + length
    if kind == A:
        return socket.inet_ntoa(data[offset:end]) if length == 4 else None
    if kind == AAAA:
        return socket.inet_ntop(socket.AF_INET6, data[offset:end]) if length == 16 else None
    if kind in (PTR, 5):
        return read_name(data, offset)[0]
    if kind == SRV:
        if length < 7:
            return None
        priority, weight, port = struct.unpack_from("!HHH", data, offset)
        return {"port": port, "target": read_name(data, offset + 6)[0]}
    if kind == TXT:
        return parse_txt(data[offset:end])
    return data[offset:end]


def parse_message(data):
    """A DNS message: {"id", "flags", "questions": [(labels, type)], "records": [{"name": labels, "type", "ttl",
    "data"}]}, with the answers, authority and additional records together. Raises DNSError without a header; a broken
    record ends the records, and the ones before it are kept."""
    if len(data) < 12:
        raise DNSError("short message")
    ident, flags, questions, answers, authority, additional = struct.unpack_from("!HHHHHH", data)
    message = {"id": ident, "flags": flags, "questions": [], "records": []}
    offset = 12
    try:
        for _ in range(questions):
            name, offset = read_name(data, offset)
            if offset + 4 > len(data):
                raise DNSError("truncated question")
            message["questions"].append((name, struct.unpack_from("!H", data, offset)[0]))
            offset += 4
        for _ in range(answers + authority + additional):
            name, offset = read_name(data, offset)
            if offset + 10 > len(data):
                raise DNSError("truncated record")
            kind, _, ttl, length = struct.unpack_from("!HHIH", data, offset)
            offset += 10
            if offset + length > len(data):
                raise DNSError("truncated data")
            try:
                value = parse_rdata(data, offset, length, kind)
            except (DNSError, ValueError, OSError, struct.error):
                value = None
            message["records"].append({"name": name, "type": kind, "ttl": ttl, "data": value})
            offset += length
    except (DNSError, struct.error):
        message["truncated"] = True
    return message


def reverse_name(address):
    return tuple(reversed(address.split("."))) + ("in-addr", "arpa")


def address_of_reverse(labels):
    """The address of a reverse name, as 5.0.168.192.in-addr.arpa, or None."""
    lower = [label.lower() for label in labels]
    if len(lower) == 6 and lower[4:] == ["in-addr", "arpa"] and all(part.isdigit() for part in lower[:4]):
        return ".".join(reversed(lower[:4]))
    return None


# Receiving answers ----------------------------------------------------------------------------------------------------

def receive(sock, seconds, handle, stop=None):
    """Hand each datagram that arrives within seconds to handle(data, address). A datagram it cannot read is skipped."""
    deadline = time.monotonic() + seconds
    while True:
        left = deadline - time.monotonic()
        if left <= 0 or (stop and stop()):
            return
        try:
            ready, _, _ = select.select([sock], [], [], min(left, 0.2))
        except (OSError, ValueError):
            return
        if not ready:
            continue
        try:
            data, address = sock.recvfrom(65535)
        except OSError:
            continue
        try:
            handle(data, address)
        except (ValueError, KeyError, IndexError, TypeError, struct.error, UnicodeError):
            continue


def multicast_socket(local_address, ttl=255):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, ttl)
        if local_address:
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(local_address))
    except OSError:
        pass
    sock.bind(("", 0))
    return sock


def send(sock, data, target):
    try:
        sock.sendto(data, target)
    except OSError:
        pass


# mDNS -----------------------------------------------------------------------------------------------------------------

def service_parts(labels):
    """(instance, type) of the name of an instance of a service, as ("Sala", "_airplay._tcp") of
    Sala._airplay._tcp.local, or None."""
    lower = [label.lower() for label in labels]
    if len(lower) >= 4 and lower[-1] == "local" and lower[-2] in ("_tcp", "_udp") and lower[-3].startswith("_") \
            and lower[-4] != "_sub":
        return ".".join(labels[:-3]), lower[-3] + "." + lower[-2]
    return None


def clean_instance(kind, instance, txt):
    """The name of a device in the name of an instance of its service, or None when it is only an id."""
    if kind == "_googlecast._tcp":
        return txt.get("fn") or None
    if kind == "_amzn-wplay._tcp" and txt.get("n"):
        return txt["n"]
    name = instance
    if kind == "_raop._tcp":
        name = re.sub(r"^[0-9A-Fa-f]{12}@", "", name)
    if kind == "_workstation._tcp":
        name = re.sub(r"\s*\[[0-9A-Fa-f:]{11,17}\]$", "", name)
    # Ids that follow a name, as Shelly1-A1B2C3D4E5F6 or Chromecast-0123456789abcdef, and the number mDNS adds to a
    # name taken, as Sala (2) or Sala #2.
    name = re.sub(r"[-_ ][0-9A-Fa-f]{12,}$", "", name)
    name = re.sub(r"\s*(#\d+|\(\d+\))$", "", name)
    if re.fullmatch(r"[0-9A-Fa-f-]{12,}", name) or plain(name).replace(" ", "") in GENERIC_NAMES:
        return None
    return name


class MDNS:
    """The answers of mDNS, gathered from every device, and what they say of each address."""

    def __init__(self):
        self.addresses = {}   # host name in lower case: [addresses]
        self.hosts = {}       # address: host name
        self.instances = {}   # instance name in lower case: (labels, instance, type, address it came from)
        self.services = {}    # instance name in lower case: (target host in lower case, port)
        self.texts = {}       # instance name in lower case: {key: value}
        self.types = set()    # types the devices listed

    def instance(self, labels, source):
        parts = service_parts(labels)
        key = ".".join(labels).lower()
        if parts and key not in self.instances:
            self.instances[key] = (labels, parts[0], parts[1], source)
        return key if parts else None

    def add(self, message, source):
        for record in message["records"]:
            name, kind, value = record["name"], record["type"], record["data"]
            if value is None or not name:
                continue
            key = ".".join(name).lower()
            if kind == A and key.endswith(".local"):
                known = self.addresses.setdefault(key, [])
                if value not in known:
                    known.append(value)
                if value == source or source not in known:
                    self.hosts.setdefault(value, name[0])
            elif kind == PTR and isinstance(value, tuple) and value:
                reverse = address_of_reverse(name)
                if reverse:
                    self.hosts[reverse] = value[0]
                elif key == "_services._dns-sd._udp.local":
                    if len(value) == 3 and value[0].startswith("_"):
                        self.types.add((value[0] + "." + value[1]).lower())
                else:
                    self.instance(value, source)
            elif kind == SRV and isinstance(value, dict) and self.instance(name, source):
                self.services[key] = (".".join(value["target"]).lower(), value["port"])
            elif kind == TXT and isinstance(value, dict) and self.instance(name, source):
                self.texts[key] = value

    def owner(self, key):
        """The address of an instance: of the host its SRV names, the one it answered from when it has several, else
        the address of the device that told of it."""
        source = self.instances[key][3]
        target = self.services.get(key)
        known = self.addresses.get(target[0], []) if target else []
        if known:
            return source if source in known else known[0]
        return source

    def devices(self):
        """{address: {"names": [(rank, name)], "types": set, "model": str, "host": str}}"""
        found = {}
        entry = lambda address: found.setdefault(address, {"names": [], "types": set(), "models": [], "host": None})
        for key, (_, instance, kind, _) in self.instances.items():
            device = entry(self.owner(key))
            device["types"].add(kind)
            txt = self.texts.get(key, {})
            if kind in NAME_TYPES:
                name = clean_instance(kind, instance, txt)
                if name:
                    device["names"].append((NAME_TYPES.index(kind), name))
            for rank, (model_kind, model_key) in enumerate(MODEL_KEYS):
                if kind == model_kind and txt.get(model_key):
                    device["models"].append((rank, txt[model_key]))
        for address, host in self.hosts.items():
            entry(address)["host"] = host
        for device in found.values():
            device["names"].sort(key=lambda pair: pair[0])
            device["models"].sort(key=lambda pair: pair[0])
            device["model"] = device["models"][0][1] if device["models"] else None
            del device["models"]
        return found

    def missing(self):
        """What to ask again: the SRV or TXT of the instances whose records did not come, and the address of the hosts
        they name. [(address to ask, labels, type)]"""
        asks = []
        for key, (labels, _, _, source) in self.instances.items():
            if key not in self.services:
                asks.append((source, labels, SRV))
            if key not in self.texts:
                asks.append((source, labels, TXT))
        for key, (target, _) in self.services.items():
            if target not in self.addresses:
                asks.append((self.instances[key][3], tuple(target.split(".")), A))
        return asks


def mdns(local_address, hosts, wait=2.0, stop=None):
    """Ask the devices for their services and names by mDNS: the types they offer, the instances of the usual types,
    and the name of each host by its address. Returns MDNS."""
    found = MDNS()
    sock = multicast_socket(local_address)
    try:
        handle = lambda data, address: found.add(parse_message(data), address[0])
        types = [("_services._dns-sd._udp.local", PTR)] + [(kind + ".local", PTR) for kind in SERVICE_TYPES]
        packets = [build_query(types[index:index + 4]) for index in range(0, len(types), 4)]
        for packet in packets:
            send(sock, packet, MDNS_GROUP)
        # The name of each host, asked of the host itself.
        for host in hosts:
            send(sock, build_query([(reverse_name(host), PTR)]), (host, 5353))
        receive(sock, wait / 2, handle, stop)
        # Multicast gets lost on Wi-Fi: once more, with the types the devices listed meanwhile.
        extra = [(kind + ".local", PTR) for kind in sorted(found.types - set(SERVICE_TYPES))]
        for packet in packets + [build_query(extra[index:index + 4]) for index in range(0, len(extra), 4)]:
            send(sock, packet, MDNS_GROUP)
        receive(sock, wait / 2, handle, stop)
        asks = found.missing()
        for source, labels, kind in asks[:64]:
            try:
                send(sock, build_query([(labels, kind)]), (source, 5353))
            except DNSError:
                continue
        if asks:
            receive(sock, 0.7, handle, stop)
    finally:
        sock.close()
    return found


# SSDP and UPnP --------------------------------------------------------------------------------------------------------

def parse_ssdp(data):
    """The headers of an answer of SSDP, in lower case, or None when it is not one."""
    text = data.decode("utf-8", "replace")
    lines = text.split("\r\n") if "\r\n" in text else text.split("\n")
    if not lines or not re.match(r"HTTP/1\.\d 200", lines[0]):
        return None
    headers = {}
    for line in lines[1:]:
        name, colon, value = line.partition(":")
        if colon and name.strip():
            headers.setdefault(name.strip().lower(), value.strip())
    return headers


def parse_description(data):
    """{"friendly_name", "manufacturer", "model", "description", "device_type"} of the description of a UPnP device,
    from its root device, or None. A description with a DOCTYPE or entities is refused."""
    if not data or b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        return None
    try:
        root = ElementTree.fromstring(data)
    except (ElementTree.ParseError, ValueError):
        return None
    device = next((element for element in root.iter() if element.tag.rsplit("}", 1)[-1] == "device"), None)
    if device is None:
        return None
    fields = {"friendlyName": "friendly_name", "manufacturer": "manufacturer", "modelName": "model",
              "modelDescription": "description", "deviceType": "device_type"}
    found = {}
    for child in device:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag in fields and child.text and child.text.strip():
            found[fields[tag]] = child.text.strip()[:120]
    return found or None


def fetch_description(url, timeout=DESCRIPTION_SECONDS, limit=DESCRIPTION_BYTES):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(urllib.request.Request(url, headers={"User-Agent": "Easy Network"}), timeout=timeout) as response:
            return parse_description(response.read(limit))
    except Exception:
        return None


def ssdp(local_address, net, wait=2.5, stop=None):
    """Ask the UPnP devices to show themselves, and read the description of each from the device itself.
    {address: {"server", "types": [...], "friendly_name", "manufacturer", "model", "description", "device_type"}}"""
    answers = {}
    sock = multicast_socket(local_address, ttl=2)

    def handle(data, address):
        headers = parse_ssdp(data)
        if headers is None or not in_network(address[0], net):
            return
        entry = answers.setdefault(address[0], {"locations": [], "server": "", "types": []})
        location = headers.get("location", "")
        if location and location not in entry["locations"]:
            # The root device first, as its description names the device.
            entry["locations"].insert(0 if "rootdevice" in headers.get("st", "") else len(entry["locations"]), location)
        entry["server"] = entry["server"] or headers.get("server", "")[:120]
        kind = headers.get("st", "")
        if kind and kind not in entry["types"] and len(entry["types"]) < 20:
            entry["types"].append(kind[:120])

    try:
        for search in ("ssdp:all", "upnp:rootdevice", "ssdp:all"):
            message = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\n"
                       "ST: %s\r\n\r\n" % search).encode("ascii")
            send(sock, message, SSDP_GROUP)
            receive(sock, 0.25, handle, stop)
        receive(sock, max(0.0, wait - 0.75), handle, stop)
    finally:
        sock.close()
    found, wanted, lock = {}, [], threading.Lock()

    def describe(address, urls, deadline):
        # A device may list several descriptions, some of them for one of its services only, or that fail: the first
        # that names the device is kept.
        for url in urls[:4]:
            left = deadline - time.monotonic()
            if left < 0.2:
                return
            description = fetch_description(url, timeout=min(DESCRIPTION_SECONDS, left))
            if description:
                with lock:
                    found[address].update(description)
                return

    for address, entry in answers.items():
        found[address] = {"server": entry["server"], "types": entry["types"]}
        # Only from the device itself, over HTTP.
        urls = [url for url in entry["locations"] if urllib.parse.urlsplit(url).scheme == "http"
                and urllib.parse.urlsplit(url).hostname == address]
        if urls:
            wanted.append((address, urls))
    for start in range(0, len(wanted), 8):
        if stop and stop():
            break
        deadline = time.monotonic() + DESCRIPTION_SECONDS + 0.5
        batch = [threading.Thread(target=describe, args=(address, urls, deadline), daemon=True)
                 for address, urls in wanted[start:start + 8]]
        for thread in batch:
            thread.start()
        for thread in batch:
            thread.join(max(0.0, deadline - time.monotonic()) + 0.1)
    with lock:
        return {address: dict(entry) for address, entry in found.items()}


# NetBIOS --------------------------------------------------------------------------------------------------------------

def netbios_query(ident):
    """A node status request of NetBIOS (NBSTAT), for the name *."""
    name = b"\x20" + b"CK" + b"A" * 30 + b"\x00"
    return struct.pack("!HHHHHH", ident & 0xFFFF, 0, 1, 0, 0, 0) + name + struct.pack("!HH", NBSTAT, 1)


def parse_netbios(data):
    """{"name", "group", "mac"} of a node status answer of NetBIOS, or None."""
    if len(data) < 12:
        return None
    _, flags, questions, answers, _, _ = struct.unpack_from("!HHHHHH", data)
    if not flags & 0x8000 or not answers:
        return None
    offset = 12
    for _ in range(questions):
        offset = read_name(data, offset)[1] + 4
    offset = read_name(data, offset)[1]
    if offset + 11 > len(data):
        return None
    kind, _, _, length = struct.unpack_from("!HHIH", data, offset)
    offset += 10
    if kind != NBSTAT:
        return None
    end = min(len(data), offset + length)
    count = data[offset]
    offset += 1
    names = []
    for _ in range(count):
        if offset + 18 > end:
            break
        raw = data[offset:offset + 15].decode("latin-1").rstrip(" \0")
        suffix, flags = data[offset + 15], struct.unpack_from("!H", data, offset + 16)[0]
        names.append((raw, suffix, bool(flags & 0x8000)))
        offset += 18
    name = next((raw for raw, suffix, group in names if suffix == 0 and not group and raw), None) or \
        next((raw for raw, suffix, group in names if suffix == 0x20 and not group and raw), None)
    if not name:
        return None
    group = next((raw for raw, suffix, is_group in names if suffix == 0 and is_group and raw), None)
    mac = normal_mac(":".join("%02x" % value for value in data[offset:offset + 6])) if offset + 6 <= end else None
    return {"name": name, "group": group, "mac": mac}


def netbios(hosts, wait=1.0, stop=None):
    """{address: name} of the devices that answer NetBIOS, as Windows computers and Samba."""
    found = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("", 0))
        for index, host in enumerate(hosts):
            send(sock, netbios_query(index + 1), (host, 137))

        def handle(data, address):
            answer = parse_netbios(data)
            if answer and address[0] in hosts:
                found[address[0]] = answer["name"]

        receive(sock, wait, handle, stop)
    return found


# Reverse DNS ----------------------------------------------------------------------------------------------------------

def private_servers(gateway):
    """The servers of DNS to ask for the names of the network: the router, and the servers of /etc/resolv.conf in a
    private network, as the names of a home network mean nothing to the servers of the internet."""
    servers = [gateway] if gateway else []
    for match in re.finditer(r"^\s*nameserver\s+(\d{1,3}(?:\.\d{1,3}){3})", read("/etc/resolv.conf") or "", re.M):
        try:
            address = ipaddress.ip_address(match.group(1))
        except ValueError:
            continue
        if address.is_private and not address.is_loopback and str(address) not in servers:
            servers.append(str(address))
    return servers[:3]


def clean_dns_name(name, address):
    """The name of a device in a reverse name, as Galaxy-A52 of Galaxy-A52.lan, or None when it says nothing."""
    label = (name[0] if isinstance(name, tuple) and name else str(name or "").split(".")[0]).strip()
    if not label or label.lower() in ("localhost", "unknown", "*") or re.fullmatch(r"[\d.-]+", label):
        return None
    if all(part in re.findall(r"\d+", label) for part in address.split(".")[2:]) and "-" in label:
        # Made of the address, as 192-168-0-5.
        return None
    return label


def reverse_dns(hosts, servers, wait=1.5, stop=None):
    """{address: name} the servers give for the addresses, as the router does with the names of DHCP."""
    found, asked = {}, {}
    if not servers or not hosts:
        return found
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("", 0))
        ident = int.from_bytes(os.urandom(2), "big")
        for server in servers:
            for host in hosts:
                ident = (ident + 1) & 0xFFFF
                asked[ident] = host
                send(sock, build_query([(reverse_name(host), PTR)], ident, recursion=True), (server, 53))

        def handle(data, address):
            if address[0] not in servers:
                return
            message = parse_message(data)
            host = asked.get(message["id"])
            if not host or host in found:
                return
            for record in message["records"]:
                if record["type"] == PTR and isinstance(record["data"], tuple):
                    name = clean_dns_name(record["data"], host)
                    if name:
                        found[host] = name
                        break

        receive(sock, wait, handle, stop)
    return found


# Latency, by ICMP echo ------------------------------------------------------------------------------------------------

def checksum(data):
    if len(data) % 2:
        data += b"\0"
    total = sum(struct.unpack("!%dH" % (len(data) // 2), data))
    total = (total >> 16) + (total & 0xFFFF)
    total += total >> 16
    return ~total & 0xFFFF


def ping(hosts, wait=1.0, stop=None):
    """{address: milliseconds} of the hosts that answer an ICMP echo. Uses the unprivileged ICMP socket of Linux, or a
    raw one as root; {} when neither can be opened."""
    raw = False
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
    except OSError:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
            raw = True
        except OSError:
            return {}
    found, sent = {}, {}
    ident = os.getpid() & 0xFFFF
    with sock:
        for sequence, host in enumerate(hosts):
            body = struct.pack("!HH", ident, sequence & 0xFFFF) + b"easy-network"
            packet = struct.pack("!BBH", 8, 0, checksum(b"\x08\x00\x00\x00" + body)) + body
            sent[host] = time.monotonic()
            send(sock, packet, (host, 0))

        def handle(data, address):
            if raw:
                data = data[(data[0] & 0x0F) * 4:]
            if len(data) >= 8 and data[0] == 0 and address[0] in sent and address[0] not in found:
                if raw and struct.unpack_from("!H", data, 4)[0] != ident:
                    return
                found[address[0]] = round((time.monotonic() - sent[address[0]]) * 1000, 1)

        receive(sock, wait, handle, stop)
    return found


# Ports ----------------------------------------------------------------------------------------------------------------

def check_ports(targets, timeout=PORT_SECONDS, limit=PORT_LIMIT, stop=None):
    """Try to connect to each (address, port), a few at a time. Returns ({address: [open ports]}, {address: ms}), the
    second with the time of the first answer of each address, open or refused."""
    opened, answered = {}, {}
    pending, active = list(targets), {}
    selector = selectors.DefaultSelector()
    waiting = (errno.EINPROGRESS, errno.EWOULDBLOCK, errno.EAGAIN, getattr(errno, "WSAEWOULDBLOCK", -1))
    try:
        while pending or active:
            if stop and stop():
                break
            while pending and len(active) < limit:
                address, port = pending.pop(0)
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.setblocking(False)
                started = time.monotonic()
                result = sock.connect_ex((address, port))
                if result == 0:
                    opened.setdefault(address, []).append(port)
                    answered.setdefault(address, 0.5)
                    sock.close()
                elif result in waiting:
                    selector.register(sock, selectors.EVENT_WRITE)
                    active[sock] = (address, port, started)
                else:
                    if result == errno.ECONNREFUSED:
                        answered.setdefault(address, 0.5)
                    sock.close()
            for key, _ in selector.select(0.05):
                sock = key.fileobj
                address, port, started = active.pop(sock)
                selector.unregister(sock)
                result = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                if result in (0, errno.ECONNREFUSED):
                    answered.setdefault(address, round((time.monotonic() - started) * 1000, 1))
                    if result == 0:
                        opened.setdefault(address, []).append(port)
                sock.close()
            now = time.monotonic()
            for sock, (address, port, started) in list(active.items()):
                if now - started > timeout:
                    del active[sock]
                    selector.unregister(sock)
                    sock.close()
    finally:
        for sock in active:
            sock.close()
        selector.close()
    for ports in opened.values():
        ports.sort()
    return opened, answered


# What a device is -----------------------------------------------------------------------------------------------------

def plain(text):
    """Lower case without accents, for comparing words."""
    return unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii").lower()


def word_kind(texts):
    """The kind that the words of the texts say, or None."""
    tokens, compact = set(), []
    for text in texts:
        if text:
            lower = plain(text)
            tokens.update(token for token in re.split(r"[^a-z0-9]+", lower) if token)
            compact.append(re.sub(r"[^a-z0-9]+", "", lower))
    joined = " ".join(compact)
    for kind, words in WORDS:
        for word in words:
            if " " in word or "-" in word:
                if re.sub(r"[^a-z0-9]+", "", word) in joined:
                    return kind
            elif word.endswith("*"):
                if any(token.startswith(word[:-1]) for token in tokens):
                    return kind
            elif word in tokens:
                return kind
    return None


# Whole words only, so that Intel is not Intelbras and Ring is not Spring.
VENDOR_PATTERNS = tuple((kind, re.compile(r"(?<![a-z0-9])(%s)(?![a-z0-9])" % "|".join(re.escape(name) for name in names)))
                        for kind, names in VENDORS)


def vendor_kind(vendor):
    lower = plain(vendor)
    if not lower:
        return None
    for kind, pattern in VENDOR_PATTERNS:
        if pattern.search(lower):
            return kind
    return None


def apple_kind(model):
    """The kind of an Apple device by the model it gives, as AppleTV11,1 or MacBookPro18,3, or None."""
    lower = plain(model)
    for prefix, kind in (("appletv", "tv"), ("audioaccessory", "speaker"), ("homepod", "speaker"), ("iphone", "phone"),
                         ("ipod", "phone"), ("ipad", "tablet"), ("macbook", "computer"), ("imac", "computer"),
                         ("macmini", "computer"), ("macpro", "computer"), ("macstudio", "computer"),
                         ("mac", "computer")):
        if lower.startswith(prefix) and (prefix != "mac" or re.match(r"mac\d", lower)):
            return kind
    return None


def classify(device):
    """The kind of a device, one of KINDS, by what is known of it: whether it is this device or the router, the name the
    user gave, its model, its services of mDNS and UPnP, its open ports, the words of its names, its maker, and whether
    its hardware address is private, in this order."""
    if device.get("self"):
        return "this"
    if device.get("gateway"):
        return "router"
    names = device.get("names") or {}
    upnp = device.get("ssdp") or {}
    types = set(device.get("mdns_types") or ())
    ports = set(device.get("ports") or ())
    model = device.get("model") or ""
    kind = word_kind([device.get("user_name")]) or apple_kind(model)
    if kind:
        return kind
    upnp_text = plain(" ".join(str(upnp.get(key) or "") for key in ("device_type", "manufacturer", "model",
                                                                    "friendly_name", "server", "description")))
    upnp_types = plain(" ".join(upnp.get("types") or ()))
    words = [model] + [names.get(source) for source in NAME_SOURCES if source != "self"] + \
        [upnp.get("friendly_name"), upnp.get("model"), upnp.get("description")]
    said = word_kind(words)
    if "_googlecast._tcp" in types:
        return "speaker" if said == "speaker" else "tv"
    if types & {"_sonos._tcp"} or "zoneplayer" in upnp_text:
        return "speaker"
    if types & {"_ipp._tcp", "_ipps._tcp", "_printer._tcp", "_pdl-datastream._tcp"} or ":printer:" in upnp_types:
        return "printer"
    if types & {"_amzn-wplay._tcp", "_androidtvremote2._tcp", "_xbmc-jsonrpc._tcp"} or "dial-multiscreen" in upnp_types \
            or "roku" in upnp_text:
        return "tv"
    if "_airplay._tcp" in types:
        return said if said in ("speaker", "computer") else "tv"
    if "_raop._tcp" in types:
        return said if said in ("tv", "computer") else "speaker"
    if types & {"_hap._tcp", "_matter._tcp", "_shelly._tcp", "_esphomelib._tcp", "_hue._tcp", "_ewelink._tcp"}:
        # Speakers and TVs are hubs of the smart home too.
        return said if said in ("speaker", "tv") else "speaker" if vendor_kind(device.get("vendor")) == "speaker" else "iot"
    if "microsoft-windows" in upnp_text:
        return said if said in ("tv", "console") else "computer"
    if "mediarenderer" in upnp_text or "mediarenderer" in upnp_types:
        return said if said in ("speaker", "console") else "tv"
    if types & {"_rtsp._tcp"} or "camera" in upnp_text:
        return "camera"
    if "xbox" in upnp_text or "playstation" in upnp_text:
        return "console"
    if ports & {8008, 8009}:
        return "speaker" if said == "speaker" else "tv"
    if ports & {9100, 631}:
        return "printer"
    if 554 in ports and not ports & {22, 445, 139}:
        return "camera"
    if said:
        return said
    if types & {"_companion-link._tcp", "_apple-mobdev2._tcp"} or 62078 in ports:
        return "phone"
    if "_spotify-connect._tcp" in types:
        return vendor_kind(device.get("vendor")) if vendor_kind(device.get("vendor")) in ("tv", "computer") else "speaker"
    if types & {"_adisk._tcp"}:
        return "nas"
    if types & {"_smb._tcp", "_afpovertcp._tcp", "_workstation._tcp", "_ssh._tcp", "_sftp-ssh._tcp"} \
            or ports & {22, 139, 445}:
        return "nas" if vendor_kind(device.get("vendor")) == "nas" else "computer"
    if ports & {9090, 7000}:
        return "tv"
    if "mediaserver" in upnp_text or "internetgatewaydevice" in upnp_text or "wfadevice" in upnp_text:
        return "nas" if "mediaserver" in upnp_text else "router"
    kind = vendor_kind(device.get("vendor"))
    if kind:
        return kind
    if device.get("mac") and is_private(device["mac"]):
        return "phone"
    return "unknown"


def services(device):
    """The services of a device, as keys of SERVICES, by its open ports and its types of mDNS."""
    ports = set(device.get("ports") or ())
    types = set(device.get("mdns_types") or ())
    found = [key for key, numbers, kinds in SERVICES if ports & set(numbers) or types & set(kinds)]
    # 8080 is the web page of Kodi when its 9090 answers too.
    if 8080 in ports and "kodi" not in found and "web" not in found:
        found.insert(0, "web")
    return found


def best_name(device):
    """The name to show of a device: the one the user gave, else the best source, or None."""
    if device.get("user_name"):
        return device["user_name"]
    names = device.get("names") or {}
    return next((names[source] for source in NAME_SOURCES if names.get(source)), None)


def clean_name(name):
    """A name fit to show, or None."""
    name = re.sub(r"[\x00-\x1f\x7f]+", " ", str(name or "")).strip()
    name = re.sub(r"\.local\.?$", "", name)
    # Samsung puts [TV] or [AV] before the name the user gave.
    name = re.sub(r"^\[(tv|av)\]\s*", "", name, flags=re.IGNORECASE)
    if not name or name.lower() in ("localhost", "unknown", "none", "(none)") or re.fullmatch(r"[\d.:]+", name):
        return None
    return name[:60]


# A scan ---------------------------------------------------------------------------------------------------------------

def scan(light=False, only=None, progress=None, stop=None, net=None, sweep_seconds=2.6, quiet=None):
    """Look at the whole network, or only at one address. progress(percent, result) is called as devices are found and
    named, with what is known so far; stop() True ends the scan early. A light scan tries no port, and quiet() True, as
    when something starts to play, stops trying them and makes the scan light. Returns the result: {"network",
    "devices", "started", "seconds", "light", "only"}, a device being {"ip", "mac", "self", "gateway", "names":
    {source: name}, "vendor", "model", "mdns_types", "ssdp", "ports", "latency", "kind"}. Raises ScanError without a
    network."""
    stop = stop or (lambda: False)
    quiet = quiet or (lambda: False)
    hushed = []
    started, clock = time.time(), time.monotonic()
    net = net or network()
    if not net.get("address"):
        raise ScanError("no network")
    devices, lock = {}, threading.RLock()

    def entry(address):
        device = devices.get(address)
        if device is None:
            device = devices[address] = {"ip": address, "mac": None, "self": False, "gateway": address == net["gateway"],
                                         "names": {}, "vendor": None, "model": None, "mdns_types": [], "ssdp": {},
                                         "ports": [], "latency": None, "kind": "unknown"}
        return device

    def result():
        with lock:
            found = [dict(device, names=dict(device["names"])) for device in devices.values()]
        makers = vendors([device["mac"] for device in found])
        for device in found:
            device["vendor"] = makers.get(device["mac"])
            device["kind"] = classify(device)
        return {"network": dict(net), "devices": found, "started": started, "seconds": round(time.monotonic() - clock, 1),
                "light": bool(light or hushed), "only": only}

    def report(percent):
        if progress:
            progress(percent, result())

    if not only or only == net["address"]:
        me = entry(net["address"])
        me.update(mac=net.get("mac"), self=True)
        me["names"]["self"] = clean_name(socket.gethostname())
    hosts = [only] if only and only != net["address"] else ([] if only else sweep_hosts(net["address"], net["prefix"]))

    # Who is there: the answers to ARP, shown as they come.
    if hosts:
        table = arp_table(net["interface"])
        if table is not None:
            for round_number in range(2):
                missing = [host for host in hosts if host not in devices]
                poke(missing, stop=stop)
                waited, step = 0.0, 0.4
                while waited < sweep_seconds / 2 and not stop():
                    time.sleep(step)
                    waited += step
                    table = arp_table(net["interface"]) or {}
                    with lock:
                        new = [address for address in hosts if address in table and address not in devices]
                        for address in new:
                            entry(address)["mac"] = table[address]
                    if new:
                        report(int(40 * (round_number * sweep_seconds / 2 + waited) / sweep_seconds))
                if only and only in devices:
                    break
        else:
            # Without a table of ARP, as on some systems: the hosts that answer an echo or a connection.
            present = ping(hosts, 1.5, stop)
            _, answered = check_ports([(host, port) for host in hosts if host not in present for port in (80, 443, 62078)],
                                      stop=stop)
            with lock:
                for address in list(present) + list(answered):
                    entry(address)
    if stop():
        return result()
    report(40)

    # Their names, latency and services, each asked in a thread of its own.
    others = [address for address in devices if address != net["address"]]
    everyone = list(devices)

    def run_mdns():
        found = mdns(net["address"], everyone, stop=stop)
        with lock:
            for address, info in found.devices().items():
                if address not in devices:
                    continue
                device = devices[address]
                for source, name in (("mdns", info["names"][0][1] if info["names"] else None), ("host", info["host"])):
                    if clean_name(name):
                        device["names"][source] = clean_name(name)
                device["mdns_types"] = sorted(set(device["mdns_types"]) | info["types"])
                device["model"] = info["model"] or device["model"]

    def run_ssdp():
        found = ssdp(net["address"], net, stop=stop)
        with lock:
            for address, info in found.items():
                if address in devices:
                    devices[address]["ssdp"] = info
                    devices[address]["names"]["ssdp"] = clean_name(info.get("friendly_name"))

    def run_netbios():
        found = netbios(others, stop=stop)
        with lock:
            for address, name in found.items():
                devices[address]["names"]["netbios"] = clean_name(name)

    def run_dns():
        found = reverse_dns(others, private_servers(net["gateway"]), stop=stop)
        with lock:
            for address, name in found.items():
                devices[address]["names"]["dns"] = clean_name(name)

    def run_ping():
        found = ping(others, stop=stop)
        with lock:
            for address, milliseconds in found.items():
                devices[address]["latency"] = milliseconds

    def run_ports():
        def hush():
            if quiet():
                hushed.append(True)
            return bool(hushed) or stop()

        opened, answered = check_ports([(address, port) for address in others for port in PORTS], stop=hush)
        if hushed:
            return
        with lock:
            for address in others:
                devices[address]["ports"] = opened.get(address, [])
                if devices[address]["latency"] is None and address in answered:
                    devices[address]["latency"] = answered[address]

    light = light or quiet()
    jobs = [run_mdns, run_ssdp, run_netbios, run_dns, run_ping] + ([] if light else [run_ports])
    threads = [threading.Thread(target=guarded(job), daemon=True) for job in jobs]
    for thread in threads:
        thread.start()
    deadline, done = time.monotonic() + 15, 0
    while time.monotonic() < deadline and not stop():
        for thread in threads:
            thread.join(0.1)
        finished = sum(not thread.is_alive() for thread in threads)
        if finished > done:
            done = finished
            report(40 + int(55 * done / len(threads)))
        if done == len(threads):
            break
    return result()


def guarded(job):
    """A job of a thread of the scan that ends quietly when the network fails under it."""
    def run():
        try:
            job()
        except (OSError, ValueError, KeyError, TypeError, struct.error):
            pass
    return run


def main(arguments):
    light, as_json = "--light" in arguments, "--json" in arguments
    started = time.monotonic()
    found = scan(light=light)
    if as_json:
        print(json.dumps(found, indent=1, default=list))
        return
    net = found["network"]
    print("network %s/%s gateway %s, %d devices in %.1f s%s" % (net["address"], net["prefix"], net["gateway"],
                                                                len(found["devices"]), time.monotonic() - started,
                                                                " (light)" if light else ""))
    for device in sorted(found["devices"], key=lambda device: tuple(int(part) for part in device["ip"].split("."))):
        print("%-15s %-9s %-28s %-24s %s %s" % (device["ip"], device["kind"], (best_name(device) or "")[:28],
                                               (device["vendor"] or ("private" if device["mac"] and is_private(device["mac"])
                                                                     else ""))[:24],
                                               "%sms" % device["latency"] if device["latency"] is not None else "-",
                                               ",".join(services(device))))


if __name__ == "__main__":
    main(sys.argv[1:])
