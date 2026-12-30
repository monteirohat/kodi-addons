"""HTTPS for the page of a phone: a certificate authority of this device, made with the openssl command when first
needed, which a phone trusts once, and the certificate of the server, which it signs for the address of the device.

Safari on the iPhone lets a page hear through speech recognition only on a secure connection, which a page at the
address of a TV cannot have without a certificate the phone trusts. No public authority signs for an address of a home
network, so the device makes its own: each phone installs it once, and trusts it in its settings.

A root certificate trusted on a phone can sign for any site, so whoever got its key could read what the phone sends to
any of them. This one cannot: critical name constraints allow it only the private addresses of home networks,
10.0.0.0/8, 172.16.0.0/12 and 192.168.0.0/16, and the name "invalid", which no site has, for domain names, mail and
URIs, so the phone refuses a certificate it signed for any other address or for any name. Its key stays in the profile
of the add-on, in a folder and files that only their owner reads (0700 and 0600), and is neither logged nor served.

The certificate of the server is made for the address of the device and lasts 397 days, within the 825 that Apple
allows. It is made again when the address changes or a month before it ends. The authority lasts ten years, and is made
again a little over a year before it ends, so that no certificate it signs outlives it; phones then install the new
one. Without openssl, or at an address outside those ranges, there is no HTTPS, and the pages stay on HTTP.

Free of Kodi imports, so it can be tested with a regular Python 3 interpreter.
"""

import hashlib
import ipaddress
import json
import os
import secrets
import shutil
import ssl
import subprocess
import threading
import time


DAY = 86400
AUTHORITY_DAYS = 3650
SERVER_DAYS = 397
# A certificate of the server is made again this many days before it ends, and the authority when it ends before a new
# certificate of the server would.
RENEW_DAYS = 30
# Seconds before making the certificates is tried again for the same address, once it failed.
RETRY_SECONDS = 3600
OPENSSL_SECONDS = 60
PRIVATE_NETWORKS = tuple(ipaddress.ip_network(network) for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
NAME = "Easy AI TV"
# The name of the server has no dot: OpenSSL takes a common name that looks like a host name for one, and checks it
# against the constraints of the authority, which allow no name.
CONFIG = """[req]
distinguished_name = name
prompt = no
x509_extensions = authority

[name]
CN = %(name)s

[authority]
basicConstraints = critical, CA:TRUE, pathlen:0
keyUsage = critical, keyCertSign, cRLSign
extendedKeyUsage = serverAuth
subjectKeyIdentifier = hash
nameConstraints = critical, %(permitted)s

[server]
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature
extendedKeyUsage = serverAuth
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
subjectAltName = IP:%(ip)s
"""
PERMITTED = ", ".join(["permitted;IP:%s/%s" % (network.network_address, network.netmask)
                       for network in PRIVATE_NETWORKS] +
                      ["permitted;DNS:invalid", "permitted;email:invalid", "permitted;URI:invalid"])


def private(ip):
    """Whether ip is an address of a home network, which the authority may sign for."""
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return address.version == 4 and any(address in network for network in PRIVATE_NETWORKS)


def find_openssl():
    return shutil.which("openssl") or next((path for path in ("/usr/bin/openssl", "/bin/openssl")
                                            if os.access(path, os.X_OK)), None)


def write_private(path, data):
    """Write a new file that only its owner reads, which no one else could open while it was written."""
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as target:
        target.write(data)


class Failure(Exception):
    pass


class Certificates:
    """The certificates of the device, in folder. ready(ip) makes them for the address of the device; context() is the
    TLS context of the server, and authority() the certificate a phone installs, with name(), its name on the phone."""

    def __init__(self, folder, log=None, openssl=None, clock=time.time):
        self.folder = folder
        self.log = log or (lambda message: None)
        self.openssl = openssl if openssl is not None else find_openssl()
        self.clock = clock
        self.lock = threading.Lock()
        self.current = None
        self.server_context = None
        self.authority_pem = b""
        self.failed = (None, 0)
        state = self.read_state()
        self.state = state if isinstance(state, dict) else {}
        if not self.openssl:
            self.log("HTTPS is off: there is no openssl command")

    def path(self, name):
        return os.path.join(self.folder, name)

    def read_state(self):
        try:
            with open(self.path("state.json"), encoding="utf-8") as source:
                return json.load(source)
        except (OSError, ValueError):
            return {}

    # What the server and the pages use

    def context(self):
        return self.server_context

    def authority(self):
        """The certificate of the authority, as PEM, which a phone installs. Never its key."""
        return self.authority_pem

    def name(self):
        return self.state.get("name", NAME)

    def serves(self, ip):
        """Whether the server has a certificate for ip now."""
        return bool(ip) and self.server_context is not None and self.current == ip

    # Making them

    def ready(self, ip):
        """Whether the server has a certificate for ip, which is made, or made again, when needed. Never raises: it
        says why in the log when it fails, and tries again an hour later, or at another address."""
        with self.lock:
            if not ip or not private(ip) or not self.openssl:
                return False
            now = self.clock()
            if self.current == ip and self.server_context is not None and self.lasts(now):
                return True
            if self.fresh(ip, now) and self.load(ip):
                return True
            failed_ip, failed_at = self.failed
            if failed_ip == ip and now - failed_at < RETRY_SECONDS:
                return False
            return self.make(ip)

    def lasts(self, now):
        """Whether the certificates last long enough not to be made again yet."""
        return self.state.get("until", 0) - now > RENEW_DAYS * DAY and \
            self.state.get("authority_until", 0) - now > (SERVER_DAYS + RENEW_DAYS) * DAY

    def fresh(self, ip, now):
        """Whether the certificates in the folder serve ip, and for long enough."""
        return self.state.get("ip") == ip and self.lasts(now) and \
            all(os.path.isfile(self.path(name)) for name in ("authority.key", "authority.pem", "server.key",
                                                             "server.pem")) and \
            self.state.get("authority") == self.fingerprint(self.read_authority())

    def read_authority(self):
        try:
            with open(self.path("authority.pem"), "rb") as source:
                return source.read()
        except OSError:
            return b""

    @staticmethod
    def fingerprint(pem):
        try:
            return hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem.decode("ascii"))).hexdigest()
        except (ValueError, UnicodeDecodeError):
            return ""

    def load(self, ip):
        """Use the certificate of the server in the folder."""
        try:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(self.path("server.pem"), self.path("server.key"))
        except (OSError, ssl.SSLError, ValueError) as error:
            self.log("the certificate of the server could not be read: %s" % type(error).__name__)
            return False
        self.authority_pem = self.read_authority()
        # A new context, rather than the same one changed, for the connections that start from now on.
        self.server_context, self.current = context, ip
        return True

    def make(self, ip):
        """Make the certificate of the server for ip, and the authority first when there is none, or it ends soon."""
        try:
            os.makedirs(self.folder, mode=0o700, exist_ok=True)
            os.chmod(self.folder, 0o700)
            now = self.clock()
            state = dict(self.state)
            pem = self.read_authority()
            if not os.path.isfile(self.path("authority.key")) or not pem or \
                    state.get("authority") != self.fingerprint(pem) or \
                    state.get("authority_until", 0) - now <= (SERVER_DAYS + RENEW_DAYS) * DAY:
                state = self.make_authority(now)
            self.make_server(ip, state["name"])
            state.update(ip=ip, until=now + SERVER_DAYS * DAY)
            self.write_state(state)
        except (OSError, subprocess.SubprocessError, Failure, KeyError) as error:
            self.failed = (ip, self.clock())
            for name in ("authority.key.new", "authority.pem.new", "server.key.new", "server.pem.new"):
                try:
                    os.unlink(self.path(name))
                except OSError:
                    pass
            self.log("HTTPS is off, the certificates could not be made: %s" % (
                error if isinstance(error, Failure) else type(error).__name__))
            return False
        self.state = state
        self.log("made the certificate of the server for its address")
        if not self.load(ip):
            self.failed = (ip, self.clock())
            return False
        return True

    def make_authority(self, now):
        # Its own name on each device, as phones list it by name.
        name = "%s %s" % (NAME, secrets.token_hex(2).upper())
        config = self.write_config(name, "127.0.0.1")
        write_private(self.path("authority.key.new"), self.run("genpkey", "-algorithm", "EC", "-pkeyopt",
                                                               "ec_paramgen_curve:P-256"))
        self.run("req", "-x509", "-new", "-key", self.path("authority.key.new"), "-config", config, "-days",
                 str(AUTHORITY_DAYS), "-sha256", "-set_serial", serial(), "-out", self.path("authority.pem.new"))
        os.replace(self.path("authority.key.new"), self.path("authority.key"))
        os.replace(self.path("authority.pem.new"), self.path("authority.pem"))
        self.log("made the certificate authority of the device")
        return {"name": name, "authority": self.fingerprint(self.read_authority()),
                "authority_until": now + AUTHORITY_DAYS * DAY}

    def make_server(self, ip, name):
        config = self.write_config(name, ip)
        write_private(self.path("server.key.new"), self.run("genpkey", "-algorithm", "EC", "-pkeyopt",
                                                            "ec_paramgen_curve:P-256"))
        request = self.run("req", "-new", "-key", self.path("server.key.new"), "-subj", "/CN=" + NAME, "-config",
                           config)
        self.run("x509", "-req", "-CA", self.path("authority.pem"), "-CAkey", self.path("authority.key"),
                 "-set_serial", serial(), "-days", str(SERVER_DAYS), "-sha256", "-extfile", config, "-extensions",
                 "server", "-out", self.path("server.pem.new"), given=request)
        # The authority must allow it, as the phone will check.
        self.run("verify", "-CAfile", self.path("authority.pem"), "-purpose", "sslserver", "-verify_ip", ip,
                 self.path("server.pem.new"))
        os.replace(self.path("server.key.new"), self.path("server.key"))
        os.replace(self.path("server.pem.new"), self.path("server.pem"))

    def write_config(self, name, ip):
        path = self.path("openssl.cnf")
        with open(path, "w", encoding="utf-8") as target:
            target.write(CONFIG % {"name": name, "permitted": PERMITTED, "ip": ip})
        return path

    def write_state(self, state):
        temporary = self.path("state.json.new")
        with open(temporary, "w", encoding="utf-8") as target:
            json.dump(state, target)
        os.replace(temporary, self.path("state.json"))

    def run(self, *arguments, given=None):
        """Run openssl with arguments, and return what it wrote. Its own configuration, not the system's, which may
        be missing, as on LibreELEC."""
        environment = dict(os.environ, OPENSSL_CONF=self.path("openssl.cnf"))
        done = subprocess.run([self.openssl] + list(arguments), input=given, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, env=environment, timeout=OPENSSL_SECONDS, check=False)
        if done.returncode:
            # What openssl says of an error holds no key; the first line is enough.
            said = done.stderr.decode("utf-8", "replace").strip().splitlines()
            raise Failure("openssl %s: %s" % (arguments[0], said[0][:160] if said else done.returncode))
        return done.stdout


def serial():
    """A random serial number, positive and not zero."""
    return "0x%032x" % (secrets.randbits(127) | 1)
