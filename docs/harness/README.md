# The design harness

The harness is the layer that lets agents do real design work on MT models without anyone losing control of the result. It is
built around one loop and one rule.

```
Brief (intent) -> Plan -> Runs on branches -> Evaluators -> Evidence -> Proposal -> A person decides -> Record
```

**The rule: an agent proposes, a tool verifies, a person decides.** An agent may draft a requirement, change a model on its own
branch and ask for a check. It cannot agree to a requirement, merge a change, or set a number that came from somewhere it did not
cite. A check that a program can run is never left to a language model's opinion.

## Why this shape

- **Verification is the ceiling.** An agent can only reliably improve what something can judge. Every requirement that gets a
  check raises what the harness can do on its own; every requirement without one stays a person's call.
- **A weak model is enough if the tools are tight.** A 27-32B local model becomes useful when it is given the MT grammar and
  examples, narrow tools, and immediate pass/fail feedback. The harness is built for that case first.
- **Intent has to be written down.** An agent only knows what the brief says. Writing it is most of the design skill, so the tool
  makes it quick and keeps it with the project.
- **Everything is a file in the project.** The brief, evidence, decisions and skills are plain files, so the Versions tab keeps
  their history, a branch carries them, and a person can read and diff them.
- **Numbers carry their origin.** A value is computed (by which tool, on which revision), cited (from where, retrieved when) or
  asserted by a person. Uncertainty is stated, never rounded away.

## Status

| Part | Document | State |
|---|---|---|
| Brief: requirements a check can pass or fail | 01-brief | **Built** (2026-11-12) |
| Evaluator contract and the first six evaluators | 02-evaluators | **Built** |
| Verdicts and the Brief page in the Agentic workspace | 01-brief, 07-workspace | **Built** |
| Evidence ledger and web/MCP data quarantine | 03-evidence, 10 | **Built (v1)**: hash-chained ledger, guarded web fetch with verified citations, MCP adapter; a person's review of a cited value is not |
| Knowledge tools, the tool contract and the benchmark; Oscar's foundation | 08-knowledge-tools | **Built** (2026-11-12): seven tools, a generated benchmark, a rules-only floor |
| Language-driven workspaces: agents act through the Studio's own commands on drafts; proposals are edit scripts | 09-language-driven-workspaces | **Built** (2026-11-12): drafts, replay, generated tool schemas; the runtime on branches is not |
| Agent runs, Proposals, permissions | 04-runs, 10 | **Built (v1)**: runs as files, guards, apply/reject by a person, Proposals page, design benchmark. Not built: runs on git branches, critics, sub-agents |
| Skills, agents, model routing, benchmark | 05-skills | **Built**: skills as files with per-skill evals ([skills/README](../../skills/README.md)), skills described in words or made from runs, agents as files, and the Orchestrate tab's Skills, Missions, Agents, Models and Automations. Model routing is designed |
| Physics, manufacturing, cost, time | 06-attaching, 10 | Cost (first) and **structure (frame solver) and flight** built as evaluators; manufacturing, time and 3D finite elements not |
| Workspace layout and the order of work | 07-workspace | Agreed order |
| The Agents tab (first in Agentic): each tool, its backend, and what to wire up next | 13-agents-tab-tools | Reviewed 2026-11-16 |
| Create benchmark: a part from a description, graded by the kernel; failure kinds and the helper tools they call for | 14-create-benchmark | **Built** (2026-11-17); first results for 4 models, one seed |
| The chat proposes changes: MT text in, app commands out | 15-chat-text-in-commands-out | **Built** (2026-11-26) |
| A guided chat: ask, plan, build feature by feature, see | 16-guided-chat | **Built** (2026-11-26), phases 1-5; phase 0 measuring |
| The chat builds parts like a coding agent: MT classes as the vocabulary, named geometry, a test per step, sub-parts | 17-coding-agent-loop | **Built** (2026-11-27, phases 0-7); results on the page |
| A harness that knows the classes and does the numbers | 18-knowing-harness | **Built** (2026-11-29): phases 1, 2, 3 and 5; phase 4 not built as planned |
| Where the class contract and the feature graph fall short | 19-contract-and-graph-critique | Critique; its fixes **built** (2026-11-29/30) |
| What we know, and the plan | 20-what-we-know-and-the-plan | Plan (2026-11-30); steps 1 to 3 built, step 2 not yet measured |
| The chess set through the harness: a describe stage gated by a build, local models against Claude, the class search's blind spots | 21-chess-set-local-models-vs-claude | **Built** (2026-11-30); local runs done (2026-12-01); the ten class gaps closed (2026-12-05), a rerun not yet measured |
| Placement by relations: the model says where, code works out the numbers | 22-placement-by-relations | Design (2026-12-05) |
| From a request to parts, assemblies and documents | 23-request-to-parts-assemblies-documents | Design (2026-12-05) |
| View tools: agents look through a model as a designer does | 24-view-tools | **Built** (2026-12-05): view tools, the live window mirror, pictures for the step agent |
| From a product link to a model | 25-product-link-to-model | One trial (2026-12-05), by Claude Code, not the Chat |
| Files in the Chat: pictures and STEP | 26-chat-attachments | **Built** (2026-12-06); STEP to MT still misses the section outline |
| The ceiling test: Claude through the same harness | 27-ceiling-test | Run (2026-12-06): Claude 24/24, qwen4 9/24 |
| The Chat builds live: the design agent works in the open draft, with no fixed caps, a to-do list and helpers | CHAT_LIVE_BUILD_PLAN | **Built** (2026-12-11); the fair test against OpenCode waits for a rerun |
| Drawings: spec, build and validation as one loop | SPEC_BUILD_VALIDATE_LOOP | **Built** (2026-12-11, extended 2026-12-13): unclear sizes are asked on the live card, the built part is laid over the sheet |
| The Chat tried as a person would, and its look reviewed | CHAT_HUMAN_TEST, CHAT_LOOK_REVIEW | Reports (2026-12-11) |
| Every Agentic page looked at, what was fixed and what is proposed | AGENTIC_UI_REVIEW | Review (2026-12-13) |
| A Level 3 practice part built by outside agents | CLOUD_TEST_3_1 | Report (2026-12-10) |
| OpenCode and the Claude Agent in the Chat's model menu | [user guide](../USER_GUIDE.md#optional-ai-chat) | **Built** (2026-12-12); the Claude Agent has only been tested with a stand-in program |
| Part, assembly or document; sizes looked up online; missing tools noted | [user guide](../USER_GUIDE.md#what-the-chat-does) | **Built** (2026-12-12 and 13) |
| Outside agents over MCP: connecting Claude Code or another MCP client to the Studio | MCP_SETUP | **Built** |

## Where the code is

| What | Where |
|---|---|
| Brief, units, evaluator contract, verdicts, built-in evaluators | `mtstudio/harness/` |
| Tool contract, MT library facade, knowledge tools, benchmark | `mtstudio/harness/tools.py`, `mtlib.py`, `mt_tools.py`, `app_tools.py`, `ribbon.py`, `benchmark.py`, `bench_cases.py`, `answerers.py`; run `python -m mtstudio.harness.bench_run` |
| Drafts, draft tools, generated class schemas; the model loop and the hybrid | `mtstudio/harness/draft.py`, `draft_tools.py`, `model_answerer.py` |
| The Studio's API for them | `mtstudio/studio/studio_harness.py`, routes `/api/harness/*` in `studio_server.py` |
| Live builds, and what kind of file they make | `mtstudio/harness/live_build.py`, `file_kind.py`, `file_tools.py`, `loop_aids.py`; `ui/src/chat/LiveBuildCard.jsx`, `liveHandoff.js` |
| Drawings | `mtstudio/harness/spec_reader.py`, `spec_loop.py`, `drawing_overlay.py` |
| OpenCode and the Claude Agent | `mtstudio/harness/opencode_acp.py` (the protocol), `opencode_agent.py` (the run), `claude_acp.py`; `ui/src/chat/ModelMenu.jsx` |
| Web pages | `mtstudio/harness/web_tools.py`, `ui/tools/web-browser.mjs` |
| Skills | `skills/`, `mtstudio/harness/skills.py`, `skill_from_words.py`, `skill_from_runs.py`; `ui/src/agentic/AgentsPages.jsx` |
| New skill and New plugin | `mtstudio/harness/maker.py` (questions, drafts waiting), `skill_from_words.py`, `plugin_from_words.py`; `ui/src/agentic/MakerForm.jsx`, `makerModel.js`; `tests/test_maker.py`, `ui/test-maker.mjs` |
| Brief page, Proposals page | `ui/src/agentic/BriefTab.jsx`, `brief.css`, `ProposalsTab.jsx`, `proposals.css`; ribbon tabs in `commandMap.js` |
| Agent runs, ledger, physics, web, MCP | `mtstudio/harness/design_agent.py`, `runs.py`, `jobs.py`, `ledger.py`, `structure.py`, `loadcases.py`, `physics_evaluators.py`, `webdata.py`, `mcp_client.py`, `design_bench.py`; `mtstudio/physics/beam.py` |
| Tests | `tests/test_harness.py`, `test_harness_knowledge.py`, `test_harness_model.py`, `test_harness_draft.py`, `test_harness_runs.py`, `test_harness_ledger.py`, `test_harness_physics.py`, `test_harness_web.py`, `test_harness_mcp.py`, `test_harness_design_bench.py`, `test_physics_beam.py` |
| Already existing and reused | `studio_versions.py` (history), `studio_agent_runs.py` (run states), `kernel/geometry_analysis.py`, `geometry_statics.py`, `geometry_fasteners_check.py`, `optimization/`, `kernel/materials.py` |
