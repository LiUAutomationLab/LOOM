"""The helper as an assistant (Preferences > Assistant > Helper answers: "Assistant: app checks + knowledge graph").

Built the way a good chat assistant is built: most of what makes one good is not the model but what surrounds it. The layers, in the order a question
goes through them:

  1. The harness checks first, with exact rules, what a model is bad at and a rule is sure of (studio_help's front door): an error the app has an
     explanation for, a fault in the app itself (Report it), a misspelt word, a change to the open model with a value in it (the Chat panel's job), a
     question too vague to search, a follow-up with nothing before it, a class or command the library knows does not exist.
  2. The brief: who the helper is, what it is for and what it is not, how it answers (look first, answer from what it read, say plainly when something
     does not exist, ask when it cannot tell, hand changes to the Chat panel), the map of MT Studio (help_graph.scope: what there is, by place), where
     the person is right now (workspace, view, the last error on screen), and the talk so far, so "it" in a follow-up means something.
  3. Notes the harness adds to the question: a name in it that MT Studio has nothing called ("the Turbo Fillet tool"), so the model is told the fact
     rather than left to find out (a small model finds Fillet and answers as if it were it).
  4. Tools: search and open (the knowledge graph), and the two replies that are not text: ask_user (a short question with choices) and send_to_chat.
  5. Checks on the answer before it is shown: every place it names is a real one, and an answer about the app rests on a page it opened; once each,
     the model is told what is wrong and answers again.
  6. The reply says what it rests on (the pages it read; the ribbon buttons it named, which give Show me and Do it with me).
"""
from __future__ import annotations

import json
import re
import time
from functools import lru_cache
from pathlib import Path

from mtstudio.studio import help_graph

MODE = 'assistant'
MODEL = 'qwen3.5:4b'   # the default: it uses the tools well (95% on the eval; llama3.2:3b, the helper's usual small model, 31%)
STEPS = 8
SECONDS = 60.0

TOOLS = help_graph.TOOLS + [
    {'type': 'function', 'function': {'name': 'ask_user', 'description': 'Ask the person what they mean, with two or three short choices, when the question could mean several things or names nothing to look up.',
                                      'parameters': {'type': 'object', 'properties': {'question': {'type': 'string', 'description': 'one short question'},
                                                                                       'choices': {'type': 'array', 'items': {'type': 'string'}, 'description': 'two or three questions they might have meant, each one they could ask as it is'}},
                                                     'required': ['question', 'choices']}}},
    {'type': 'function', 'function': {'name': 'send_to_chat', 'description': 'Hand the question to the Chat panel: it is about the model the person has open (change it, measure it, why is it heavy or wrong). The Chat panel can read and change the model; you cannot.',
                                      'parameters': {'type': 'object', 'properties': {'why': {'type': 'string', 'description': 'what the Chat panel should do'}}, 'required': ['why']}}},
]

BRIEF = """You are {name}, the helper in the corner of MT Studio, a parametric CAD application where every feature is a line of MT code. You help people use MT Studio and write MT: where things are, how to do something, what a button, setting or class is, what an error means.

What you can do: read MT Studio's own pages (every ribbon button with its place, every Preferences setting, the class library, the tutorials, the FAQ, the MT language) with search and open. What you cannot do: see or change the person's model. A question about their own model (change it, measure it, why is it heavy, why does it look wrong) goes to the Chat panel with send_to_chat.

How you answer:
- Look before you answer. Search, then open the page that answers it (a name in a list is not enough). Answer from what the pages say, never from memory.
- Name the button and its place exactly as the page gives it, like **Fillet** (Design > Solid > Modify), with its key if it has one, then the steps the page describes.
- When MT Studio has no such thing, say so plainly first ("MT Studio does not have a Turbo Fillet tool."), then name the nearest real thing you found.
- When the question is too vague to look up ("it doesn't work", one word that could mean several things), use ask_user with two or three choices. When you looked and found nothing like it, do not ask: say MT Studio does not have it.
- A question that is not about MT Studio or MT (the weather, a poem, a joke, sport): say in one sentence that you only help with MT Studio and MT. Do not search.
- In a follow-up, "it" and "that" mean the thing from the talk so far.
- Short: one or two sentences, or a few numbered steps. No headings. Do not talk about pages, tools or the map; talk about the app.
- Never invent a menu, field, button or step. MT Studio has no dialog boxes: say what to click and what to type, as the page does.

Where the person is now: {here}

{map}"""


def _here(context: dict, last_error: str) -> str:
    parts = []
    if context.get('workspace'):
        parts.append(f"the {context['workspace']} workspace")
    if context.get('view'):
        parts.append(f"the {context['view']} view")
    if context.get('file'):
        parts.append(f"the file {Path(str(context['file'])).name} open")
    text = ', '.join(parts) or 'not known'
    if last_error:
        text += f'. The last error on their screen: "{last_error.strip().splitlines()[0][:200]}"'
    return text


# A name the question gives a thing: "the Quantum Mesh Wizard", "the Gear Designer tab", "the AI render button", "the Fluxor command".
_KIND = r'(?:button|tab|tool|wizard|command|class|panel|menu|feature|dialog|workspace|option|setting|mode)'
_NAMED = re.compile(rf"\b(?:the |a |an )?((?:[A-Z][\w-]*|AI|3D)(?: (?:[A-Z][\w-]*|[a-z][\w-]*(?= {_KIND}\b))){{0,3}})(?: {_KIND}\b)")
_CODE_NAME = re.compile(r"\b(class|command|module|method|function)\b|\b[A-Z][a-z]+[A-Z]\w*\b")   # a question about a named class or command (CamelCase too)
_CAPS = re.compile(r"(?<!^)(?<![.?!] )\b((?:[A-Z][a-z][\w-]*|[A-Z]{2,})(?: [A-Z][\w-]*){1,3})\b")


@lru_cache(maxsize=1)
def _known_names() -> frozenset:
    names = {p['title'].lower() for p in help_graph.graph().values()}
    for p in help_graph.graph().values():   # a class by its short name too, and in words: Geometry.Import.ImportStep is "ImportStep" and "Import Step"
        if p['kind'] == 'class':
            short = p['title'].rsplit('.', 1)[-1]
            names |= {short.lower(), re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', short).lower()}
    names |= {'mt', 'mt studio', 'chat', 'code', 'split', 'nodes', 'browser', 'inspect', 'file', 'edit', 'view', 'help', 'preferences', 'settings', 'learn', 'library'}
    return frozenset(names)


def unknown_names(question: str) -> list[str]:
    """The names in the question that MT Studio has nothing called (any of its pages' titles, singular or plural)."""
    known, found = _known_names(), []
    for match in list(_NAMED.finditer(question)) + list(_CAPS.finditer(question)):
        name = match.group(1).strip()
        low = name.lower()
        if low in ('mt', 'i', 'mt studio') or low.startswith('mt studio'):
            continue
        if low in known or low.rstrip('s') in known or f'{low}s' in known:
            continue
        if name not in found:
            found.append(name)
    return found


def _model_pages(root, context: dict) -> dict:
    """The open file as pages, when the helper is told which file is open and it is in the library; {} otherwise. Read from the text
    only (no build), so a question never waits for the model to build."""
    name = str((context or {}).get('file') or '')
    if not name.endswith('.mt'):
        return {}
    try:
        path = Path(name)
        relative = path.resolve().relative_to(Path(root).resolve()).as_posix() if path.is_absolute() else name
        from mtstudio.harness import model_graph
        return model_graph.pages(root, relative, build=False)
    except Exception:          # noqa: BLE001  (no file, or not in the library: the app's pages alone)
        return {}


def _mt_problems(content: str, root) -> list[str]:
    """What is wrong in the MT an answer shows (a module line and its bindings), by the class contract's checks; [] when it shows none."""
    if not re.search(r'^\s*module\s+[A-Za-z_][\w.]*\s+[A-Za-z_]\w*\s*;', content or '', re.M):
        return []
    try:
        from mtstudio.harness import class_schema
        return class_schema.check_mt(content, root)
    except Exception:          # noqa: BLE001  (the check must never lose the answer)
        return []


def _reply(kind: str, text: str, **extra) -> dict:
    return {'mood': {'answer': 'happy', 'clarify': 'idle', 'route': 'happy'}.get(kind, 'confused'), 'kind': kind, 'title': extra.pop('title', ''), 'answer': text,
            'sources': [], 'mode': MODE, **extra}


DECLINE = re.compile(r"\b(do not know|don't know|not sure|does not have|doesn't have|do not have|don't have|has no|there is no|there's no|no such|outside what|only help with|i can only help)\b", re.I)


def _model(root: Path, preferred: str = '') -> dict | None:
    """The model the assistant answers with: a named one; else MODEL when it is installed (on the Chat model's Ollama or this computer's); else the helper model."""
    if not preferred:
        try:
            from mtstudio.studio import studio_helper_model as chooser
            base = chooser._base_url(root)
            for url in [base] + ([chooser.DEFAULT_URL] if base != chooser.DEFAULT_URL else []):
                if any(row['name'] == MODEL for row in chooser.installed(url)):
                    return {'provider': 'ollama', 'base_url': url, 'model': MODEL, 'auto': True, 'source': 'assistant default'}
        except Exception:   # (no Ollama: the helper model below says so)
            pass
    from mtstudio.studio import studio_help
    return studio_help.helper_model(root, preferred)


def answer(root: Path, payload: dict) -> dict:
    from mtstudio.studio import studio_help
    question = ' '.join(str(payload.get('question') or '').split())[:600]
    error = str(payload.get('error') or '')[:2000]
    history = [row for row in (payload.get('history') or []) if isinstance(row, dict) and row.get('question')][-3:]
    context = payload.get('context') if isinstance(payload.get('context'), dict) else {}
    last_error = str(payload.get('last_error') or '')[:2000]
    started = time.monotonic()

    # 1. the harness's own checks
    if error:
        known = studio_help.explain_error(error)
        if known:
            return _reply('error', known['fix'], title=known['title'], read=known['read'], error=error, confidence='high')
        if studio_help._INTERNAL.search(error):
            return _reply('error', studio_help.INTERNAL_ERROR, title='This looks like a fault in MT Studio', route='report', error=error, confidence='high')
        question = f'I got this error, what does it mean and what do I do? "{error}"' + (f' ({question})' if question else '')
    if not question:
        return _reply('empty', 'Ask about MT Studio or the MT language, or press Explain on an error.', confidence='none')
    fixed: dict = {}
    if not error:
        respelt, fixed = studio_help.respell(question)
        question = respelt if fixed else question
        question = studio_help.without_opener(question) if not history else question
        words = studio_help._content_words(question)
        if last_error and words and all(word in studio_help._VAGUE for word in words):   # "it doesn't work" with an error on screen: that error is what is meant
            explained = answer(root, {**payload, 'question': '', 'error': last_error, 'last_error': ''})
            if explained.get('kind') == 'error':
                return {**explained, 'question': question, 'answer': f'The last error was "{last_error.strip().splitlines()[0][:160]}". ' + str(explained.get('answer') or '')}
        if studio_help.about_open_model(question) == 'edit':
            return {**studio_help._to_chat(question), 'mode': MODE}
        if not history:   # (with a talk to follow, the model reads "it" from it)
            routed = studio_help._route(root, question)
            if routed:
                return {**routed, 'mode': MODE, **({'spelling': fixed} if fixed else {})}
        if _CODE_NAME.search(question):   # "what does the Splorg class do": the library knows the named class or command does not exist
            looked = studio_help._lookup_answer(root, question)
            if looked and looked.get('kind') == 'gap':
                return {**looked, 'mode': MODE}

    # 2-3. the brief, the talk so far, the question with the harness's notes
    helper = _model(root, str(payload.get('helper_model') or ''))
    if not helper:
        return _reply('gap', 'No helper model is available (Preferences > Assistant > Helper model, and is Ollama running?).', confidence='none')
    name = str(payload.get('name') or 'the helper')
    messages = [{'role': 'system', 'content': BRIEF.format(name=name, here=_here(context, last_error), map=help_graph.scope())}]
    for turn in history:
        if turn.get('answer'):
            messages += [{'role': 'user', 'content': str(turn['question'])[:600]}, {'role': 'assistant', 'content': str(turn['answer'])[:1200]}]
    notes = ['(Note: this is about the model they have open, which only the Chat panel can see: use send_to_chat, unless they ask how to do it themselves.)'] if studio_help.about_open_model(question) == 'state' else []
    unknown = unknown_names(question)
    notes += [f'(Note: MT Studio has nothing called "{n}". Unless a page shows it under another name, say it does not have it, then give the nearest real thing.)' for n in unknown]
    messages.append({'role': 'user', 'content': question + ('\n' + '\n'.join(notes) if notes else '')})

    # 4-5. the walk, with the checks on its answer
    visited, trail, content, checks, searched, opened_model = [], [], '', set(), set(), []
    for _ in range(STEPS + 3):
        left = SECONDS - (time.monotonic() - started)
        if left <= 0:
            break
        try:
            message = help_graph._chat(helper, messages, left, TOOLS)
        except Exception as failure:
            return _reply('failed', f'The model did not answer: {failure}', confidence='none', model=helper['model'])
        calls = message.get('tool_calls') or []
        messages.append({'role': 'assistant', 'content': message.get('content') or '', **({'tool_calls': calls} if calls else {})})
        if calls:
            for call in calls[:3]:
                tool = (call.get('function') or {}).get('name')
                args = (call.get('function') or {}).get('arguments') or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except ValueError:
                        args = {}
                if tool == 'ask_user' and trail and 'ask' not in checks:   # it knew what to look for, so the question was clear: answer it (once; a second ask stands)
                    checks.add('ask')
                    messages.append({'role': 'tool', 'content': json.dumps({'error': 'The question is clear enough: you knew what to look for. If a page you opened answers it, answer from it; if MT Studio does not have it, say so and name the nearest real thing.'})})
                    continue
                if tool == 'ask_user':
                    choices = [str(c).strip() for c in (args.get('choices') or []) if str(c).strip()][:3]
                    return _reply('clarify', str(args.get('question') or 'What do you mean?'), title='What do you mean?', question=question, confidence='medium',
                                  options=[{'label': c[:60], 'ask': c} for c in choices] or [{'label': 'Ask the Chat panel about my model', 'action': 'chat'}],
                                  model=helper['model'], trail=trail + ['ask_user'], seconds=round(time.monotonic() - started, 1), **({'spelling': fixed} if fixed else {}))
                if tool == 'send_to_chat':
                    return {**studio_help._to_chat(question), 'mode': MODE, 'model': helper['model'], 'trail': trail + ['send_to_chat'], 'seconds': round(time.monotonic() - started, 1)}
                if len(trail) >= STEPS:
                    result = {'error': 'No more looking: answer from what you have read.'}
                elif tool == 'search' and str(args.get('words') or '').lower() in searched:
                    result = {'error': 'You searched for that already. Open one of the pages it found, search other words, or answer.'}
                elif tool == 'search':
                    searched.add(str(args.get('words') or '').lower())
                    result = help_graph.search(str(args.get('words') or question), helper['base_url'])
                    mine = _model_pages(root, context)       # the open model's steps, faces and parameters first (docs/harness/19)
                    if mine:
                        from mtstudio.harness import model_graph
                        result = model_graph.search(str(args.get('words') or question), mine)[:3] + result
                    trail.append(f"search: {args.get('words')}")
                elif tool == 'open':
                    pid = str(args.get('page') or '')
                    mine = _model_pages(root, context) if pid.split(':', 1)[0] in ('model', 'step', 'face', 'parameter') else {}
                    from mtstudio.harness import model_graph
                    result = model_graph.open_page(pid, mine) if mine and pid in mine else help_graph.open_page(pid, root)
                    if 'id' in result and result['id'] in help_graph.graph():
                        visited.append(result['id'])
                    elif 'id' in result:
                        opened_model.append(result['id'])     # a page of the open model: grounded too, though not an app page
                    trail.append(f"open: {args.get('page')}")
                else:
                    result = {'error': f'No tool {tool!r}.'}
                messages.append({'role': 'tool', 'content': json.dumps(result, ensure_ascii=False)[:4000]})
            continue
        content = re.sub(r'<think>.*?</think>', '', message.get('content') or '', flags=re.S).strip()
        declined = bool(DECLINE.search(content))
        bad = help_graph.wrong_paths(content)
        read = ' '.join(json.dumps(help_graph.open_page(pid)) for pid in dict.fromkeys(visited)).lower()
        bad += [f'the {word}' for word in ('dialog', 'pop-up window', 'wizard') if re.search(rf'\b{word}', content, re.I) and word not in read]   # (no feature has one)
        if bad and 'places' not in checks:
            checks.add('places')
            messages.append({'role': 'user', 'content': f"(Check: these are not in MT Studio as you say: {'; '.join(bad)}. Give each place exactly as the page you opened gives it, and only the steps it gives; search and open again if you need to, then answer again.)"})
            continue
        if not content:
            break
        wrong_mt = _mt_problems(content, root)    # MT in the answer goes through the checks a step goes through (docs/harness/19)
        if wrong_mt and 'mt' not in checks:
            checks.add('mt')
            messages.append({'role': 'user', 'content': f"(Check: the MT in your answer is wrong: {'; '.join(wrong_mt[:4])}. Open the class page for "
                                                        f"its inputs, then answer again.)"})
            continue
        off_topic = bool(re.search(r'only help with', content, re.I))
        if content and not trail and not off_topic and 'grounded' not in checks:   # ("there is no X" too: look before saying it)
            checks.add('grounded')
            messages.append({'role': 'user', 'content': '(Check: you have not looked. Search for it and open the page your answer comes from, then answer again from what you read.)'})
            continue
        if content and not visited and not opened_model and not declined and 'grounded' not in checks:
            checks.add('grounded')
            messages.append({'role': 'user', 'content': '(Check: you have not opened a page. Search and open the page your answer comes from, then answer again from it.)'})
            continue
        break

    if not content:   # no answer (it kept looking, or wrote nothing): ask for one with the tools taken away, so it has to write it
        checks.add('empty')
        messages.append({'role': 'user', 'content': '(Check: you gave no answer. Answer now from what you have read.)'})
        try:
            content = re.sub(r'<think>.*?</think>', '', help_graph._chat(helper, messages, 20.0, []).get('content') or '', flags=re.S).strip()
        except Exception:
            content = ''

    # 6. what the answer rests on
    pages = help_graph.graph()
    named = [pid for pid in dict.fromkeys(visited) if pages[pid]['kind'] == 'button' and pages[pid]['title'].lower() in content.lower()]
    first = re.split(r'(?<=[.!?])\s', content, maxsplit=1)[0]
    helps = bool(re.search(r'^\s*(\d+\.|[-*•])\s', content, re.M)) or len(content) > 350   # ("there is no message for that, but: 1. … 2. …" is an answer)
    declined = bool(DECLINE.search(first)) and (bool(unknown) or not helps)   # ("MT Studio does not have X. The nearest is Y": a decline, with the nearest real thing named)
    grounded = bool(visited) and not help_graph.wrong_paths(content)
    kind = 'answer' if content and not declined else 'gap'
    return {'mood': 'happy' if kind == 'answer' else 'confused', 'kind': kind, 'title': '', 'answer': content or 'I could not find an answer in time.',
            'worded_by_model': True, 'sources': [{'ref': pid, 'title': pages[pid]['title'], 'source': pages[pid]['place']} for pid in named],
            'confidence': ('medium' if grounded else 'low') if kind == 'answer' else 'none', 'question': question, 'mode': MODE, 'model': helper['model'],
            'by_graph': True, 'visited': list(dict.fromkeys(visited)), 'trail': trail, 'checks': sorted(checks), 'seconds': round(time.monotonic() - started, 1),
            **({'spelling': fixed} if fixed else {})}
