# ModelChecks: an example plugin with automations only

It adds two automation workflows (plugin.json `"automations"`), offered in every project while the plugin is on and each off until a
person switches it on for a project on Agentic > Automations:

- **Structure and sketches on save** (trigger `save`): the `model.lint` and `sketch.validity` checks after every save of a model.
- **Mass, size and the Brief** (trigger `manual`, Run now): `geometry.mass`, then `brief.verify`.

A step is `{"check": <evaluator id or brief.verify>, "args": {...}}` or `{"command": <a Studio editing command, or one of the plugin's own
command ids>, "params": {...}}`. Commands only ever edit a draft: when they change the model, the result is a proposal on
Agents > Proposals that a person applies or rejects. A plugin's automation names no model and has no schedule (a person's own can).
