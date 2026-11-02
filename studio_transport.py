"""Lossless sharing of derived workspace data on the local Studio connection.

This is a transport projection, not an alternative model or evaluation cache.
Ordinary API clients retain the unmodified JSON contract.
"""


def shared_workspace(value):
    if not isinstance(value,dict):return value
    if isinstance(value.get('workspace'),dict):
        value={**value,'workspace':normalize_workspace(value['workspace'])}
    else:value=normalize_workspace(value)
    if not ('wireframe' in value and 'geometry' in value or 'workspace' in value):return value
    seen={};refs=[]

    def encode(item,path):
        if not isinstance(item,(dict,list)):return item
        # Tiny values cost less than a reference path. Track larger records,
        # traces, native meshes and their already shared arrays by identity.
        if len(item)>3:
            previous=seen.get(id(item))
            if previous is not None:
                refs.append([path,previous]);return None
            seen[id(item)]=path
        if isinstance(item,list):return [encode(child,[*path,index]) for index,child in enumerate(item)]
        return {key:encode(child,[*path,key]) for key,child in item.items()}

    return {'mt_transport':'shared-workspace-v1','value':encode(value,[]),'refs':refs}


def normalize_workspace(value):
    geometry=value.get('geometry');wire=value.get('wireframe')
    if isinstance(geometry,dict) and wire is not None and geometry.get('wireframe')==wire:
        return {**value,'geometry':{**geometry,'wireframe':wire}}
    return value
