"""The app's how-to knowledge as a tool: the FAQ, the Learn tutorials, the MT guide and resolved reports Oscar already knows.

`app.how_to` wraps the help search that was already there, so the same knowledge answers through the same tool contract as
everything else: sources named, nothing invented. Importing this module registers it.
"""
from __future__ import annotations

from mtstudio.harness.tools import Param, Tool, register, result, source


def _kind(label: str) -> str:
    return 'faq' if label.startswith('FAQ') else 'tutorial' if label.startswith('Tutorial') else 'report' if label.startswith('Solved') else 'doc'


def _how_to(context, question, limit):
    from mtstudio.studio import studio_help
    passages = studio_help.search(context.root, question, limit)
    passages = [row for row in passages if row['score'] >= 2.0]   # the help bot's own bar for "this answers it"
    rows = [{'title': row['title'], 'text': row['text'], 'where': row['source'], 'score': row['score']} for row in passages]
    return result({'question': question, 'passages': rows, 'note': '' if rows else 'The FAQ, tutorials and solved reports do not answer that.'},
                  [source(_kind(row['source']), f'{row["source"]}#{row["title"]}', row['title']) for row in passages])


register(Tool('app.how_to', 'How to use the app', 'Search what the app already teaches: the FAQ, the Learn tutorials, the MT guide and solved reports. Use this for how-do-I questions and for what MT and LOOM are. Quote what it returns; do not add steps it does not contain.',
              (Param('question', 'string', 'The question, in the user\'s words'), Param('limit', 'integer', 'How many passages', False, default=3)), _how_to,
              returns='{passages: [{title, text, where}]}', example='app_how_to(question="How do I make a drawing?")'))
