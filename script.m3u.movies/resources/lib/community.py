"""The community list of Stremio addons of stremio-addons.net, read from its public API and kept in a file for a day.
Free of Kodi imports.

The API is documented at https://docs.stremio-addons.net/developers/api. It is read-only, needs no account, and
answers each page from its cache for up to a day. Its terms allow personal use and ask for a visible credit to
Stremio Addons, stremio-addons.net, wherever its data is shown. Adult addons are left out.

Each addon of the list comes with its manifest as it was when the site read it, which tells what it gives and whether
it must be configured on its site before it is installed.
"""

import gzip
import json
import os
import tempfile
import time
import urllib.parse
import urllib.request

from resources.lib import stremio


SITE = "stremio-addons.net"
API = "https://stremio-addons.net/api/v0/addons"
USER_AGENT = stremio.USER_AGENT
TIMEOUT = 30
# The API gives at most 100 addons a page. The list has about 600, so 10 pages leave room for it to grow.
PAGE_SIZE, MAX_PAGES = 100, 10
# Seconds a saved list is used before it is read again, the time the API keeps its answers.
MAX_AGE = 24 * 3600
# Types of the catalogs Easy Movie shows, and of the titles it asks sources for.
CATALOG_TYPES = ("movie", "series", "anime")
STREAM_TYPES = ("movie", "series", "anime")
# Types shown in the list, in this order. Others, as the names of the catalogs some addons give as types, are not.
SHOWN_TYPES = ("movie", "series", "anime", "channel", "tv")
# Characters of a description kept for the confirmation before installing.
DESCRIPTION_LENGTH = 400


class CatalogError(Exception):
    """The list could not be read, or the site answered with something else. The message explains why."""


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        data = response.read()
        if response.headers.get("Content-Encoding") == "gzip" or data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
    return json.loads(data.decode("utf-8"))


def page_url(cursor=None):
    query = {"sort_by": "stars", "order": "desc", "limit": PAGE_SIZE, "nsfw": "exclude"}
    if cursor:
        query["cursor"] = cursor
    return API + "?" + urllib.parse.urlencode(query)


def download(get=None):
    """Every addon of the list, most starred first, as the API gives them. get reads an address as JSON, fetch when
    it is not given."""
    get = get or fetch
    found, cursor = [], None
    for _ in range(MAX_PAGES):
        try:
            data = get(page_url(cursor))
        except ValueError:
            raise CatalogError("the answer of %s is not a list of addons" % SITE)
        if not isinstance(data, dict) or not isinstance(data.get("addons"), list):
            raise CatalogError("the answer of %s is not a list of addons" % SITE)
        found += data["addons"]
        cursor = (data.get("pagination") or {}).get("nextCursor")
        if not cursor:
            break
    return found


def text_list(value):
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def resource_types(manifest, wanted):
    """The types a resource of an addon is for, as ["movie", "series"], or [] when it has no such resource."""
    types = []
    for resource in manifest.get("resources") or []:
        if isinstance(resource, str) and resource == wanted:
            types += text_list(manifest.get("types"))
        elif isinstance(resource, dict) and resource.get("name") == wanted:
            types += text_list(resource.get("types", manifest.get("types")))
    return types


def gives(manifest):
    """What of an addon Easy Movie uses: "catalog" when it has catalogs of movies, series or anime that show without a
    search, and "stream" when it gives sources of movies, series or anime."""
    found = []
    named = dict(manifest, name=manifest.get("name") or "")
    try:
        if any(stremio.browsable_catalogs(named, kind) for kind in CATALOG_TYPES):
            found.append("catalog")
    except (AttributeError, TypeError):
        pass
    if any(kind in STREAM_TYPES for kind in resource_types(manifest, "stream")):
        found.append("stream")
    return found


def entry(addon):
    """The part of an addon of the list that Easy Movie shows and uses, or None for one it cannot install.

    gives is what Easy Movie uses of it, also once configured: an addon whose catalogs are chosen on its site lists
    none before. required tells that it must be configured on its site first, as it asks so, or as it gives nothing
    Easy Movie uses until then. configure is the address of its configuration page."""
    if not isinstance(addon, dict) or addon.get("nsfw"):
        return None
    manifest = addon.get("manifest") if isinstance(addon.get("manifest"), dict) else {}
    url = addon.get("manifestUrl")
    if not isinstance(url, str) or not url.lower().startswith(("http://", "https://")):
        return None
    hints = manifest.get("behaviorHints") if isinstance(manifest.get("behaviorHints"), dict) else {}
    configure = addon.get("configureUrl") if isinstance(addon.get("configureUrl"), str) else ""
    if (hints.get("configurationRequired") or hints.get("configurable")) and not configure:
        configure = stremio.base_url(url) + "/configure"
    if not configure.lower().startswith(("http://", "https://")):
        configure = ""
    now = gives(manifest)
    later = list(now)
    if "catalog" not in now and not manifest.get("catalogs") \
            and any(kind in CATALOG_TYPES for kind in resource_types(manifest, "catalog")):
        later.insert(0, "catalog")
    logo = manifest.get("logo") if isinstance(manifest.get("logo"), str) else ""
    types = text_list(manifest.get("types"))
    stars = addon.get("stars")
    return {
        "id": manifest.get("id") if isinstance(manifest.get("id"), str) else "",
        "name": stremio.plain(manifest.get("name") if isinstance(manifest.get("name"), str) else "")
                or addon.get("slug") or stremio.base_url(url),
        "description": stremio.plain(manifest.get("description") if isinstance(manifest.get("description"), str) else ""),
        "logo": logo if logo.lower().startswith(("http://", "https://")) else "",
        "types": [kind for kind in SHOWN_TYPES if kind in types],
        "resources": [name for name in (resource if isinstance(resource, str) else resource.get("name")
                                        for resource in manifest.get("resources") or [] if isinstance(resource, (str, dict)))
                      if isinstance(name, str)],
        "gives": later,
        "url": url,
        "configure": configure,
        "required": bool(configure) and (bool(hints.get("configurationRequired")) or (not now and bool(later))),
        "stars": stars if isinstance(stars, int) else 0,
    }


def usable(item):
    """Whether Easy Movie can use an addon: it gives catalogs or sources Easy Movie shows, or it must be configured
    first and tells nothing of what it gives until then."""
    return bool(item["gives"]) or (item["required"] and not item["resources"])


def parse(addons):
    """The addons of the list that Easy Movie can use, in the order given, without repeats, and how many the list has
    in all."""
    found, seen, total = [], set(), 0
    for addon in addons:
        item = entry(addon)
        if not item or item["url"] in seen:
            continue
        seen.add(item["url"])
        total += 1
        if usable(item):
            found.append(item)
    return found, total


# What entry keeps of each addon, and the type of each part, to check a saved list.
FIELDS = {"id": str, "name": str, "description": str, "logo": str, "types": list, "resources": list, "gives": list,
          "url": str, "configure": str, "required": bool, "stars": int}


def valid(item):
    return isinstance(item, dict) and all(isinstance(item.get(key), kind) for key, kind in FIELDS.items())


def read(path):
    """The saved list: {"time", "total", "addons"}, or None when there is none or it cannot be read, as one saved by
    another version that keeps other parts of the addons."""
    try:
        with open(path, encoding="utf-8") as source:
            saved = json.load(source)
    except (OSError, ValueError):
        return None
    if not isinstance(saved, dict) or not isinstance(saved.get("addons"), list) \
            or not isinstance(saved.get("time"), (int, float)) or not all(valid(item) for item in saved["addons"]):
        return None
    return saved


def write(path, saved):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".community-", dir=os.path.dirname(path))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            json.dump(saved, output, ensure_ascii=False)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def load(path, get=None, now=None):
    """The list, from the file at path while it is fresh, or from the site. Returns (saved, error): error is the
    reason the site could not be read, with the older saved list when there is one, or with None.

    saved is {"time", "total", "addons"}, time being when the list was read from the site."""
    now = time.time() if now is None else now
    saved = read(path)
    if saved and 0 <= now - saved["time"] < MAX_AGE:
        return saved, None
    try:
        addons, total = parse(download(get))
    except Exception as error:
        return saved, str(error) or error.__class__.__name__
    if not addons:
        return saved, "%s listed no addons" % SITE
    fresh = {"time": int(now), "total": total, "addons": addons}
    try:
        write(path, fresh)
    except OSError:
        pass
    return fresh, None


def installed(item, addons):
    """The installed addon that is this addon of the list, by its id, as Easy Movie keeps one addon of each id, or by
    its address, or None."""
    return next((addon for addon in addons if (item["id"] and addon["manifest"].get("id") == item["id"])
                 or addon["url"] == item["url"]), None)


def matches(item, words):
    """Whether an addon has every word of a search in its name or description."""
    found = (item["name"] + " " + item["description"]).casefold()
    return all(word in found for word in words.casefold().split())


def short(description, length=DESCRIPTION_LENGTH):
    if len(description) <= length:
        return description
    return description[:length].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"
