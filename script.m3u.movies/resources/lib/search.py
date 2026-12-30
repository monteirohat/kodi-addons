"""The search of Easy Movie: the titles of the lists that match the words typed, the results of the sources that
answer later, the filters of the results with their counts, and the recent searches. Free of Kodi imports."""

import functools
import threading

from resources.lib import cinemeta


PENDING, DONE, FAILED = "pending", "done", "failed"
# Recent searches kept.
RECENT = 10
# The filters before those of the sources: every result, the movies and the series.
KIND_FILTERS = ("all", "movie", "series")


@functools.lru_cache(maxsize=1 << 16)
def folded(text):
    """A name as searches compare it: lower case, without accents and punctuation. Kept, since the names of the lists
    are compared again at each search."""
    return cinemeta.normalized(text)


def matches(words, *names):
    """Whether every word searched is in one of the names, in any order, also as part of a word."""
    for name in names:
        if name:
            name = folded(name)
            if all(word in name for word in words):
                return True
    return False


def local_matches(movies, shows, query):
    """The movies and series of the lists that match the words of a search, by their names and their Cinemeta names,
    and a series also by the names of its episodes. Movies first, then the series named so, then those with an
    episode named so, each in the order given."""
    words = folded(query).split()
    if not words:
        return []
    found = [movie for movie in movies if matches(words, movie["channel"]["name"], (movie.get("meta") or {}).get("name"))]
    named = [show for show in shows if matches(words, show["name"], (show.get("meta") or {}).get("name"))]
    shown = {id(show) for show in named}
    return found + named + [show for show in shows if id(show) not in shown
                            and any(matches(words, entry["channel"]["name"]) for entry in show["episodes"])]


def kind_of(item):
    """movie or series, for an entry of the lists, which has a list, or a title of the catalog, which has a kind."""
    if "list" in item:
        return "series" if item.get("series") else "movie"
    return item.get("kind") or "movie"


def remember(recent, words):
    """The recent searches with words first, once whatever their case, and the oldest left out past RECENT."""
    wanted = words.casefold()
    return ([words] + [item for item in recent if item.casefold() != wanted])[:RECENT]


class Search:
    """A search and its results by source, in the order they show: the lists, Cinemeta and the addons. Each source
    answers once, on a thread. A title of the catalog found by several sources shows once, where it was found first,
    and counts for each of them."""

    def __init__(self, query, sources):
        """sources are (key, name), in the order their results show."""
        self.query = query
        self.sources = [{"key": key, "name": name, "state": PENDING, "items": []} for key, name in sources]
        self.lock = threading.Lock()

    def source(self, key):
        return next(source for source in self.sources if source["key"] == key)

    def arrived(self, key, items=(), failed=False):
        """Keep the answer of a source: its items, or none when it failed."""
        with self.lock:
            source = self.source(key)
            source["items"], source["state"] = list(items), FAILED if failed else DONE

    def pending(self):
        """The names of the sources that have not answered yet."""
        return [source["name"] for source in self.sources if source["state"] == PENDING]

    def failed(self):
        """The names of the sources that did not answer."""
        return [source["name"] for source in self.sources if source["state"] == FAILED]

    def results(self):
        """Every result once, as (item, the keys of the sources that found it)."""
        found, titles = [], {}
        with self.lock:
            for source in self.sources:
                for item in source["items"]:
                    title_id = None if "list" in item else item.get("id")
                    if title_id in titles:
                        titles[title_id][1].add(source["key"])
                        continue
                    row = (item, {source["key"]})
                    if title_id:
                        titles[title_id] = row
                    found.append(row)
        return found

    def filters(self):
        """The keys of the filters: every result, the movies, the series, and, with more than one source, the
        results of each source."""
        keys = list(KIND_FILTERS)
        if len(self.sources) > 1:
            keys += [source["key"] for source in self.sources]
        return keys

    @staticmethod
    def passes(key, item, origins):
        if key == "all":
            return True
        if key in KIND_FILTERS:
            return kind_of(item) == key
        return key in origins

    def shown(self, key, results=None):
        """The results that a filter shows. results are those of results(), when already at hand."""
        return [item for item, origins in (self.results() if results is None else results) if self.passes(key, item, origins)]

    def count(self, key, results=None):
        return len(self.shown(key, results))
