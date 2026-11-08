"""Read-only skills available to the LOOM chat supervisor.

Contracts describe what the model may request. ``StudioSkills.execute`` checks
those contracts and runs the corresponding deterministic library query. Skills
may index a draft, but they never save or rewrite an MT file.
"""

from __future__ import annotations

import re
from time import perf_counter
from collections import Counter
from pathlib import Path

from mt_index_extract import reference_paths
from mt_reuse_match import match_line_group
from studio_chat_construction import plan_construction
from studio_chat_completion import trace_geometry_completion
from mt_edit_plan import EDIT_PARAMETERS, class_contracts, verify_edit


SKILLS = {
    'inspect_model': {
        'label': 'Model inspector',
        'requires': [],
        'produces': ['ModelFacts', 'BindingEvidence', 'SourceRevision'],
        'description': 'Inspect the current MT draft, its objects, inputs and consumers.',
        'parameters': {'type': 'object', 'properties': {}, 'additionalProperties': False},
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
        'description': 'Find exact constructions replaceable by the selected reusable group in the active project. Return boundary maps, consumer references and matching evidence; never change files.',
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
        'description': 'Resolve a requested library method and target in the active MT file. Report required inputs and missing placement decisions; do not edit the source.',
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
        'description': 'Identify the library method and existing MT elements involved in an unclear addition or replacement request. Ask the user to select an exact element; never edit MT source.',
        'parameters': {
            'type': 'object',
            'properties': {
                'request': {'type': 'string', 'description': 'The modeling request needing an exact geometry selection'},
            },
            'required': ['request'],
            'additionalProperties': False,
        },
    },
    'trace_geometry_completion': {
        'label': 'Geometry review',
        'requires': ['inspect_model'],
        'produces': ['ProfileTopology', 'DependencyClosure', 'MissingGeometryCandidates'],
        'description': 'Review selected project points and lines against the requested library profile. Report whether the boundary is complete, incomplete, ambiguous, or unmatched; suggest existing missing objects without editing MT source.',
        'parameters': {
            'type': 'object',
            'properties': {'request': {'type': 'string', 'description': 'The requested library method and replacement intent'}},
            'required': ['request'],
            'additionalProperties': False,
        },
    },
    'class_contract': {
        'label': 'Class contract',
        'requires': [],
        'produces': ['ClassContract', 'Defaults', 'Checks'],
        'model_only': True,
        'description': 'Read class contracts from the knowledge graph: inputs with types and defaults, outputs, checks and whether LOOM can execute each class. Ask for several classes in one call with names.',
        'parameters': {
            'type': 'object',
            'properties': {
                'name': {'type': 'string', 'description': 'One qualified class name, e.g. WingTutorial.WingRib'},
                'names': {'type': 'array', 'items': {'type': 'string'}, 'maxItems': 8,
                          'description': 'Up to 8 qualified class names, e.g. ["Geometry.Solids.SolidBetweenPlanes", "Geometry.Planes.PlaneThroughPointNormal"]'},
            },
            'additionalProperties': False,
        },
    },
    'propose_edit': {
        'label': 'Edit check',
        'requires': [],
        'produces': ['ProposedEdit', 'CompiledDraft', 'ResultComparison'],
        'model_only': True,
        'description': 'Propose a structured edit of the current MT file. LOOM renders it, compiles it, evaluates the geometry and indexes the draft, and reports whether it is valid and which results change. Nothing is written; the user decides.',
        'parameters': EDIT_PARAMETERS,
    },
}


class StudioSkills:
    """Execute approved skill names against one fixed MT source snapshot."""

    def __init__(self, root: Path, index, context: dict, *, max_calls: int = 20):
        self.root = root
        self.index = index
        self.context = context
        self.max_calls = max_calls
        self.call_count = 0

    def execute(self, name: str, arguments: dict, observations: list, trace: list):
        """Validate arguments, run prerequisites, and record the resulting evidence."""
        contract = SKILLS.get(name)
        if contract is None:
            raise ValueError('Supervisor requested an unavailable skill')
        allowed = contract['parameters']['properties']
        if not isinstance(arguments, dict) or set(arguments) - set(allowed):
            raise ValueError('Skill arguments are outside the allowed contract')

        for prerequisite in contract['requires']:
            completed = any(item['skill'] == prerequisite and 'error' not in item['result']
                            for item in observations)
            if not completed:
                self.execute(prerequisite, {}, observations, trace)

        if self.call_count >= self.max_calls:
            raise ValueError('Per-message skill limit reached')
        self.call_count += 1
        started = perf_counter()

        if name == 'inspect_model':
            result = self.inspect_model()
        elif name == 'find_producers':
            result = self.find_producers(arguments.get('output_type'))
        elif name == 'match_group':
            result = self.match_group(arguments.get('template_path', ''))
        elif name == 'plan_construction':
            result = self.plan_construction(arguments.get('request'))
        elif name == 'trace_geometry_completion':
            result = trace_geometry_completion(self.index, self.context, arguments.get('request'))
        elif name == 'class_contract':
            result = class_contracts(self.root, self.index, self.context, arguments.get('name'), arguments.get('names'))
        elif name == 'propose_edit':
            result = verify_edit(self.root, self.index, self.context, arguments)
        else:
            result = self.clarify_geometry(arguments.get('request'))

        observations.append({'skill': name, 'result': result})
        from studio_chat_activity import public_arguments
        trace.append({'skill': name, 'label': contract['label'], 'status': 'complete',
                      'arguments': public_arguments(arguments, allowed),
                      'elapsed_ms': round((perf_counter() - started) * 1000, 3)})
        return result

    def inspect_model(self):
        """Summarize the indexed revision, capped for model context size."""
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
        from kg2_methods import OUTPUT_TYPE_COMPATIBILITY
        from recipe_contract import MT_INPUT_TYPES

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
                        cache[mt_type].append({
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
