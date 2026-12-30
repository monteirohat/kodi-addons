"""AirPlay: the receiver of Kodi, the music that comes through it, who sends it, and the volume of the TV before it.

Kodi starts its AirPlay receiver as soon as it starts. When the network is not up yet, as on a device on Wi-Fi, the
receiver takes a made-up hardware address (00:01:02:03:04:05) for its name and signs its answers with another one, so
iPhones list it but cannot play to it. signed_address() asks the receiver to sign a challenge, the way a phone does, and
returns the address it used, so the service of Easy Music can restart the receiver when that address is not one of this
device.

Does not import Kodi modules, so it can be tested with a regular Python 3 interpreter.
"""

import base64
import hashlib
import os
import re
import socket
import subprocess

# Music that comes by AirPlay plays from a pipe of Kodi, such as pipe://1/.
PIPE = "pipe://"
# The port of the AirPlay receiver of Kodi, unless advancedsettings.xml changes it.
PORT = 36666
# Properties of the home window: the name of the phone that sends the music, set by the service, and the time the
# screen of AirPlay was last seen open, which it keeps fresh so a second one does not open over it.
SENDER_PROPERTY = "EasyMusic.AirPlaySender"
SCREEN_PROPERTY = "EasyMusic.NowPlaying"
# Public key of the AirPort Express, which signs the answers of the receivers of AirPlay 1, Kodi's included.
AIRPORT_KEY = int(
    "E7D744F2A2E2788B6C1F55A08EB70544A8FA7945AA8BE6C62CE5F51CBDD4DC6842FE3D1083DD2EDEC1BFD4252DC02E6F"
    "398BDF0E6148EA84855E2E442DA6D62664F674A1F304929ADE4F6893EF2DF6E711A8C77A0D91C9D980822E50D12922AF"
    "EA40EA9F0E14C0F76938C5F3882FC0323DD9FE55155F51BB5921C201629FD73352D5E2EFAABF9BA048D7B813A2B6767F"
    "6C3CCF1EB4CE673D037B0D2EA30C5FFFEB06F8D08ADDE409571A9C689FEF10728855DD8CFB9A8BEF5C8943EF3B5FAA15"
    "DDE698BEDDF3599603EB3E6F61372BB628F6559F599A78BF500687AA7F4976C0562D412956F8989E18A6355BD8159782"
    "5E0FC875343EC782117625CDBF98447B", 16)
AIRPORT_EXPONENT = 65537


def is_airplay(path):
    return bool(path) and path.startswith(PIPE)


# The receiver ------------------------------------------------------------------------------------------------------

def open_signature(response, challenge):
    """The hardware address inside the answer of a receiver to a challenge, as "aa:bb:cc:dd:ee:ff", or None when the
    answer is not a signature of that challenge."""
    try:
        raw = base64.b64decode(response + "=" * (-len(response) % 4))
    except ValueError:
        return None
    if not raw:
        return None
    signed = pow(int.from_bytes(raw, "big"), AIRPORT_EXPONENT, AIRPORT_KEY).to_bytes(256, "big")
    # PKCS #1 padding of type 1: 00 01 FF ... FF 00, then the data.
    if signed[:2] != b"\x00\x01" or b"\x00" not in signed[2:]:
        return None
    data = signed[signed.index(b"\x00", 2) + 1:]
    # The challenge, the IP address of the receiver (4 bytes, or 16 for IPv6), then its hardware address. Receivers
    # pad it with zeros to 32 bytes when it is shorter, as Kodi's does for IPv4.
    if data[:16] != challenge:
        return None
    if len(data) in (26, 32):
        address = data[20:26]
    elif len(data) == 38:
        address = data[32:38]
    else:
        return None
    return ":".join("%02x" % byte for byte in address)


def signed_address(host="127.0.0.1", port=PORT, timeout=3):
    """The hardware address the AirPlay receiver signs its answers with, or None when it does not answer.

    Sends what a phone sends first: an OPTIONS request with a challenge. Nothing plays."""
    challenge = os.urandom(16)
    request = ("OPTIONS * RTSP/1.0\r\nCSeq: 1\r\nUser-Agent: EasyMusic\r\nApple-Challenge: %s\r\n\r\n"
               % base64.b64encode(challenge).decode().rstrip("="))
    try:
        with socket.create_connection((host, port), timeout) as connection:
            connection.sendall(request.encode())
            reply = b""
            while b"\r\n\r\n" not in reply and len(reply) < 8192:
                part = connection.recv(4096)
                if not part:
                    break
                reply += part
    except OSError:
        return None
    for line in reply.decode("latin-1").split("\r\n"):
        name, _, value = line.partition(":")
        if name.strip().lower() == "apple-response":
            return open_signature(value.strip(), challenge)
    return None


def own_addresses(root="/sys/class/net"):
    """The hardware addresses of the network connections of this device that are up, or None where they cannot be read
    (systems other than Linux)."""
    try:
        names = os.listdir(root)
    except OSError:
        return None
    found = set()
    for name in names:
        if name == "lo":
            continue
        try:
            with open(os.path.join(root, name, "operstate")) as state:
                if state.read().strip() != "up":
                    continue
            with open(os.path.join(root, name, "address")) as address:
                found.add(address.read().strip().lower())
        except OSError:
            continue
    found.discard("00:00:00:00:00:00")
    return found


def receiver_needs_restart(signed, own):
    """True when the receiver signs with an address that is not one of this device, while the network is up."""
    return bool(signed and own) and signed.lower() not in own


# The phone that sends the music --------------------------------------------------------------------------------------

def _address(hexadecimal):
    """An address of /proc/net/tcp, such as 0F00A8C0, or the IPv4 address mapped in an IPv6 one."""
    if len(hexadecimal) == 32:
        if hexadecimal[:24] != "0000000000000000FFFF0000":
            return None
        hexadecimal = hexadecimal[24:]
    return ".".join(str(int(hexadecimal[index:index + 2], 16)) for index in (6, 4, 2, 0))


def sender_address(port=PORT, tables=("/proc/net/tcp", "/proc/net/tcp6")):
    """The IP address of the device connected to the AirPlay receiver, or None when nothing is connected or the system
    does not tell. Connections of this device to itself are left out."""
    for table in tables:
        try:
            with open(table) as data:
                lines = data.read().splitlines()[1:]
        except OSError:
            continue
        for line in lines:
            parts = line.split()
            if len(parts) < 4 or parts[3] != "01":  # 01: established
                continue
            local, remote = parts[1].split(":"), parts[2].split(":")
            if int(local[1], 16) != port:
                continue
            address = _address(remote[0])
            if address and not address.startswith("127."):
                return address
    return None


def unescape(text):
    """A name as avahi-browse prints it, with bytes such as \\032 for a space."""
    raw = bytearray()
    index = 0
    while index < len(text):
        match = re.match(r"\\(\d{3})", text[index:])
        if match:
            raw.append(int(match.group(1)))
            index += 4
        else:
            raw.extend(text[index].encode("utf-8"))
            index += 1
    return raw.decode("utf-8", errors="replace")


def pretty_host(host):
    """A device name from its host name: iPhone-de-Andre.local becomes iPhone de Andre."""
    name = re.sub(r"\.local\.?$", "", host or "")
    return re.sub(r"\s+", " ", name.replace("-", " ").replace("_", " ")).strip()


def sender_name(address, timeout=8):
    """The name of the device at an address, from the remote control service that iPhones, iPads and Macs announce while
    they play by AirPlay, or "" when it is not found. Uses avahi-browse, which LibreELEC includes."""
    if not address:
        return ""
    try:
        output = subprocess.run(["avahi-browse", "--resolve", "--parsable", "--terminate", "_dacp._tcp"],
                                capture_output=True, timeout=timeout).stdout.decode("utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError):
        return ""
    for line in output.splitlines():
        fields = line.split(";")
        # =;interface;protocol;name;type;domain;host;address;port;txt
        if len(fields) > 7 and fields[0] == "=" and fields[7] == address:
            return pretty_host(unescape(fields[6]))
    return ""


# What the screen shows ---------------------------------------------------------------------------------------------

class Song:
    """What the screen of AirPlay shows, from what Kodi tells at each moment.

    Kodi does not know when the phone pauses: its player goes on, but no sound comes and its time stops. So a time that
    does not move for a few seconds counts as a pause. When the player of Kodi stops while the phone is still connected,
    the song stays on the screen, paused."""

    STALL = 2.5  # seconds

    def __init__(self):
        self.values = {"title": "", "artist": "", "album": "", "cover": ""}
        self.time = None
        self.moved = 0
        self.stalled = False

    def update(self, plays, kodi_paused, title, artist, album, time, cover, now):
        """The properties of the screen. cover is the copy of the cover (see copy_cover), "" while there is none."""
        if plays:
            if time != self.time or self.time is None:
                self.time, self.moved = time, now
            # Singles and medleys often have the title as album: it shows once.
            self.values = {"title": title, "artist": artist, "album": "" if album == title else album, "cover": cover}
        self.stalled = plays and not kodi_paused and now - self.moved >= self.STALL
        paused = not plays or kodi_paused or self.stalled
        return dict(self.values, paused="true" if paused else "")


# The cover -------------------------------------------------------------------------------------------------------------

def copy_cover(source, folder, keep=4):
    """A copy of the cover of the song, named after its content, or "" when there is none.

    Kodi writes the cover of every song that comes by AirPlay to the same file, so a window that shows that file keeps
    the first cover. A new name for each cover makes the window load it. The oldest copies beyond keep are removed."""
    try:
        with open(source, "rb") as image:
            data = image.read()
    except OSError:
        return ""
    if not data:
        return ""
    target = os.path.join(folder, "cover-%s%s" % (hashlib.md5(data).hexdigest()[:16], os.path.splitext(source)[1] or ".jpg"))
    try:
        os.makedirs(folder, exist_ok=True)
        if not os.path.exists(target):
            with open(target, "wb") as copy:
                copy.write(data)
        os.utime(target)
        copies = sorted((os.path.join(folder, name) for name in os.listdir(folder) if name.startswith("cover-")),
                        key=os.path.getmtime, reverse=True)
        for old in copies[keep:]:
            if old != target:
                os.remove(old)
    except OSError:
        return ""
    return target


# The volume of the TV ------------------------------------------------------------------------------------------------

def volume_before(history, started, quiet=5):
    """The volume of Kodi before an AirPlay session, from history, a list of (time, volume) in the order they changed.

    The phone sets the volume of Kodi as it connects, a moment before the music starts, so changes in the last quiet
    seconds before started do not count."""
    before = [volume for moment, volume in history if moment <= started - quiet]
    if before:
        return before[-1]
    return history[0][1] if history else None
