"""Claude in the Chat, the way OpenCode is: the Claude Agent (Anthropic's Claude Agent SDK) as a background program spoken to over the Agent
Client Protocol, with Studio's tools over MCP. Only how it starts and what it is given differ from OpenCode, so this file is a Session of
opencode_acp.py; the run it works in, the steps, Stop and Undo are opencode_agent.py's, as they are.

The program is the adapter `claude-agent-acp` (npm package @agentclientprotocol/claude-agent-acp, Apache-2.0), which the person installs.

What Studio holds to:
* **An API key, never a claude.ai login.** Anthropic lets other products use Claude through an API key, not through a person's claude.ai
  plan. The adapter's own switch for that (--hide-claude-auth) refuses a plan, and the program runs with a settings folder of its own, so the
  Claude login and settings on this computer are neither read nor changed. The key is the one kept under Preferences > Assistant, or
  ANTHROPIC_API_KEY; it goes to this one process and is never written to a log or an answer.
* **Studio's tools only.** Its own tools (files, shell, web) are not loaded at all, and no settings, hooks or instructions from disk.
* **The name** is "Claude Agent", as Anthropic's rules for products built on the SDK ask.
"""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

from mtstudio.harness import opencode_acp
from mtstudio.harness.opencode_acp import CALL_MS, SERVER, OpenCodeError, Session

NAME = 'Claude Agent'
PREFIX = 'claude-agent/'   # a model id as the Chat keeps it: claude-agent/claude-opus-5-5
INSTALL = 'npm install -g @agentclientprotocol/claude-agent-acp'
DROPPED = re.compile(r'^(CLAUDECODE|CLAUDE_.*|ANTHROPIC_AUTH_TOKEN|ANTHROPIC_MODEL)$')   # what would give it another login, or a Claude this Studio was started from


def mine(model: str) -> bool:
    return str(model or '').startswith(PREFIX)


def command() -> str:
    """The adapter, or '' when it is not installed. MT_CLAUDE_AGENT names another one (tests)."""
    return os.environ.get('MT_CLAUDE_AGENT') or shutil.which('claude-agent-acp') or ''


def api_key(root) -> str:
    """The key under Preferences > Assistant, or the one in the environment. Never shown."""
    from mtstudio.studio.chat import model
    saved = (model.load_saved(root) or {}) if root is not None else {}
    return str(saved.get('anthropic_api_key') or os.environ.get('ANTHROPIC_API_KEY') or '').strip()


def use(root) -> str:
    return 'off' if opencode_acp.kept(root).get('claude') == 'off' else 'on'


def save_use(root, value: str) -> str:
    if value not in ('on', 'off'):
        raise ValueError('The Claude Agent in the Chat is on or off.')
    opencode_acp._keep(root, claude=value)
    return value


def models() -> list[dict]:
    from mtstudio.studio.chat.model import CLAUDE_MODELS
    return [{'id': PREFIX + name, 'label': label.split(':')[0], 'detail': label.partition(':')[2].strip(), 'online': True} for name, label in CLAUDE_MODELS.items()]


def refusal(root, model: str) -> str:
    if not command():
        return f'The Claude Agent is not installed on this computer. Install it with: {INSTALL}'
    if use(root) == 'off':
        return 'The Claude Agent is switched off for the Chat. Switch it on under Preferences > Outside agents.'
    if not api_key(root):
        return 'The Claude Agent needs an Anthropic API key. Add it under Preferences > Assistant.'
    if model not in {row['id'] for row in models()}:
        return 'Choose one of the Claude Agent\'s models in the Chat\'s model menu.'
    return ''


def status(root) -> dict:
    """For the model menu and Preferences. The key itself is never in it."""
    ready = bool(command())
    out = {'installed': ready, 'use': use(root), 'has_key': bool(api_key(root)), 'install': INSTALL, 'models': []}
    if ready and out['use'] == 'on' and out['has_key']:
        out['models'] = models()
    return out


def home_folder() -> Path:
    """The program's own settings and conversations, apart from any Claude the person uses themself."""
    place = Path(os.environ.get('MT_CLAUDE_HOME') or Path.home() / '.mt-studio' / 'claude-agent')
    (place / 'work').mkdir(parents=True, exist_ok=True)
    return place


class ClaudeSession(Session):
    NAME = NAME
    root = None

    def _launch(self, project: str):
        program, key = command(), api_key(self.root)
        if not program:
            raise OpenCodeError(f'The Claude Agent is not installed on this computer. Install it with: {INSTALL}')
        if not key:
            raise OpenCodeError('The Claude Agent needs an Anthropic API key. Add it under Preferences > Assistant.')
        home = home_folder()
        folder = home / 'work' / (re.sub(r'[^\w\- ]+', '_', project) or 'none')
        folder.mkdir(parents=True, exist_ok=True)
        environment = {name: value for name, value in os.environ.items() if not DROPPED.match(name)}
        environment.update(ANTHROPIC_API_KEY=key, CLAUDE_CONFIG_DIR=str(home), MCP_TOOL_TIMEOUT=str(CALL_MS), MCP_TIMEOUT='30000', ENABLE_TOOL_SEARCH='false',
                           MAX_MCP_OUTPUT_TOKENS='100000', CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1')
        return opencode_acp._argv(program, '--hide-claude-auth'), folder, environment

    def _place(self) -> dict:
        servers = [{'type': 'http', 'name': SERVER, 'url': self.url, 'headers': [{'name': 'X-MT-Run', 'value': self.key}]}] if self.url else []
        options = {'tools': [], 'settingSources': [], 'allowedTools': [f'mcp__{SERVER}'] if self.url else []}   # none of its own tools, nothing read from disk, no question for Studio's
        return {'cwd': str(self.folder), 'mcpServers': servers, '_meta': {'claudeCode': {'options': options}}}

    def open(self, model: str, earlier: str = '', think: str = '') -> str:
        return super().open(model.removeprefix(PREFIX), earlier, think)

    def _plain(self, error: dict) -> str:
        text = ' '.join(str(error.get('message') or '').split())
        low = text.lower()
        if error.get('code') == -32000 or 'api key' in low or 'authentication' in low:
            return 'Anthropic did not accept the API key. Check it under Preferences > Assistant, or at console.anthropic.com.'
        if 'credit' in low or 'billing' in low:
            return 'Anthropic says this API key has no credit left. Add credit at console.anthropic.com.'
        if 'rate limit' in low or '429' in low:
            return 'Anthropic says this API key has reached its rate limit. Wait a little and send it again.'
        return text.removeprefix('Internal error: ')[:400] or 'The Claude Agent could not go on.'


def opener(root):
    """`Session`'s counterpart for this library's key."""
    return type('ClaudeSession', (ClaudeSession,), {'root': root})
