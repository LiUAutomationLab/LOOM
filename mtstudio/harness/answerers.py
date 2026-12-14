"""Answerers: things that turn a question into an answer with sources. They all run through the same benchmark.

`LookupAnswerer` is the floor: no model, only the knowledge tools. It recognises what is being asked (inputs, defaults, types,
outputs, purpose, an example, where something is in the app, how to do something), calls the tool that holds the answer, and
words it from the result. Anything it cannot ground in a tool result it declines. It is a useful fast path for Oscar in its own right
and the baseline every model-driven answerer has to beat. A model answerer plugs in beside it: same `answer(question)` shape.
"""
from __future__ import annotations

import re

from mtstudio.harness import search, tools
from mtstudio.harness import mt_tools, app_tools, doc_tools  # noqa: F401  (importing registers the tools)

DOTTED = re.compile(r'\b[A-Z][A-Za-z0-9]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+\b')
TOKEN = re.compile(r'[A-Za-z][A-Za-z0-9]*')
GENERIC = {'model', 'models', 'mt', 'default', 'size', 'type', 'types', 'input', 'inputs', 'output', 'outputs', 'module', 'class', 'classes', 'point', 'plane', 'line', 'part', 'file', 'value', 'values', 'studio', 'app', 'oscar', 'chat'}
KNOWN_WORDS = {'studio', 'oscar', 'chat', 'standard', 'library', 'user', 'model', 'learn', 'inspect', 'code', 'nodes', 'graph', 'split', 'ribbon', 'step', 'stl', 'iso', 'mt'}
PROSE = '```'
ARTICLES = {'a', 'an', 'the', 'of', 'does', 'do', 'is', 'for', 'to', 'my', 'with', 'about', 'uses', 'use', 'make', 'create', 'add', 'insert'}
INPUTS = re.compile(r'\b(inputs?|arguments?|take|takes|need to give|needs?|configure|parameters?|accepts?)\b', re.I)
OUTPUTS = re.compile(r'\b(produce|produces|output|outputs|return|returns|give back|gives back|result|come out|comes out)\b', re.I)
EXAMPLE = re.compile(r'\b(example|show me|code|write|snippet)\b', re.I)
FIND = re.compile(r'^(which|what) (class|module|classes)\b', re.I)
WHERE = re.compile(r'\b(where|which tab|ribbon|button|shortcut|how do i (get|find|open|make|create|add|build|insert))\b', re.I)
PURPOSE = re.compile(r'\b(what (does|is|do)|explain|describe|tell me about|about the)\b|\bdoes \w+ do\b', re.I)   # not a bare "do": that is "how do I..."
IDIOM = re.compile(r"^(where|how) (do|should|can) i (start|begin|get started)|^(where|what) (is|are) (the )?(start|beginning)", re.I)   # about the person, not a command


FIND_SYNONYMS = (('join', 'boolean union'), ('merge', 'boolean union'), ('combine', 'boolean union'), ('subtract', 'boolean difference'), ('cut away', 'boolean difference'))
# "how do I move a solid by 10 mm" / "can I rotate a solid around a line": a verb and a solid, with no word for the app's layout, is the operation that does it
MOTION = re.compile(r'\b(move|translate|shift|slide|rotate|turn|spin)\b.*\bsolids?\b', re.I)
MOTION_CLASS = {'move': 'TranslateSolid', 'translate': 'TranslateSolid', 'shift': 'TranslateSolid', 'slide': 'TranslateSolid', 'rotate': 'RotateSolid', 'turn': 'RotateSolid', 'spin': 'RotateSolid'}
CORE_TABS ={'Solid', 'Surface', 'Reference', 'Sketch', 'Assembly', 'Home'}
# A question about a place in the app, not about a class: it names a tab, a setting, a button, a shortcut or Preferences.
APP_PLACE = re.compile(r'\b(tab|setting|button|shortcut|preferences|ribbon)\b', re.I)
SHORTCUT = re.compile(r'\b(shortcut|key|keyboard)\b', re.I)
APP_NAME = (r'what does (?:the )?(?:setting |button )?(?P<name>.+?)(?: on the [\w ]+? tab)? do\b',
            r'where (?:is|do i find) (?:the )?setting (?P<name>.+?)\??$',
            r'where (?:is|do i find) (?:the )?(?P<name>.+?) (?:setting|button)\??$',
            r'(?:shortcut|key) for (?:the )?(?P<name>.+?)\??$')
# A thing asked for by name: it must exist, or the answer is that it does not.
NAMED_THING = (r'^where (?:do i find|is) the (?P<name>.+?) (?:button|setting|command|tool)\??$',
               r'^what does the (?P<name>.+?) (?:button|command|tool) do\??$',
               r'^how do i use (?:the )?(?P<name>.+?) on (?:a|an|the) \w+\??$')
CAN_DO = re.compile(r'^(?:can|does|is) (?:mt studio|it|the app)(?: do this:| do| have| support| let me)? (?P<what>.+)$', re.I)
WHICH_DOES = re.compile(r'^(?:(?:which|what) (?P<kind>command|button|tool|setting)(?: does| is| for| will)?(?: this| that| it)?:?|is there an? (?P<kind2>setting|command|button) for(?: this)?:?) (?P<what>.+)$', re.I)
WHERE_NAMED = re.compile(r'^where (?:do i find|is|can i find|are) (?:the )?(?P<name>[^?]+?)(?: (?:button|command))?\??$', re.I)
CAN_FILLER = frozenset('mt studio this that with what the and for can does have support'.split())


def _name_words(name: str) -> list[str]:
    """The words of a name, camelCase split: 'HoleSolid' -> ['hole', 'solid'], 'Fillet radius law' -> ['fillet', 'radius', 'law']."""
    return [word.lower() for word in re.findall(r'[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])', name)]


class LookupAnswerer:
    name = 'lookup (the knowledge tools, no model)'

    def __init__(self, context: tools.ToolContext):
        self.context = context
        self.library = context.get('library')
        self.calls: list = []

    # -- tool use ---------------------------------------------------------------------------------------------------------------
    def _call(self, tool: str, **args) -> dict:
        envelope = tools.call(tool, self.context, args)
        self.calls.append(envelope)
        return envelope

    # -- reading the question ---------------------------------------------------------------------------------------------------
    def _class_in(self, question: str) -> tuple[str | None, str | None]:
        """(the class asked about, or None; a name that looks like a class and is not one, or None)."""
        for token in DOTTED.findall(question):
            item, candidates = self.library.resolve(token)
            if item:
                return item.qualified_name, None
            if not candidates:
                return None, token
        words = TOKEN.findall(question)
        found = []
        for position, word in enumerate(words):
            if word.lower() in GENERIC or (len(word) < 3 and not (word[0].isupper() and position > 0)):
                continue
            item, candidates = self.library.resolve(word)
            after = words[position + 1].lower() if position + 1 < len(words) else ''
            introduced = words[position - 1].lower() in ARTICLES if position else False   # "a box", "of sphere": a word like and, or, count is not a class unless the question treats it as one
            if item and (word[0].isupper() or ((introduced or after in {'class', 'module'}) and self.library.resolve(word)[0].scope == 'standard')):
                found.append((word[0].isupper(), position, item.qualified_name))
        if found:   # a capitalised name is the class; a lower-case word that happens to be a class (count) is probably an input name
            return max(found, key=lambda row: (row[0], row[1]))[2], None
        for position, word in enumerate(words[1:], 1):   # not the first word of the sentence: CamelCase or a capitalised name that is not a class
            looks = len(word) >= 5 and word[0].isupper() and word.lower() not in KNOWN_WORDS or re.search(r'[a-z][A-Z]', word)
            if looks and not self.library.resolve(word)[0]:
                return None, word
        return None, None

    def _port(self, question: str, inputs: list) -> dict | None:
        lowered = question.lower()
        for row in sorted(inputs, key=lambda row: -len(row['name'])):
            if re.search(rf'(?<![a-z0-9]){re.escape(row["name"].lower())}(?![a-z0-9])', lowered):
                return row
        asked = set(re.findall(r'[a-z0-9]+', lowered))   # "radius of the cone at the start" is radiusStart: every word of the camelCase name is in the question
        best = None
        for row in inputs:
            parts = [part.lower() for part in re.findall(r'[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])', row['name'])]
            if len(parts) > 1 and set(parts) <= asked and (best is None or len(parts) > best[0]):
                best = (len(parts), row)
        return best[1] if best else None

    # -- wording ----------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _port_text(row: dict) -> str:
        bits = [row['type'] or 'value'] + (['required'] if row['required'] else []) + ([f'default {row["default"]}'] if row['default'] else []) + ([f'range {row["domain"]}'] if row['domain'] else [])
        return f'{row["name"]} ({", ".join(bits)})'

    def _refuse(self, text: str, sources=()) -> dict:
        return self._reply(text, sources, refused=True)

    def _reply(self, text: str, sources=(), *, refused=False, code=(), via='') -> dict:
        refs = {(row['kind'], row['ref']): row for envelope in self.calls for row in envelope['sources']}
        shown = list(sources) if sources else list(refs.values())
        return {'text': text, 'sources': shown, 'refused': refused, 'code': list(code), 'tool_calls': len(self.calls), 'tools': [row['tool'] for row in self.calls], 'via': via}

    def unknown_class(self, question: str) -> str | None:
        """A class-like name in a question about classes that is not in the library, or None.

        This is the gate that keeps any answerer, a model included, from describing something that does not exist: a model that is
        handed the nearest real class by a search will happily describe it as the thing asked about.
        """
        question = ' '.join(question.split())
        named, unknown = self._class_in(question)
        if not unknown or FIND.search(question):
            return None
        asks_where = bool(WHERE.search(question)) and not IDIOM.search(question)
        class_question = bool(INPUTS.search(question) or OUTPUTS.search(question) or EXAMPLE.search(question) or re.search(r'\b(default|type|unit|range)\b', question, re.I) or (PURPOSE.search(question) and not asks_where))
        return unknown if class_question else None

    def refusal_for(self, unknown: str) -> str:
        near = self.library.suggest(unknown)
        return f'I do not know a class called {unknown}.' + (f' Did you mean {", ".join(near[:3])}?' if near else '')

    # -- answering --------------------------------------------------------------------------------------------------------------
    def _app_feature(self, question: str) -> dict | None:
        """A question about a part of the app ("What does Wind on the Flight tab do?", "the setting Interface font", "the shortcut for Hole"): the feature registry
        holds its own record, so read that. Before this, "Flight" or "Interface" was taken for a class name and the answer was "I do not know a class called Flight"."""
        if not APP_PLACE.search(question):
            return None
        name = question
        for pattern in APP_NAME:
            found = re.search(pattern, question, re.I)
            if found:
                name = found.group('name')
                break
        else:
            return None
        name = name.strip(' ?.')
        place = re.search(r'on the (?P<tab>[\w ]+?) tab', question, re.I)
        kind = 'setting' if re.search(r'\bsetting\b', question, re.I) else 'any'
        found = self._call('app.feature', query=name, kind=kind, limit=12)
        rows = [row for row in (found['data']['matches'] if found['ok'] else []) if row['name'].lower() == name.lower() and row['kind'] != 'class']
        if place:
            rows = [row for row in rows if place.group('tab').lower() in row['where'].lower()] or rows
        if not rows:
            return None
        row = rows[0]
        if SHORTCUT.search(question):
            keyed = [item for item in rows if item['keys']]
            text = f'{row["name"]}: key {keyed[0]["keys"]} ({keyed[0]["where"]}).' if keyed else f'{row["name"]} has no key of its own. It is at {row["where"]}; Ctrl+K finds it by name.'
        else:
            text = f'{row["name"]}: {row["summary"]} You find it at {row["where"]}.'
            if len(rows) > 1:
                text += ' Also at: ' + '; '.join(item['where'] for item in rows[1:4]) + '.'
        return self._reply(text, [{'kind': 'feature', 'ref': row['id'], 'title': row['name']}], via='app.feature')

    def _no_such_thing(self, question: str) -> dict | None:
        """A button, setting or command asked for by name that MT Studio does not have ("Where do I find the Holo glue button?"). Every word of the name must be in
        the name of one record (any kind, classes included) or it does not exist; before this, the nearest name that shared a word ("Glue parts") was given."""
        for pattern in NAMED_THING:
            found = re.search(pattern, question, re.I)
            if found:
                break
        else:
            return None
        name = re.sub(r'^(setting|button|command|tool) ', '', found.group('name').strip(' ?.'), flags=re.I)
        whole = re.sub(r'^(?:where (?:do i find|is)|what does|how do i use) (?:the )?(?:setting |button |command )?', '', question.strip(' ?.'), flags=re.I)
        whole = re.sub(r' (do|on (a|an|the) \w+)$', '', whole, flags=re.I)   # the full name may end in "button" or "tool" itself: "Fit view button", "Group headers over runs of one tool"
        candidates = [{word for word in re.findall(r'[a-z0-9]+', text.lower()) if word not in {'the', 'a', 'an'}} for text in (name, whole)]
        if not candidates[0]:
            return None
        from mtstudio.studio import feature_registry
        for row in feature_registry.load()['features']:
            words = set(_name_words(row['name']))
            if any(wanted and wanted <= words for wanted in candidates):
                return None
        near = [row['name'] for row in feature_registry.search(name, limit=3)]
        return self._reply(f'MT Studio has no {name}.' + (f' The nearest: {", ".join(near)}.' if near else ''), refused=True, via='app.feature')

    def _can_it(self, question: str) -> dict | None:
        """"Can MT Studio do X?" for X still on the list of what is open: say how far it is (not yet, partly) from the survey's own status, instead of describing the
        nearest thing that exists as if X were done. Only a close match counts: most of the question's words must be in the gap's name."""
        found = CAN_DO.search(question)
        if not found:
            return None
        asked = found.group('what').strip(' ?.')
        words = {word for word in _name_words(asked) if len(word) > 2 and word not in CAN_FILLER}
        if len(words) < 2:   # one word is not enough to say which gap: "is it free" matched "Extrude arrow ... with Alt to free it"
            return None
        result = self._call('app.feature', query=asked, kind='open', limit=5)
        scored = [(len(words & set(_name_words(row['name']))) / len(words), row) for row in (result['data']['matches'] if result['ok'] else [])]
        survey = [item for item in scored if item[1]['kind'] == 'gap' and item[0] >= 0.6]   # the survey's own row beats a to-do that names the same thing (to-dos lag behind)
        best, share = max(survey or scored, key=lambda item: item[0], default=(0.0, None))[::-1]
        if best:
            best = {**best, 'name': best['name'].replace('**', '')}
        if not best or share < 0.6:
            return None
        status = best['status'] or 'Open'
        lead = status.split(':', 1)[0].split('(', 1)[0].strip().lower()
        verdict = 'Yes' if lead.startswith(('done', 'had it', 'yes')) else 'Partly' if lead.startswith(('partly', 'mostly')) else 'Not yet'
        detail = status.split(':', 1)[1].strip() if ':' in status else ''
        text = {'Yes': f'Yes: {best["name"]}.', 'Partly': f'Partly: {best["name"]}.', 'Not yet': f'Not yet: {best["name"]} is still open.'}[verdict]
        if detail:
            text += f' {detail[0].upper()}{detail[1:]}.'
        return self._reply(text, [{'kind': 'feature', 'ref': best['id'], 'title': best['name']}], via='app.feature')

    def _which_does(self, question: str) -> dict | None:
        """"Which command does this: <the job>?" or "Is there a setting for this: <the job>?": search the buttons' and settings' own tips for the job, and offer
        the closest three with where each is (a person describes the job, not the command's name)."""
        found = WHICH_DOES.search(question)
        if not found:
            return None
        kinds = ('setting',) if (found.group('kind') or found.group('kind2')).lower() == 'setting' else ('ribbon', 'behaviour')
        result = self._call('app.feature', query=found.group('what').strip(' ?.'), kind=kinds[0], limit=3)
        rows = result['data']['matches'] if result['ok'] else []
        if not rows:
            return None
        text = 'The closest: ' + '; '.join(f'{row["name"]} ({row["where"]})' for row in rows) + '.'
        return self._reply(text, [{'kind': 'feature', 'ref': rows[0]['id'], 'title': rows[0]['name']}], via='app.feature')

    def _where_named(self, question: str) -> dict | None:
        """"Where do I find Hole?": the registry records with exactly that name (buttons, settings, behaviours), every place each is. A name that is also a
        class (Hole, Cylinder, Parameters) went to the class lookup or the general "press Ctrl+K" before; a name nothing has falls through to the rest."""
        found = WHERE_NAMED.search(question)
        if not found:
            return None
        name = found.group('name').strip(' ?.')
        from mtstudio.studio import feature_registry
        rows = [row for row in feature_registry.load()['features'] if row['kind'] in ('ribbon', 'setting') and row['name'].lower() == name.lower()]
        if not rows:
            return None
        places = list(dict.fromkeys(feature_registry.where(row) for row in rows))
        keys = sorted({row['keys'] for row in rows if row['keys']})
        text = f'{rows[0]["name"]}: ' + '; '.join(places[:5]) + ('; and more' if len(places) > 5 else '') + '.'
        if keys and not any(f'key {key}' in text for key in keys):
            text += f' Key: {", ".join(keys)}.'
        return self._reply(text, [{'kind': 'feature', 'ref': rows[0]['id'], 'title': rows[0]['name']}], via='app.feature')

    def answer(self, question: str) -> dict:
        self.calls = []
        question = ' '.join(question.split())
        for step in (self._no_such_thing, self._can_it, self._which_does, self._where_named, self._app_feature):
            app = step(question)
            if app:
                return app
        named, unknown = self._class_in(question)
        asks_where = bool(WHERE.search(question)) and not IDIOM.search(question)
        if FIND.search(question):
            query = re.sub(r'^(which|what) (class|module|classes)( would i use| do i use)?( for| to| that| which)?( this)?:?', '', question, flags=re.I)
            for word, wanted in FIND_SYNONYMS:   # "join two solids" is what MT calls a union: the library says union, the question says join
                if re.search(rf'\b{word}\b', query, re.I):
                    query = f'{query} {wanted}'
            found = self._call('mt.find_class', query=query, limit=3)
            if found['ok'] and found['data']['matches']:
                return self._reply('The closest classes: ' + '; '.join(f'{row["qualified_name"]} ({row["summary"][:90]})' for row in found['data']['matches']) + '.')
            return self._refuse('I found no class that does that.')
        moving = MOTION.search(question)
        if moving and not re.search(r'\b(where|button|ribbon|tab|shortcut|example|code)\b', question, re.I) and not unknown:
            described = self._call('mt.describe_class', name=MOTION_CLASS[moving.group(1).lower()])
            if described['ok']:
                item = described['data']
                return self._reply(f'Use {item["qualified_name"]}: {item["summary"]} It takes ' + '; '.join(self._port_text(row) for row in item['inputs']) + '.')
        asks_example = bool(EXAMPLE.search(question))
        asks_inputs, asks_outputs =bool(INPUTS.search(question)), bool(OUTPUTS.search(question))
        class_question = asks_inputs or asks_outputs or asks_example or bool(re.search(r'\b(default|type|unit|range)\b', question, re.I)) or bool(PURPOSE.search(question)) and not asks_where
        if named and not class_question and not asks_where:   # a class and one of its inputs, with no other question word: "radius of the cone at the start"
            class_question = self.library.resolve(named)[0] is not None and self._port(question, [{'name': row['name']} for row in self.library.resolve(named)[0].inputs]) is not None

        if unknown and class_question:
            near = self.library.suggest(unknown)
            return self._refuse(f'I do not know a class called {unknown}.' + (f' Did you mean {", ".join(near[:3])}?' if near else ''))
        if asks_where and not asks_example and not asks_inputs:   # a command named in the question beats a class that merely shares one of its words (Weld bead is not Bead)
            label = re.sub(r'\b(where|is|do|i|find|the|in|app|how|a|an|get|ribbon|button|can|tab|which)\b', ' ', question, flags=re.I)
            label = re.sub(r'\s+', ' ', label).strip(' ?')
            quoted = re.search(r'\b(?:find|get an?|get)\s+(.+?)(?:\s+in the app)?\s*\??$', question, re.I)   # "Where do I find In a hole in the app?": the command's own name keeps its small words
            for candidate in ([quoted.group(1).strip()] if quoted else []) + ([label] if label else []):
                found = self._call('app.where_in_ribbon', query=candidate, limit=12)
                exact = [row for row in (found['data']['locations'] if found['ok'] else []) if row['label'].lower() == candidate.lower()]
                if exact:
                    return self._reply(self._where_text(exact), via='where.exact')
        if named and asks_where and not asks_example and not asks_inputs and self._covers(named, question):   # "where is Holo glue" is not a question about the class Glue
            found = self._call('app.where_in_ribbon', query=named)
            if found['ok'] and found['data']['locations']:
                return self._reply(self._where_text(found['data']['locations']), via='where.class')
        if named and class_question:
            described = self._call('mt.describe_class', name=named)
            if not described['ok']:
                return self._refuse(described['error'])
            item = described['data']
            if asks_example:
                return self._example(item)
            port = self._port(question, item['inputs'])
            lowered = question.lower()
            if re.search(r'(?<![a-z])defaults?(?![a-z])', lowered):   # the word, not a class called PlasticDefaults
                rows = [port] if port else [row for row in item['inputs'] if row['default']]
                return self._reply(f'The default {"value" if not port else port["name"]} of {item["qualified_name"]}: ' + ('; '.join(f'{row["name"]} = {row["default"]} (range {row["domain"]})' if row['default'] else f'{row["name"]} has no default' for row in rows) or 'none of its inputs has a default') + '.')
            if re.search(r'\b(type|unit)\b', lowered):
                rows = [port] if port else item['inputs']
                return self._reply(f'In {item["qualified_name"]}: ' + '; '.join(f'{row["name"]} is a {row["type"]}' + (f' in {row["unit"]}' if row['unit'] else '') for row in rows) + '.')
            if asks_inputs and not asks_outputs:
                return self._reply(f'{item["qualified_name"]} takes {len(item["inputs"])} input{"" if len(item["inputs"]) == 1 else "s"}: ' + '; '.join(self._port_text(row) for row in item['inputs']) + '.')
            if port and not asks_outputs:   # a named input and nothing else asked: say what it is
                return self._reply(f'The {port["name"]} input of {item["qualified_name"]}: ' + self._port_text(port) + '.')
            if asks_outputs:
                return self._reply(f'{item["qualified_name"]} produces: ' + ', '.join(f'{row["name"]} ({row["type"]})' for row in item['outputs']) + '.')
            return self._reply(f'{item["qualified_name"]}: {item["summary"]}')
        if asks_example or re.search(r'\b(make|create|build|add)\b', question, re.I) and not named:
            found = self._call('mt.find_class', query=re.sub(r'\b(write|show|me|code|mt|example|that|makes?|creates?|builds?|a|an|the|how|do|i)\b', ' ', question, flags=re.I), limit=1)
            if found['ok'] and found['data']['matches'] and asks_example:   # a class a word search found, not one the question named: a guess ("write a for loop" found SheetFromDxf)
                return {**self._example(self._call('mt.describe_class', name=found['data']['matches'][0]['qualified_name'])['data']), 'via': 'example.guess'}
        if asks_where and not named:   # a where-question is about the app's layout first: the ribbon, before any passage that happens to share words
            label = re.sub(r'\b(where|is|do|i|find|the|in|app|how|a|an|get|ribbon|button|can|tab|which)\b', ' ', question, flags=re.I).strip(' ?')
            found = self._call('app.where_in_ribbon', query=label) if re.sub(r'\W', '', label) else None
            asked = set(search.words(label)) - {'tool', 'tools', 'command', 'option', 'feature', 'thing'}   # every word asked must be in the command's name or tip: "make a new part" is not "New sketch"
            hits = [row for row in (found['data']['locations'] if found and found['ok'] else []) if asked and asked <= set(search.words(row['label'] + ' ' + row['tip']))
                    and asked & set(search.words(row['label']))]   # and one of them in its name: "the measure tool" is Measure, not Add ("…which tool measures it")
            if hits:
                return self._reply(self._where_text(hits))
        if named and not asks_where and re.search(r'(?<![a-z])(have|has|there|exist|exists)(?![a-z])', question, re.I):   # "does MT have a cone": a class by that name is the answer, not a passage that shares a word
            described = self._call('mt.describe_class', name=named)
            if described['ok']:
                return self._reply(f'Yes. {described["data"]["qualified_name"]}: {described["data"]["summary"]}')
        howto = self._call('app.how_to', question=question, limit=2)
        if howto['ok'] and howto['data']['passages']:
            best = howto['data']['passages'][0]
            text = best['text'] if len(best['text']) < 480 else best['text'][:480].rsplit(' ', 1)[0] + '…'
            return self._reply(text, howto['sources'][:1], via='app.how_to')
        if asks_where:   # ribbon labels that share any word with the question: a guess ("how do I make a drawing of my part" found Check again)
            found = self._call('app.where_in_ribbon', query=re.sub(r'\b(where|is|do|i|find|the|in|app|how|a|an|get|ribbon|button|can)\b', ' ', question, flags=re.I))
            if found['ok'] and found['data']['locations']:
                return self._reply(self._where_text(found['data']['locations']), via='where.guess')
        grammar = self._call('mt.grammar', topic=question, limit=2)
        if grammar['ok'] and grammar['data']['passages'] and not unknown:
            best = grammar['data']['passages'][0]
            return self._reply(f'{best["heading"]}: ' + (best['text'][:420].rsplit(' ', 1)[0] + '…'), grammar['sources'][:1], via='mt.grammar')
        return self._refuse('I do not know that one yet. Nothing I can look up answers it.')

    @staticmethod
    def _covers(named: str, question: str) -> bool:
        """Does the class name cover what a where-question asks for? "where is the Fillet" yes; "where is Holo glue" (the class Glue) no: Holo is asked too."""
        label = re.sub(r'\b(where|is|are|do|i|find|the|in|app|how|a|an|get|ribbon|button|can|tab|which|command|tool|setting|to|my|of)\b', ' ', question, flags=re.I)
        asked = {word for word in _name_words(label) if len(word) > 1}
        return asked <= set(_name_words(named.rsplit('.', 1)[-1]))

    def _where_text(self, locations: list) -> str:
        lines = []
        # a command that makes a class comes first, and one in a main tab before one in a specialist workspace tab: cutting at three rows must not drop it
        locations = sorted(locations, key=lambda row: (not row.get('class'), row['tab'] not in CORE_TABS))
        for row in locations[:3]:
            where = f'{row["label"]}: {row["workspace"]} workspace, {row["tab"]} tab, {row["panel"]} panel'
            if row['key'] and not row['button']:
                where += f'. It has no button: press {row["key"].upper()} (its keyboard shortcut), or press Ctrl+K and type {row["label"]}'
            elif row['key']:
                where += f' (shortcut {row["key"].upper()})'
            lines.append(where)
        return '. '.join(lines) + '.'

    def _example(self, item: dict) -> dict:
        found = self._call('mt.find_usage', name=item['qualified_name'], limit=3)
        for example in (found['data']['examples'] if found['ok'] else []):
            checked = self._call('mt.check', code=example['snippet'])
            if checked['ok'] and checked['data']['valid']:
                return self._reply(f'Real MT from {example["source_path"]} that uses {item["qualified_name"]}:\n{PROSE}mt\n{example["snippet"]}\n{PROSE}', code=[example['snippet']])
        return self._refuse(f'I found no checked example of {item["qualified_name"]} to show you.')


class HelpAnswerer:
    """Oscar's quick path as it stood before the knowledge tools: the FAQ, tutorials and guide search (`studio_help.answer`, no model).

    Kept as an answerer so the benchmark can say, in numbers, what the tools added.
    """
    name = 'help search (the FAQ, tutorials and guide)'

    def __init__(self, root):
        self.root = root

    def answer(self, question: str) -> dict:
        from mtstudio.studio import studio_help
        reply = studio_help.answer(self.root, {'question': question, 'use_model': False})
        refused = reply['kind'] in {'gap', 'empty', 'clarify', 'route'}   # asking what is meant, or sending it to the Chat panel, is not an answer
        # a passage carries `source`; a library or app lookup carries `ref` (it crashed here as KeyError: 'source'); `read` is the line the panel shows under the answer
        sources = [{'kind': 'faq' if 'source' in row else row.get('kind', 'lookup'), 'ref': f'{row["source"]}#{row.get("title", "")}' if 'source' in row else str(row.get('ref', '')),
                    'title': row.get('title', '')} for row in (reply.get('sources') or [])[:1]] if not refused else []
        if sources and reply.get('read'):
            sources.append({'kind': 'shown', 'ref': str(reply['read']), 'title': ''})
        return {'text': reply.get('answer', ''), 'sources': sources, 'refused': refused, 'hedged': bool(reply.get('hedged')), 'code': [], 'tool_calls': 0}
