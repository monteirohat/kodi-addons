"""The list of sources of a movie or an episode on the sources screen: the answers of the addons as they arrive,
the quality, kind, languages and addon of each source, the filters with their counts, and the orders. Free of Kodi
imports."""

import re
import threading


PENDING, DONE, FAILED = "pending", "done", "failed"
# Qualities from the best, as the badges of the rows show them. A source whose quality is not known has "".
QUALITIES = ("4K", "1080p", "720p", "SD")
# The words that give the quality, looked for in the quality the addon names first, then in the release name.
QUALITY_WORDS = [(quality, re.compile(r"(?<![a-z0-9])(%s)(?![a-z0-9])" % words, re.IGNORECASE)) for quality, words in (
    ("4K", r"2160p|4k|uhd"),
    ("1080p", r"1080[pi]|full[ ._-]?hd|fhd"),
    ("720p", r"720p|hd"),
    ("SD", r"480p|576p|360p|sd|dvdrip|dvd|hdcam|cam|ts|telesync"))]
KINDS = ("torrent", "url")
# Languages in the order the filters list them, then the other codes in alphabetical order, the marks of
# stremio.MARKS, and the sources whose addon gives no language.
LANGUAGES = ("PT-BR", "PT", "EN", "ES", "FR", "IT", "DE", "JA", "KO", "ZH", "RU")
MARKS = ("MULTI", "DUAL", "SUBS")
# The groups of filters, in the order they show. A source has one value in each, except languages, which can be many.
GROUPS = ("quality", "kind", "language", "addon")
# The orders of the list. best puts the best quality first, then the most seeds and the largest file, with torrents
# that have no seeds last. addon is the order of the addons, each in the order it gave its sources.
ORDERS = ("best", "quality", "size", "seeds", "addon")


def quality_of(quality, label):
    """4K, 1080p, 720p or SD, from the quality an addon names, or else from the release name. "" when neither says."""
    for text in (quality, label):
        for name, words in QUALITY_WORDS:
            if words.search(text or ""):
                return name
    return ""


def extras(quality):
    """What the quality an addon names says besides the resolution, as "DV HDR" of "4k DV | HDR"."""
    words = [word for word in re.split(r"[\s|/,]+", quality or "") if word]
    return " ".join(word for word in words if not any(pattern.fullmatch(word) for _, pattern in QUALITY_WORDS))


def size_bytes(size):
    """Bytes of a size written as an addon writes it, as in "8.69 GB", or 0 when it cannot be read."""
    match = re.match(r"([\d.,]+)\s*([KMGT])i?B", size or "", re.IGNORECASE)
    if not match:
        return 0
    try:
        return int(float(match.group(1).replace(",", ".")) * 1024 ** " KMGT".index(match.group(2).upper()))
    except ValueError:
        return 0


def row_of(source, addon, position):
    """A source as the screen lists it: the source of stremio.describe, with its addon, and what the filters and
    orders use. key names it while the screen is open."""
    return {"key": "%d:%d" % (addon, position), "source": source, "addon": addon, "position": position,
            "quality": quality_of(source.get("quality"), source.get("label")), "bytes": size_bytes(source.get("size")),
            "seeds": source.get("seeds"), "kind": "torrent" if source.get("kind") == "torrent" else "url",
            "languages": list(source.get("languages") or [])}


class Sources:
    """The sources of a title, by addon, in the order the addons were added. Each addon answers once, on its thread."""

    def __init__(self, names):
        self.addons = [{"name": name, "state": PENDING, "rows": []} for name in names]
        self.lock = threading.Lock()

    def arrived(self, index, found=(), failed=False):
        """Keep the answer of an addon: its sources, or none when it failed. Each source is named by its addon, as
        Downloads and the direct links use it."""
        with self.lock:
            addon = self.addons[index]
            rows = []
            for position, source in enumerate(found):
                source["addon"] = addon["name"]
                rows.append(row_of(source, index, position))
            addon["rows"], addon["state"] = rows, FAILED if failed else DONE

    def pending(self):
        """The names of the addons that have not answered yet."""
        with self.lock:
            return [addon["name"] for addon in self.addons if addon["state"] == PENDING]

    def failed(self):
        """The names of the addons that did not answer."""
        with self.lock:
            return [addon["name"] for addon in self.addons if addon["state"] == FAILED]

    def rows(self):
        with self.lock:
            return [row for addon in self.addons for row in addon["rows"]]

    def name(self, index):
        return self.addons[index]["name"]


def values(row, group):
    """The values of a source in a group of filters. A source with no language given has the language ""."""
    if group == "quality":
        return [row["quality"]]
    if group == "kind":
        return [row["kind"]]
    if group == "language":
        return row["languages"] or [""]
    return [row["addon"]]


def passes(row, filters, leave_out=None):
    """Whether a source passes the filters, as {group: value}, but the one of leave_out."""
    return all(value in values(row, group) for group, value in filters.items() if group != leave_out)


def language_rank(language):
    if language in LANGUAGES:
        return (0, LANGUAGES.index(language), "")
    if language in MARKS:
        return (2, MARKS.index(language), "")
    return (3, 0, "") if not language else (1, 0, language)


def rank(group, value):
    """Where a value shows in its group."""
    if group == "quality":
        return QUALITIES.index(value) if value in QUALITIES else len(QUALITIES)
    if group == "kind":
        return KINDS.index(value)
    if group == "language":
        return language_rank(value)
    return value


def facets(rows, filters):
    """The groups of filters to show, as (group, [(value, count)]), each value with the count of sources it shows with
    the filters of the other groups. A group shows when its sources have more than one value in it, or while one of
    its values is chosen, so it can be turned off."""
    shown = []
    for group in GROUPS:
        found = {value for row in rows for value in values(row, group)}
        if len(found) < 2 and group not in filters:
            continue
        counts = dict.fromkeys(found, 0)
        for row in rows:
            if passes(row, filters, group):
                for value in values(row, group):
                    counts[value] += 1
        shown.append((group, [(value, counts[value]) for value in sorted(found, key=lambda value: rank(group, value))]))
    return shown


def sort_key(order):
    def quality(row):
        return QUALITIES.index(row["quality"]) if row["quality"] in QUALITIES else len(QUALITIES)

    def seeds(row):
        return row["seeds"] or 0

    def place(row):
        return (row["addon"], row["position"])

    if order == "quality":
        return lambda row: (quality(row), -row["bytes"], place(row))
    if order == "size":
        return lambda row: (not row["bytes"], -row["bytes"], place(row))
    if order == "seeds":
        return lambda row: (row["seeds"] is None, -seeds(row), quality(row), place(row))
    if order == "addon":
        return place
    # A torrent with no seeds cannot download, whatever its quality.
    return lambda row: (row["kind"] == "torrent" and row["seeds"] == 0, quality(row), -seeds(row), -row["bytes"], place(row))


def shown(rows, filters, order):
    """The sources that pass the filters, in the order chosen."""
    return sorted((row for row in rows if passes(row, filters)), key=sort_key(order if order in ORDERS else "best"))
