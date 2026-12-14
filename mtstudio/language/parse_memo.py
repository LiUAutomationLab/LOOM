"""The last few parses of MT texts, kept pickled, so that the same text is parsed once.

One warm edit of a model parsed its edited text eight times over (parse_descriptor: the configuration edit, the identity remap, the
declarations, the collection calls; parse_mt: the catalog compile, the workspace and the saved file's library entry), 8 to 12 ms each for
a bicycle. A parse is decided by its arguments alone (the text, and for parse_mt the file's place), so a later parse of the same text
is the kept one, unpickled: every caller gets a copy of its own to change, as a parse of its own gave it (about 0.5 ms). A text that does
not parse is not kept: it raises again, in the same words. MT_PARSE_MEMO=0 turns this off."""
from __future__ import annotations

import os
import pickle
import threading
from collections import OrderedDict

ENTRIES = 24


class TextMemo:
    def __init__(self, entries: int = ENTRIES):
        self.entries = entries
        self._kept: OrderedDict = OrderedDict()
        self._lock = threading.Lock()
        self.hits = self.misses = 0

    def get(self, key, parse):
        """parse() for `key`, or a copy of what it gave for the same key before."""
        if os.environ.get('MT_PARSE_MEMO') == '0':
            return parse()
        with self._lock:
            blob = self._kept.get(key)
            if blob is not None:
                self._kept.move_to_end(key)
                self.hits += 1
        if blob is not None:
            return pickle.loads(blob)
        result = parse()
        try:
            blob = pickle.dumps(result, pickle.HIGHEST_PROTOCOL)
        except Exception:          # something in it does not pickle: not kept (still correct, only not faster)
            return result
        with self._lock:
            self.misses += 1
            self._kept[key] = blob
            self._kept.move_to_end(key)
            while len(self._kept) > self.entries:
                self._kept.popitem(last=False)
        return result                # the kept one is the pickled text, never an object a caller holds

    def clear(self):
        with self._lock:
            self._kept.clear()
