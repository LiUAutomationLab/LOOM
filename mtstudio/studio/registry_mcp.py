"""The feature registry over MCP: built 2026-11-25 inside the Studio's MCP server (mtstudio/harness/mcp_server.py, StudioServer).

What an outside assistant gets (read-only; nothing here edits a model):

    resources   registry://map        the capability map (docs/feature_registry/CAPABILITY_MAP.md)
                registry://coverage   what the records still lack (COVERAGE.md)
    tools       app_feature           feature_registry.search: the records matching a query, with where, keys and status
                app_feature_record    feature_registry.get: one whole record, with its ribbon path (studio_tools.py)

Still open from the original plan: one resource per record (registry://features/{id}) and skills as resources. Keep in mind:
  * Records hold nothing private except the names of the user's own models (kind `model`); the Studio answers MCP only from this computer.
  * parity records describe MT Studio's answer to another product's commands and hold no text of that product (clean room); keep it so.
  * feature_registry.load reads the newest copy, so an outside assistant reads today's app.
See docs/harness/MCP_SETUP.md.
"""
from __future__ import annotations

ENABLED = True


def available() -> bool:
    """Whether the registry is offered over MCP (it is, with outside agents at read or propose access)."""
    return ENABLED
