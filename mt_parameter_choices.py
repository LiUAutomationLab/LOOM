"""Explicit interface constraints on typed method fields in configuration records."""
import re
from mt_source_document import mask,sections,statements


def method_field_interfaces(source):
    annotation=next((b['body'] for b in sections(source) if b['name']=='annotation'),'')
    result=[]
    for statement in statements(annotation):
        match=re.fullmatch(r'\s*parameterChoices\s+(\w+)\.(\w+)\s+implements\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*;',mask(statement))
        if match:
            parameter,field,interface=match.groups()
            result.append(dict(parameter=parameter,field=field,interface=interface))
    return result


def validate_method_fields(definition,configured,catalog):
    from mt_composites import method_class
    for constraint in definition.get('method_field_interfaces',[]):
        value=configured.get(constraint['parameter'])
        if value is None:continue
        for row in value.value if value.type.startswith('List<') else [value]:
            selected=row.value.get(constraint['field'])
            if selected is not None and selected.type.startswith('List<Method<'):
                if len(selected.value)>1:raise ValueError('A method override accepts zero or one class')
                candidates=selected.value
            else:candidates=[selected]
            if any(candidate is None or not candidate.type.startswith('Method<') for candidate in candidates):
                raise ValueError('Interface choices require a typed Method field')
            for selected in candidates:
                name=selected.value.get('method') if isinstance(selected.value,dict) else selected.value
                called=method_class(catalog,name)
                if constraint['interface'] not in called.get('class_features',{}).get('implements',[]):
                    raise ValueError(f"{name} must explicitly implement {constraint['interface']}")
