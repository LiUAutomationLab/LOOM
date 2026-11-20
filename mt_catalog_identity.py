"""Resolve canonical method IDs and only unambiguous legacy recipe IDs."""
from collections import defaultdict


class MethodIndex(dict):
    def __init__(self, catalog):
        super().__init__()
        self.ambiguous = set()
        self.aliases = {}
        aliases = defaultdict(dict)
        for method in catalog.get('methods', []):
            key = method['id']
            if key in self:
                raise ValueError('Duplicate catalogue method ID: ' + key)
            self[key] = method
            for alias in method.get('legacy_ids', []):
                aliases[alias][key] = method
        for alias, matches in aliases.items():
            if alias in self:
                continue
            if len(matches) == 1:
                self.aliases[alias] = next(iter(matches.values()))
            else:
                self.ambiguous.add(alias)

    def get(self, key, default=None):
        return dict.get(self, key, self.aliases.get(key, default))

    def __getitem__(self, key):
        if dict.__contains__(self, key):
            return dict.__getitem__(self, key)
        return self.aliases[key]

    def __contains__(self, key):
        return dict.__contains__(self, key) or key in self.aliases


def method_index(catalog):
    return MethodIndex(catalog)
