import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Background, Controls, Handle, MarkerType, MiniMap, Position, ReactFlow, ReactFlowProvider, useEdgesState, useNodesState } from '@xyflow/react';
import { ChevronDown, ChevronRight, CircleDot, ClipboardPaste, Copy, Plus, RefreshCw, SlidersHorizontal, Trash2, Wrench, PackagePlus, X } from 'lucide-react';
import { api, slug } from './model.js';
import { MT_METHOD_DRAG } from './LibraryPanel.jsx';
import { DockTabs, StructureList } from './WorkspaceDock.jsx';
import { extractedClassPosition, nodeBounds } from './extractedClassLayout.js';
import MTBodyGraph from './MTBodyGraph.jsx';
import TypedConfiguration from './TypedConfiguration.jsx';
import CollectionCallEditor from './CollectionCallEditor.jsx';
import { instanceOutputPorts, evaluatedOutputPorts, inputPortOptions, projectedEdgeKey, projectedOutputPort, recordPortConnection, withInputIds, valuePortOptions, bindValuePort, disconnectValuePort, remapValuePorts, withoutValueSources, computeCallsForInstance } from './componentPorts.js';
const INPUT_OBJECT_TYPES = {
  GeometryMember: 'GeometricAssembly',
  Geometry: 'GeometricAssembly',
  GeometryCollection: 'GeometricAssembly',
  SolidCollection: 'GeometricRegion',
  Solid: 'GeometricRegion',
  Surface: 'Surface',
  ClosedProfile: 'Profile',
  Profile: 'Profile',
  SplineCurve: 'Spline',
  Curve: 'Curve',
  Line3D: 'Line',
  Line2D: 'Line',
  Line: 'Line',
  Circle: 'Circle',
  Arc: 'Arc',
  Plane: 'Plane',
  Axis: 'Axis',
  Point3D: 'Point',
  Point: 'Point',
  Direction3D: 'Direction',
  Direction: 'Direction'
};
const INPUT_COMPATIBILITY = {
  GeometryMember: ['GeometricAssembly', 'GeometricRegion', 'CrossSection', 'Profile', 'Surface', 'Curve', 'Line', 'Circle', 'Arc', 'Spline', 'Plane', 'Axis', 'Point', 'Direction'],
  Geometry: ['GeometricAssembly'],
  GeometryCollection: ['GeometricAssembly'],
  SolidCollection: ['GeometricAssembly', 'GeometricRegion'],
  Solid: ['GeometricRegion'],
  Surface: ['Surface'],
  ClosedProfile: ['CrossSection', 'Profile'],
  Profile: ['CrossSection', 'Profile'],
  SplineCurve: ['Spline', 'Curve'],
  Curve: ['Curve', 'Line', 'Circle', 'Arc', 'Spline'],
  Line3D: ['Line'],
  Line2D: ['Line'],
  Line: ['Line'],
  Circle: ['Circle'],
  Arc: ['Arc'],
  Plane: ['Plane'],
  Axis: ['Axis'],
  Point3D: ['Point'],
  Point: ['Point'],
  Direction3D: ['Direction'],
  Direction: ['Direction']
};
const VALUE_COMPATIBILITY = {
  Length: ['Length'],
  Angle: ['Angle'],
  Ratio: ['Ratio'],
  Integer: ['Integer'],
  Boolean: ['Boolean'],
  Real: ['Real', 'Integer', 'Ratio']
};
const SEMANTIC_ROLE_OPTIONS = ['StartSection', 'EndSection', 'LowerSection', 'UpperSection', 'RootSection', 'TipSection', 'ForwardSection', 'AftSection', 'BoundaryGuideA', 'BoundaryGuideB', 'LeadingGuide', 'TrailingGuide', 'PortBoundary', 'StarboardBoundary', 'AnchoredStartPoint', 'DrivenEndPoint'];
function refreshParameterStatuses(recipe) {
  const bound = new Set((recipe.value_bindings || []).filter(item => item.status === 'Bound').flatMap(item => item.parameter_ids || [item.parameter_id]));
  return {
    ...recipe,
    parameters: (recipe.parameters || []).map(item => ({
      ...item,
      status: bound.has(item.id) ? 'Bound' : 'Unbound'
    })),
    unresolved_parameters: (recipe.parameters || []).filter(item => !bound.has(item.id)).map(item => item.id)
  };
}
function RecipeNode({
  data,
  selected
}) {
  const method = data.kind === 'method';
  const constructed = method || data.constructed;
  const parameter = data.kind === 'parameter';
  return <div data-instance-id={data.instanceId || ''} className={'recipe-node ' + data.kind + (constructed && !method ? ' constructed' : '') + (selected ? ' selected' : '')}>
      {!constructed && !parameter && <Handle id="object-input" type="target" position={Position.Left} />}
      <div className="node-type">
        {data.hidePrimaryOutput ? 'MT component' : method ? 'MT method' : parameter ? 'Design parameter' : constructed ? 'MT method · ' + data.type : data.type}
      </div>
      <div className="node-label">{constructed && !method ? data.methodName : data.label}</div>
      {data.hidePrimaryOutput && <div className="node-meta">{data.label}</div>}
      {data.runtimeStatus && <div className="node-runtime-status">{data.runtimeStatus}</div>}
      {data.onToggleExpand && <button className="component-expand nodrag" title={data.expanded ? 'Collapse ' + data.label : 'Expand ' + data.label} aria-pressed={data.expanded} onClick={event => { event.stopPropagation(); data.onToggleExpand(); }}>{data.expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}Internals</button>}
      {(!constructed || method || data.meta && data.meta !== data.methodName) && <div className="node-meta">{data.meta}</div>}
      {constructed && data.slots.map(slot => <div className="node-port-row" key={slot.name}>
          <Handle id={'input:' + slot.name} type="target" position={Position.Left} className="typed-handle input-handle" />
          <span>{slot.name}</span>
          <small>{slot.type} [{slot.count}/{slot.maximum ?? '*'}]</small>
        </div>)}
      {constructed && data.valueSlots.map(slot => <div className="node-port-row value-port-row" key={'value-' + slot.name}>
          <Handle id={'value:' + slot.name} type="target" position={Position.Left} className="typed-handle value-input-handle" />
          <span>{slot.name}</span>
          <small>{slot.type}{slot.bound ? ' · bound' : ''}</small>
        </div>)}
      {(data.perItemPorts || []).map(port => <div className="node-port-row" key={'item-' + port.name}>
        <span>{port.name}</span><small>{port.type} · per item</small>
      </div>)}
      {constructed && !method && !data.hidePrimaryOutput && <div className="node-port-row output-port-row main-output-row">
        <span>{data.primaryOutput?.name || data.label}</span><small>{data.primaryOutput?.type || data.type}</small>
        <Handle id="object-output" type="source" position={Position.Right} className="typed-handle output-handle" />
      </div>}
      {(data.outputPorts || []).map(port => <div className="node-port-row output-port-row" data-port-id={port.name} key={port.name} title={`${port.name}: ${port.type} · ${port.evaluated ? 'valid' : port.objectId || port.typed ? 'bound' : 'unresolved'}`}>
        <span>{port.name}</span><small>{port.type}{port.unit ? ` ${port.unit}` : ''}{Array.isArray(port.result) ? ` · ${port.result.length} ordered` : typeof port.result === 'number' ? ` · ${port.result}` : port.evaluated ? ` · ${port.result?.kind || 'valid'}` : ''}</small>
        <Handle id={'export:' + port.name} type="source" position={Position.Right} className="typed-handle output-handle" />
      </div>)}
      {(method || parameter || !constructed) && <Handle id={method ? 'method-output' : parameter ? 'parameter-output' : 'object-output'} type="source" position={Position.Right} className={method || parameter ? 'typed-handle output-handle' : ''} />}
    </div>;
}
const nodeTypes = {
  recipe: RecipeNode
};
function freshId(base, used) {
  const stem = slug(base);
  let result = stem;
  let index = 2;
  while (used.has(result)) result = stem + '_' + index++;
  used.add(result);
  return result;
}
function methodSignature(method) {
  return method?.method_signature || null;
}
const POINT_ROLE_ORDER = ['leading', 'upper', 'trailing', 'lower', 'start', 'end', 'base', 'top'];
const LINE_ROLE_ORDER = ['leading_to_upper', 'upper_to_trailing', 'trailing_to_lower', 'lower_to_leading', 'chord', 'leading_rail', 'upper_rail', 'trailing_rail', 'lower_rail'];
function roleRank(identifier, order) {
  const value = String(identifier || '').toLowerCase();
  const found = order.findIndex(role => value.includes(role));
  return found === -1 ? order.length : found;
}
function sectionRank(identifier) {
  const value = String(identifier || '').toLowerCase();
  const section = value.match(/(?:^|_)sec(?:tion)?_?(\d+)/);
  if (section) return Number(section[1]) - 1;
  const segment = value.match(/(?:^|_)seg(?:ment)?_?(\d+)/);
  if (segment) return 8 + Number(segment[1]);
  return 20;
}
function sourceSeedRank(identifier, index) {
  const value = String(identifier || '').toLowerCase();
  return sectionRank(value) * 12 + roleRank(value, LINE_ROLE_ORDER) + index / 1000;
}
function computeRecipeLayout(recipe) {
  if (!recipe) return {};
  const positions = {};
  if (recipe.source_seed?.mode === 'PointLineWireframe') {
    const pointObjects = recipe.objects.filter(item => item.type === 'Point');
    const lineObjects = recipe.objects.filter(item => item.type === 'Line');
    (recipe.parameters || []).forEach((item, index) => {
      positions[item.id] = {
        x: -1000,
        y: 80 + index * 130
      };
    });
    pointObjects.forEach((item, index) => {
      positions[item.id] = {
        x: -250,
        y: 80 + index * 230
      };
      if (item.producer_method_instance_id) {
        positions[item.producer_method_instance_id] = {
          x: -650,
          y: 80 + index * 230
        };
      }
    });
    lineObjects.forEach((item, index) => {
      positions[item.id] = {
        x: 510,
        y: 80 + index * 180
      };
      if (item.producer_method_instance_id) {
        positions[item.producer_method_instance_id] = {
          x: 170,
          y: 80 + index * 180
        };
      }
    });
    const descriptiveY = 180 + Math.max(pointObjects.length * 230, lineObjects.length * 180);
    recipe.objects.filter(item => item.type !== 'Point' && item.type !== 'Line').forEach((item, index) => {
      positions[item.id] = {
        x: -250 + index % 3 * 380,
        y: descriptiveY + Math.floor(index / 3) * 140
      };
    });
    return positions;
  }
  const methods = [...(recipe.methods || [])].sort((a, b) => sourceSeedRank(a.output_object_id || a.id, 0) - sourceSeedRank(b.output_object_id || b.id, 0));
  const methodY = new Map(methods.map((item, index) => [item.id, 80 + index * 112]));
  const outputY = new Map(methods.map((item, index) => [item.output_object_id, 80 + index * 112]));
  (recipe.parameters || []).forEach((item, index) => {
    positions[item.id] = {
      x: -360,
      y: 80 + index * 112
    };
  });
  const pointObjects = (recipe.objects || []).filter(item => item.type === 'Point');
  pointObjects.forEach((item, index) => {
    const section = sectionRank(item.id);
    const role = roleRank(item.id, POINT_ROLE_ORDER);
    if (section < 20 && role < POINT_ROLE_ORDER.length) {
      positions[item.id] = {
        x: 60 + section * 190,
        y: 80 + role * 86
      };
    } else {
      positions[item.id] = {
        x: 60 + index % 4 * 180,
        y: 80 + Math.floor(index / 4) * 96
      };
    }
  });
  let existingIndex = 0;
  let goalIndex = 0;
  (recipe.objects || []).forEach(item => {
    if (positions[item.id]) return;
    const y = outputY.get(item.id);
    if (item.origin === 'Goal' || item.required) {
      positions[item.id] = {
        x: 980,
        y: y ?? 80 + goalIndex * 112
      };
      goalIndex += 1;
    } else {
      positions[item.id] = {
        x: 70 + existingIndex % 3 * 220,
        y: 520 + Math.floor(existingIndex / 3) * 112
      };
      existingIndex += 1;
    }
  });
  methods.forEach(item => {
    positions[item.id] = {
      x: 650,
      y: methodY.get(item.id) ?? 80
    };
  });
  return positions;
}
function detachMethod(recipe, methodId) {
  if (!recipe.methods.some(item => item.id === methodId)) return recipe;
  return refreshParameterStatuses({
    ...recipe,
    objects: recipe.objects.map(item => item.producer_method_instance_id === methodId ? {
      ...item,
      producer_method_instance_id: null
    } : item),
    methods: recipe.methods.filter(item => item.id !== methodId).map(item => withoutValueSources(item, new Set([methodId]))),
    value_bindings: (recipe.value_bindings || []).filter(item => item.method_instance_id !== methodId)
  });
}
function removeMethodTree(recipe, rootMethodId) {
  const methods = new Map(recipe.methods.map(item => [item.id, item]));
  const objects = new Map(recipe.objects.map(item => [item.id, item]));
  const removeMethods = new Set();
  const removeObjects = new Set();
  const walk = methodId => {
    if (!methodId || removeMethods.has(methodId)) return;
    const instance = methods.get(methodId);
    if (!instance) return;
    removeMethods.add(methodId);
    const group = recipe.composites?.find(item => item.method_instance_id === methodId);
    if (group) {
      group.member_method_ids.forEach(id => removeMethods.add(id));
      group.member_object_ids.forEach(id => removeObjects.add(id));
    }
    Object.values(instance.inputs || {}).flat().forEach(objectId => {
      const object = objects.get(objectId);
      if (object?.origin === 'Generated') {
        walk(object.producer_method_instance_id);
        removeObjects.add(objectId);
      }
    });
  };
  walk(rootMethodId);
  return refreshParameterStatuses({
    ...recipe,
    objects: recipe.objects.filter(item => !removeObjects.has(item.id)).map(item => removeMethods.has(item.producer_method_instance_id) ? {
      ...item,
      producer_method_instance_id: null
    } : item),
    methods: recipe.methods.filter(item => !removeMethods.has(item.id)).map(item => ({
      ...withoutValueSources(item, removeMethods),
      inputs: Object.fromEntries(Object.entries(item.inputs || {}).map(([port, ids]) => [port, ids.filter(id => !removeObjects.has(id))]))
    })),
    composites: (recipe.composites || []).filter(item => !removeMethods.has(item.method_instance_id)),
    value_bindings: (recipe.value_bindings || []).filter(item => !removeMethods.has(item.method_instance_id))
  });
}
function hasMethodCycle(recipe) {
  const producerByObject = new Map(recipe.objects.filter(item => item.producer_method_instance_id).map(item => [item.id, item.producer_method_instance_id]));
  const graph = new Map(recipe.methods.map(method => [method.id, new Set([
    ...Object.values(method.inputs || {}).flat().map(objectId => producerByObject.get(objectId)),
    ...Object.values(method.value_port_bindings || {}).map(endpoint => endpoint.instance_id),
    ...Object.values(method.input_port_bindings || {}).flat().map(endpoint => endpoint?.instance_id)
  ].filter(Boolean))]));
  const visiting = new Set();
  const visited = new Set();
  const visit = methodId => {
    if (visiting.has(methodId)) return true;
    if (visited.has(methodId)) return false;
    visiting.add(methodId);
    if ([...(graph.get(methodId) || [])].some(visit)) return true;
    visiting.delete(methodId);
    visited.add(methodId);
    return false;
  };
  return [...graph.keys()].some(visit);
}
function connectionResult(connection, recipe, catalog) {
  if (!recipe || !catalog || !connection.source || !connection.target) {
    return {
      problem: 'The connector is incomplete.'
    };
  }
  const objects = new Map(recipe.objects.map(item => [item.id, item]));
  const instances = new Map(recipe.methods.map(item => [item.id, item]));
  const catalogMethods = new Map(catalog.methods.map(item => [item.id, item]));
  const targetProducer = objects.get(connection.target)?.producer_method_instance_id;
  if (targetProducer && /^(input|value):/.test(connection.targetHandle || '')) connection = {
    ...connection,
    target: targetProducer
  };
  if (String(connection.sourceHandle || '').startsWith('export:') && String(connection.targetHandle || '').startsWith('value:')) {
    const sourceId = objects.get(connection.source)?.producer_method_instance_id || connection.source;
    return bindValuePort(recipe, catalog, connection.target, connection.targetHandle.slice(6),
      { instance_id: sourceId, port_id: connection.sourceHandle.slice(7) });
  }
  let sourceEndpoint = null;
  if (String(connection.sourceHandle || '').startsWith('export:')) {
    const group = recipe.composites?.find(row => row.output_object_id === connection.source);
    const child = group?.exposed_ports?.[connection.sourceHandle.slice(7)];
    if (!child) return {
      problem: 'The class output port is unavailable.'
    };
    sourceEndpoint = { instance_id: group.method_instance_id, port_id: connection.sourceHandle.slice(7), object_id: child };
    connection = {
      ...connection,
      source: child,
      sourceHandle: 'object-output'
    };
  }
  const sourceObject = objects.get(connection.source);
  const sourceParameter = (recipe.parameters || []).find(item => item.id === connection.source);
  const targetMethod = instances.get(connection.target);
  if (sourceParameter && targetMethod && connection.sourceHandle === 'parameter-output' && String(connection.targetHandle || '').startsWith('value:')) {
    const valuePort = connection.targetHandle.slice('value:'.length);
    const method = catalogMethods.get(targetMethod.method_id);
    const slot = methodSignature(method)?.value_inputs.find(item => item.name === valuePort);
    if (!slot) {
      return {
        problem: (method?.mt_name || targetMethod.method_id) + ' has no ' + valuePort + ' value port.'
      };
    }
    const accepted = VALUE_COMPATIBILITY[slot.type] || [slot.type];
    if (!accepted.includes(sourceParameter.type)) {
      return {
        problem: sourceParameter.type + ' cannot bind to ' + slot.type + ' value ' + valuePort + '.'
      };
    }
    const existing = (recipe.value_bindings || []).find(item => item.method_instance_id === targetMethod.id && item.value_port === valuePort);
    if (existing) {
      return {
        problem: targetMethod.id + '.' + valuePort + ' is already bound.'
      };
    }
    const used = new Set((recipe.value_bindings || []).map(item => item.id));
    const bindingId = freshId(sourceParameter.id + '__' + targetMethod.id + '__' + valuePort, used);
    return {
      recipe: refreshParameterStatuses({
        ...recipe,
        value_bindings: [...(recipe.value_bindings || []), {
          id: bindingId,
          parameter_id: sourceParameter.id,
          method_instance_id: targetMethod.id,
          value_port: valuePort,
          expression: sourceParameter.id,
          status: 'Bound',
          source: 'User'
        }],
        methods: recipe.methods.map(item => item.id === targetMethod.id ? {
          ...item,
          values: {
            ...(item.values || {}),
            [valuePort]: sourceParameter.id
          }
        } : item)
      })
    };
  }
  if (sourceObject && targetMethod && connection.sourceHandle === 'object-output' && String(connection.targetHandle || '').startsWith('input:')) {
    const slotName = connection.targetHandle.slice('input:'.length);
    const method = catalogMethods.get(targetMethod.method_id);
    const slot = methodSignature(method)?.geometry_inputs.find(item => item.name === slotName);
    if (!slot) return {
      problem: (method?.mt_name || targetMethod.method_id) + ' has no ' + slotName + ' input port.'
    };
    const accepted = INPUT_COMPATIBILITY[slot.type] || [slot.type];
    if (!accepted.includes(sourceObject.type)) {
      return {
        problem: sourceObject.type + ' cannot connect to ' + slot.type + ' input ' + slotName + '.'
      };
    }
    const current = targetMethod.inputs[slotName] || [];
    if (current.includes(sourceObject.id)) {
      return {
        problem: sourceObject.label + ' is already connected to ' + slotName + '.'
      };
    }
    if (slot.maximum !== null && current.length >= slot.maximum) {
      return {
        problem: slotName + ' accepts at most ' + slot.maximum + ' object(s).'
      };
    }
    const next = {
      ...recipe,
      methods: recipe.methods.map(item => item.id === targetMethod.id ? {
        ...item,
        inputs: {
          ...item.inputs,
          [slotName]: [...current, sourceObject.id]
        }
      } : item)
    };
    const connected = recordPortConnection(next, connection, sourceEndpoint);
    if (hasMethodCycle(connected)) return {
      problem: 'That connector would create a cyclic method dependency.'
    };
    return {
      recipe: connected
    };
  }
  const sourceMethod = instances.get(connection.source);
  const targetObject = objects.get(connection.target);
  if (sourceMethod && targetObject && connection.sourceHandle === 'method-output' && connection.targetHandle === 'object-input') {
    const method = catalogMethods.get(sourceMethod.method_id);
    if (!method?.kg1_types?.includes(targetObject.type)) {
      return {
        problem: (method?.mt_name || sourceMethod.method_id) + ' cannot produce ' + targetObject.type + '.'
      };
    }
    if (targetObject.producer_method_instance_id && targetObject.producer_method_instance_id !== sourceMethod.id) {
      return {
        problem: targetObject.label + ' already has a producing method.'
      };
    }
    const next = {
      ...recipe,
      objects: recipe.objects.map(item => {
        if (item.producer_method_instance_id === sourceMethod.id && item.id !== targetObject.id) {
          return {
            ...item,
            producer_method_instance_id: null
          };
        }
        return item.id === targetObject.id ? {
          ...item,
          producer_method_instance_id: sourceMethod.id
        } : item;
      }),
      methods: recipe.methods.map(item => item.id === sourceMethod.id ? {
        ...item,
        output_object_id: targetObject.id
      } : item)
    };
    if (hasMethodCycle(next)) return {
      problem: 'That connector would create a cyclic method dependency.'
    };
    return {
      recipe: next
    };
  }
  return {
    problem: 'Connect geometry to a compatible method port, a parameter to a typed value port, or a method output to an object.'
  };
}
function graphEdges(recipe) {
  const result = [];
  recipe.methods.forEach(instance => {
    Object.entries(instance.inputs || {}).forEach(([slot, objectIds]) => {
      objectIds.forEach((objectId, index) => result.push({
        id: 'input:' + instance.id + ':' + slot + ':' + objectId,
        source: objectId,
        sourceHandle: 'object-output',
        target: instance.id,
        targetHandle: 'input:' + slot,
        label: slot,
        markerEnd: {
          type: MarkerType.ArrowClosed
        },
        className: 'recipe-input-edge',
        data: {
          kind: 'input',
          methodId: instance.id,
          slot,
          objectId,
          sourceEndpoint: instance.input_port_bindings?.[slot]?.[index] || null
        }
      }));
    });
    if (instance.output_object_id) {
      result.push({
        id: 'output:' + instance.id + ':' + instance.output_object_id,
        source: instance.id,
        sourceHandle: 'method-output',
        target: instance.output_object_id,
        targetHandle: 'object-input',
        label: 'output',
        markerEnd: {
          type: MarkerType.ArrowClosed
        },
        className: 'recipe-output-edge',
        data: {
          kind: 'output',
          methodId: instance.id,
          objectId: instance.output_object_id
        }
      });
    }
  });
  recipe.methods.forEach(instance => Object.entries(instance.value_port_bindings || {}).forEach(([slot, endpoint]) => result.push({
    id: `value-port:${instance.id}:${slot}`, source: endpoint.instance_id, sourceHandle: 'export:' + endpoint.port_id,
    target: instance.id, targetHandle: 'value:' + slot, label: slot + ' · strict',
    markerEnd: { type: MarkerType.ArrowClosed }, className: 'recipe-value-edge',
    data: { kind: 'value-port', methodId: instance.id, slot, sourceEndpoint: endpoint }
  })));
  (recipe.value_bindings || []).forEach(binding => {
    (binding.parameter_ids || [binding.parameter_id]).forEach(parameterId => result.push({
      id: 'value:' + binding.id + ':' + parameterId,
      source: parameterId,
      sourceHandle: 'parameter-output',
      target: binding.method_instance_id,
      targetHandle: 'value:' + binding.value_port,
      label: binding.value_port,
      markerEnd: {
        type: MarkerType.ArrowClosed
      },
      className: 'recipe-value-edge',
      data: {
        kind: 'value',
        bindingId: binding.id
      }
    }));
  });
  recipe.methods.filter(item => item.composite_parent && Object.keys(item.values || {}).length).forEach(item => {
    result.push({
      id: 'composite:' + item.id,
      source: item.composite_parent,
      sourceHandle: 'method-output',
      target: item.id,
      targetHandle: 'value:' + Object.keys(item.values)[0],
      selectable: false,
      className: 'recipe-composite-edge',
      data: {
        kind: 'composite'
      }
    });
  });
  return result;
}
function inputDisplay(method, slot, value) {
  if (Array.isArray(value)) return '[' + value.join(', ') + ']';
  return method?.composite && slot?.type === 'Length' && /^-?\d+(?:\.\d+)?$/.test(String(value)) ? String(Number(value) * 1000) : value ?? '';
}
function inputValue(method, slot, value) {
  if (slot?.type.startsWith('List<')) {
    try { const parsed = JSON.parse(value); if (Array.isArray(parsed)) return parsed; } catch { /* MT expressions are validated by the compiler. */ }
  }
  return method?.composite && slot?.type === 'Length' && /^-?\d+(?:\.\d+)?$/.test(value) ? String(Number(value) / 1000) : value;
}
function editableTarget(target) {
  const tag = target?.tagName?.toLowerCase();
  return target?.isContentEditable || ['input', 'textarea', 'select'].includes(tag);
}
function NodeModeller({
  designId,
  componentId,
  setNotice,
  setProblems,
  onRecipeChange,
  initialRecipePreview,
  rightPanel = 'inspector',
  onRightPanelChange,
  onDockPopout,
  onPanelPopout,
  detachedPanels,
  dockTarget,
  productPanel,
  geometryRevision,
  geometryParameters = [],
  onParameterChange,
  onParameterEdit,
  geometry,
  workspacePreview = null,
  initialPreviewLayout = {},
  onPreviewLayoutChange,
  sourcePanel,
  selectedObjectId = null,
  focusRequest = null,
  onObjectSelect,
  reviewSelectedObjectIds = [],
  modelEpoch = 0,
  editingLocked = false,
  extractionBlocked = false,
  workingSource = '',
  onExtractionSaved,
  onSourceEdit,
  bodyEditingLocked = false,
  onOpenMTDefinition,
}) {
  const definitionOnly = Boolean(workspacePreview?.definition_only);
  const classOutputs = workspacePreview?.entry?.method_signature?.outputs || [];
  const [recipe, setRecipe] = useState(null);
  const [collectionEditor, setCollectionEditor] = useState(null);
  const [catalog, setCatalog] = useState(null);
  const [selectedId, setSelectedId] = useState(selectedObjectId);
  const [inspectedOutput, setInspectedOutput] = useState(null);
  const [catalogOpen, setCatalogOpen] = useState(false);
  const [overviewOpen, setOverviewOpen] = useState(false);
  const [sourceOpen, setSourceOpen] = useState(false);
  const [view, setView] = useState('nodes');
  const [focusId, setFocusId] = useState('');
  const [expandedGroups, setExpandedGroups] = useState(() => new Set());
  const showInternals = expandedGroups.size > 0;
  const setShowInternals = value => setExpandedGroups(current => {
    const id = focusId || selectedObjectId;
    if (!value) return new Set();
    return id ? new Set([...current, id]) : current;
  });
  const toggleGroup = useCallback(id => setExpandedGroups(current => {
    const next = new Set(current);
    if (next.has(id)) next.delete(id); else next.add(id);
    return next;
  }), []);
  const flowRef = useRef(null);
  const [busy, setBusy] = useState(false);
  const [layoutState, setLayoutState] = useState({
    scope: '',
    positions: {}
  });
  const [viewPositions, setViewPositions] = useState({
    scope: '',
    positions: {}
  });
  const [selection, setSelection] = useState({
    nodeIds: [],
    edgeIds: []
  });
  const [contextMenu, setContextMenu] = useState(null),
    [extractOpen, setExtractOpen] = useState(false),
    [className, setClassName] = useState('');
  const skipLocalSelection = useRef(null);
  useEffect(() => {
    const escape = event => {
      if (event.key === 'Escape') {
        setContextMenu(null);
        setExtractOpen(false);
      }
    };
    window.addEventListener('keydown', escape);
    return () => window.removeEventListener('keydown', escape);
  }, []);
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const nodesRef = useRef([]);
  const edgesRef = useRef([]);
  const nodeScopeRef = useRef('');
  const pendingPositionsRef = useRef({});
  const pendingSelectionRef = useRef(new Set());
  const dragStartPositionsRef = useRef(new Map());
  const clipboardRef = useRef(null);
  const pasteCountRef = useRef(0);
  const loadRequestRef = useRef(0);
  const selectionRef = useRef({
    nodeIds: [],
    edgeIds: []
  });
  const activeEdgeRef = useRef(null);
  const previewRef = useRef(initialRecipePreview);
  const previewLayoutRef = useRef(initialPreviewLayout);
  useEffect(() => {
    previewRef.current = initialRecipePreview;
  }, [initialRecipePreview]);
  useEffect(() => {
    if (modelEpoch && initialRecipePreview?.designId === designId) setRecipe(initialRecipePreview.recipe);
  }, [modelEpoch]);
  useEffect(() => {
    if (!onObjectSelect) return;
    if (skipLocalSelection.current === selectedObjectId) {
      skipLocalSelection.current = null;
      return;
    }
    if (!selectedObjectId) {
      setSelectedId(null);
      return;
    }
    if (![...(recipe?.objects || []), ...(recipe?.parameters || [])].some(row => row.id === selectedObjectId)) {
      const generated = ['points','edges','curves','meshes'].flatMap(kind=>geometry?.wireframe?.[kind] || []).find(row => row.id === selectedObjectId);
      const producer = recipe?.methods.find(row => row.id === generated?.provenance?.producer_method_instance_id);
      if (!producer) return;
      const group = recipe.composites?.find(row => row.member_method_ids.includes(producer.id));
      const nodeId = group?.output_object_id || producer.output_object_id;
      setSelectedId(producer.output_object_id);
      setInspectedOutput({ instanceId: producer.id, port: generated.provenance.output_port });
      if (group) setExpandedGroups(current => new Set([...current, group.output_object_id]));
      setFocusId(nodeId);
      return;
    }
    setSelectedId(selectedObjectId);
    const group = recipe.composites?.find(row => row.member_object_ids.includes(selectedObjectId));
    if (group) {
      setFocusId(group.output_object_id);
      setExpandedGroups(current => new Set([...current, group.output_object_id]));
    }
    setNodes(current => current.map(row => ({
      ...row,
      selected: row.id === selectedObjectId
    })));
  }, [selectedObjectId, recipe?.objects, onObjectSelect, geometry]);
  useEffect(() => {
    if (focusRequest?.id && recipe?.objects.some(row => row.id === focusRequest.id)) setFocusId(focusRequest.id);
  }, [focusRequest?.id, focusRequest?.key, recipe?.objects]);
  useEffect(() => {
    previewLayoutRef.current = initialPreviewLayout;
  }, [initialPreviewLayout]);
  useEffect(() => {
    if (!modelEpoch) return;
    const defaults = computeRecipeLayout(initialRecipePreview?.recipe || workspacePreview.recipe);
    setNodes(current => current.map(node => ({
      ...node,
      position: initialPreviewLayout[node.id] || defaults[node.id] || node.position
    })));
    setLayoutState({
      scope: 'library:' + workspacePreview.entry.source_path,
      positions: initialPreviewLayout
    });
    setViewPositions({
      scope: 'library:' + workspacePreview.entry.source_path,
      positions: {}
    });
  }, [modelEpoch]);
  useEffect(() => {
    if (recipe) onRecipeChange?.({
      designId,
      recipe
    });
  }, [designId, recipe, onRecipeChange]);
  useEffect(() => {
    const values = new Map(geometryParameters.map(item => [item.id, item.default_value]));
    setRecipe(current => current && current.goal_revision_id === geometryRevision && current.parameters.some(item => values.has(item.id) && item.default_value !== values.get(item.id)) ? {
      ...current,
      parameters: current.parameters.map(item => values.has(item.id) ? {
        ...item,
        default_value: values.get(item.id)
      } : item)
    } : current);
  }, [geometryParameters, geometryRevision]);
  useEffect(() => {
    nodesRef.current = nodes;
  }, [nodes]);
  useEffect(() => {
    edgesRef.current = edges;
  }, [edges]);
  const ownerId = componentId;
  const layoutKey = 'library:' + workspacePreview.entry.source_path;
  const load = useCallback(() => {
    const preview = previewRef.current;
    setRecipe(preview?.designId === designId ? preview.recipe : workspacePreview.recipe);
    setCatalog(workspacePreview.catalog);
    setLayoutState({
      scope: layoutKey,
      positions: previewLayoutRef.current
    });
    if (nodeScopeRef.current !== layoutKey) setFocusId('');
  }, [layoutKey, designId, workspacePreview]);
  useEffect(() => {
    loadRequestRef.current += 1;
    pendingPositionsRef.current = {};
    pendingSelectionRef.current = new Set();
    dragStartPositionsRef.current = new Map();
    nodeScopeRef.current = '';
    setRecipe(null);
    setSelectedId(null);
    setExpandedGroups(new Set());
    setNodes([]);
    setEdges([]);
    selectionRef.current = {
      nodeIds: [],
      edgeIds: []
    };
    activeEdgeRef.current = null;
    setSelection({
      nodeIds: [],
      edgeIds: []
    });
    setLayoutState({
      scope: layoutKey,
      positions: {}
    });
    setViewPositions({
      scope: layoutKey,
      positions: {}
    });
  }, [layoutKey, setEdges, setNodes]);
  useEffect(() => {
    load();
  }, [load, geometryRevision]);
  useEffect(() => {
    if (!recipe || !catalog) {
      setNodes([]);
      setEdges([]);
      return;
    }
    const methodMap = new Map(catalog.methods.map(item => [item.id, item]));
    const pendingPositions = pendingPositionsRef.current;
    const pendingSelection = pendingSelectionRef.current;
    const layoutPositions = computeRecipeLayout(recipe);
    setNodes(current => {
      const sameScope = nodeScopeRef.current === layoutKey;
      const currentById = new Map(sameScope ? current.map(item => [item.id, item]) : []);
      const saved = layoutState.scope === layoutKey ? layoutState.positions : {};
      const positioned = (id, fallback) => pendingPositions[id] || currentById.get(id)?.position || saved[id] || fallback;
      const objectNodes = recipe.objects.map((item, index) => ({
        id: item.id,
        type: 'recipe',
        className: reviewSelectedObjectIds.includes(item.id) ? 'recipe-review-selected' : '',
        position: positioned(item.id, {
          x: layoutPositions[item.id]?.x ?? (item.origin === 'Goal' ? 780 : 80 + index % 3 * 245),
          y: layoutPositions[item.id]?.y ?? 70 + Math.floor(index / 3) * 145
        }),
        selected: pendingSelection.size ? pendingSelection.has(item.id) : item.id === selectedObjectId || Boolean(currentById.get(item.id)?.selected),
        data: {
          kind: 'object',
          type: item.type,
          label: item.label,
          meta: item.class_name || (definitionOnly ? 'MT definition' : item.origin === 'Goal' ? 'Declared object' : item.origin === 'Existing' ? 'Provided object' : 'Method input')
        }
      }));
      const parameterNodes = (recipe.parameters || []).map((item, index) => ({
        id: item.id,
        type: 'recipe',
        position: positioned(item.id, {
          x: layoutPositions[item.id]?.x ?? -420,
          y: layoutPositions[item.id]?.y ?? 70 + index * 120
        }),
        selected: pendingSelection.size ? pendingSelection.has(item.id) : item.id === selectedObjectId || Boolean(currentById.get(item.id)?.selected),
        data: {
          kind: 'parameter',
          type: item.type,
          label: item.label,
          meta: item.status + ' · ' + item.default_value + (item.unit ? ' ' + item.unit : '')
        }
      }));
      const methodNodes = recipe.methods.map((item, index) => {
        const method = methodMap.get(item.method_id);
        const signature = methodSignature(method);
        const boundPorts = new Set((recipe.value_bindings || []).filter(binding => binding.method_instance_id === item.id).map(binding => binding.value_port));
        return {
          id: item.id,
          type: 'recipe',
          position: positioned(item.id, {
            x: layoutPositions[item.id]?.x ?? 500,
            y: layoutPositions[item.id]?.y ?? 75 + index * 165
          }),
          selected: pendingSelection.size ? pendingSelection.has(item.id) : Boolean(currentById.get(item.id)?.selected),
          data: {
            kind: 'method',
            label: method?.mt_name || item.method_id,
            meta: method?.operation || 'Method',
            slots: (signature?.geometry_inputs || []).map(slot => ({
              ...slot,
              count: (item.inputs[slot.name] || []).length
            })),
            valueSlots: (signature?.value_inputs || []).map(slot => ({
              ...slot,
              bound: boundPorts.has(slot.name)
            }))
          }
        };
      });
      nodeScopeRef.current = layoutKey;
      return [...parameterNodes, ...objectNodes, ...methodNodes];
    });
    setEdges(current => {
      const selected = new Set(current.filter(item => item.selected).map(item => item.id));
      const definitionEdges = definitionOnly ? recipe.objects.filter(item => item.class_name).map(item => ({
        id: 'definition:' + item.id,
        source: 'definition_root',
        target: item.id,
        sourceHandle: 'object-output',
        targetHandle: 'object-input',
        label: 'module',
        selectable: false
      })) : [];
      return [...graphEdges(recipe), ...definitionEdges].map(item => ({
        ...item,
        selected: selected.has(item.id)
      }));
    });
    pendingPositionsRef.current = {};
    pendingSelectionRef.current = new Set();
  }, [recipe, catalog, layoutKey, layoutState, setEdges, setNodes, definitionOnly, reviewSelectedObjectIds]);
  const persistLayout = useCallback(async (positions, replace = false) => {
    const changed = Object.fromEntries(positions.map(item => [item.node_id, {
      x: item.x,
      y: item.y
    }]));
    setLayoutState(current => ({
      scope: layoutKey,
      positions: replace ? changed : {
        ...(current.scope === layoutKey ? current.positions : {}),
        ...changed
      }
    }));
    onPreviewLayoutChange?.(changed, replace);
    return;
  }, [layoutKey, workspacePreview, onPreviewLayoutChange]);
  const selectedObject = recipe?.objects.find(item => item.id === selectedId) || null;
  const selectedParameter = recipe?.parameters?.find(item => item.id === selectedId) || null;
  const selectedRoles = selectedObject ? (recipe?.semantic_roles || []).filter(item => item.object_id === selectedObject.id) : [];
  const selectedInstance = selectedObject?.producer_method_instance_id ? recipe.methods.find(item => item.id === selectedObject.producer_method_instance_id) : null;
  const selectedMethod = selectedInstance ? catalog?.methods.find(item => item.id === selectedInstance.method_id) : null;
  const selectedMultiOutput = Boolean(methodSignature(selectedMethod)?.output?.internal);
  const compatibleMethods = selectedObject ? (catalog?.methods || []).filter(item => item.selectable && !item.generic && !item.compiler_generated && methodSignature(item) && item.kg1_types.includes(selectedObject.type)
    && (!selectedMultiOutput || item.id === selectedMethod.id)) : [];
  const chooseMethod = (method, target = selectedObject, position = null, current = recipe) => {
    if (editingLocked) return;
    if (!target || !current) return;
    if (!method.kg1_types.includes(target.type)) {
      setProblems([`${method.mt_name} cannot produce ${target.type}.`]);
      return;
    }
    const base = target.producer_method_instance_id ? removeMethodTree(current, target.producer_method_instance_id) : current;
    const used = new Set([...base.objects.map(item => item.id), ...base.methods.map(item => item.id)]);
    const instanceId = freshId(target.id + '_' + method.mt_name, used);
    const signature = methodSignature(method);
    const newObjects = [];
    const inputs = {};
    signature.geometry_inputs.forEach(slot => {
      inputs[slot.name] = [];
      for (let index = 0; index < slot.minimum; index += 1) {
        const objectId = freshId(target.id + '_' + slot.name + '_' + (index + 1), used);
        inputs[slot.name].push(objectId);
        newObjects.push({
          id: objectId,
          type: INPUT_OBJECT_TYPES[slot.type] || slot.type,
          label: slot.name + ' ' + (index + 1),
          origin: 'Generated',
          required: false,
          producer_method_instance_id: null
        });
      }
    });
    const outputPosition = position || nodesRef.current.find(item => item.id === target.id)?.position || {
      x: 780,
      y: 90
    };
    if (position) pendingPositionsRef.current[target.id] = position;
    pendingPositionsRef.current[instanceId] = {
      x: outputPosition.x - 265,
      y: outputPosition.y
    };
    const total = newObjects.length;
    newObjects.forEach((item, index) => {
      pendingPositionsRef.current[item.id] = {
        x: outputPosition.x - 555,
        y: outputPosition.y + (index - (total - 1) / 2) * 105
      };
    });
    const values = Object.fromEntries(signature.value_inputs.map(slot => {
      const coordinate = ['x', 'y', 'z'].indexOf(slot.name);
      const expression = target.coordinate_expressions?.[slot.name];
      if (expression !== undefined && method.operation === 'pointXYZ') return [slot.name, expression];
      if (coordinate >= 0 && target.coordinates && method.operation === 'pointXYZ') return [slot.name, String(target.coordinates[coordinate])];
      const parameterName = slot.source?.replace(/^configuration\./, '');
      const parameter = method.parameters?.find(item => item.name === parameterName);
      if (slot.type === 'PlaneSelection') return [slot.name, String(parameter?.default || '"XY"').replace(/^"|"$/g, '')];
      const match = String(parameter?.default ?? '').match(/^(-?\d+(?:\.\d+)?)(?:\s+(m|mm|cm|rad|deg))?$/);
      const factors = {
        m: 1,
        mm: 0.001,
        cm: 0.01,
        rad: 1,
        deg: Math.PI / 180
      };
      return [slot.name, match ? String(Number(match[1]) * (factors[match[2]] || 1)) : null];
    }));
    const next = {
      ...base,
      objects: [...base.objects.map(item => item.id === target.id ? {
        ...item,
        producer_method_instance_id: instanceId
      } : item), ...newObjects],
      methods: [...base.methods, {
        id: instanceId,
        method_id: method.id,
        output_object_id: target.id,
        inputs,
        values
      }]
    };
    const bindings = signature.value_inputs.flatMap(slot => valueBindings(next, instanceId, slot.name, values[slot.name]));
    const prepared = refreshParameterStatuses({
      ...next,
      value_bindings: [...(next.value_bindings || []), ...bindings]
    });
    if (method.composite) {
      setBusy(true);
      api('/api/model/expand-composite', {
        method: 'POST',
        body: JSON.stringify({
          geometry,
          recipe: prepared,
          method_instance_id: instanceId
        })
      }).then(result => {
        setRecipe(result.recipe);
        setFocusId(target.id);
        setProblems([]);
      }).catch(error => setProblems(error.problems || [error.message])).finally(() => setBusy(false));
    } else setRecipe(prepared);
    setSelectedId(target.id);
    onObjectSelect?.(target.id);
    onRightPanelChange?.('inspector');
    setProblems([]);
  };
  const valueBindings = (current, methodId, port, expression) => {
    const references = new Set(String(expression ?? '').match(/\b[A-Za-z_]\w*\b/g) || []);
    const ids = (current.parameters || []).filter(item => references.has(item.id)).map(item => item.id);
    return ids.length ? [{
      id: `${methodId}_${port}_expression`,
      parameter_id: ids[0],
      parameter_ids: ids,
      method_instance_id: methodId,
      value_port: port,
      expression,
      status: 'Bound',
      source: 'User'
    }] : [];
  };
  const updateValue = (methodId, port, expression) => setRecipe(current => refreshParameterStatuses({
    ...current,
    methods: current.methods.map(item => item.id === methodId ? {
      ...disconnectValuePort(item, port),
      values: {
        ...item.values,
        [port]: expression
      }
    } : item),
    value_bindings: [...current.value_bindings.filter(item => !(item.method_instance_id === methodId && item.value_port === port)), ...valueBindings(current, methodId, port, expression)]
  }));
  const updatePlane = (methodId, plane) => setRecipe(current => {
    const instance = current.methods.find(item => item.id === methodId);
    const axes = {
      XY: ['lx', 'ly', 'lz'],
      XZ: ['lx', 'lz', 'ly'],
      YZ: ['ly', 'lz', 'lx']
    };
    const oldAxes = axes[instance.values.plane] || axes.XY,
      newAxes = axes[plane];
    const centre = {
      lx: 'cx',
      ly: 'cy',
      lz: 'cz'
    };
    const values = {
      ...instance.values,
      plane
    };
    newAxes.forEach((port, index) => {
      values[port] = instance.values[oldAxes[index]];
      values[centre[port]] = instance.values[centre[oldAxes[index]]];
    });
    const next = {
      ...current,
      methods: current.methods.map(item => item.id === methodId ? {
        ...item,
        values
      } : item),
      value_bindings: current.value_bindings.filter(item => item.method_instance_id !== methodId)
    };
    next.value_bindings.push(...Object.entries(values).flatMap(([port, expression]) => valueBindings(next, methodId, port, expression)));
    return refreshParameterStatuses(next);
  });
  const dropMethod = async event => {
    event.preventDefault();
    if (definitionOnly || editingLocked) return;
    const source = event.dataTransfer.getData(MT_METHOD_DRAG);
    if (!source || !recipe || !flowRef.current) return;
    const position = flowRef.current.screenToFlowPosition({
      x: event.clientX,
      y: event.clientY
    });
    const targetId = event.target.closest('.react-flow__node')?.getAttribute('data-id');
    let current = recipe,
      activeCatalog = catalog;
    try {
      let method = activeCatalog.methods.find(item => item.source_path === source && item.selectable);
      if (!method) {
        throw new Error('That file has no typed method in the current library.');
      }
      if (method.generic) {
        setCollectionEditor({ component: method.operation === 'collectionCount' ? 'Count' : 'Map' });
        return;
      }
      let target = current.objects.find(item => item.id === targetId);
      if (targetId && !target) throw new Error('Drop on a geometry object or empty canvas.');
      if (!target) {
        const used = new Set([...current.objects, ...current.methods, ...(current.parameters || [])].map(item => item.id));
        target = {
          id: freshId(ownerId + '_' + slug(method.mt_name) + '_object', used),
          type: INPUT_OBJECT_TYPES[methodSignature(method).output.type] || method.kg1_types[0],
          label: method.mt_name + ' output',
          origin: 'Generated',
          required: false,
          producer_method_instance_id: null
        };
        current = {
          ...current,
          objects: [...current.objects, target]
        };
      }
      chooseMethod(method, target, targetId ? null : position, current);
    } catch (error) {
      setProblems(error.problems || [error.message]);
    }
  };
  const visibleIds = useMemo(() => {
    if (!focusId || !recipe?.objects.some(item => item.id === focusId)) return null;
    const visible = new Set();
    const visit = (id, expand = true) => {
      if (visible.has(id)) return;
      visible.add(id);
      const instance = recipe.methods.find(item => item.output_object_id === id);
      if (!instance) return;
      visible.add(instance.id);
      const group = recipe.composites?.find(item => item.output_object_id === id);
      if (group && expandedGroups.has(group.output_object_id) && expand) group.member_object_ids.forEach(member => visit(member));
      if (group) recipe.value_bindings.filter(item => group.member_method_ids.includes(item.method_instance_id)).forEach(item => (item.parameter_ids || [item.parameter_id]).forEach(parameter => visible.add(parameter)));
      if (instance.composite_parent) {
        const parent = recipe.methods.find(item => item.id === instance.composite_parent);
        if (parent) visit(parent.output_object_id, false);
      }
      Object.values(instance.inputs || {}).flat().forEach(id => visit(id));
      recipe.value_bindings.filter(item => item.method_instance_id === instance.id).forEach(item => (item.parameter_ids || [item.parameter_id]).forEach(parameter => visible.add(parameter)));
    };
    visit(focusId);
    return visible;
  }, [focusId, recipe, expandedGroups]);
  const viewGraph = useMemo(() => {
    if (!recipe) return {
      nodes,
      edges
    };
    const composites = recipe.composites || [];
    const closedGroups = composites.filter(group => !expandedGroups.has(group.output_object_id));
    const hidden = new Set(closedGroups.flatMap(group => [...group.member_object_ids, ...group.member_method_ids]));
    const aliases = new Map();
    closedGroups.forEach(group => [...group.member_object_ids, ...group.member_method_ids].forEach(id => aliases.set(id, group.output_object_id)));
    recipe.methods.filter(item => !hidden.has(item.id)).forEach(item => {
      hidden.add(item.id);
      aliases.set(item.id, item.output_object_id);
    });
    const methodMap = new Map(catalog?.methods.map(item => [item.id, item]) || []);
    const instanceMap = new Map(recipe.methods.map(item => [item.output_object_id, item]));
    const edgeMap = new Map();
    edges.forEach(edge => {
      const source = aliases.get(edge.source) || edge.source,
        target = aliases.get(edge.target) || edge.target;
      if (source === target) return;
      const sourceGroup = composites.find(group => group.output_object_id === source);
      const exposedPort = projectedOutputPort(edge, sourceGroup);
      const mapped = {
        ...edge,
        source,
        target,
        sourceHandle: edge.data?.kind === 'value-port' ? edge.sourceHandle : source !== edge.source ? exposedPort ? 'export:' + exposedPort : 'object-output' : edge.sourceHandle,
        targetHandle: edge.targetHandle
      };
      if (edge.data?.kind === 'value' && closedGroups.some(group => group.member_method_ids.includes(edge.target))) {
        return;
      }
      edgeMap.set(projectedEdgeKey(mapped), mapped);
    });
    return {
      nodes: nodes.map(node => {
        const instance = instanceMap.get(node.id),
          method = instance && methodMap.get(instance.method_id);
        if (hidden.has(node.id)) return {
          ...node,
          hidden: true
        };
        if (!instance) return node;
        return {
          ...node,
          data: {
            ...node.data,
            constructed: true,
            runtimeStatus: geometry?.wireframe?.port_results?.[instance.id] ? 'valid' : method?.operation === 'loftSurface' ? 'unsupported / failed' : '',
            instanceId: instance.id,
            primaryOutput: methodSignature(method)?.output,
            hidePrimaryOutput: Boolean(methodSignature(method)?.output?.internal),
            expanded: expandedGroups.has(node.id),
            onToggleExpand: method?.composite ? () => toggleGroup(node.id) : null,
            methodName: method?.mt_name || instance.method_id,
            perItemPorts: method?.collection?.input_specs?.filter(p => p.name in method.collection.per_item) || [],
            outputPorts: evaluatedOutputPorts(recipe, catalog, instance,geometry?.wireframe?.port_results).filter(port =>
              methodSignature(method)?.output?.internal || port.name !== methodSignature(method)?.output?.name),
            meta: method?.composite && instance.values.plane ? `${method.mt_name} · ${instance.values.plane}` : method?.mt_name,
            slots: (methodSignature(method)?.geometry_inputs || []).map(slot => ({
              ...slot,
              count: (instance.inputs[slot.name] || []).length
            })),
            valueSlots: (methodSignature(method)?.value_inputs || []).filter(slot => slot.type !== 'PlaneSelection').map(slot => ({
              ...slot,
              bound: Boolean(instance.value_port_bindings?.[slot.name]) || recipe.value_bindings.some(item => item.method_instance_id === instance.id && item.value_port === slot.name)
            }))
          }
        };
      }),
      edges: [...edgeMap.values()]
    };
  }, [recipe, nodes, edges, catalog, expandedGroups, toggleGroup, geometry]);
  const compactView = Boolean(recipe);
  const presentationId = useCallback(id => '@view/' + encodeURIComponent(JSON.stringify([focusId, false, id])), [focusId]);
  const compactNodes = useMemo(() => {
    if (!compactView) return nodes;
    const focusedEdges = viewGraph.edges.filter(item => !visibleIds || visibleIds.has(item.source) && visibleIds.has(item.target));
    const levels = new Map();
    const rank = (id, visiting = new Set()) => {
      if (levels.has(id)) return levels.get(id);
      if (visiting.has(id)) return 0;
      const incoming = focusedEdges.filter(item => item.target === id);
      const level = incoming.length ? 1 + Math.max(...incoming.map(item => rank(item.source, new Set([...visiting, id])))) : 0;
      levels.set(id, level);
      return level;
    };
    const rows = new Map();
    const spacing = new Map();
    viewGraph.nodes.filter(item => !item.hidden && (!visibleIds || visibleIds.has(item.id))).forEach(item => {
      const level = rank(item.id);
      const height = nodeBounds(item).height;
      spacing.set(level, Math.max(spacing.get(level) || 130, height));
    });
    return viewGraph.nodes.map(item => {
      if (item.hidden || visibleIds && !visibleIds.has(item.id)) return {
        ...item,
        hidden: true
      };
      const level = rank(item.id),
        row = rows.get(level) || 0;
      rows.set(level, row + 1);
      return {
        ...item,
        hidden: false,
        draggable: true,
        position: {
          x: level * 280,
          y: row * (spacing.get(level) || 230)
        }
      };
    });
  }, [compactView, visibleIds, nodes, viewGraph]);
  const displayNodes = useMemo(() => {
    if (!compactView) return nodes;
    const saved = layoutState.scope === layoutKey ? layoutState.positions : {};
    const moved = viewPositions.scope === layoutKey ? viewPositions.positions : {};
    return compactNodes.map(node => ({
      ...node,
      position: moved[presentationId(node.id)] || saved[presentationId(node.id)] || node.position
    }));
  }, [compactView, compactNodes, nodes, layoutKey, layoutState, viewPositions, presentationId]);
  const rememberViewPositions = useCallback(positions => {
    setViewPositions(current => ({
      scope: layoutKey,
      positions: {
        ...(current.scope === layoutKey ? current.positions : {}),
        ...positions
      }
    }));
  }, [layoutKey]);
  const handleNodesChange = useCallback(changes => {
    if (!compactView) {
      onNodesChange(changes);
      return;
    }
    const positions = Object.fromEntries(changes.filter(change => change.type === 'position' && change.position).map(change => [presentationId(change.id), change.position]));
    if (Object.keys(positions).length) rememberViewPositions(positions);
    onNodesChange(changes.filter(change => change.type !== 'position'));
  }, [compactView, onNodesChange, presentationId, rememberViewPositions]);
  const handleNodeDragStart = useCallback((_, node, draggedNodes) => {
    const moved = draggedNodes?.length ? draggedNodes : [node];
    dragStartPositionsRef.current = new Map(moved.map(item => [item.id, {
      ...item.position
    }]));
  }, []);
  const handleNodeDragStop = useCallback((_, node, draggedNodes) => {
    const moved = draggedNodes?.length ? draggedNodes : [node];
    const starts = dragStartPositionsRef.current;
    dragStartPositionsRef.current = new Map();
    const positions = moved.filter(item => {
      const start = starts.get(item.id);
      return start && (start.x !== item.position.x || start.y !== item.position.y);
    }).map(item => ({
      node_id: compactView ? presentationId(item.id) : item.id,
      x: item.position.x,
      y: item.position.y
    }));
    if (!positions.length) return;
    if (compactView) rememberViewPositions(Object.fromEntries(positions.map(item => [item.node_id, {
      x: item.x,
      y: item.y
    }])));
    activeEdgeRef.current = null;
    selectionRef.current = {
      nodeIds: [],
      edgeIds: []
    };
    setSelection(selectionRef.current);
    setNodes(current => current.map(item => ({
      ...item,
      selected: false
    })));
    persistLayout(positions).catch(error => setProblems(error.problems || error.message.split('\n')));
  }, [compactView, presentationId, rememberViewPositions, persistLayout, setNodes, setProblems]);
  const autoLayout = useCallback(() => {
    if (!recipe) return;
    let positions;
    if (compactView) {
      positions = compactNodes.filter(node => !node.hidden).map(node => ({
        node_id: presentationId(node.id),
        x: node.position.x,
        y: node.position.y
      }));
      rememberViewPositions(Object.fromEntries(positions.map(item => [item.node_id, {
        x: item.x,
        y: item.y
      }])));
    } else {
      const defaults = computeRecipeLayout(recipe);
      positions = nodesRef.current.map(node => ({
        node_id: node.id,
        ...(defaults[node.id] || node.position)
      }));
      pendingPositionsRef.current = Object.fromEntries(positions.map(item => [item.node_id, {
        x: item.x,
        y: item.y
      }]));
      setNodes(current => current.map(node => ({
        ...node,
        position: pendingPositionsRef.current[node.id] || node.position
      })));
    }
    persistLayout(positions).then(() => setNotice('Node model layout arranged.')).catch(error => setProblems(error.problems || error.message.split('\n')));
  }, [recipe, compactView, compactNodes, presentationId, rememberViewPositions, persistLayout, setNodes, setNotice, setProblems]);
  useEffect(() => {
    if (view !== 'nodes') return;
    const timer = window.setTimeout(() => flowRef.current?.fitView({
      nodes: displayNodes.filter(item => !item.hidden),
      padding: 0.14,
      minZoom: 0.1,
      maxZoom: 1,
      duration: 180
    }), 50);
    return () => window.clearTimeout(timer);
  }, [focusId, view, layoutKey, nodes.length, showInternals]);
  const addInput = slot => {
    if (editingLocked) return;
    if (!selectedInstance || !selectedObject) return;
    const used = new Set([...recipe.objects.map(item => item.id), ...recipe.methods.map(item => item.id)]);
    const count = (selectedInstance.inputs[slot.name] || []).length + 1;
    const objectId = freshId(selectedObject.id + '_' + slot.name + '_' + count, used);
    const methodPosition = nodesRef.current.find(item => item.id === selectedInstance.id)?.position || {
      x: 500,
      y: 80
    };
    pendingPositionsRef.current[objectId] = {
      x: methodPosition.x - 270,
      y: methodPosition.y + (count - 1) * 95
    };
    pendingSelectionRef.current = new Set([objectId]);
    setRecipe(current => ({
      ...current,
      objects: [...current.objects, {
        id: objectId,
        type: INPUT_OBJECT_TYPES[slot.type] || slot.type,
        label: slot.name + ' ' + count,
        origin: 'Generated',
        required: false,
        producer_method_instance_id: null
      }],
      methods: current.methods.map(item => item.id === selectedInstance.id ?
        withInputIds(item, slot.name, [...(item.inputs[slot.name] || []), objectId]) : item)
    }));
    setSelectedId(objectId);
  };
  const bindInput = (slotName, index, address) => {
    if (editingLocked) return;
    const slot = methodSignature(selectedMethod).geometry_inputs.find(row => row.name === slotName);
    const option = inputPortOptions(recipe, catalog, INPUT_COMPATIBILITY[slot.type] || [slot.type], selectedInstance.id).find(row => row.value === address);
    const objectId = option?.objectId || address;
    const bound = selectedInstance.inputs[slotName] || [];
    if (bound.some((value, itemIndex) => value === objectId && itemIndex !== index)) {
      setProblems([objectId + ' is already connected to ' + slotName + '.']);
      return;
    }
    setRecipe(current => ({
      ...current,
      methods: current.methods.map(item => {
        if (item.id !== selectedInstance.id) return item;
        const updated = withInputIds(item, slotName, item.inputs[slotName].map((value, itemIndex) => itemIndex === index ? objectId : value));
        const endpoints = [...(updated.input_port_bindings?.[slotName] || item.inputs[slotName].map(() => null))];
        endpoints[index] = option?.endpoint || null;
        return { ...updated, input_port_bindings: { ...updated.input_port_bindings, [slotName]: endpoints } };
      })
    }));
  };
  const removeInput = (slotName, objectId) => {
    if (editingLocked) return;
    setRecipe(current => ({
      ...current,
      methods: current.methods.map(item => item.id === selectedInstance.id ?
        withInputIds(item, slotName, item.inputs[slotName].filter(value => value !== objectId)) : item)
    }));
  };
  const isValidConnection = useCallback(connection => !connectionResult(connection, recipe, catalog).problem, [recipe, catalog]);
  const connect = useCallback(connection => {
    if (editingLocked) return;
    const result = connectionResult(connection, recipe, catalog);
    if (result.problem) {
      setProblems([result.problem]);
      return;
    }
    setProblems([]);
    setRecipe(result.recipe);
  }, [recipe, catalog, setProblems, editingLocked]);
  const handleSelectionChange = useCallback(({
    nodes: selectedNodes,
    edges: selectedEdges
  }) => {
    const next = {
      nodeIds: selectedNodes.map(item => item.id),
      edgeIds: selectedEdges.map(item => item.id)
    };
    selectionRef.current = next;
    setSelection(next);
  }, []);
  const handleEdgeClick = useCallback((_, edge) => {
    const next = {
      nodeIds: [],
      edgeIds: [edge.id]
    };
    activeEdgeRef.current = edge.id;
    selectionRef.current = next;
    setSelectedId(null);
    setNodes(current => current.map(item => ({
      ...item,
      selected: false
    })));
    setEdges(current => current.map(item => ({
      ...item,
      selected: item.id === edge.id
    })));
    setSelection(next);
  }, [setEdges, setNodes]);
  const handleNodeClick = useCallback((event, node) => {
    activeEdgeRef.current = null;
    setContextMenu(null);
    if (['object', 'parameter'].includes(node.data.kind)) {
      const id = node.id;
      skipLocalSelection.current = id;
      setSelectedId(id);
      onObjectSelect?.(id);
    }
  }, [onObjectSelect]);
  const handlePaneClick = useCallback(() => {
    activeEdgeRef.current = null;
    setSelectedId(null);
    onObjectSelect?.(null);
    setContextMenu(null);
  }, [onObjectSelect]);
  const openContextMenu = event => {
    event.preventDefault();
    if (selectionRef.current.nodeIds.length && recipe && !editingLocked && !extractionBlocked && !definitionOnly) {
      setContextMenu({
        x: Math.max(8, Math.min(event.clientX, window.innerWidth - 220)),
        y: Math.max(8, Math.min(event.clientY, window.innerHeight - 70))
      });
    }
  };
  const createClass = async event => {
    event.preventDefault();
    if (extractionBlocked || editingLocked || !workingSource) return;
    setBusy(true);
    setProblems([]);
    try {
      const selectedIds = [...selectionRef.current.nodeIds];
      const visibleNodes = displayNodes.filter(row => !row.hidden);
      const result = await api('/api/library/classes/extract', {
        method: 'POST',
        body: JSON.stringify({
          class_name: className,
          source: workingSource,
          content_hash: workspacePreview.content_hash,
          geometry,
          recipe,
          node_ids: selectedIds,
          node_positions: Object.fromEntries(visibleNodes.map(row => [row.id, row.position])),
          ...{
            source_path: workspacePreview.entry.source_path
          }
        })
      });
      const portCount = result.input_ports.length + result.output_ports.length + Object.keys(result.workspace.recipe.methods.find(row => row.output_object_id === result.root_object_id)?.values || {}).length;
      const position = extractedClassPosition(visibleNodes, selectedIds, portCount);
      const collapsedId = id => '@view/' + encodeURIComponent(JSON.stringify(['', false, id]));
      const preserved = !focusId && !showInternals ? Object.fromEntries(visibleNodes.filter(row => !selectedIds.includes(row.id)).map(row => [collapsedId(row.id), row.position])) : {};
      const layout = {
        ...preserved,
        [result.root_object_id]: position,
        [collapsedId(result.root_object_id)]: position
      };
      pendingPositionsRef.current[result.root_object_id] = position;
      pendingSelectionRef.current = new Set([result.root_object_id]);
      onPreviewLayoutChange?.(layout, false);
      rememberViewPositions(layout);
      onExtractionSaved?.(result.workspace);
      setCatalog(result.workspace.catalog);
      setRecipe(result.workspace.recipe);
      setSelectedId(result.root_object_id);
      skipLocalSelection.current = result.root_object_id;
      onObjectSelect?.(result.root_object_id);
      setFocusId('');
      setShowInternals(false);
      setExtractOpen(false);
      setClassName('');
      window.dispatchEvent(new CustomEvent('mt-library-changed', {
        detail: {
          created_source_path: result.source_path
        }
      }));
      setNotice('Created ' + result.source_path + ' and saved the caller.');
    } catch (error) {
      setProblems(error.problems || [error.message]);
    } finally {
      setBusy(false);
    }
  };
  const deleteSelection = useCallback(() => {
    if (!recipe) return;
    const selectedEdgeIds = new Set(activeEdgeRef.current ? [activeEdgeRef.current] : selectionRef.current.edgeIds);
    const selectedNodeIds = new Set(selectionRef.current.nodeIds);
    const selectedEdges = edgesRef.current.filter(item => selectedEdgeIds.has(item.id));
    const selectedNodes = selectedEdges.length ? [] : nodesRef.current.filter(item => selectedNodeIds.has(item.id));
    if (!selectedEdges.length && !selectedNodes.length) return;
    let next = recipe;
    selectedEdges.forEach(edge => {
      if (edge.data?.kind === 'value-port') {
        next = { ...next, methods: next.methods.map(row => row.id === edge.data.methodId ? disconnectValuePort(row, edge.data.slot) : row) };
      } else if (edge.data?.kind === 'value') {
        const binding = (next.value_bindings || []).find(item => item.id === edge.data.bindingId);
        if (!binding) return;
        const instance = next.methods.find(item => item.id === binding.method_instance_id);
        const method = catalog?.methods?.find(item => item.id === instance?.method_id);
        const valueSlot = methodSignature(method)?.value_inputs.find(item => item.name === binding.value_port);
        next = refreshParameterStatuses({
          ...next,
          value_bindings: (next.value_bindings || []).filter(item => item.id !== binding.id),
          methods: next.methods.map(item => item.id === binding.method_instance_id ? {
            ...item,
            values: {
              ...(item.values || {}),
              [binding.value_port]: valueSlot?.source || null
            }
          } : item)
        });
      } else if (edge.data?.kind === 'input') {
        next = {
          ...next,
          methods: next.methods.map(method => method.id === edge.data.methodId ?
            withInputIds(method, edge.data.slot, (method.inputs[edge.data.slot] || []).filter(objectId => objectId !== edge.data.objectId)) : method)
        };
      } else if (edge.data?.kind === 'output') {
        next = detachMethod(next, edge.data.methodId);
      }
    });
    const selectedMethodIds = new Set(selectedNodes.filter(item => item.data.kind === 'method').map(item => item.id));
    selectedMethodIds.forEach(methodId => {
      next = detachMethod(next, methodId);
    });
    const blocked = [];
    const selectedObjectIds = new Set(selectedNodes.filter(item => item.data.kind === 'object').map(item => item.id));
    const selectedParameterIds = new Set(selectedNodes.filter(item => item.data.kind === 'parameter').map(item => item.id));
    selectedParameterIds.forEach(parameterId => {
      const parameter = next.parameters?.find(item => item.id === parameterId);
      if (parameter) {
        blocked.push(parameter.label + ' belongs to the Geometry Goal and cannot be deleted here. ' + 'Delete its connectors to leave it floating.');
      }
    });
    selectedObjectIds.forEach(objectId => {
      const object = next.objects.find(item => item.id === objectId);
      if (!object) return;
      if (object.required || object.origin === 'Goal') {
        blocked.push(object.label + ' is a required geometry goal and cannot be deleted.');
        return;
      }
      if (object.producer_method_instance_id) {
        next = detachMethod(next, object.producer_method_instance_id);
      }
      next = {
        ...next,
        objects: next.objects.filter(item => item.id !== objectId),
        methods: next.methods.map(method => ({
          ...method,
          inputs: Object.fromEntries(Object.entries(method.inputs || {}).map(([slot, objectIds]) => [slot, objectIds.filter(item => item !== objectId)]))
        }))
      };
    });
    setRecipe(next);
    if (selectedObjectIds.has(selectedId)) setSelectedId(null);
    selectionRef.current = {
      nodeIds: [],
      edgeIds: []
    };
    activeEdgeRef.current = null;
    setSelection(selectionRef.current);
    if (blocked.length) setProblems(blocked);
  }, [recipe, selectedId, setProblems, catalog]);
  const copySelection = useCallback(() => {
    if (!recipe) return;
    const selectedIds = new Set(selectionRef.current.nodeIds);
    const objects = recipe.objects.filter(item => selectedIds.has(item.id));
    objects.forEach(item => {
      if (item.producer_method_instance_id) selectedIds.add(item.producer_method_instance_id);
    });
    const selectedNodes = nodesRef.current.filter(item => selectedIds.has(item.id));
    const objectIds = new Set(objects.map(item => item.id));
    const methods = recipe.methods.filter(item => selectedIds.has(item.id) && objectIds.has(item.output_object_id)).map(item => {
      let result = item;
      Object.entries(item.inputs || {}).forEach(([slot, ids]) => { result = withInputIds(result, slot, ids.filter(id => objectIds.has(id))); });
      return result;
    });
    if (!objects.length) {
      setNotice('Select one or more geometry object nodes before copying.');
      return;
    }
    const methodIds = new Set(methods.map(item => item.id));
    clipboardRef.current = {
      objects: objects.map(item => ({
        ...item,
        producer_method_instance_id: methodIds.has(item.producer_method_instance_id) ? item.producer_method_instance_id : null
      })),
      methods,
      valueBindings: (recipe.value_bindings || []).filter(item => methodIds.has(item.method_instance_id)),
      positions: Object.fromEntries(selectedNodes.filter(item => objectIds.has(item.id) || methodIds.has(item.id)).map(item => [item.id, {
        ...item.position
      }]))
    };
    pasteCountRef.current = 0;
    const skipped = selectedNodes.filter(item => item.data.kind === 'method' && !methodIds.has(item.id)).length;
    setNotice('Copied ' + objects.length + ' object(s) and ' + methods.length + ' complete method fragment(s)' + (skipped ? '; ' + skipped + ' method(s) without a selected output were skipped.' : '.'));
  }, [recipe, setNotice]);
  const pasteSelection = useCallback(() => {
    if (!recipe || !clipboardRef.current) return;
    const copied = clipboardRef.current;
    const used = new Set([...recipe.objects.map(item => item.id), ...recipe.methods.map(item => item.id)]);
    const objectIds = new Map();
    copied.objects.forEach(item => {
      objectIds.set(item.id, freshId(item.id + '_copy', used));
    });
    const methodIds = new Map();
    copied.methods.forEach(item => {
      methodIds.set(item.id, freshId(item.id + '_copy', used));
    });
    const objects = copied.objects.map(item => ({
      ...item,
      id: objectIds.get(item.id),
      label: item.label + ' copy',
      origin: 'Generated',
      required: false,
      producer_method_instance_id: methodIds.get(item.producer_method_instance_id) || null
    }));
    const methods = copied.methods.map(item => ({
      ...remapValuePorts(item, methodIds),
      id: methodIds.get(item.id),
      output_object_id: objectIds.get(item.output_object_id),
      input_port_bindings: Object.fromEntries(Object.entries(item.input_port_bindings || {}).map(([slot, endpoints]) =>
        [slot, endpoints.map(endpoint => endpoint && methodIds.has(endpoint.instance_id) && objectIds.has(endpoint.object_id)
          ? { ...endpoint, instance_id: methodIds.get(endpoint.instance_id), object_id: objectIds.get(endpoint.object_id) } : null)])),
      inputs: Object.fromEntries(Object.entries(item.inputs || {}).map(([slot, ids]) => [slot, ids.map(id => objectIds.get(id)).filter(Boolean)]))
    }));
    const valueBindings = (copied.valueBindings || []).map(item => ({
      ...item,
      id: freshId(item.id + '_copy', used),
      method_instance_id: methodIds.get(item.method_instance_id)
    }));
    pasteCountRef.current += 1;
    const offset = 48 * pasteCountRef.current;
    copied.objects.forEach(item => {
      const position = copied.positions[item.id] || {
        x: 100,
        y: 100
      };
      pendingPositionsRef.current[objectIds.get(item.id)] = {
        x: position.x + offset,
        y: position.y + offset
      };
    });
    copied.methods.forEach(item => {
      const position = copied.positions[item.id] || {
        x: 360,
        y: 100
      };
      pendingPositionsRef.current[methodIds.get(item.id)] = {
        x: position.x + offset,
        y: position.y + offset
      };
    });
    pendingSelectionRef.current = new Set([...objects.map(item => item.id), ...methods.map(item => item.id)]);
    setRecipe(refreshParameterStatuses({
      ...recipe,
      objects: [...recipe.objects, ...objects],
      methods: [...recipe.methods, ...methods],
      value_bindings: [...(recipe.value_bindings || []), ...valueBindings]
    }));
    setSelectedId(objects[0]?.id || null);
    setNotice('Pasted ' + objects.length + ' object(s) and ' + methods.length + ' method(s).');
  }, [recipe, setNotice]);
  useEffect(() => {
    const keyboard = event => {
      if (editableTarget(event.target) || definitionOnly || editingLocked) return;
      const command = event.ctrlKey || event.metaKey;
      if (command && event.key.toLowerCase() === 'c') {
        event.preventDefault();
        copySelection();
      } else if (command && event.key.toLowerCase() === 'v') {
        event.preventDefault();
        pasteSelection();
      } else if (!command && ['Delete', 'Backspace'].includes(event.key)) {
        event.preventDefault();
        deleteSelection();
      }
    };
    window.addEventListener('keydown', keyboard);
    return () => window.removeEventListener('keydown', keyboard);
  }, [copySelection, deleteSelection, pasteSelection, definitionOnly, editingLocked]);
  const addSemanticRole = role => {
    if (!selectedObject || !role || selectedRoles.some(item => item.role === role)) return;
    setRecipe(current => ({
      ...current,
      semantic_roles: [...(current.semantic_roles || []), {
        object_id: selectedObject.id,
        role,
        source: 'User',
        confidence: 1
      }]
    }));
  };
  const removeSemanticRole = role => {
    if (!selectedObject) return;
    setRecipe(current => ({
      ...current,
      semantic_roles: (current.semantic_roles || []).filter(item => !(item.object_id === selectedObject.id && item.role === role))
    }));
  };
  const updateFrameAxis = (axis, value) => {
    setRecipe(current => ({
      ...current,
      coordinate_frame: {
        ...current.coordinate_frame,
        provenance: 'User',
        axes: {
          ...current.coordinate_frame.axes,
          [axis]: value
        }
      }
    }));
  };
  return <main className="recipe-workspace">
      <div className="recipe-toolbar">
        {<strong className="toolbar-label">{workspacePreview.entry.name}</strong>}
        {onSourceEdit && <button className="icon-button" title="Add legacy collection Map" disabled={editingLocked || definitionOnly || Boolean(workspacePreview.body_graph)} onClick={() => setCollectionEditor({ component: 'LegacyMap' })}><Plus size={15} /></button>}
        <button className="icon-button" title="Copy selected nodes (Ctrl+C)" onClick={copySelection} disabled={definitionOnly || !selection.nodeIds.length}>
          <Copy size={15} />
        </button>
        <button className="icon-button" title="Paste copied nodes (Ctrl+V)" onClick={pasteSelection} disabled={definitionOnly || editingLocked || !clipboardRef.current}>
          <ClipboardPaste size={15} />
        </button>
        <button className="icon-button danger" title="Delete selected nodes or connectors" onClick={deleteSelection} disabled={definitionOnly || editingLocked || !selection.nodeIds.length && !selection.edgeIds.length}>
          <Trash2 size={15} />
        </button>
        <button className="icon-button" onClick={autoLayout} disabled={busy || !recipe || Boolean(workspacePreview.body_graph)} title="Arrange geometry and parameter nodes">
          <SlidersHorizontal size={15} />
        </button>
        <button className="icon-button" title="Toggle graph overview" aria-pressed={overviewOpen} onClick={() => setOverviewOpen(value => !value)}><CircleDot size={15} /></button>
        {false}
        <div className="recipe-status">
          {workspacePreview.body_graph ? 'MT definition graph' : definitionOnly ? 'MT definition' : 'Source model'}
        </div>
        {false}
      </div>
      <div className={'recipe-layout'+(workspacePreview.body_graph && view==='nodes' && rightPanel==='inspector' && !dockTarget ? ' mt-body-wide':'')}>
        <section className="modeller-center">
          <div className="model-view-tabs" role="tablist" aria-label="Modeller views">{[['nodes', 'Node'], ['configure', 'Configure'], ['source', 'Source']].map(([id, label]) => <button key={id} role="tab" aria-selected={view === id} className={view === id ? 'active' : ''} onClick={() => setView(id)}>{label}</button>)}</div>
        {view === 'source' ? sourcePanel : view === 'configure' ? <div className="model-configuration">
          <div className="configuration-heading"><h2>Parameters</h2>{false}</div>
          {geometryParameters.filter(item=>!(workspacePreview.configuration_parameters || []).some(p=>p.name===item.source_symbol || p.name===item.label)).map(item => <label className="configuration-parameter" key={item.id}><span>{item.label}</span><input type={typeof item.default_value === 'number' ? 'number' : 'text'} step="any" aria-label={item.label} value={item.default_value ?? ''} disabled={item.editable === false || (workspacePreview.body_graph ? bodyEditingLocked : editingLocked)} onChange={event => onParameterChange(item.id, event.target.value === '' ? '' : Number(event.target.value))} /><small>{item.unit}</small></label>)}
          {!!workspacePreview.configuration_parameters?.length && <TypedConfiguration parameters={workspacePreview.configuration_parameters} onEdit={onParameterEdit} locked={bodyEditingLocked} />}
          {!workspacePreview.body_graph && <><h2>Method inputs</h2><table className="method-configuration"><thead><tr><th>Method</th><th>Input</th><th>Value / object</th></tr></thead><tbody>
            {(recipe?.methods || []).flatMap(instance => [...Object.entries(instance.values || {}).map(([port, expression]) => {
                const method = catalog?.methods.find(item => item.id === instance.method_id);
                const slot = methodSignature(method)?.value_inputs.find(item => item.name === port);
                return <tr key={`${instance.id}.${port}`}><td>{recipe.objects.find(item => item.id === instance.output_object_id)?.label || instance.id}</td><td>{port}{method?.composite && slot?.type === 'Length' ? ' (mm)' : ''}</td><td>{slot?.type === 'PlaneSelection' ? <select aria-label={`${instance.id}.${port}`} value={expression} onChange={event => updatePlane(instance.id, event.target.value)}>{['XY', 'XZ', 'YZ'].map(plane => <option key={plane}>{plane}</option>)}</select> : <input aria-label={`${instance.id}.${port}`} value={inputDisplay(method, slot, expression)} onChange={event => updateValue(instance.id, port, inputValue(method, slot, event.target.value))} />}</td></tr>;
              }), ...Object.entries(instance.inputs || {}).map(([port, ids]) => <tr key={`${instance.id}.${port}`}><td>{instance.id}</td><td>{port}</td><td>{ids.join(', ')}</td></tr>)])}
          </tbody></table></>}
        </div> : <section className="recipe-canvas" onContextMenuCapture={openContextMenu} onDragOver={event => {
          if (event.dataTransfer.types.includes(MT_METHOD_DRAG)) {
            event.preventDefault();
            event.dataTransfer.dropEffect = 'copy';
          }
        }} onDrop={workspacePreview.body_graph ? undefined : dropMethod}>
          {!workspacePreview.body_graph && !!classOutputs.length && <div className="class-public-ports" title="Only these explicitly declared ports are exported by this MT class. Child instance outputs remain internal.">Class outputs: {classOutputs.map(port => `${port.name}: ${port.type}`).join(' · ')}</div>}
          {!workspacePreview.body_graph && <div className="graph-focus"><select aria-label="Graph focus" value={focusId} onChange={event => setFocusId(event.target.value)}><option value="">All geometry</option>{(recipe?.objects || []).filter(item => item.producer_method_instance_id).map(item => <option value={item.id} key={item.id}>{item.label}</option>)}</select>{!!recipe?.composites?.length && <button className="icon-button" title={showInternals ? 'Collapse composite internals' : 'Expand composite internals'} aria-pressed={showInternals} disabled={!showInternals && !focusId} onClick={() => showInternals ? setExpandedGroups(new Set()) : toggleGroup(focusId)}>{showInternals ? <ChevronDown size={16} /> : <ChevronRight size={16} />}</button>}</div>}
          {workspacePreview.body_graph ? <MTBodyGraph selectedGeometry={['points','edges','curves','meshes'].flatMap(kind=>geometry?.wireframe?.[kind] || []).find(row=>row.id===selectedObjectId)} onParameterEdit={onParameterEdit} graph={workspacePreview.body_graph} source={workingSource} sourcePath={workspacePreview.entry.source_path} onSourceEdit={onSourceEdit} onDefinition={onOpenMTDefinition} signature={workspacePreview.entry.method_signature} parameters={geometryParameters} onParameterChange={onParameterChange} layoutPositions={initialPreviewLayout} onLayoutChange={onPreviewLayoutChange} locked={bodyEditingLocked} onSource={id => { onObjectSelect?.(id); setView('source'); }} /> : busy && !recipe ? <div className="recipe-empty">
              <RefreshCw className="spin" size={22} />Loading node modeller...
            </div> : !recipe ? <div className="recipe-empty">
              <CircleDot size={24} />No geometry in this component.
            </div> : <ReactFlowProvider>
              <ReactFlow key={layoutKey} nodes={displayNodes} onInit={instance => {
              flowRef.current = instance;
            }} edges={viewGraph.edges.map(item => ({
              ...item,
              hidden: Boolean(visibleIds && (!visibleIds.has(item.source) || !visibleIds.has(item.target)))
            }))} nodeTypes={nodeTypes} onNodesChange={handleNodesChange} onEdgesChange={onEdgesChange} onConnect={connect} nodesConnectable={!definitionOnly} isValidConnection={isValidConnection} onConnectEnd={(_, state) => {
              if (state.fromNode && state.toNode && !state.isValid) {
                setProblems(['Those ports are not type-compatible or their cardinality is already full.']);
              }
            }} onNodeClick={handleNodeClick} onNodeDoubleClick={(_, node) => {
              const id = recipe.methods.find(item => item.id === node.id)?.output_object_id || (recipe.objects.some(item => item.id === node.id) ? node.id : '');
              setFocusId(id);
              if (recipe.composites?.some(item => item.output_object_id === id)) setExpandedGroups(current => new Set([...current, id]));
            }} onEdgeClick={handleEdgeClick} onPaneClick={handlePaneClick} onSelectionChange={handleSelectionChange} onNodeDragStart={handleNodeDragStart} onNodeDragStop={handleNodeDragStop} onSelectionDragStart={(event, moved) => {
              if (moved.length) handleNodeDragStart(event, moved[0], moved);
            }} onSelectionDragStop={(event, moved) => {
              if (moved.length) handleNodeDragStop(event, moved[0], moved);
            }} selectionKeyCode="Control" multiSelectionKeyCode="Control" selectionOnDrag selectionMode="partial" panOnDrag={[1]} selectNodesOnDrag={false} nodeDragThreshold={0} fitView minZoom={0.25} maxZoom={1.8} deleteKeyCode={null}>
                <Background color="#d7dde1" gap={20} size={1} />
                {!visibleIds && overviewOpen && <MiniMap position="top-right" pannable zoomable nodeColor={node => node.data.kind === 'method' ? '#8a5b20' : node.data.kind === 'parameter' ? '#b87920' : node.data.meta === 'Declared object' ? '#18765c' : '#47758f'} />}
                <Controls showInteractive={false} />
              </ReactFlow>
            </ReactFlowProvider>}
        </section>}
        </section>
        {((panel) => dockTarget ? createPortal(panel, dockTarget) : panel)(<aside className="recipe-inspector">
          <DockTabs value={rightPanel} onChange={onRightPanelChange} onPopout={onDockPopout} onPanelPopout={onPanelPopout} detachedPanels={detachedPanels} detached={Boolean(dockTarget)} />
          {rightPanel === 'product' ? productPanel : rightPanel === 'structure' ? <StructureList groups={[{
          label: 'Parameters',
          items: recipe?.parameters || []
        }, {
          label: 'Geometry',
          items: (recipe?.objects || []).map(object => {
            const instance = recipe.methods.find(method => method.id === object.producer_method_instance_id);
            const method = catalog?.methods.find(item => item.id === instance?.method_id);
            return { ...object, label: instance ? (method?.mt_name || instance.method_id) + ' · ' + object.label : object.label };
          })
        }]} selectedId={selectedId} onSelect={item => {
          setSelectedId(item.id);
          onObjectSelect?.(item.id);
          onRightPanelChange('inspector');
        }} /> : <fieldset className="model-edit-controls" disabled={editingLocked}>
          <div className="inspector-heading">
            <Wrench size={17} /><span>Method selection</span>
          </div>
          {selectedParameter ? <>
              <div className="recipe-object-heading parameter-heading">
                <span>{selectedParameter.type}</span>
                <strong>{selectedParameter.label}</strong>
                <small>{selectedParameter.id}</small>
              </div>
              <div className="parameter-inspector">
                <div>
                  <span>Status</span>
                  <strong className={'binding-status ' + selectedParameter.status.toLowerCase()}>
                    {selectedParameter.status}
                  </strong>
                </div>
                <div>
                  <span>Default</span>
                  <strong>
                    {String(selectedParameter.default_value)}
                    {selectedParameter.unit ? ' ' + selectedParameter.unit : ''}
                  </strong>
                </div>
                <div>
                  <span>Measurement</span>
                  <strong>{selectedParameter.measurement_kind}</strong>
                </div>
              </div>
              <h3>Value bindings</h3>
              {(recipe.value_bindings || []).filter(item => (item.parameter_ids || [item.parameter_id]).includes(selectedParameter.id)).map(item => <div className="binding-summary" key={item.id}>
                    <strong>{item.method_instance_id}.{item.value_port}</strong>
                    <span>{item.expression}</span>
                    <small>{item.source}</small>
                  </div>)}
              {!(recipe.value_bindings || []).some(item => (item.parameter_ids || [item.parameter_id]).includes(selectedParameter.id)) && <p className="muted-copy">
                  Floating parameter. Auto-bind it or connect it to a compatible value port.
                </p>}
            </> : !selectedObject ? <div className="empty-inspector">
              <p>Select a geometry object or design parameter.</p>
            </div> : <>
              <div className="recipe-object-heading">
                <span>{selectedMultiOutput ? 'MT component · named outputs' : selectedObject.type}</span>
                <strong>{selectedObject.label}</strong>
                <small>{selectedObject.id}</small>
              </div>
              {selectedMethod && <><h3>Declared output ports</h3>
                <div className="component-output-list">{evaluatedOutputPorts(recipe, catalog, selectedInstance,geometry?.wireframe?.port_results).map(port => <button type="button" key={port.name} disabled={!port.evaluated && !port.objectId && !port.typed} onClick={() => { setInspectedOutput({ instanceId: selectedInstance.id, port: port.name }); if (port.objectId) setSelectedId(port.objectId); if (port.runtimeObjectId || port.objectId) onObjectSelect?.(port.runtimeObjectId || port.objectId); }}><strong>{port.name}</strong><small>{port.type} · {port.evaluated ? 'valid' : port.objectId || port.typed ? 'bound' : 'unresolved'}</small></button>)}</div></>}
              {selectedMethod?.collection && (() => {
                const symbol = geometry?.geometry_objects?.find(o => o.id === selectedObject.id)?.definition?.mt_symbol;
                const call = workspacePreview.collection_calls?.find(c => c.symbol === symbol);
                return <section><h3>Collection application</h3><p>{selectedMethod.collection.item_type} items · ordered · strict matching</p>
                  {call && onSourceEdit && <button type="button" className="button" onClick={() => setCollectionEditor({ existing: call })}>Edit collection bindings</button>}
                  {!call && <small>Edit this call in its defining MT class.</small>}
                </section>;
              })()}
              {inspectedOutput?.instanceId === selectedInstance?.id && inspectedOutput && (() => {
                const value = geometry?.wireframe?.port_results?.[inspectedOutput.instanceId]?.[inspectedOutput.port];
                return <div className="typed-output-inspector"><h3>{inspectedOutput.port} · strict matching</h3>{value === undefined ? <small>Result not evaluated</small> : Array.isArray(value) ? <><small>{value.length} ordered items</small><ol>{value.map((item, index) => <li key={item.id || item.index || index}><button disabled={!item.id} onClick={() => onObjectSelect?.(item.id)}>{index}: {item.id || (typeof item === 'object' ? `station ${item.index} · x ${item.position} · r ${item.radius}` : String(item))}</button></li>)}</ol></> : <pre>{JSON.stringify(value, null, 2)}</pre>}</div>;
              })()}
              {selectedInstance && (() => {
                const calls = computeCallsForInstance(recipe, geometry?.wireframe?.program_trace, selectedInstance.id);
                return calls.length ? <details className="mt-compute-trace"><summary>MT evaluation · {calls.length} calls</summary>
                  <p>These calls are derived from MT. Edit the definitions in MT Source to change expressions or mapped construction.</p>
                  <ol>{calls.map(row => <li key={row.instance_path}><strong>{row.class}</strong><code>{row.instance_path}</code><small>{row.source_path}</small>
                    {row.declared_at && <small>Called at {row.declared_at.source_path}:{row.declared_at.line}</small>}
                    <details><summary>Resolved inputs</summary><pre>{JSON.stringify(row.inputs, null, 2)}</pre></details></li>)}</ol>
                </details> : null;
              })()}
              <h3>Semantic roles</h3>
              <div className="semantic-role-list">
                {selectedRoles.map(item => <div key={item.role}>
                    <span>{item.role}</span>
                    <small>{item.source}</small>
                    <button className="icon-button danger" title="Remove semantic role" onClick={() => removeSemanticRole(item.role)}>
                      <Trash2 size={13} />
                    </button>
                  </div>)}
                <select value="" onChange={event => addSemanticRole(event.target.value)}>
                  <option value="">Add role...</option>
                  {SEMANTIC_ROLE_OPTIONS.filter(role => !selectedRoles.some(item => item.role === role)).map(role => <option key={role}>{role}</option>)}
                </select>
              </div>
              <h3>Chosen method</h3>
              {selectedMethod ? <div className="chosen-method">
                  <strong>{selectedMethod.mt_name}</strong>
                  <span>{selectedMethod.summary}</span>
                  {selectedMethod.runtime_support && <small>{selectedMethod.runtime_support.status.replaceAll('_', ' ')} · {selectedMethod.runtime_support.detail}</small>}
                  <button className="icon-button danger" title="Remove method and its generated inputs" onClick={() => setRecipe(removeMethodTree(recipe, selectedInstance.id))}>
                    <Trash2 size={15} />
                  </button>
                </div> : <p className="muted-copy">No method chosen. Select one below.</p>}
              <h3>Compatible MT methods</h3>
              <div className="method-choice-list">
                {compatibleMethods.map(method => <button className={selectedMethod?.id === method.id ? 'selected' : ''} key={method.id} onClick={() => chooseMethod(method)}>
                    <strong>{method.mt_name}</strong>
                    <span>{method.operation}</span>
                    <small>{method.source_path}</small>
                  </button>)}
                {!compatibleMethods.length && <p className="muted-copy">
                    No typed MT method can produce {selectedObject.type}.
                  </p>}
              </div>
              {selectedMethod && <>
                  {!!methodSignature(selectedMethod).value_inputs.length && <h3>Method values</h3>}
                  {methodSignature(selectedMethod).value_inputs.map(slot => <label className="coordinate-value" key={slot.name}>
                      <span>{slot.name.toUpperCase()}{selectedMethod.composite && slot.type === 'Length' ? ' (mm)' : ''}</span>
                      <select aria-label={`${selectedObject.label} ${slot.name} value source`} value={selectedInstance.value_port_bindings?.[slot.name] ? `port:${selectedInstance.value_port_bindings[slot.name].instance_id}:${selectedInstance.value_port_bindings[slot.name].port_id}` : ''} onChange={event => {
                        if (!event.target.value) { setRecipe(current => ({ ...current, methods: current.methods.map(row => row.id === selectedInstance.id ? disconnectValuePort(row, slot.name) : row) })); return; }
                        const option = valuePortOptions(recipe, catalog, slot.type, selectedInstance.id).find(row => row.value === event.target.value);
                        const result = bindValuePort(recipe, catalog, selectedInstance.id, slot.name, option.endpoint);
                        if (result.problem) setProblems([result.problem]); else setRecipe(refreshParameterStatuses(result.recipe));
                      }}><option value="">Literal / expression</option>{valuePortOptions(recipe, catalog, slot.type, selectedInstance.id).map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select>
                      {slot.type === 'PlaneSelection' ? <select aria-label={selectedObject.label + ' ' + slot.name} value={selectedInstance.values?.[slot.name]} onChange={event => updatePlane(selectedInstance.id, event.target.value)}>{['XY', 'XZ', 'YZ'].map(plane => <option key={plane}>{plane}</option>)}</select> : <input aria-label={selectedObject.label + ' ' + slot.name} value={inputDisplay(selectedMethod, slot, selectedInstance.values?.[slot.name])} onChange={event => {
                  const expression = inputValue(selectedMethod, slot, event.target.value);
                  updateValue(selectedInstance.id, slot.name, expression);
                }} />}
                    </label>)}
                  <h3>Required inputs</h3>
                  {methodSignature(selectedMethod).geometry_inputs.map(slot => {
                const bound = selectedInstance.inputs[slot.name] || [];
                const canAdd = slot.maximum === null || bound.length < slot.maximum;
                const compatible = recipe.objects.filter(item => item.id !== selectedObject.id && (INPUT_COMPATIBILITY[slot.type] || [slot.type]).includes(item.type));
                const portOptions = inputPortOptions(recipe, catalog, INPUT_COMPATIBILITY[slot.type] || [slot.type], selectedInstance.id);
                return <div className="input-slot" key={slot.name}>
                        <div className="input-slot-heading">
                          <strong>{slot.name}</strong>
                          <span>{slot.type} [{slot.minimum}, {slot.maximum ?? '*'}]</span>
                          {canAdd && <button className="icon-button" title={'Add ' + slot.name} onClick={() => addInput(slot)}>
                              <Plus size={14} />
                            </button>}
                        </div>
                        {bound.map((objectId, index) => {
                    const available = compatible.filter(item => item.id === objectId || !bound.includes(item.id));
                    const endpoint = selectedInstance.input_port_bindings?.[slot.name]?.[index];
                    const address = endpoint ? `port:${endpoint.instance_id}:${endpoint.port_id}` : '';
                    return <div className="input-binding" key={slot.name + '-' + objectId}>
                              <select aria-label={`${selectedObject.label} ${slot.name} source`} value={portOptions.some(row => row.value === address) ? address : objectId} onChange={event => bindInput(slot.name, index, event.target.value)}>
                                <optgroup label="Component output ports">{portOptions.filter(row => row.objectId === objectId || !bound.includes(row.objectId)).map(row => <option key={row.value} value={row.value}>{row.label}</option>)}</optgroup>
                                <optgroup label="Geometry objects">
                                {available.map(item => <option key={item.id} value={item.id}>
                                    {item.label} · {item.type}
                                  </option>)}
                                </optgroup>
                              </select>
                              <button className="icon-button danger" title="Remove connector" onClick={() => removeInput(slot.name, objectId)}>
                                <Trash2 size={14} />
                              </button>
                            </div>;
                  })}
                        {!bound.length && <small className="missing-input">No object connected.</small>}
                      </div>;
              })}
                </>}
            </>}
          {recipe?.coordinate_frame && !(workspacePreview.body_graph?.sections?.length === 1 && workspacePreview.body_graph.sections[0] === 'collections') && <section className="frame-editor">
              <div className="frame-heading">
                <strong>Coordinate frame</strong>
                <span>{recipe.coordinate_frame.handedness}</span>
              </div>
              <small>
                {recipe.coordinate_frame.id}
                {recipe.coordinate_frame.parent_frame_id ? ' relative to ' + recipe.coordinate_frame.parent_frame_id : ''}
              </small>
              {['x', 'y', 'z'].map(axis => <label key={axis}>
                  <span>{axis.toUpperCase()}</span>
                  <input value={recipe.coordinate_frame.axes?.[axis] || ''} onChange={event => updateFrameAxis(axis, event.target.value)} />
                </label>)}
              <p>
                Deterministic binding interprets dimensions in this local frame. The start
                section and its first point remain anchored by default.
              </p>
            </section>}
          <button className="drawer-toggle" onClick={() => setCatalogOpen(value => !value)}>
            {catalogOpen ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
            MT method catalog
          </button>
          {catalogOpen && <div className="catalog-drawer">
              {false}
              {(catalog?.methods || []).filter(item => item.selectable && methodSignature(item)).map(item => <div key={item.id}>
                    <strong>{item.mt_name}</strong>
                    <span>{item.kg1_types.join(', ')}</span>
                  </div>)}
            </div>}
          <button className="drawer-toggle" onClick={() => setSourceOpen(value => !value)}>
            {sourceOpen ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
            Node model source
          </button>
          {sourceOpen && <pre className="recipe-source">{JSON.stringify(recipe, null, 2)}</pre>}
          </fieldset>}
        </aside>)}
      </div>
      {contextMenu && <><div className="scene-context-shield" onPointerDown={() => setContextMenu(null)} onContextMenu={event => {
        event.preventDefault();
        setContextMenu(null);
      }} />
        <div className="scene-context-menu" role="menu" style={{
        left: contextMenu.x,
        top: contextMenu.y
      }}>
          <button autoFocus role="menuitem" onClick={() => {
          setContextMenu(null);
          setExtractOpen(true);
        }}><PackagePlus size={16} />Create MT class</button>
        </div></>}
      {collectionEditor && <CollectionCallEditor catalog={catalog} source={workingSource} sourcePath={workspacePreview.entry.source_path} {...collectionEditor} onClose={() => setCollectionEditor(null)} onSource={onSourceEdit} />}
      {extractOpen && <div className="modal-backdrop"><form className="modal mt-import-modal" role="dialog" aria-modal="true" aria-labelledby="create-class-title" onSubmit={createClass}>
        <div className="modal-heading"><h2 id="create-class-title">Create MT class</h2><button type="button" className="icon-button" title="Close class creation" disabled={busy} onClick={() => setExtractOpen(false)}><X size={16} /></button></div>
        <div className="modal-body"><label className="field"><span>Class name</span><input autoFocus aria-label="MT class name" value={className} required maxLength={80} pattern="[A-Za-z_][A-Za-z0-9_]*" disabled={busy} onChange={event => setClassName(event.target.value)} /></label>
          <div className="library-path" aria-label="New MT class file">{workspacePreview?.entry.source_path?.startsWith('User Library/')
            ? `${workspacePreview.entry.source_path.split('/').slice(0, 2).join('/')}/library/`
            : workspacePreview?.entry.source_path?.replace(/[^/]+$/, '')}{className || 'NewClass'}.mt</div>
          <ul aria-label="Selected class nodes">{displayNodes.filter(row => !row.hidden && selection.nodeIds.includes(row.id)).map(row => <li key={row.id}>{row.data.label}</li>)}</ul>
        </div>
        <div className="modal-actions"><button type="button" className="button" disabled={busy} onClick={() => setExtractOpen(false)}>Cancel</button><button className="button primary" disabled={busy || extractionBlocked || editingLocked} type="submit"><PackagePlus size={16} />Create class</button></div>
      </form></div>}
    </main>;
}
export default NodeModeller;
