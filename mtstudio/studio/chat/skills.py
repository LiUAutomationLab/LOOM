"""Read-only skills available to the LOOM chat supervisor.

Contracts describe what the model may request. ``StudioSkills.execute`` checks
those contracts and runs the corresponding deterministic library query. Skills
may index a draft, but they never save or rewrite an MT file.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from mtstudio.language.mt_index_extract import reference_paths
from mtstudio.knowledge.mt_reuse_match import match_line_group
from mtstudio.studio.chat.construction import plan_construction
from mtstudio.studio.chat.completion import trace_geometry_completion


# the harness evaluators (mtstudio/harness/builtin.py) the Chat's measure tool may run: every one that measures a model (the
# drawing ones measure a drawing). tests/test_chat_measure.py keeps this list equal to the registry.
MEASURE_EVALUATORS = (
    'part.topology', 'part.shape', 'geometry.mass', 'model.builds', 'geometry.interference', 'geometry.stability', 'assembly.connected', 'assembly.order',
    'assembly.mates', 'assembly.holes', 'cost.material', 'fabrication.cost', 'sketch.validity', 'model.tree_style', 'model.lint', 'model.quality', 'model.feature_volume',
    'model.parameter', 'faces.coplanar', 'sheet.bends', 'sheet.manufacturability', 'nesting.yield', 'fasteners.fit', 'routing.connections',
    'weld.coverage', 'strength.hand_checks', 'structure.frame', 'flight.glide', 'motion.tip_margin', 'motion.stands', 'motion.joint_reach', 'motion.sweep_clear',
    'motion.joint_load', 'robot.reach', 'robot.program', 'robot.holding', 'geometry.gap', 'geometry.wall', 'bodies.values', 'section.properties', 'shape.symmetry', 'print.check', 'tolerance.stack', 'watch.values', 'model.fitting_checks',
    'tolerance.status', 'model.repair', 'model.compare_version', 'lca.material', 'structure.solid', 'thermal.steady', 'accessibility.reach',
    'surface.joints', 'surface.radius', 'surface.draft', 'surface.distance', 'surface.comb', 'plastic.mould', 'surface.faults',
)

SCOPE_KEYS = {'project', 'project_id', 'source_path', 'path', 'file', 'folder', 'root', 'library', 'library_root', 'scope'}
SKILLS = {
    'inspect_model': {
        'label': 'Model inspector',
        'requires': [],
        'produces': ['ModelFacts', 'BindingEvidence', 'SourceRevision'],
        'description': 'Inspect the current MT draft, its objects, inputs and consumers.',
        'parameters': {'type': 'object', 'properties': {}, 'additionalProperties': False},
    },
    'look_up': {
        'label': 'Model and library pages',
        'requires': [],
        'produces': ['ModelPages'],
        'description': ('Find pages by words in the open model (its steps, named faces and parameters: "top plate", "the mounting hole", '
                        '"thickness") and in the class library. Then read one with open_page.'),
        'parameters': {'type': 'object', 'properties': {'words': {'type': 'string', 'description': 'what to look for'}},
                       'required': ['words'], 'additionalProperties': False},
    },
    'open_page': {
        'label': 'Read a page',
        'requires': [],
        'produces': ['ModelPages'],
        'description': ('Read one page: a step of the model (its class, the inputs it is given, its size, the steps it feeds, the faces it made), '
                        'a face (base.top: where it is, which step made it), a parameter (what uses it), or a class (class:<name>: its inputs, '
                        'their meanings and rules).'),
        'parameters': {'type': 'object', 'properties': {'id': {'type': 'string', 'description': 'a page id from look_up or from a link'}},
                       'required': ['id'], 'additionalProperties': False},
    },
    'find_producers': {
        'label': 'Method finder',
        'requires': ['inspect_model'],
        'produces': ['ProducerContracts', 'PrerequisiteTree'],
        'description': 'Work backwards from a required MT output type to scoped methods and their required inputs. This is a bounded prerequisite tree, not an executable plan.',
        'parameters': {
            'type': 'object',
            'properties': {
                'output_type': {'type': 'string', 'description': 'MT type, e.g. Point, Line, Plane or GeometryCollection'},
            },
            'required': ['output_type'],
            'additionalProperties': False,
        },
    },
    'match_group': {
        'label': 'Group matcher',
        'requires': ['inspect_model'],
        'produces': ['ExactConstructionMatches', 'BoundaryMaps', 'ConsumerMaps'],
        'description': 'Find exact constructions replaceable by the selected reusable group in the active project. Return boundary maps, consumer references and matching evidence; it changes nothing itself.',
        'parameters': {
            'type': 'object',
            'properties': {
                'template_path': {'type': 'string', 'description': 'Project-relative library path, or omit to use the selected group'},
            },
            'additionalProperties': False,
        },
    },
    'plan_construction': {
        'label': 'Construction check',
        'requires': ['inspect_model'],
        'produces': ['MethodContract', 'TargetObject', 'MissingDecisions'],
        'description': 'Resolve a requested library method and target in the active MT file. Report required inputs and missing placement decisions: evidence for the change, it changes nothing itself.',
        'parameters': {
            'type': 'object',
            'properties': {
                'request': {'type': 'string', 'description': 'The user request to resolve against the scoped library and active MT file'},
            },
            'required': ['request'],
            'additionalProperties': False,
        },
    },
    'clarify_geometry': {
        'label': 'Geometry selection',
        'requires': ['inspect_model'],
        'produces': ['CandidateElements', 'SelectedElement', 'ConsumerEvidence'],
        'description': 'Identify the library method and existing MT elements involved in an unclear addition or replacement request. Ask the user to select an exact element; it changes nothing itself.',
        'parameters': {
            'type': 'object',
            'properties': {
                'request': {'type': 'string', 'description': 'The modeling request needing an exact geometry selection'},
            },
            'required': ['request'],
            'additionalProperties': False,
        },
    },
    'propose_optimisation': {
        'label': 'Optimisation setup',
        'requires': [],
        'produces': ['OptimisationStudy'],
        'description': ('Set up an optimisation study for the active model: choose which of its parameters to vary and how far, '
                        'what to minimise or maximise, and what limits to keep. Names are checked against the real model; if something is wrong the '
                        'result lists the problems and the valid parameter and response names, so call again with corrections. '
                        'Nothing is saved or run: the user saves the proposed study with a button.'),
        'parameters': {
            'type': 'object',
            'properties': {
                'name': {'type': 'string', 'description': 'A short name for the study'},
                'variables': {'type': 'array', 'description': 'Parameters to vary', 'items': {
                    'type': 'object',
                    'properties': {
                        'parameter': {'type': 'string', 'description': 'A model parameter name, exactly as the model spells it'},
                        'low': {'type': 'number', 'description': 'Lowest value, in the parameter unit'},
                        'high': {'type': 'number', 'description': 'Highest value, in the parameter unit'},
                        'percent': {'type': 'number', 'description': 'Instead of low and high: vary this many percent either side of the default'},
                    },
                    'required': ['parameter'], 'additionalProperties': False}},
                'objectives': {'type': 'array', 'description': 'What to optimise', 'items': {
                    'type': 'object',
                    'properties': {'response': {'type': 'string', 'description': 'volume_m3, mass_kg, size_x_m, size_y_m, size_z_m, part_count, com_x_m, com_y_m, com_z_m, '
                                                                                  'a derived name, out_<port> (a number the model outputs), or a check such as chk_flight_glide__distance'},
                                   'goal': {'type': 'string', 'enum': ['min', 'max', 'target']},
                                   'value': {'type': 'number', 'description': 'For goal target: the value to come as close as possible to'},
                                   'unit': {'type': 'string', 'description': 'The unit of value, such as mm or g'}},
                    'required': ['response', 'goal'], 'additionalProperties': False}},
                'constraints': {'type': 'array', 'description': 'Limits a design must respect', 'items': {
                    'type': 'object',
                    'properties': {'response': {'type': 'string'}, 'op': {'type': 'string', 'enum': ['<=', '>=', '=']}, 'value': {'type': 'number'},
                                   'unit': {'type': 'string', 'description': 'The unit the person said, such as mm, g, cm3 (65 mm, not 0.065)'},
                                   'tolerance': {'type': 'number', 'description': 'For =: how far off is still fine, in the same unit'}},
                    'required': ['response', 'op', 'value'], 'additionalProperties': False}},
                'method': {'type': 'string', 'enum': ['auto', 'doe', 'nsga2', 'simplex', 'cmaes', 'gradient', 'surface'],
                           'description': 'How to search: auto (default) picks for you; doe samples only (to see the space first); nsga2 for several goals; '
                                          'simplex, cmaes or gradient for one goal; surface when each design is slow'},
                'derived': {'type': 'array', 'description': 'Calculated responses, e.g. mass_kg / volume_m3', 'items': {
                    'type': 'object', 'properties': {'name': {'type': 'string'}, 'expression': {'type': 'string'}},
                    'required': ['name', 'expression'], 'additionalProperties': False}},
                'evaluations': {'type': 'integer', 'description': 'Roughly how many designs to evaluate in total; default 100'},
            },
            'required': ['variables', 'objectives'],
            'additionalProperties': False,
        },
    },
    'evaluate_model': {
        'label': 'Measure the model',
        'requires': [],
        'produces': ['MassProperties'],
        'description': ('Build the open model (the draft as it is now) and measure it: mass (only parts with a material count), volume, '
                        'bounding-box size, number of solids, centre of mass, surface area, and mass per material. Use it for weight, mass, size or volume questions; '
                        'for faces, edges, holes, clashes and other checks use measure.'),
        'parameters': {'type': 'object', 'properties': {}, 'additionalProperties': False},
    },
    'measure': {
        'label': 'Measure with an evaluator',
        'requires': [],
        'produces': ['Measurements'],
        'description': ('Build the open model (the draft as it is now) and measure one thing with a Studio evaluator: values with units; a failed '
                        'measurement gives no number. Asked to check or analyse it without saying what for -> model.fitting_checks, then the ones it names. Choose by the question: faces, edges, vertices, holes, flat or cylindrical faces, circle edges -> '
                        'part.topology; separate bodies and bounding-box sides -> part.shape; mass, volume, size -> geometry.mass; does it build, '
                        'warnings -> model.builds; parts that overlap -> geometry.interference; is the assembly connected -> assembly.connected; can it be put together, in what order -> assembly.order; '
                        'mates -> assembly.mates; holes of two parts in line -> assembly.holes; shortest distance between two named parts -> geometry.gap; '
                        'thinnest wall -> geometry.wall; is the form smooth, do faces meet without a crease, G1, G2 -> surface.joints; tightest curve, smallest radius -> surface.radius; '
                        'draft, undercut, does it leave the mould -> surface.draft; how far two shapes differ -> surface.distance; is a curve or section fair, curvature comb -> surface.comb; wall band, sink, ribs, side actions of a moulded part -> plastic.mould; open skin, faces that cross, strips -> surface.faults; heaviest parts, parts without a material -> bodies.values; beam section, second moment, '
                        'section modulus -> section.properties; left and right the same -> shape.symmetry; 3D printing, overhangs, support -> print.check; '
                        'tolerances adding up to a gap or fit -> tolerance.stack; the values the user watches -> watch.values; would it tip over -> geometry.stability; what it costs to make, a quote, the price of a part or a batch -> fabrication.cost (by process, with the shop profile); raw material cost only -> cost.material; sketches not fully '
                        'defined -> sketch.validity; how the feature tree is written -> model.tree_style; is it well built, easy to change, what breaks when a size changes (slow on a large model) -> model.quality; sheet metal -> sheet.bends, '
                        'sheet.manufacturability; fasteners -> fasteners.fit; welds -> weld.coverage; strength of joints, ladders and stairs -> strength.hand_checks; frame strength (slow) -> structure.frame; '
                        'motion (slow simulations) -> motion.tip_margin, motion.stands, motion.joint_reach, motion.sweep_clear, motion.joint_load.'),
        'parameters': {
            'type': 'object',
            'properties': {
                'evaluator': {'type': 'string', 'enum': list(MEASURE_EVALUATORS), 'description': 'The evaluator id, such as part.topology'},
                'args': {'type': 'object', 'description': 'Its own arguments, rarely needed'},
            },
            'required': ['evaluator'],
            'additionalProperties': False,
        },
    },
    'find_class': {
        'label': 'Find a class',
        'requires': [],
        'produces': ['ClassDeclarations'],
        'description': ('Find MT library classes for something you want to build or change (for example "hole", "fillet", "circular pattern", or an exact '
                        'class name): each with its exact inputs, outputs and one real use from the library. Use it before writing a module you are unsure of.'),
        'parameters': {'type': 'object', 'properties': {'query': {'type': 'string', 'description': 'What the class should do, or its name'}},
                       'required': ['query'], 'additionalProperties': False},
    },
    'read_skill': {   # offered on a change turn whose prompt carries the skills' short form only (audit CS-019, agent.py)
        'label': 'Read a skill',
        'requires': [],
        'produces': ['SkillNotes'],
        'description': 'The how-to of a skill named in your instructions, with a worked example in MT. Read it before writing a change of a kind you are unsure of.',
        'parameters': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The skill name, as listed in your instructions'}},
                       'required': ['name'], 'additionalProperties': False},
    },
    'flex_check': {
        'label': 'Flex a parameter',
        'requires': [],
        'produces': ['FlexCheck'],
        'description': ('The flex check: set one parameter to nearby values (10 % down and up, or the values given), rebuild each on a copy and '
                        'compare: it holds when the model still builds with the same bodies, holes, faces and edges. Runs on your last checked '
                        'change if there is one, else on the open model; nothing is changed. Use it after a sketch or feature change to show it '
                        'keeps its intent when a size changes.'),
        'parameters': {'type': 'object', 'properties': {'name': {'type': 'string', 'description': 'The parameter, such as width'},
                                                        'values': {'type': 'array', 'items': {'type': 'string'},
                                                                   'description': 'Values to try instead of 10 % either way (optional)'}},
                       'required': ['name'], 'additionalProperties': False},
    },
    'calculate': {
        'label': 'Calculate',
        'requires': [],
        'produces': ['Calculation'],
        'description': ('A calculator with units: use it for every sum instead of working it out yourself. Named steps in order, "name = sum" or '
                        '"name = sum -> unit", such as ["area = pi * (50 mm / 2)^2", "mass = area * 8 mm * 7850 kg/m3 -> g"]. The parameters of the '
                        'open model can be used by name; a step that uses one also gives the formula to write into the model instead of the number.'),
        'parameters': {'type': 'object', 'properties': {'steps': {'type': 'array', 'items': {'type': 'string'}, 'description': 'The steps, in order'}},
                       'required': ['steps'], 'additionalProperties': False},
    },
    'ask_helper': {
        'label': 'Ask a helper',
        'requires': [],
        'produces': ['HelperAnswer'],
        'description': ('Ask a helper one narrow question about the open model (where something is, what a part measures, which step makes a face, '
                        'whether the Brief holds). The helper reads and measures in a fresh context, without this conversation, and cannot change '
                        'anything; you get its short answer and the tool results behind it, marked as the helper\'s.'),
        'parameters': {'type': 'object', 'properties': {'task': {'type': 'string', 'description': 'The question, in one or two sentences'},
                                                        'names': {'type': 'string', 'description': 'Modules, faces or parameters it is about, comma separated (optional)'}},
                       'required': ['task'], 'additionalProperties': False},
    },
    'read_source': {
        'label': 'Read the source',
        'requires': [],
        'produces': ['SourceLines'],
        'description': ('Exact, numbered lines of the open MT file: one module\'s lines (module), a range (lines "40-90"), the lines that use a '
                        'parameter, module or value (users_of), or what one is built from (inputs_of). component reads a part file of this assembly '
                        'instead, with the same options. Find before you read: the outline, then one module. Copy SEARCH text exactly from what it returns.'),
        'parameters': {'type': 'object', 'properties': {'module': {'type': 'string', 'description': 'A module name in this file'},
                                                         'lines': {'type': 'string', 'description': '"start-end"'},
                                                         'users_of': {'type': 'string', 'description': 'A parameter, module or value'},
                                                         'inputs_of': {'type': 'string', 'description': 'A module or value'},
                                                         'component': {'type': 'string', 'description': 'A component of this assembly (module name, class or path)'}},
                       'additionalProperties': False},
    },
    'trace_geometry_completion': {
        'label': 'Geometry review',
        'requires': ['inspect_model'],
        'produces': ['ProfileTopology', 'DependencyClosure', 'MissingGeometryCandidates'],
        'description': 'Review selected project points and lines against the requested library profile. Report whether the boundary is complete, incomplete, ambiguous, or unmatched; suggest existing missing objects; it changes nothing itself.',
        'parameters': {
            'type': 'object',
            'properties': {'request': {'type': 'string', 'description': 'The requested library method and replacement intent'}},
            'required': ['request'],
            'additionalProperties': False,
        },
    },
}

from mtstudio.studio.chat.questions import CONTRACT as _ASK_PERSON   # noqa: E402  (ask_person: questions as one card)
SKILLS['ask_person'] = _ASK_PERSON
REPORT_TOOLS = {'feedback_find': 'feedback.find', 'feedback_draft': 'feedback.draft'}   # offered only on a bug report's turns (agent.py _bind, skill report-a-bug)


def report_contracts() -> dict:
    from mtstudio.harness import feedback_tools, tools as harness_tools  # noqa: F401  (registers them)
    return {row['function']['name']: {'label': harness_tools.REGISTRY[REPORT_TOOLS[row['function']['name']]].label, 'requires': [], 'produces': ['BugReportDraft'],
                                      'description': row['function']['description'], 'parameters': {**row['function']['parameters'], 'additionalProperties': False}}
            for row in harness_tools.schemas(list(REPORT_TOOLS.values()), access=('screen',))}


class StudioSkills:
    """Execute approved skill names against one fixed MT source snapshot."""

    def __init__(self, root: Path, index, context: dict, *, max_calls: int = 8, documents: bool = False):
        self.root = root
        self.index = index
        self.context = context
        self.max_calls = max_calls
        self.call_count = 0
        self.documents = documents   # offer the document skills too (chat/documents.py)
        self.eyes = None    # the view tools' state for this turn (studio_chat_sight)
        self.slim = False   # the MT source is in the model's prompt: inspect_model leaves out what the source says plainly
        self._measured = None   # the evaluator context of this turn: the draft is built once for every measurement
        self.helper_client = None   # () -> (client, model, problem) for ask_helper; None: the Chat's own local model (helper_agent.chat_client)
        self.helpers_asked = 0
        self._outside = None   # the project's MCP tools as contracts, found once per turn (outside_contracts)

    def contracts(self) -> dict:
        """The skills this chat turn may request: the model skills, and the document skills when the question or workspace is about documents,
        and the project's allow-listed MCP tools (audit AW-001)."""
        from mtstudio.studio.chat import sight as studio_chat_sight
        if not self.documents:
            return {**SKILLS, **studio_chat_sight.contracts(), **report_contracts(), **self.outside_contracts()}
        from mtstudio.studio.chat import documents as studio_chat_documents
        return {**SKILLS, **studio_chat_documents.contracts(), **self.outside_contracts()}

    def outside_contracts(self) -> dict:
        """The tools of the project's MCP servers a person switched on and allow-listed (harness/mcp_client.offered), as read tools of this
        turn: mcp_<server>_<tool>. A server not running yet is started the first time a turn asks. Their results are marked untrusted."""
        if self._outside is None:
            self._outside = {}
            project = (self.context or {}).get('project')
            if project:
                from mtstudio.harness import mcp_client, tools as harness_tools
                try:
                    ids = mcp_client.offered(self.root, project)
                except Exception:   # noqa: BLE001  an MCP server never ends a Chat turn
                    ids = []
                for row in harness_tools.schemas(ids, access=('reach',)):
                    function = row['function']
                    self._outside[function['name']] = {'label': harness_tools.get(harness_tools.resolve_name(function['name'])).label, 'description': function['description'],
                                                       'parameters': function['parameters'], 'requires': [], 'outside': True}
        return self._outside

    def outside_call(self, name: str, arguments: dict) -> dict:
        """Run one allow-listed MCP tool through the harness tool contract (checked arguments, the untrusted mark, the server as the source)."""
        from mtstudio.harness import tools as harness_tools
        identifier = harness_tools.resolve_name(name)
        context = harness_tools.ToolContext(self.root, project=(self.context or {}).get('project'), allow=('read',))
        context.granted.add(identifier)
        envelope = harness_tools.call(identifier, context, arguments)
        if not envelope['ok']:
            return {'error': envelope['error'] + (f' {envelope["hint"]}' if envelope.get('hint') else '')}
        return {**(envelope['data'] if isinstance(envelope['data'], dict) else {'data': envelope['data']}), 'sources': envelope['sources']}

    def execute(self, name: str, arguments: dict, observations: list, trace: list, counted: bool = True):
        """Validate arguments, run prerequisites, and record the resulting evidence."""
        contract = self.contracts().get(name)
        if contract is None:
            raise ValueError('Supervisor requested an unavailable skill')
        allowed = contract['parameters']['properties']
        if not isinstance(arguments, dict):
            raise ValueError(f'{name} takes named inputs: {", ".join(allowed) or "none"}')
        ignored = sorted(set(arguments) - set(allowed))
        if set(ignored) & SCOPE_KEYS:   # another project, file or folder: refused, never quietly narrowed back
            raise ValueError(f'{name} works on the open file only; it does not take {", ".join(sorted(set(ignored) & SCOPE_KEYS))}')
        if ignored:   # an input the tool does not take (evaluate_model was given measure's "evaluator"): the call runs without it, and says so,
            arguments = {key: value for key, value in arguments.items() if key in allowed}   # where it used to fail and the model then said
            trace.append({'skill': name, 'label': f'Left out {", ".join(ignored)}: {name} does not take it',   # it had no tool for the question
                          'status': 'complete'})

        for prerequisite in contract['requires']:
            completed = any(item['skill'] == prerequisite and 'error' not in item['result']
                            for item in observations)
            if not completed:
                self.execute(prerequisite, {}, observations, trace, counted=False)   # a prerequisite does not use up the model's calls (audit finding 12)

        if counted and self.call_count >= self.max_calls:
            raise ValueError('Per-message skill limit reached')
        self.call_count += counted

        if name == 'inspect_model':
            result = self.inspect_model(slim=self.slim)
        elif name == 'find_producers':
            result = self.find_producers(arguments.get('output_type'))
        elif name == 'match_group':
            result = self.match_group(arguments.get('template_path', ''))
        elif name == 'plan_construction':
            result = self.plan_construction(arguments.get('request'))
        elif name == 'propose_optimisation':
            from mtstudio.studio.chat.optimise import propose
            result = propose(self.root, self.context['source_path'], arguments)
        elif name == 'evaluate_model':
            result = self.evaluate_model()
        elif name == 'measure':
            result = self.measure(arguments.get('evaluator', ''), arguments.get('args') or {})
        elif name == 'read_source':
            from mtstudio.studio.chat.edit import read_source
            result = read_source(self.context.get('source') or '', arguments.get('module', ''), arguments.get('lines', ''),
                                 users_of=arguments.get('users_of', ''), inputs_of=arguments.get('inputs_of', ''), component=arguments.get('component', ''),
                                 root=self.root, source_path=self.context.get('source_path') or '')
        elif name in ('look_up', 'open_page'):
            result = self.model_pages(name, arguments)
        elif name == 'ask_helper':
            result = self.ask_helper(arguments.get('task', ''), arguments.get('names', ''))
        elif name == 'find_class':
            from mtstudio.studio.chat.edit import find_class
            result = find_class(self.root, arguments.get('query', ''))
        elif name == 'read_skill':
            result = self.read_skill(arguments.get('name', ''))
        elif name == 'flex_check':
            result = self.flex_check(arguments.get('name', ''), arguments.get('values') or [], observations)
        elif name == 'calculate':
            result = self.calculate(arguments.get('steps') or [])
        elif name.startswith('view_'):
            from mtstudio.studio.chat import sight as studio_chat_sight
            self.eyes = self.eyes or studio_chat_sight.Eyes(self.root, self.context)
            result = self.eyes.run(name, arguments)
        elif name in REPORT_TOOLS:   # a bug report: looked through and drafted, never saved (harness/feedback_tools.py)
            from mtstudio.harness import feedback_tools, tools as harness_tools
            context = feedback_tools.grant(harness_tools.ToolContext(self.root, allow=('read',)), (self.context or {}).get('_recent'))
            envelope = harness_tools.call(REPORT_TOOLS[name], context, arguments)
            if not envelope['ok']:
                raise ValueError(envelope['error'] + (f' {envelope["hint"]}' if envelope.get('hint') else ''))
            result = envelope['data']
        elif name == 'ask_person':   # questions for the person as a card; the turn ends after it (agent.py)
            from mtstudio.studio.chat import questions as studio_chat_questions
            result = studio_chat_questions.clean(arguments, self.context)
        elif name == 'trace_geometry_completion':
            result = trace_geometry_completion(self.index, self.context, arguments.get('request'))
        elif contract.get('outside'):   # an MCP server's tool (audit AW-001)
            result = self.outside_call(name, arguments)
        elif name.startswith('doc_'):
            from mtstudio.studio.chat import documents as studio_chat_documents
            result = studio_chat_documents.run(self.root, self.context.get('project'), name, arguments)
        else:
            result = self.clarify_geometry(arguments.get('request'))

        observations.append({'skill': name, 'result': result, 'args': arguments})
        trace.append({'skill': name, 'label': contract['label'], 'status': 'complete'})
        return result

    def read_skill(self, name: str) -> dict:
        """A skill's how-to and the worked example nearest the request, capped as the full notes were (chat/sight.notes)."""
        from mtstudio.studio.chat import sight as studio_chat_sight
        found, _ = studio_chat_sight.discover(self.root, (self.context or {}).get('project'))
        skill = found.get(str(name or '').strip())
        if skill is None:
            raise ValueError(f'There is no skill {name!r}. The skills: ' + ', '.join(sorted(found)[:30]))
        asked = (self.context or {}).get('request') or (self.context or {}).get('_question') or ''
        return {'name': skill.name, 'notes': studio_chat_sight.notes(skill, asked).strip()}

    def calculate(self, steps) -> dict:
        """The agents' calculator (harness/calc_tools.py) with the parameters of the open model as names."""
        from mtstudio.harness import calc_tools, draft, tools as harness_tools  # noqa: F401  (importing registers the calculator)
        context = harness_tools.ToolContext(self.root)
        try:
            context.state['draft'] = draft.Draft(self.root, self.context['source_path'], self.context.get('source') or None)
        except (ValueError, OSError, KeyError):
            pass      # no model to take sizes from: the sums still work
        envelope = harness_tools.call('calc.evaluate', context, {'steps': steps})
        if not envelope['ok']:
            raise ValueError(envelope['error'] + (f' {envelope["hint"]}' if envelope.get('hint') else ''))
        found = envelope['data']
        for row in found['results']:
            row.pop('write_it', None)      # a command of the agents; the Chat writes the formula in its edit
        if any('formula' in row for row in found['results']):
            found['note'] = 'A value with a formula follows a parameter: write the formula into the model, not the number, so it keeps following.'
        return found

    def flex_check(self, name: str, values: list, observations: list) -> dict:
        """The flex check (harness/flex.py) on the change this turn last checked (propose_edit's proposed source), else on the open draft."""
        from mtstudio.harness import flex
        proposed = next((item['result'].get('proposed_source') for item in reversed(observations)
                         if item.get('skill') == 'propose_edit' and (item.get('result') or {}).get('proposed_source')), None)
        found = flex.flex_source(self.root, self.context['source_path'], proposed or self.context.get('source') or '', str(name or ''),
                                 [str(value) for value in values] or None)
        return {**found, 'on': 'the proposed change' if proposed else 'the open model'}

    MAX_HELPERS = 2   # helpers one Chat turn may ask: each costs up to a minute of the model

    def ask_helper(self, task: str, names: str = '') -> dict:
        """A read-only helper answers one question in a fresh context: only the task, the file and the draft as it is now, never this conversation
        (harness/helper_agent.py). A failure (no local model, model off) is an error result the Chat model reads, never a crash."""
        from mtstudio.harness import agents, helper_agent
        if self.helpers_asked >= self.MAX_HELPERS:
            raise ValueError(f'This turn has asked {self.MAX_HELPERS} helpers already: answer from what they found.')
        self.helpers_asked += 1
        seconds = agents.HELPER['seconds']
        client, model, problem = (self.helper_client or (lambda: helper_agent.chat_client(self.root, seconds)))()
        if client is None:
            return {'by': 'helper', 'task': task, 'error': problem or 'No local model is available for a helper.'}
        answer = helper_agent.delegate(self.root, task=task, names=[item.strip() for item in str(names or '').split(',') if item.strip()],
                                       source_path=self.context['source_path'], source=self.context.get('source') or '', client=client, model=model,
                                       thread=str(self.context.get('_thread') or ''), caller='chat')
        out = {key: answer.get(key) for key in ('by', 'task', 'answer', 'evidence', 'steps', 'seconds', 'model', 'note', 'run', 'stopped')}
        return out if answer.get('ok') else {**out, 'error': answer.get('error') or 'The helper gave no answer.'}

    def model_pages(self, name: str, arguments: dict) -> dict:
        """The open model as pages (mtstudio/harness/model_graph), and the class pages they lead to (help_graph): one walk."""
        from mtstudio.harness import model_graph
        from mtstudio.studio import help_graph
        graph = model_graph.pages(self.root, self.context['source_path'], self.context.get('source'))
        if name == 'look_up':
            words = str(arguments.get('words') or '')
            library = [row for row in help_graph.search(words) if row['kind'] == 'class'][:4]
            found = model_graph.search(words, graph)
            return {'model': found, 'library': library,
                    **({} if found or library else {'note': f'Nothing in the model or the library matches "{words}".'})}
        pid = str(arguments.get('id') or '')
        page = model_graph.open_page(pid, graph) or (help_graph.open_page(pid, self.root) if pid.startswith('class:') else None)
        return page or {'error': f'No page {pid!r}: use an id from look_up or from a link.'}

    def evaluation_context(self):
        """The harness evaluator context for the draft as it is now (mtstudio/harness/evaluators.py), shared by this turn's measurements."""
        if self._measured is None:
            from mtstudio.harness import builtin  # noqa: F401  (importing registers the evaluators)
            from mtstudio.harness import evaluators
            self._measured = evaluators.Context(self.root, self.context['source_path'], source=self.context.get('source'))
        return self._measured

    def measure(self, evaluator_id: str, args: dict) -> dict:
        """One harness evaluator on the draft: the same measurement layer as the design agent's draft_measure."""
        from mtstudio.harness import evaluators
        if evaluator_id not in MEASURE_EVALUATORS:
            raise ValueError(f'There is no evaluator {evaluator_id!r} for a model. Known: {", ".join(MEASURE_EVALUATORS)}.')
        rows = evaluators.run(evaluator_id, self.evaluation_context(), args)   # a wrong argument raises with what it takes
        failed = [row for row in rows if row['status'] != 'ok']
        if failed:
            raise ValueError(f"{evaluator_id} gave no result ({failed[0]['status']}): {failed[0]['note'] or 'no reason given'}")
        keep = lambda row: {key: value for key, value in (('quantity', row['quantity']), ('value', row['value']), ('unit', row['unit']),
                                                          ('low', row['low']), ('high', row['high']), ('note', row['note']),
                                                          ('findings', row['findings'][:5])) if value not in (None, '', [])}
        return {'evaluator': evaluator_id, 'label': evaluators.get(evaluator_id).label, 'results': [keep(row) for row in rows],
                'revision': self._measured.revision, 'unsaved': self.context.get('unsaved', False)}

    def evaluate_model(self):
        """Mass properties of the draft as it is now, from the kernel (the same responses an optimisation study reads)."""
        from mtstudio.kernel.geometry_analysis import mass_properties
        meshes, warnings = self.evaluation_context().built()
        if not meshes:
            raise ValueError('The model builds no solids to measure: ' + '; '.join(str(w) for w in (warnings or [])[:2]))
        parts, _ = self.evaluation_context().parts()
        if not parts:
            raise ValueError('The model builds no solids to measure.')
        report = mass_properties(parts)
        x0, y0, z0, x1, y1, z1 = report['bounds_m']
        r = lambda value, digits=6: None if value is None else round(value, digits)
        return {'mass_kg': r(report['total_mass_kg'], 4), 'volume_m3': r(report['total_volume_m3'], 9), 'solids': report['parts'],
                'solids_without_material': report['parts_without_material'],
                'size_m': {'x': r(x1 - x0), 'y': r(y1 - y0), 'z': r(z1 - z0)}, 'bounds_m': [r(v) for v in report['bounds_m']],
                'centre_of_mass_m': [r(v) for v in report['centre_of_mass_m']] if report['centre_of_mass_m'] else None,
                'surface_area_m2': r(sum(mesh.get('area') or 0.0 for mesh, _ in parts), 6),
                'by_material': {name: {'solids': row['parts'], 'mass_kg': r(row['mass_kg'], 4), 'volume_m3': r(row['volume_m3'], 9)}
                                for name, row in report['by_material'].items()},
                'note': report['note'], 'unsaved': self.context.get('unsaved', False)}

    def inspect_model(self, slim=False):
        """Summarize the indexed revision, capped for model context size. `slim` (the MT source is in the prompt too): no empty fields
        and only what the source does not say plainly (types, the class each object is made by, connections)."""
        result = self._inspect_model()
        def clean(row):
            return {key: value for key, value in row.items() if value not in (None, '', [], {})}
        result['objects'] = [clean(row) for row in result['objects']]
        result['parameters'] = [clean(row) for row in result['parameters']]
        if slim:
            result['objects'] = [{key: row[key] for key in ('symbol_path', 'mt_type', 'construction_name') if key in row} for row in result['objects']]
            result.pop('parameters')   # the parameters section of the source lists them, with domains and defaults
        if not result.get('available_templates'):
            result.pop('available_templates', None)
            result.pop('template_path', None)
        return result

    def _inspect_model(self):
        context = self.context
        graph = context['graph']
        fields = ('symbol_path', 'display_name', 'kind', 'mt_type', 'construction_name', 'operation_name',
                  'execution_support', 'value_number', 'value_text', 'unit', 'minimum', 'maximum')
        nodes_by_id = {node['element_id']: node for node in graph['nodes']}
        objects = [node for node in graph['nodes'] if node['kind'] in {'GeometryObject', 'Module', 'Method'}]
        selected = next((node for node in graph['nodes']
                         if node['symbol_path'] == context['selected_symbol']), None)
        links = graph['bindings']
        if selected:
            links = [binding for binding in links
                     if selected['element_id'] in {binding['source_element_id'], binding['target_element_id']}]

        connections = [
            {
                'from': nodes_by_id.get(binding['source_element_id'], {}).get('symbol_path')
                        or binding['expression_text'],
                'member': binding['source_path'],
                'to': nodes_by_id[binding['target_element_id']]['symbol_path'],
                'slot': binding['target_slot'],
                'kind': binding['kind'],
            }
            for binding in links[:80]
        ]
        return {
            'class_name': graph['class']['qualified_name'],
            'source_hash': context['source_hash'],
            'source_set_hash': context['source_set_hash'],
            'unsaved': context['unsaved'],
            'selected_symbol': context['selected_symbol'],
            'object_count': len(objects),
            'binding_count': len(graph['bindings']),
            'kind_counts': dict(Counter(node['kind'] for node in graph['nodes'])),
            'objects': [{key: node.get(key) for key in fields} for node in objects[:80]],
            'parameters': [{key: node.get(key) for key in fields}
                           for node in graph['nodes'] if node['kind'] == 'Parameter'],
            'connections': connections,
            'truncated': len(objects) > 80 or len(links) > 80,
            'available_templates': context['templates'],
            'template_path': context['template_path'],
        }

    def find_producers(self, output_type):
        """Look backwards from an output type, then one level through its inputs."""
        from mtstudio.language.kg2_methods import OUTPUT_TYPE_COMPATIBILITY
        from mtstudio.language.recipe_contract import MT_INPUT_TYPES

        if not isinstance(output_type, str) or not re.fullmatch(r'[A-Za-z_]\w{0,63}', output_type):
            raise ValueError('Provide an MT output type such as Point or Line')

        context = self.context
        cache = {}

        def methods(mt_type):
            if mt_type not in cache:
                cache[mt_type] = self.index.producers(context['project'], mt_type)
                if context['unsaved']:
                    # The draft's method signature supersedes its saved contract.
                    graph = context['graph']
                    cache[mt_type] = [method for method in cache[mt_type]
                                      if method['source_path'] != context['source_path']]
                    accepted = MT_INPUT_TYPES.get(mt_type, {mt_type})
                    root = next(node for node in graph['nodes'] if node['symbol_path'] == '@class')
                    for port in graph['nodes']:
                        if port['section'] != 'methodSignature' or port['direction'] != 'Output':
                            continue
                        if not accepted & set(OUTPUT_TYPE_COMPATIBILITY.get(port['mt_type'], [port['mt_type']])):
                            continue
                        cache[mt_type].insert(0, {   # the open draft's own method first: appended last, it fell past the 30-method cut once the library grew
                            'scope': graph['class']['project_id'],
                            'qualified_name': graph['class']['qualified_name'],
                            'source_path': context['source_path'],
                            'source_hash': context['source_hash'],
                            'source_set_hash': context['source_set_hash'],
                            'index_status': graph['revision']['index_status'],
                            'revision_id': graph['revision']['revision_id'],
                            **{key: port[key] for key in ('mt_type', 'display_name', 'direction', 'symbol_path')},
                            'operation_name': root['operation_name'],
                            'execution_support': root['execution_support'],
                            'inputs': [
                                {key: item[key] for key in ('symbol_path', 'mt_type', 'direction',
                                                            'cardinality_min', 'cardinality_max', 'unbounded', 'optional')}
                                for item in graph['nodes']
                                if item['section'] == 'methodSignature' and item['direction'] in {'Input', 'ValueInput'}
                            ],
                            'runtime_requirements': [
                                {key: item[key] for key in ('display_name', 'expression_text', 'source_text', 'origin')}
                                for item in graph['nodes'] if item['kind'] == 'ExecutionRequirement'
                            ],
                        })
            return cache[mt_type]

        roots = methods(output_type)
        required_types = sorted({port['mt_type'] for method in roots for port in method['inputs']
                                 if port['direction'] == 'Input'})
        # Scalar inputs are configuration requirements, not geometry producers.
        prerequisites = {mt_type: methods(mt_type)[:12]
                         for mt_type in required_types[:12] if mt_type != output_type}
        return {
            'output_type': output_type,
            'methods': roots[:30],
            'prerequisites': prerequisites,
            'method_count': len(roots),
            'depth': 2,
            'executable_plan': False,
            'truncated': len(roots) > 30 or len(required_types) > 12
                         or any(len(methods(mt_type)) > 12 for mt_type in prerequisites),
            'limitation': 'Type-compatible contracts are alternatives. Actual bindings, values, cycles and runtime support still need validation.',
        }

    def match_group(self, template_path=''):
        """Find exact reusable-group candidates in the selected source."""
        context = self.context
        path = template_path or context['template_path']
        if not path:
            raise ValueError('Select the reusable group in the chat template selector, then find matches again')
        if path not in {item['source_path'] for item in context['templates']}:
            raise ValueError('Reusable template must belong to the active project library')
        return match_line_group(self.index, context['project'], context['source_path'], path, context['source'])

    def plan_construction(self, request):
        """Resolve a requested method and target without editing the MT source."""
        return plan_construction(self.root, self.context, request)

    def clarify_geometry(self, request):
        """Return exact MT symbols for a user-directed selection, not a rewrite."""
        plan = plan_construction(self.root, self.context, request)
        graph = self.context['graph']
        nodes = {node['element_id']: node for node in graph['nodes']}
        candidates = [node for node in graph['nodes']
                      if node['kind'] == 'GeometryObject'
                      and node['symbol_path'].startswith('geometry.')
                      and '.' not in node['symbol_path'].removeprefix('geometry.')]
        selected_symbol = self.context['selected_symbol']
        selected = next((node for node in candidates if node['symbol_path'] == selected_symbol), None)
        consumers = []
        if selected:
            for binding in graph['bindings']:
                references = reference_paths(binding.get('expression_text') or '')
                if not any(ref == selected_symbol or ref.startswith(selected_symbol + '.') for ref in references):
                    continue
                target = nodes.get(binding['target_element_id'])
                if target and target['symbol_path'] != selected_symbol:
                    consumers.append({'symbol': target['symbol_path'], 'slot': binding['target_slot']})

        fields = ('symbol_path', 'display_name', 'mt_type', 'construction_name')
        # "Use METHOD instead of ..." names the producer first; "replace METHOD
        # with ..." does not. Keep the direction explicit before asking for a target.
        method_name = (plan['methods'][0]['qualified_name'].rsplit('.', 1)[-1].lower()
                       if len(plan['methods']) == 1 else '')
        replacement_phrase = re.search(r'\b(?:instead of|in place of|rather than)\b', request, re.I)
        directed_replacement = bool(method_name and replacement_phrase and
                                    0 <= request.lower().find(method_name) < replacement_phrase.start())
        requested_operation = ('replace_existing' if directed_replacement else
                               'add' if re.search(r'\b(insert|add|place|put|create)\b', request, re.I)
                               and not replacement_phrase else 'unclear')
        return {
            'methods': plan['methods'],
            'method_ambiguous': plan['method_ambiguous'],
            'requested_operation': requested_operation,
            'candidates': [{field: node.get(field) for field in fields} for node in candidates[:100]],
            'candidate_count': len(candidates),
            'truncated': len(candidates) > 100,
            'selected': {field: selected.get(field) for field in fields} if selected else None,
            'selected_consumers': consumers[:30],
            'consumer_count': len(consumers),
            'source_hash': self.context['source_hash'],
            'source_changed': False,
            'executable_plan': False,
        }
