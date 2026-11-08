"""Plain-language replies built from verified, read-only skill results."""

from pathlib import Path


def _construction_reply(plan):
    """Explain a proposed method instance without claiming it was created."""
    if plan.get('composition'):
        composition = plan['composition']
        return (f'I can compose {composition["producer_class"]} with {composition["consumer_class"]} '
                'using their declared Surface ports. Choose a new instance or reuse an existing one, '
                'review the input bindings and selected faces, then preview the MT changes below. '
                'The preview checks compilation and a closed positive-volume native solid with a 3D mesh. '
                'Nothing has been built or saved yet. Add a successful preview to the draft, then save it.')
    if plan.get('repeat'):
        repeat = plan['repeat']
        names = ', '.join(item['alias'] for item in repeat['proposed'])
        pattern = '; '.join(f'{port} steps {" → ".join(info["values"])} → {" → ".join(info["next"])}'
                            for port, info in repeat['varying'].items()) or 'no input changes between the instances'
        copied = len(repeat['copied'])
        lists = ', '.join(c['name'] for c in repeat['collections'])
        text = (f'The current file has {len(repeat["instances"])} {repeat["method"]} instances '
                f'({", ".join(i["alias"] for i in repeat["instances"])}). From their indexed bindings: {pattern}. '
                f'{copied} other inputs are the same and are copied. I propose {names}'
                + ((f' and add {"them" if len(repeat["proposed"]) > 1 else "it"} to {lists}') if lists else ', not connected to any list')
                + '. ')
        if repeat['unresolved']:
            text += ('These inputs differ in a way I cannot continue and are copied from the last instance; '
                     f'review them: {", ".join(repeat["unresolved"])}. ')
        return text + ('Review the bindings below and preview: the preview compiles and evaluates the draft and checks '
                       'that the existing results are unchanged. Nothing has been built or saved yet.')
    methods = plan['methods']
    targets = plan['targets']
    if not methods:
        return 'I cannot identify a library method in that request. Name the MT method to add. No MT file was changed.'
    if plan['method_ambiguous']:
        return 'Several scoped library methods match that name. Specify the fully qualified method name. No MT file was changed.'

    method = methods[0]
    between = plan.get('group_between')
    if between:
        if between['missing']:
            return (f'{", ".join(between["missing"])} is not present as a top-level object in the current MT source or draft. '
                    'Create that rib first, then ask to connect the two ribs. No MT file was changed.')
        if between['ambiguous']:
            return (f'{", ".join(between["ambiguous"])} matches multiple top-level objects. '
                    'Use the exact MT symbols for both endpoints. No MT file was changed.')
        if between['error']:
            return between['error'] + '. No MT file was changed.'
        suggestion = between['suggestion']
        if suggestion['existing_instance']:
            return (f'{suggestion["existing_instance"]} already connects '
                    f'{between["requested"][0]} and {between["requested"][1]}. No duplicate was added.')
        return (f'I found {between["requested"][0]} ({between["providers"][0]}) and '
                f'{between["requested"][1]} ({between["providers"][1]}). '
                f'The existing {method["qualified_name"]} instance establishes the eight corner-point roles. '
                'I mapped those inputs to the two requested ribs and can preview a new instance below. '
                'No MT file was changed.')

    if not targets:
        return (f'{method["qualified_name"]} is available, but I cannot identify the target object in this MT file. '
                'Select or name the target and specify its placement. No MT file was changed.')
    if plan['target_ambiguous']:
        return 'Several objects match that target name. Select the exact object in the model. No MT file was changed.'

    target = targets[0]
    suggestion = plan['suggestion']
    if not suggestion:
        return (f'I found {method["qualified_name"]} and {target["display_name"]} '
                f'({target["symbol_path"]}), but that target is not an instance of this method. '
                'Select an existing instance to use as the copy pattern. No MT file was changed.')

    bindings = ', '.join(
        f'{port} = {value}' for port, value in suggestion['bindings'].items()
        if port in suggestion['changed_bindings']
    )
    return (f'{target["display_name"]} ({target["symbol_path"]}) is one of '
            f'{len(plan["instances"])} {method["qualified_name"]} instances in this MT file. '
            'They use configuration-driven dimensions and offsets; the copied bindings are shown below. '
            f'A next instance can be named {suggestion["alias"]} ({suggestion["label"]}). '
            f'The sequence suggests {bindings or "copying the existing bindings"}; change any binding before preview. '
            'This would add only the profile. Existing rails, reusable groups and assembly membership '
            'would stay unchanged and need a separate connection plan. No MT file was changed.')


def _match_reply(match):
    """Summarize exact reuse candidates and their limits."""
    name = Path(match['template_path']).stem
    existing = match.get('existing_instance_providers') or []
    first = existing[0] if existing else None
    location = (
        ' between ' + ' and '.join(item.removeprefix('geometry.') for item in first['providers'])
        if first else ''
    )
    other_uses = ', '.join(
        f'{row["instance"].removeprefix("geometry.")} between '
        + ' and '.join(item.removeprefix('geometry.') for item in row['providers'])
        for row in existing[1:]
    )
    other_uses_text = f' It is also used as {other_uses}.' if other_uses else ''
    count = match['candidate_count']
    if not count:
        return (f'{name} is already used in this model{location}.{other_uses_text} '
                'I found no other exact four-line construction with the same boundary roles. '
                'I would leave the MT source unchanged. This matcher cannot rule out less direct reuse.')

    pairs = ', '.join(
        '–'.join(item.removeprefix('geometry.') for item in candidate['providers'])
        for candidate in match['candidates']
    )
    consumers = sorted({
        consumer['target']
        for candidate in match['candidates']
        for output in candidate['output_map']
        for consumer in output['consumers']
    })
    if consumers:
        consumer_sentence = (f'The existing line references in {", ".join(consumers)} would be redirected '
                             'to the corresponding outputs.')
    else:
        consumer_sentence = 'No indexed consumer references need redirecting.'
    plural = 's' if count != 1 else ''
    return (f'Yes. {name} is already used{location}.{other_uses_text} '
            f'I found {count} more structurally matching span{plural}: {pairs}.\n\n'
            f'I recommend reusing {name} at those spans. That would replace {match["matched_line_count"]} '
            f'direct line declarations with {count} {name} instance{plural}, while keeping every rib and corner point. '
            f'{consumer_sentence}\n\n'
            'These are exact structural matches, not yet verified edits. Preview a span to check compilation, '
            'consumer bindings and parameterized 3D geometry before approving it. No MT file has been changed.')


def _clarification_reply(result):
    """Ask for an exact modeling role when a replacement request is ambiguous."""
    methods = result['methods']
    if result['method_ambiguous']:
        method_text = ('Several library methods match that name; use the fully qualified method name.'
                       if methods else 'I cannot identify a library method in the request.')
    else:
        method = methods[0]
        output = method['signature'].get('output') or {}
        method_text = f'{method["qualified_name"]} is a library method producing {output.get("type", "an output")}.'

    selected = result['selected']
    if result['requested_operation'] == 'replace_existing':
        if not selected:
            return (f'{method_text} You want to use this method instead of existing geometry. '
                    'Select the exact element to replace in the 3D view, node modeller, or current-MT '
                    'knowledge graph, then use that selection below. No MT file was changed.')
        consumer_count = result['consumer_count']
        consumer_text = (f'{consumer_count} indexed binding(s) refer to it or its members.' if consumer_count
                         else 'No referring bindings were found in this indexed snapshot.')
        return (f'{method_text} You selected {selected["display_name"]} ({selected["symbol_path"]}), '
                f'a {selected["mt_type"]} in this MT file. {consumer_text} '
                'This identifies a possible replacement target, but its inputs, consumers, and geometry '
                'have not been validated as a rewrite plan. No MT file was changed.')
    if result['requested_operation'] == 'add':
        if not selected:
            return (f'{method_text} A new instance can be added without replacing an existing object. '
                    'Specify its plane, dimensions and offsets, or select geometry in 3D, the node modeller, '
                    'or the current-MT knowledge graph as a placement reference. '
                    'No MT file was changed.')
        return (f'{method_text} You selected {selected["display_name"]} ({selected["symbol_path"]}) '
                'as a possible placement reference. Confirm the new instance\'s plane, dimensions and offsets; '
                'the selected object will not be replaced. No MT file was changed.')
    if not selected:
        return (f'{method_text} I cannot tell whether you want to add a new instance or replace an existing '
                'element, or which element you mean. Select the existing geometry in the 3D view, node modeller, '
                'or current-MT knowledge graph, then use that selection below. No MT file was changed.')

    consumer_count = result['consumer_count']
    consumer_text = (f'{consumer_count} indexed binding(s) refer to it or its members.' if consumer_count
                     else 'No referring bindings were found in this indexed snapshot.')
    return (f'{method_text} You selected {selected["display_name"]} ({selected["symbol_path"]}), '
            f'a {selected["mt_type"]} in this MT file. {consumer_text} '
            'Confirm whether you want to add a separate instance or replace this selected element. '
            'This is selection evidence, not a verified replacement plan. No MT file was changed.')


def format_observations(observations):
    """Prefer the most specific successful skill; fall back to a short summary."""
    for item in reversed(observations):
        if item['skill'] == 'trace_geometry_completion' and 'error' not in item['result']:
            result = item['result']
            status = result['selection_status']
            if status == 'empty':
                return ('Select one or more existing lines or points in 3D, the node modeller, or the '
                        'current-MT knowledge graph to review a possible profile. No MT file was changed.')
            if status == 'unmatched':
                return (f'No existing {result["required_line_count"]}-edge closed loop could be linked to '
                        'the selected geometry. Select another boundary edge or corner point; this does not '
                        'rule out constructing new geometry. '
                        'No MT file was changed.')
            count = result['candidate_count']
            caution = (' This checks topology only; planarity, right angles, dimensions, consumers, and the '
                       'replacement itself have not been verified. No MT file was changed.')
            if status == 'complete':
                return (f'Your selection already defines a complete {result["required_line_count"]}-edge closed '
                        f'boundary. All corner points are selected or traced from the selected lines; no existing '
                        f'points or lines are missing. {result["method"]} is a possible profile method, not yet '
                        'a verified replacement.' + caution)
            if status == 'ambiguous':
                return (f'Your selection fits {count} equally supported {result["required_line_count"]}-edge '
                        'boundaries. Choose the intended loop; the cards show what each one includes or still '
                        'needs.' + caution)
            candidate = result['candidates'][0]
            missing = [*candidate['missing_lines'], *candidate['missing_points']]
            missing_text = f' Existing members missing from the selection: {", ".join(missing)}.' if missing else ''
            if status == 'mixed':
                outside = candidate['outside_selection']
                return (f'Part of your selection traces a {result["required_line_count"]}-edge boundary, but '
                        f'{", ".join(outside)} is outside that loop.{missing_text} Choosing the loop would '
                        'remove outside objects from the selection only.' + caution)
            return (f'Your selection traces one incomplete {result["required_line_count"]}-edge boundary.'
                    f'{missing_text} Points at selected line endpoints are already accounted for. Review the '
                    'suggested members before choosing the loop.' + caution)
    for item in reversed(observations):
        if item['skill'] == 'propose_edit':
            result = item['result']
            if not result.get('verified'):
                return ('The last proposed edit did not pass LOOM\'s check: ' + str(result.get('error')) +
                        ' No MT file was changed.')
            check = result['verification']
            return (f"{result.get('explanation') or 'A proposed edit'} LOOM compiled, evaluated and indexed it: "
                    f"{len(check['added'])} new, {len(check['changed'])} changed, {len(check['removed'])} removed and "
                    f"{len(check['unchanged'])} unchanged results. Review it below and add it to the MT draft "
                    'if it is what you want. Nothing has been saved.')
    for item in reversed(observations):
        if item['skill'] == 'clarify_geometry' and 'error' not in item['result']:
            return _clarification_reply(item['result'])
    for item in reversed(observations):
        if item['skill'] == 'plan_construction' and 'error' not in item['result']:
            return _construction_reply(item['result'])
    for item in reversed(observations):
        if item['skill'] == 'match_group' and 'error' not in item['result']:
            return _match_reply(item['result'])

    lines = []
    for item in observations:
        result = item['result']
        if 'error' in result:
            lines.append(result['error'])
        elif item['skill'] == 'inspect_model':
            selected = result['selected_symbol']
            detail = f' Selected object: {selected}.' if selected else ''
            lines.append(f'{result["class_name"]} contains {result["object_count"]} geometry objects '
                         f'and {result["binding_count"]} indexed bindings.{detail}')
        elif item['skill'] == 'find_producers':
            lines.append(f'Found {result["method_count"]} methods producing {result["output_type"]}. '
                         'Required geometry input types are traced one level further in the method cards. '
                         'Runtime support is shown for each method; this is not yet an executable plan.')
    return '\n\n'.join(lines) or (
        'Use Inspect model, Find methods, or Find similar groups. '
        'Connect a model in local configuration for open-ended conversation.'
    )
