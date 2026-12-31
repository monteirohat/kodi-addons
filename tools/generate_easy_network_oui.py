"""Generate the table of makers of Easy Network, script.easy.network/resources/data/oui.tsv.gz, from the public MA-L
registry of the IEEE: the first half of a hardware address, the OUI, and the short name of the company it belongs to.

Each line is the OUI in hexadecimal, a tab and the name, sorted by OUI, compressed with gzip. The names lose what does
not help to recognize a maker on a TV: the legal form (Co., Ltd., Inc., GmbH, S.A.), words such as Technologies or
Electronics, and the Chinese city before the name.

Downloads the registry, or reads a copy of it:

    python3 tools/generate_easy_network_oui.py [path/to/oui.csv]
"""

import csv
import gzip
import html
import io
import os
import re
import sys
import urllib.request

URL = "https://standards-oui.ieee.org/oui/oui.csv"
OUTPUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "script.easy.network", "resources", "data",
                      "oui.tsv.gz")
# Some servers refuse scripts; a browser's name is tried after the plain one.
AGENTS = ("Easy Network OUI generator", "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
          "(KHTML, like Gecko) Version/17.0 Safari/605.1.15")
LEGAL = (r"co\.?,?\s*ltd\.?", r"co\.?,?\s*limited", r"company\s+limited", r"limited", r"ltd\.?", r"l\.?t\.?d\.?",
         r"inc\.?", r"incorporated", r"corporation", r"corp\.?", r"corporate", r"co\.", r"co", r"company", r"llc",
         r"l\.l\.c\.?", r"gmbh(\s*&\s*co\.?\s*kg)?", r"ag", r"kg", r"s\.?\s*a\.?", r"s\.?\s*a\.?\s*s\.?", r"s\.?p\.?a\.?",
         r"s\.?r\.?l\.?", r"b\.?v\.?", r"n\.?v\.?", r"plc", r"pte\.?", r"pty\.?", r"oy", r"ab", r"a/?s", r"ltda\.?",
         r"eireli", r"s/a", r"sdn\.?\s*bhd\.?", r"bhd\.?", r"k\.?k\.?", r"spol\.?\s*s\s*r\.?\s*o\.?", r"s\.?r\.?o\.?",
         r"sp\.?\s*z\s*o\.?\s*o\.?", r"zrt\.?", r"ltd\.?\s*sti\.?")
# Words at the end of a name that say what the company does, not who it is.
DESCRIPTIVE = {"technologies", "technology", "tecnologia", "tech", "electronics", "electronic", "eletronica",
               "eletronicos", "electric", "electrical", "communications", "communication", "telecommunications",
               "telecommunication", "telecom", "networks", "network", "networking", "systems", "system", "digital",
               "industrial", "industries", "industry", "ind", "international", "intl", "group", "holdings", "holding",
               "solutions", "devices", "device", "products", "manufacturing", "manufacture", "mobility", "mobile",
               "computer", "computers", "information", "science", "sciences", "software", "smart", "intelligent",
               "robotics", "precision", "trading", "development", "dev", "equipment", "enterprise", "enterprises",
               "global", "worldwide", "america", "usa", "europe", "japan", "china", "shenzhen", "hk", "and", "&",
               "e", "de", "do", "da", "comercio", "industria", "brasileira", "telecomunicacao", "audio", "video",
               "visual", "imaging", "semiconductor", "microelectronics", "connectivity", "wireless", "labs", "lab",
               "innovation", "innovations", "service", "services", "research", "engineering", "instruments",
               "broadband", "multimedia", "appliances", "appliance", "foundation"}
# Names that end in one of those words and need it.
KEEP = {"western digital", "texas instruments", "national instruments", "sony interactive", "general electric",
        "schneider electric", "panasonic mobile", "nothing technology", "honor device", "vivo mobile"}
# Places at the start of many names of Chinese companies.
PLACES = {"shenzhen", "guangzhou", "hangzhou", "beijing", "shanghai", "dongguan", "zhejiang", "jiangsu", "fujian",
          "xiamen", "wuhan", "chengdu", "suzhou", "ningbo", "qingdao", "zhuhai", "foshan", "zhongshan", "nanjing",
          "tianjin", "chongqing", "hefei", "shandong", "sichuan", "guangdong", "hunan", "hubei", "anhui", "jiangxi",
          "hebei", "henan", "liaoning", "jilin", "yunnan", "huizhou", "hui", "zhou", "kunshan", "changsha", "xian",
          "jinan", "fuzhou", "wuxi", "changzhou", "taizhou", "wenzhou", "jiaxing", "shaoxing", "yantai", "weihai"}
# Casing of names written in capitals.
CASING = {"TP-LINK": "TP-Link", "D-LINK": "D-Link", "ASUSTEK": "ASUS", "NETGEAR": "Netgear", "SAGEMCOM": "Sagemcom",
          "ZYXEL": "Zyxel", "ARRIS": "Arris", "BUFFALO": "Buffalo", "SONOS": "Sonos", "ROKU": "Roku", "NVIDIA": "Nvidia",
          "QNAP": "QNAP", "AVM": "AVM", "INTELBRAS": "Intelbras", "MULTILASER": "Multilaser", "XIAOMI": "Xiaomi",
          "HUAWEI": "Huawei", "ESPRESSIF": "Espressif", "TENDA": "Tenda", "MERCUSYS": "Mercusys", "SHELLY": "Shelly",
          "ZTE": "ZTE"}
LIMIT = 32


def download():
    for agent in AGENTS:
        try:
            request = urllib.request.Request(URL, headers={"User-Agent": agent})
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read().decode("utf-8", "replace")
        except Exception as error:
            print("%s refused (%s)" % (URL, error), file=sys.stderr)
    raise SystemExit("Download %s with a browser and pass its path." % URL)


def recase(word):
    """A word in capitals in title case, unless it is short, as an acronym, or a known name."""
    if word.upper() in CASING:
        return CASING[word.upper()]
    letters = re.sub(r"[^A-Za-z]", "", word)
    if letters.isupper() and len(letters) > 4 and not re.search(r"\d", word):
        return word.capitalize() if "-" not in word else "-".join(part.capitalize() for part in word.split("-"))
    return word


def strip_legal(words):
    """Remove the legal forms and the punctuation at the end of the words of a name, keeping one word at least."""
    changed = True
    while changed and len(words) > 1:
        changed = False
        tail = " ".join(words[-3:]).lower()
        for pattern in LEGAL:
            match = re.search(r"(?:^|\s)(" + pattern + r")\s*$", tail)
            if match:
                count = len(match.group(1).split())
                if count < len(words):
                    del words[-count:]
                    changed = True
                break
        while len(words) > 1 and words[-1] in (",", ".", "-", "&", "/"):
            words.pop()
            changed = True


def shorten(name):
    """The short name of a company: Huawei of Huawei Technologies Co.,Ltd, Hikvision of Hangzhou Hikvision Digital
    Technology Co.,Ltd., Intelbras of Intelbras S.A. Industria de Telecomunicacao Eletronica Brasileira."""
    name = html.unescape(name).replace("\u00a0", " ").replace("\uff0c", ",")
    name = re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", " ", name)).strip().strip('"').strip()
    # "Motorola Mobility LLC, a Lenovo Company"
    name = re.sub(r",\s*an?\s+.*$", "", name, flags=re.I)
    # What follows a legal form in the middle is a description, as in "Intelbras S.A. Industria de ...".
    for legal in (r"\bS\.A\.", r"\bS/A\b", r"\bLtda\b", r"\bCo\.,\s*Ltd\b", r"\bInc\.", r"\bGmbH\b"):
        match = re.search(legal, name, re.I)
        if match and match.start() > 2:
            name = name[:match.start()]
            break
    words = name.replace(",", " , ").split()
    strip_legal(words)
    legal_only = list(words)
    while len(words) > 1 and re.sub(r"[^a-z&]", "", words[-1].lower()) in DESCRIPTIVE \
            and " ".join(words).lower() not in KEEP:
        words.pop()
        strip_legal(words)
    while len(words) > 1 and re.sub(r"[^a-z]", "", words[0].lower()) in PLACES:
        words.pop(0)
    if len(words) == 1 and re.sub(r"[^a-z]", "", words[0].lower()) in PLACES | DESCRIPTIVE | {"china"}:
        # "China" of China Mobile Group Device: the long name says more.
        words = legal_only
    short = " ".join(recase(word) for word in words if word != ",").strip(" ,.-&/")
    short = re.sub(r"\s+,", ",", short)
    if len(short) > LIMIT:
        short = short[:LIMIT].rsplit(" ", 1)[0].strip(" ,.-&/")
    return short or name[:LIMIT]


def main():
    text = open(sys.argv[1], encoding="utf-8", errors="replace").read() if len(sys.argv) > 1 else download()
    table = {}
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 3 or row[0] != "MA-L" or not re.fullmatch(r"[0-9A-Fa-f]{6}", row[1]):
            continue
        name = shorten(row[2])
        if name and name.lower() not in ("private", "ieee registration authority"):
            table[row[1].upper()] = name
    if len(table) < 10000:
        raise SystemExit("Only %d entries: not the registry?" % len(table))
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    body = "".join("%s\t%s\n" % (prefix, table[prefix]) for prefix in sorted(table)).encode("utf-8")
    # mtime 0 keeps the file the same for the same registry.
    with open(OUTPUT, "wb") as output, gzip.GzipFile(filename="", mode="wb", fileobj=output, compresslevel=9, mtime=0) as packed:
        packed.write(body)
    print("%d makers, %d bytes" % (len(table), os.path.getsize(OUTPUT)))


if __name__ == "__main__":
    main()
