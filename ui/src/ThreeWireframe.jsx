import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { Box, Code2, FolderPlus, RefreshCw, RotateCcw, X } from 'lucide-react';
import { api } from './model.js';
import { geometrySelection, reconcileGeneratedSelection } from './geometrySelection.js';
import { highlightedGeometryIds, nextGeometrySelection } from './geometryMultiSelection.js';
import TypedConfiguration from './TypedConfiguration.jsx';
import { InspectorConfigurationTabs } from './InstanceConfiguration.jsx';
import { sourceItemSummary } from './collectionShape.js';
import { reconcileMeshes,sameSegments,updatePositions,scenePoint } from './sceneGeometry.js';
import { previewOutputGroups,previewOutputKey,filterPreviewOutputs,sourcePreviewPayload,acceptedSourcePreview } from './previewOutputs.js';
function coordinateValue(value) {
  if (Array.isArray(value) && value.length >= 3) {
    return [Number(value[0]) || 0, Number(value[1]) || 0, Number(value[2]) || 0];
  }
  if (value && typeof value === 'object') {
    return [Number(value.x ?? value.X ?? 0) || 0, Number(value.y ?? value.Y ?? 0) || 0, Number(value.z ?? value.Z ?? 0) || 0];
  }
  return null;
}
function collectPoints(geometry) {
  const points = new Map();
  (geometry?.geometry_objects || []).forEach(item => {
    if (item.type !== 'Point') return;
    const coordinates = coordinateValue(item.coordinates);
    if (coordinates) points.set(item.id, {
      id: item.id,
      label: item.label || item.id,
      coordinates
    });
  });
  (geometry?.wireframe?.points || []).forEach(item => {
    const coordinates = coordinateValue(item.coordinates);
    if (coordinates) points.set(item.id, {
      id: item.id,
      label: item.label || item.id,
      coordinates
    });
  });
  return points;
}
function lineRelations(geometry) {
  const endpoints = new Map();
  (geometry?.geometry_relations || []).forEach(relation => {
    if (!['StartPoint', 'EndPoint'].includes(relation.predicate)) return;
    const current = endpoints.get(relation.subject_id) || {};
    endpoints.set(relation.subject_id, {
      ...current,
      [relation.predicate === 'StartPoint' ? 'start' : 'end']: relation.object_id
    });
  });
  return endpoints;
}
function geometrySegments(geometry) {
  const points = collectPoints(geometry);
  const segments = [];
  (geometry?.wireframe?.edges || []).forEach(edge => {
    if (!points.has(edge.source) || !points.has(edge.target)) return;
    segments.push({
      id: edge.id,
      source: edge.source,
      target: edge.target,
      from: points.get(edge.source).coordinates,
      to: points.get(edge.target).coordinates,
      basis: 'Geometry wireframe'
    });
  });
  (geometry?.wireframe?.curves || []).forEach(curve => {
    (curve.points || []).slice(1).forEach((to, index) => {
      const from = curve.points[index];
      if (!coordinateValue(from) || !coordinateValue(to)) return;
      segments.push({
        id: curve.id,
        source: curve.source || curve.id,
        target: curve.target || curve.id,
        from: coordinateValue(from),
        to: coordinateValue(to),
        basis: 'Curve preview'
      });
    });
  });
  if (segments.length) return {
    points,
    segments,
    meshes: geometry?.wireframe?.meshes || []
  };
  const endpoints = lineRelations(geometry);
  (geometry?.geometry_objects || []).forEach(item => {
    if (item.type !== 'Line') return;
    const pair = endpoints.get(item.id);
    if (!pair || !points.has(pair.start) || !points.has(pair.end)) return;
    segments.push({
      id: item.id,
      source: pair.start,
      target: pair.end,
      from: points.get(pair.start).coordinates,
      to: points.get(pair.end).coordinates,
      basis: 'Geometry relations'
    });
  });
  return {
    points,
    segments,
    meshes: geometry?.wireframe?.meshes || []
  };
}
function toThreePoint([x, y, z]) {
  return new THREE.Vector3(x, z, -y);
}
function boundsForSegments(segments) {
  const box = new THREE.Box3();
  segments.forEach(segment => {
    box.expandByPoint(toThreePoint(segment.from));
    box.expandByPoint(toThreePoint(segment.to));
  });
  if (box.isEmpty()) box.expandByPoint(new THREE.Vector3(0, 0, 0));
  return box;
}
const PLAN_COLORS = { keep: 0x2878aa, add: 0x138e85, change: 0xb87920, remove: 0xc44363, verify: 0x2878aa };
function ThreeScene({
  renderData,
  fitToken=0,
  selectionInfo = {},
  selectedObjectId,
  selectedObjectIds = [],
  reviewSelectedObjectIds = [],
  planFocus,
  onObjectSelect,
  onContextMenu
}) {
  const containerRef = useRef(null);
  const [error, setError] = useState('');
  const [hover, setHover] = useState(null);
  const current = useRef({}),
    repaint = useRef(null),
    view = useRef(null),
    updateScene = useRef(null), fit = useRef(null);
  current.current = {
    selectionInfo,
    selectedObjectId,
    selectedObjectIds,
    reviewSelectedObjectIds,
    planFocus,
    onObjectSelect,
    onContextMenu
  };
  useEffect(() => {
    repaint.current?.();
  }, [selectedObjectIds, reviewSelectedObjectIds, selectionInfo, planFocus]);
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return undefined;
    container.innerHTML = '';
    setError('');
    setHover(null);
    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true
      });
    } catch (exc) {
      setError(exc.message || 'WebGL is unavailable.');
      return undefined;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setClearColor(0xf7f9f9, 1);
    container.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xf7f9f9);
    const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 10000);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    const light = new THREE.HemisphereLight(0xffffff, 0xd7dde1, 1.8);
    scene.add(light);
    let segments = renderData.segments || [];
    const box = boundsForSegments(segments);
    if (!segments.length) box.makeEmpty();
    renderData.points.forEach(point => box.expandByPoint(toThreePoint(point.coordinates)));
    (renderData.meshes || []).forEach(mesh => mesh.vertices.forEach(vertex => box.expandByPoint(toThreePoint(vertex))));
    if (box.isEmpty()) box.expandByPoint(new THREE.Vector3());
    const nativeMeshes = new Map();
    let surfaceMeshes = [];
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    const radius = Math.max(size.x, size.y, size.z, 1);
    const grid = new THREE.GridHelper(Math.max(radius * 1.8, 4), 12, 0xcbd3d6, 0xe2e7e8);
    grid.position.set(center.x, Math.min(0, box.min.y), center.z);
    scene.add(grid);
    const axes = new THREE.AxesHelper(Math.max(radius * 0.35, 0.75));
    axes.position.copy(center);
    scene.add(axes);
    const linePositions = [];
    segments.forEach(segment => {
      const from = toThreePoint(segment.from);
      const to = toThreePoint(segment.to);
      linePositions.push(from.x, from.y, from.z, to.x, to.y, to.z);
    });
    const lineGeometry = new THREE.BufferGeometry();
    lineGeometry.setAttribute('position', new THREE.Float32BufferAttribute(linePositions, 3));
    const lines = new THREE.LineSegments(lineGeometry, new THREE.LineBasicMaterial({
      color: 0x18765c,
      linewidth: 2
    }));
    scene.add(lines);
    const pointMaterial = new THREE.MeshBasicMaterial({
      color: 0x18765c
    });
    const pointGeometry = new THREE.SphereGeometry(Math.max(radius * 0.008, 0.025), 10, 8);
    const markers = new Map();
    renderData.points.forEach(point => {
      const marker = new THREE.Mesh(pointGeometry, pointMaterial);
      marker.position.copy(toThreePoint(point.coordinates));
      marker.userData.objectId = point.id;
      markers.set(point.id, marker);
      scene.add(marker);
    });
    const hoverMaterial = new THREE.MeshBasicMaterial({
      color: 0xb87920
    });
    const selectedMaterial = new THREE.MeshBasicMaterial({
      color: 0x2878aa
    });
    const reviewMaterial = new THREE.MeshBasicMaterial({ color: 0xc44363 });
    const planMaterial = new THREE.MeshBasicMaterial({ color: PLAN_COLORS.keep });
    const overlays = [0xb87920, 0x2878aa, 0xc44363, PLAN_COLORS.keep].map(color => {
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(Math.max(6, segments.length * 6)), 3));
      geometry.setDrawRange(0, 0);
      const overlay = new THREE.LineSegments(geometry, new THREE.LineBasicMaterial({
        color,
        depthTest: false
      }));
      overlay.renderOrder = 2;
      overlay.frustumCulled = false;
      scene.add(overlay);
      return overlay;
    });
    const planTubeGeometry = new THREE.CylinderGeometry(1, 1, 1, 7);
    const planTubeMaterial = new THREE.MeshBasicMaterial({ color: PLAN_COLORS.keep, depthTest: false });
    let planTubes = segments.map(segment => {
      const from = toThreePoint(segment.from), to = toThreePoint(segment.to);
      const direction = new THREE.Vector3().subVectors(to, from);
      const length = direction.length();
      const tube = new THREE.Mesh(planTubeGeometry, planTubeMaterial);
      tube.position.copy(from).add(to).multiplyScalar(0.5);
      if (length > 0) tube.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.normalize());
      tube.scale.set(Math.max(radius * 0.018, 0.035), length, Math.max(radius * 0.018, 0.035));
      tube.renderOrder = 3;
      tube.visible = false;
      scene.add(tube);
      return tube;
    });
    let hoveredId = null,
      pointerStart = null;
    const highlight = () => {
      const planIds = new Set(current.current.planFocus?.geometry_ids || []);
      const planSegments = segments.filter(segment => planIds.has(segment.id));
      planSegments.forEach(segment => { planIds.add(segment.source); planIds.add(segment.target); });
      const groups = [highlightedGeometryIds(hoveredId ? [hoveredId] : [], current.current.selectionInfo, segments),
        highlightedGeometryIds(current.current.selectedObjectIds, current.current.selectionInfo, segments),
        highlightedGeometryIds(current.current.reviewSelectedObjectIds, current.current.selectionInfo, segments),
        { ids: planIds, highlighted: planSegments }];
      const color = PLAN_COLORS[current.current.planFocus?.effect] || PLAN_COLORS.keep;
      planMaterial.color.setHex(color);
      planTubeMaterial.color.setHex(color);
      overlays[3].material.color.setHex(color);
      const planLineIds = new Set(planSegments.map(segment => segment.id));
      planTubes.forEach((tube, index) => { tube.visible = planLineIds.has(segments[index].id); });
      surfaceMeshes.forEach(mesh => {
        const id = mesh.userData.objectId;
        mesh.material.color.set(groups[1].ids.has(id) ? '#2878aa' : groups[0].ids.has(id) ? '#b87920' : mesh.userData.displayColor || '#60a99c');
      });
      markers.forEach((marker, id) => {
        marker.material = groups[3].ids.has(id) ? planMaterial : groups[2].ids.has(id) ? reviewMaterial : groups[1].ids.has(id) ? selectedMaterial : groups[0].ids.has(id) ? hoverMaterial : pointMaterial;
      });
      groups.forEach(({
        highlighted
      }, index) => {
        const geometry = overlays[index].geometry,
          positions = geometry.attributes.position;
        geometry.setDrawRange(0, highlighted.length * 2);
        highlighted.forEach((segment, edge) => {
          [segment.from, segment.to].forEach((point, vertex) => {
            const value = toThreePoint(point);
            positions.setXYZ(edge * 2 + vertex, value.x, value.y, value.z);
          });
        });
        positions.needsUpdate = true;
      });
    };
    repaint.current = highlight;
    highlight();
    const raycaster = new THREE.Raycaster(),
      pointer = new THREE.Vector2();
    const pick = event => {
      const rect = renderer.domElement.getBoundingClientRect();
      if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) return null;
      pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
      raycaster.params.Line.threshold = camera.position.distanceTo(controls.target) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * 16 / rect.height;
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects([...markers.values(), lines, ...surfaceMeshes], false);
      const marker = hits.find(hit => markers.has(hit.object.userData.objectId));
      const solid = hits.find(hit => hit.object.userData.isNativeSolid);
      if(solid && (!marker || solid.distance <= marker.distance))return solid.object.userData.objectId;
      if (marker) return marker.object.userData.objectId;
      const line = hits.find(hit => hit.object === lines);
      if (line) return segments[Math.floor(line.index / 2)]?.id;
      return hits.find(hit => hit.object.userData.objectId)?.object.userData.objectId || null;
    };
    const move = event => {
      hoveredId = event.buttons ? null : pick(event);
      const rect = renderer.domElement.getBoundingClientRect(),
        hit = current.current.selectionInfo[hoveredId];
      const info = current.current.selectionInfo[hit?.hoverInstanceId] || hit;
      setHover(info ? {
        ...info,
        hit,
        x: Math.max(8, Math.min(event.clientX - rect.left + 14, rect.width - 250)),
        y: Math.max(8, Math.min(event.clientY - rect.top + 14, rect.height - 160))
      } : null);
      renderer.domElement.style.cursor = event.buttons ? 'grabbing' : hoveredId ? 'pointer' : 'grab';
      highlight();
    };
    const down = event => {
      if (event.button === 0) pointerStart = [event.clientX, event.clientY];
    };
    const up = event => {
      if (event.button === 0 && pointerStart && Math.hypot(event.clientX - pointerStart[0], event.clientY - pointerStart[1]) < 5)
        current.current.onObjectSelect?.(pick(event), event.ctrlKey || event.metaKey);
      pointerStart = null;
    };
    const context = event => {
      event.preventDefault();
      setHover(null);
      current.current.onContextMenu?.({ x: event.clientX, y: event.clientY });
    };
    const leave = () => {
      hoveredId = null;
      setHover(null);
      highlight();
    };
    renderer.domElement.addEventListener('pointermove', move);
    renderer.domElement.addEventListener('pointerdown', down);
    renderer.domElement.addEventListener('pointerup', up);
    renderer.domElement.addEventListener('contextmenu', context);
    renderer.domElement.addEventListener('pointerleave', leave);
    let currentBox=box,currentRadius=radius;
    const fitView=()=>{
      const center=currentBox.getCenter(new THREE.Vector3()),size=currentBox.getSize(new THREE.Vector3());
      const radius=Math.max(size.x,size.y,size.z,1);
      controls.target.copy(center);
      camera.position.set(center.x+radius*1.4,center.y+radius*.9,center.z+radius*1.65);
      controls.update();
    };
    fit.current=fitView;
    if(view.current){controls.target.copy(view.current.target);camera.position.copy(view.current.position);}
    else fitView();
    const inspectCamera=()=>{
      // Keep useful depth precision for thin native layers at assembly scale,
      // while allowing close inspection as the orbit camera approaches its target.
      const distance=camera.position.distanceTo(controls.target);
      camera.near=Math.max(Math.min(currentRadius/100,distance/10),.0001);
      camera.far=Math.max(currentRadius*20,distance*4,100);
      camera.updateProjectionMatrix();
      container.dataset.cameraPosition=JSON.stringify(camera.position.toArray());
      container.dataset.cameraTarget=JSON.stringify(controls.target.toArray());
    };
    controls.addEventListener('change',inspectCamera);
    const update=data=>{
      const nextSegments=data.segments || [];
      const changed=!sameSegments(segments,nextSegments);
      const counts=reconcileMeshes(scene,nativeMeshes,data.meshes || []);
      surfaceMeshes=[...nativeMeshes.values()];
      if(changed){
        segments=nextSegments;
        updatePositions(lineGeometry,segments.flatMap(row=>[...scenePoint(row.from),...scenePoint(row.to)]));
        for(const tube of planTubes)scene.remove(tube);
        planTubes=segments.map(segment=>{
          const from=toThreePoint(segment.from),to=toThreePoint(segment.to),direction=new THREE.Vector3().subVectors(to,from);
          const length=direction.length(),tube=new THREE.Mesh(planTubeGeometry,planTubeMaterial);
          tube.position.copy(from).add(to).multiplyScalar(.5);
          if(length>0)tube.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),direction.normalize());
          tube.scale.set(Math.max(radius*.018,.035),length,Math.max(radius*.018,.035));
          tube.renderOrder=3;tube.visible=false;scene.add(tube);return tube;
        });
        for(const overlay of overlays)if(overlay.geometry.attributes.position.count<segments.length*2){
          overlay.geometry.dispose();overlay.geometry=new THREE.BufferGeometry();
          overlay.geometry.setAttribute('position',new THREE.Float32BufferAttribute(new Float32Array(Math.max(6,segments.length*6)),3));
        }
      }
      for(const [id,marker] of markers)if(!data.points.has(id)){scene.remove(marker);markers.delete(id);}
      data.points.forEach(point=>{
        let marker=markers.get(point.id);
        if(!marker){marker=new THREE.Mesh(pointGeometry,pointMaterial);marker.userData.objectId=point.id;markers.set(point.id,marker);scene.add(marker);}
        marker.position.copy(toThreePoint(point.coordinates));
      });
      currentBox=new THREE.Box3();
      segments.forEach(row=>{currentBox.expandByPoint(toThreePoint(row.from));currentBox.expandByPoint(toThreePoint(row.to));});
      data.points.forEach(point=>currentBox.expandByPoint(toThreePoint(point.coordinates)));
      (data.meshes || []).forEach(mesh=>mesh.vertices.forEach(point=>currentBox.expandByPoint(toThreePoint(point))));
      if(currentBox.isEmpty())currentBox.expandByPoint(new THREE.Vector3());
      const newRadius=Math.max(...currentBox.getSize(new THREE.Vector3()).toArray(),1);
      currentRadius=newRadius;
      grid.position.set(currentBox.getCenter(new THREE.Vector3()).x,Math.min(0,currentBox.min.y),currentBox.getCenter(new THREE.Vector3()).z);
      grid.scale.setScalar(newRadius/radius);axes.scale.setScalar(newRadius/radius);
      container.dataset.meshUpdates=JSON.stringify(counts);
      container.dataset.lineBufferUpdated=String(changed);
      container.dataset.sceneUpdates=String(Number(container.dataset.sceneUpdates || 0)+1);
      hoveredId=null;setHover(null);highlight();inspectCamera();
    };
    updateScene.current=update;
    update(renderData);
    controls.update();inspectCamera();
    const resize = () => {
      const width = Math.max(container.clientWidth, 1);
      const height = Math.max(container.clientHeight, 1);
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(container);
    resize();
    let frame = 0;
    const animate = () => {
      controls.update();
      renderer.render(scene, camera);
      frame = window.requestAnimationFrame(animate);
    };
    animate();
    return () => {
      view.current = { position: camera.position.clone(), target: controls.target.clone() };
      renderer.domElement.removeEventListener('pointermove', move);
      renderer.domElement.removeEventListener('pointerdown', down);
      renderer.domElement.removeEventListener('pointerup', up);
      renderer.domElement.removeEventListener('contextmenu', context);
      renderer.domElement.removeEventListener('pointerleave', leave);
      repaint.current = null;
      updateScene.current=null;fit.current=null;
      controls.removeEventListener('change',inspectCamera);
      window.cancelAnimationFrame(frame);
      observer.disconnect();
      controls.dispose();
      const resources = new Set([pointGeometry,pointMaterial, hoverMaterial, selectedMaterial, reviewMaterial, planMaterial,planTubeGeometry,planTubeMaterial]);
      scene.traverse(object => {
        if (object.geometry) resources.add(object.geometry);
        (Array.isArray(object.material) ? object.material : [object.material]).filter(Boolean).forEach(material => resources.add(material));
      });
      resources.forEach(resource => resource.dispose());
      renderer.dispose();
      renderer.forceContextLoss();
      container.innerHTML = '';
    };
  }, []);
  useEffect(()=>{updateScene.current?.(renderData);},[renderData]);
  useEffect(()=>{if(fitToken)fit.current?.();},[fitToken]);
  return <div className="three-scene-shell" data-selected-output-port={selectionInfo[selectedObjectId]?.outputPort || ''} data-producing-method-id={selectionInfo[selectedObjectId]?.methodInstanceId || ''}>
      <div className="three-scene" ref={containerRef} data-point-count={renderData.points.size} data-curve-count={new Set(renderData.segments.filter(row=>row.basis==='Curve preview').map(row=>row.id)).size} data-mesh-count={(renderData.meshes || []).length} data-triangle-count={(renderData.meshes || []).reduce((count, mesh) => count + mesh.triangles.length, 0)} data-selected-object-id={selectedObjectId || ''} data-selected-object-ids={selectedObjectIds.join(',')} data-review-object-ids={reviewSelectedObjectIds.join(',')} data-selected-instance-id={selectionInfo[selectedObjectId]?.hoverInstanceId || selectedObjectId || ''} data-plan-step={planFocus?.id || ''} data-plan-geometry-ids={planFocus?.geometry_ids?.join(',') || ''} data-plan-line-count={renderData.segments.filter(segment => planFocus?.geometry_ids?.includes(segment.id)).length} />
      <button type="button" className="three-fit-view" aria-label="Fit geometry in view" onClick={()=>fit.current?.()}><Box size={15}/>Fit view</button>
      {hover && <div className="three-object-tooltip" data-object-id={hover.hit.id} data-instance-id={hover.id} data-highlighted-object-ids={hover.hit.hoverObjectIds.join(',')} style={{
      left: hover.x,
      top: hover.y
    }}>
        <strong>{hover.label}</strong><code>{hover.id}</code><small>{hover.method || hover.type}</small>
        {hover.id !== hover.hit.id && <small className="three-tooltip-member">{hover.hit.label}<br />{hover.hit.method || hover.hit.type}</small>}
      </div>}
      {error && <div className="three-empty">{error}</div>}
    </div>;
}
export function WireframePreview({
  wireframe
}) {
  const renderData = useMemo(() => geometrySegments({
    wireframe
  }), [wireframe]);
  return renderData.points.size || renderData.segments.length || renderData.meshes?.length ? <ThreeScene renderData={renderData} /> : <div className="three-empty"><Box size={24} /><strong>No point-line realization</strong></div>;
}
export default function ThreeWireframe({
  designId,
  geometryScope,
  componentId,
  geometry,
  geometryRevision,
  recipePreview,
  onParameterChange,
  onParameterEdit,
  onVisibilityEdit,
  configurationParameters = [],
  replacementConfiguration,
  instanceInspector,
  onReset,
  onSave,
  saving,
  dockHeader,
  rightPanelContent,
  dockTarget,
  libraryPreviewPath = '',
  librarySource = '',
  sourceWorkspace = null,
  catalog,
  selectedObjectId,
  reviewSelectedObjectIds = [],
  onObjectSelect,
  onCreateGroup,
  onShowSource,
  onOpenMTDefinition,
  previewGeometry = false,
  editingLocked = false,
  planFocus = null
}) {
  const [evaluated, setEvaluated] = useState(null);
  const [loadingRecipe, setLoadingRecipe] = useState(false);
  const [message, setMessage] = useState('');
  const [selectedObjectIds, setSelectedObjectIds] = useState([]);
  const [contextMenu, setContextMenu] = useState(null);
  const [groupOpen, setGroupOpen] = useState(false);
  const [groupName, setGroupName] = useState('');
  const [groupError, setGroupError] = useState('');
  const [groupBusy, setGroupBusy] = useState(false);
  const [hiddenOutputs,setHiddenOutputs]=useState(new Set());
  const [isolatedOutput,setIsolatedOutput]=useState(null);
  const [colorOutputs,setColorOutputs]=useState(true);
  const [inspectionFit,setInspectionFit]=useState(0);
  useEffect(()=>setHiddenOutputs(new Set()),[libraryPreviewPath]);
  const selectedIdsRef = useRef([]);
  const previousWireframe=useRef(null);
  const emittedSelection = useRef(undefined);
  useEffect(() => {
    selectedIdsRef.current = [];
    previousWireframe.current=null;
    setSelectedObjectIds([]);
    setContextMenu(null);
    setGroupOpen(false);
    setGroupName('');
  }, [designId]);
  useEffect(() => {
    if (!contextMenu && !groupOpen) return undefined;
    const closeOnEscape = event => {
      if (event.key !== 'Escape') return;
      setContextMenu(null);
      if (!groupBusy) setGroupOpen(false);
    };
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, [contextMenu, groupOpen, groupBusy]);
  useEffect(() => {
    if (emittedSelection.current === selectedObjectId) {
      emittedSelection.current = undefined;
      return;
    }
    const next = selectedObjectId ? [selectedObjectId] : [];
    selectedIdsRef.current = next;
    setSelectedObjectIds(next);
  }, [selectedObjectId]);
  const route = '/api/library/evaluate';
  const parameterValues = useMemo(() => Object.fromEntries((geometry?.parameters || []).map(item => [item.id, item.default_value])), [geometry?.parameters]);
  const preview = recipePreview?.designId === designId && recipePreview?.recipe?.owner_id === (geometryScope === 'product' ? designId : componentId) && recipePreview.recipe.goal_revision_id === geometryRevision ? recipePreview.recipe : null;
  const acceptedPreview=useMemo(()=>acceptedSourcePreview({workspace:sourceWorkspace,sourcePath:libraryPreviewPath,
    source:librarySource,geometry,recipe:preview || sourceWorkspace?.recipe}),[sourceWorkspace,libraryPreviewPath,librarySource,geometry,preview]);
  useEffect(() => {
    let cancelled = false;
    setMessage('');
    if(acceptedPreview){
      setEvaluated(acceptedPreview);setMessage(acceptedPreview.warnings.join('; '));setLoadingRecipe(false);
      return ()=>{cancelled=true;};
    }
    if (!route || !geometryRevision && !libraryPreviewPath) return () => {
      cancelled = true;
    };
    setLoadingRecipe(true);
    const timer = window.setTimeout(() => api(route, {
      method: 'POST',
      body: JSON.stringify(sourcePreviewPayload({sourcePath:libraryPreviewPath,source:librarySource,
        parameterValues,geometry:previewGeometry?geometry:null,recipe:preview}))
    }).then(result => {
      if (cancelled) return;
      setEvaluated(result);
      setMessage((result.warnings || []).join('; '));
    }).catch(error => {
      if (cancelled) return;
      setEvaluated(null);
      setMessage(error.message);
    }).finally(() => {
      if (!cancelled) setLoadingRecipe(false);
    }), 150);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [route, geometryRevision, parameterValues, preview, libraryPreviewPath, librarySource, previewGeometry, previewGeometry ? geometry : null,acceptedPreview]);
  const completeRenderData = useMemo(() => geometrySegments({
    wireframe: evaluated?.wireframe
  }), [evaluated]);
  const outputGroups=useMemo(()=>previewOutputGroups(evaluated?.wireframe),[evaluated]);
  useEffect(()=>{if(isolatedOutput&&!outputGroups.some(g=>g.key===isolatedOutput))setIsolatedOutput(null);},[outputGroups,isolatedOutput]);
  const renderData=useMemo(()=>{
    const filtered=filterPreviewOutputs(completeRenderData,evaluated?.wireframe,hiddenOutputs,isolatedOutput);
    const colors=new Map(outputGroups.map(g=>[g.key,g.color]));
    return {...filtered,meshes:filtered.meshes.map(row=>({...row,displayColor:row.color || (colorOutputs?colors.get(previewOutputKey(row)):null)}))};
  },[completeRenderData,evaluated,hiddenOutputs,isolatedOutput,colorOutputs,outputGroups]);
  const basis = evaluated?.basis || (loadingRecipe ? 'Evaluating' : 'No line geometry');
  const selectionInfo = useMemo(() => geometrySelection({ ...geometry, wireframe: evaluated?.wireframe }, preview, catalog), [geometry, preview, catalog, evaluated]);
  const selectInScene = (hit, additive = false) => {
    const id = selectionInfo[hit]?.hoverInstanceId || hit;
    const next = nextGeometrySelection(selectedIdsRef.current, id, additive);
    selectedIdsRef.current = next;
    setSelectedObjectIds(next);
    setContextMenu(null);
    const focused = next.at(-1) || null;
    emittedSelection.current = focused;
    onObjectSelect?.(focused, next.length > 1);
  };
  const clearSelection = () => selectInScene(null, false);
  const toggleOutput=async (group,visible)=>{
    if(!visible&&isolatedOutput===group.key)setIsolatedOutput(null);
    if(onVisibilityEdit){
      try {await onVisibilityEdit(group,visible);setMessage('Visibility applied to MT draft. Save the MT file to persist it.');}
      catch(error){setMessage(error.message);return;}
    } else setHiddenOutputs(previous=>{const next=new Set(previous);visible?next.delete(group.key):next.add(group.key);return next;});
    if(!visible && selectedIdsRef.current.some(id=>group.ids.has(id)))clearSelection();
  };
  const createGroup = async event => {
    event.preventDefault();
    if (!onCreateGroup || selectedIdsRef.current.length < 2) return;
    setGroupBusy(true);
    setGroupError('');
    try {
      const id = await onCreateGroup(selectedIdsRef.current, groupName.trim());
      setGroupOpen(false);
      setGroupName('');
      if (id) selectInScene(id, false);
    } catch (error) {
      setGroupError(error.message);
    } finally {
      setGroupBusy(false);
    }
  };
  const selectedInfo = selectionInfo[selectedObjectId];
  const selectedCurve=(evaluated?.wireframe?.curves || []).find(row=>row.id===selectedObjectId);
  const inspectedMeshes=(renderData.meshes || []).filter(mesh=>mesh.id===selectedObjectId || renderData.meshes.length===1);
  const renderedIds = [...new Set([...renderData.points.keys(), ...renderData.segments.map(row => row.id), ...(renderData.meshes || []).map(row => row.id),
    ...(geometry?.geometry_objects || []).filter(row => row.type === 'GeometricAssembly').map(row => row.id)])];
  useEffect(() => {
    if (!evaluated) return;
    const previous = previousWireframe.current;
    previousWireframe.current=evaluated.wireframe;
    if (instanceInspector?.selectionByName) return;
    const next = reconcileGeneratedSelection(selectedIdsRef.current,previous,evaluated.wireframe,renderedIds);
    if (next.length === selectedIdsRef.current.length && next.every((id,i)=>id===selectedIdsRef.current[i])) return;
    selectedIdsRef.current = next;
    setSelectedObjectIds(next);
    emittedSelection.current = next.at(-1) || null;
    onObjectSelect?.(emittedSelection.current, next.length > 1);
  }, [evaluated]);
  const visibleParameters = instanceInspector ? geometry?.parameters || [] : selectedObjectIds.length > 1 ? [] : selectedInfo ? (geometry?.parameters || []).filter(row => selectedInfo.parameterIds.includes(row.id)) : geometry?.parameters || [];
  const visibleConfiguration=instanceInspector ? configurationParameters : selectedObjectIds.length>1?[]:selectedInfo?configurationParameters.filter(p=>
    selectedInfo.configurationDependencies?.includes(p.name) || visibleParameters.some(n=>n.source_symbol===p.name || n.label===p.name)):configurationParameters;
  const origin=selectedInfo?.parameterOrigin;
  const visibleCurveCount=new Set(renderData.segments.filter(row=>row.basis==='Curve preview').map(row=>row.id)).size;
  const canGroup = Boolean(onCreateGroup && selectedObjectIds.length >= 2 && !editingLocked && !saving && !groupBusy);
  const inspectorParameters = <>
    {replacementConfiguration}
    <div className="three-parameter-heading">
      <strong>{instanceInspector ? 'Assembly parameters' : selectedObjectIds.length > 1 ? 'Selection' : selectedInfo ? 'Driving parameters' : 'Dimensions'}</strong>
      <button className="icon-button" title="Reset dimensions to the source baseline" onClick={onReset} disabled={saving || editingLocked}>
        <RotateCcw size={15} />
      </button>
    </div>
    {geometry?.baseline_kind && <small className="three-baseline">{geometry.baseline_kind}</small>}
    {selectedObjectIds.length === 1 && selectedInfo && !visibleParameters.length && !visibleConfiguration.length && <p className="three-fixed-object">No driving parameters</p>}
    {!!visibleConfiguration.length && <TypedConfiguration parameters={visibleConfiguration} onEdit={onParameterEdit} locked={saving||editingLocked} focusRows={origin && !instanceInspector ? {[origin.parameter]:origin.row} : {}}/>}
    {visibleParameters.filter(parameter=>!configurationParameters.some(p=>p.name===parameter.source_symbol || p.name===parameter.label)).map(parameter => <label className="three-parameter" key={parameter.id}>
      <span>{parameter.label}</span>
      <div>
        <input type={typeof parameter.default_value === 'number' ? 'number' : 'text'} aria-label={parameter.label} value={parameter.default_value ?? ''} min={parameter.minimum} max={parameter.maximum} step="any" disabled={saving || editingLocked || parameter.editable === false || parameter.parameter_role === 'Derived'} onChange={event => onParameterChange(parameter.id, event.target.value === '' ? '' : Number(event.target.value))} />
        <small>{parameter.unit}</small>
      </div>
    </label>)}
  </>;
  return <section className="three-workspace">
      <div className="three-toolbar">
        <div className="three-title">
          <Box size={16} />
          <strong>{renderData.meshes?.length ? '3D geometry' : '3D wireframe'}</strong>
          <span>{basis}</span>
        </div>
        <div className="three-stats">
          {loadingRecipe && <span><RefreshCw className="spin" size={13} />Loading node model</span>}
          <span>{renderData.points.size} points</span>
          <span>{renderData.segments.filter(segment => segment.basis !== 'Curve preview').length} lines</span>
          {!!visibleCurveCount && <span>{visibleCurveCount} curves</span>}
          {!!renderData.meshes?.length && <span>{renderData.meshes.length} kernel result · {renderData.meshes[0].kind}</span>}
          {selectedObjectIds.length > 1 && <span>{selectedObjectIds.length} selected</span>}
        </div>
      </div>
      <div className="three-layout">
        <div className="three-viewport">
          {renderData.points.size || renderData.segments.length || renderData.meshes?.length ? <ThreeScene key={libraryPreviewPath || designId} fitToken={inspectionFit} renderData={renderData} selectionInfo={selectionInfo} selectedObjectId={selectedObjectId} selectedObjectIds={selectedObjectIds} reviewSelectedObjectIds={reviewSelectedObjectIds} planFocus={planFocus} onObjectSelect={selectInScene} onContextMenu={setContextMenu} /> : <div className="three-empty">
              {loadingRecipe ? <RefreshCw className="spin" size={26} /> : <Box size={26} />}
              <strong>{loadingRecipe ? 'Evaluating geometry' : hiddenOutputs.size ? 'All outputs are hidden' : 'No geometry available'}</strong>
              <span>{message}</span>
            </div>}
          {message && (renderData.points.size > 0 || renderData.meshes?.length) && <div className="three-message">{message}</div>}
          {planFocus && <div className={`three-plan-status plan-${planFocus.effect}`} role="status">{planFocus.title}</div>}
          {editingLocked && <div className="three-edit-status" role="status">MT edit pending. Showing the last valid model.</div>}
          {contextMenu && <><div className="scene-context-shield" onPointerDown={() => setContextMenu(null)} onContextMenu={event => { event.preventDefault(); setContextMenu(null); }} /><div className="scene-context-menu" role="menu" style={{ left: Math.max(4, Math.min(contextMenu.x, window.innerWidth - 220)), top: Math.max(4, Math.min(contextMenu.y, window.innerHeight - 100)) }}>
            <button role="menuitem" disabled={!canGroup} title={!onCreateGroup ? 'Open a User Library project MT file' : ''} onClick={() => { setContextMenu(null); setGroupError(''); setGroupOpen(true); }}><FolderPlus size={15} />Create MT group{selectedObjectIds.length > 1 ? ` (${selectedObjectIds.length})` : ''}</button>
            <button role="menuitem" disabled={!selectedObjectIds.length} onClick={clearSelection}><X size={15} />Clear selection</button>
          </div></>}
        </div>
        {((panel) => dockTarget ? createPortal(panel, dockTarget) : panel)(<aside className="three-parameters">
          {dockHeader}
          {rightPanelContent || <>
          {onObjectSelect && <div className="three-object-selection"><label><span>Object</span><select aria-label="Selected geometry object" value={selectedObjectIds.length > 1 ? '' : renderedIds.includes(selectedObjectId) ? selectedObjectId : ''} onChange={event => selectInScene(event.target.value || null, false)}>
            <option value="">All geometry</option>{renderedIds.map(id => <option key={id} value={id}>{selectionInfo[id]?.label || id}</option>)}</select></label>
            {selectedObjectIds.length > 1 ? <div className="three-multi-selection"><div className="selected-geometry-heading"><strong>{selectedObjectIds.length} objects selected</strong><button className="icon-button" title="Clear geometry selection" onClick={clearSelection}><X size={14} /></button></div>
              <ul>{selectedObjectIds.map(id => <li key={id}>{selectionInfo[id]?.label || id}</li>)}</ul>
              <button className="tool-button" disabled={!canGroup} onClick={() => { setGroupError(''); setGroupOpen(true); }}><FolderPlus size={14} />Create MT group</button></div> : selectedInfo && <><div className="selected-geometry-heading"><strong>{selectedInfo.label}</strong><button className="icon-button" title="Clear geometry selection" onClick={clearSelection}><X size={14} /></button></div>
              <code>{selectedInfo.symbol}</code><small>{selectedInfo.method || selectedInfo.type}</small>
              {selectedInfo.generatedIndex !== undefined && <small>{selectedInfo.station?.position!==undefined ? <>Station {selectedInfo.generatedIndex} · position {selectedInfo.station.position} m · radius {selectedInfo.station.radius?.toFixed(4)} m</> : <>Generated item {selectedInfo.generatedIndex}{selectedInfo.station?.coordinates ? ` · source point (${selectedInfo.station.coordinates.join(', ')}) m` : selectedInfo.station!==undefined && ` · input ${sourceItemSummary(selectedInfo.station)}`}</>}</small>}
              {selectedInfo.outputPort && <small>Output {selectedInfo.outputPort} · {selectedInfo.methodInstanceId}</small>}
              {selectedInfo.collectionPath && <small>Collection path {selectedInfo.collectionPath.map(i=>'['+i+']').join('')}</small>}
              {selectedInfo.callChain?.length>0 && <details><summary>MT instance provenance</summary><ol>{selectedInfo.callChain.map((call,i)=><li key={i}><code>{call.instance_path}.{call.output_port}</code><small>{call.source_path}</small></li>)}</ol></details>}
              {selectedInfo.sourcePoints?.length>0 && <details><summary>Ordered source points · {selectedInfo.sourcePoints.length}</summary><ol>{selectedInfo.sourcePoints.map((point,i)=><li key={i}><code>{point.geometry_id || point.id || i}</code><small>({point.coordinates.join(', ')}) m</small></li>)}</ol></details>}
              {onShowSource && <button className="tool-button" onClick={onShowSource}><Code2 size={14} />MT declaration</button>}</>}
          {selectedInfo?.authoredAt?.source_path && onOpenMTDefinition && <button className="tool-button" onClick={()=>onOpenMTDefinition(selectedInfo.authoredAt.source_path)}><Code2 size={14}/>Open producing MT · line {selectedInfo.authoredAt.line}</button>}
          </div>}
          {outputGroups.length>0 && <fieldset className="three-output-visibility"><legend>Visible outputs</legend>
            <label><input type="checkbox" checked={colorOutputs} onChange={e=>setColorOutputs(e.target.checked)}/>Color solids by output</label>
            <small>Inspect only isolates an output temporarily. Visibility checkboxes update the MT draft.</small>
            {isolatedOutput&&<button type="button" className="button" onClick={()=>{setIsolatedOutput(null);setInspectionFit(n=>n+1);}}>Show all outputs</button>}
            {outputGroups.map(group=><div key={group.key} style={{display:'flex',alignItems:'center',gap:6}}>
              <label style={{flex:1}}><input type="checkbox" aria-label={`Show ${group.label}`} checked={group.visible && !hiddenOutputs.has(group.key)} disabled={editingLocked} onChange={event=>toggleOutput(group,event.target.checked)}/>
                <span style={{display:'inline-block',width:10,height:10,background:colorOutputs?group.color:'#60a99c',borderRadius:2}}/>
                <span>{group.label} · {group.count}</span></label>
              <button type="button" className="button" aria-label={`Inspect only ${group.label}`} disabled={!group.visible} onClick={()=>{setIsolatedOutput(group.key);clearSelection();setInspectionFit(n=>n+1);}}>Only</button>
            </div>)}
          </fieldset>}
          {instanceInspector ? <InspectorConfigurationTabs active={instanceInspector.active} onChange={instanceInspector.onChange}
            parameters={inspectorParameters} instances={instanceInspector.content}/> : inspectorParameters}
          {selectedCurve?.length!==undefined && <div className="kernel-surface-info"><strong>valid · {selectedCurve.representation}</strong><small>{selectedCurve.backend}</small><small>{selectedCurve.segment_count} segments · length {selectedCurve.length.toFixed(6)} m</small></div>}
          {renderData.meshes?.length>1 && <div className="kernel-surface-info"><strong>{renderData.meshes.length} native geometry results</strong>{renderData.meshes.some(m=>m.volume!==undefined) && <small>total volume {renderData.meshes.reduce((sum,m)=>sum+(m.volume || 0),0).toFixed(6)} m³</small>}<small>Select a result to inspect its measurements.</small></div>}
          {inspectedMeshes.map(mesh => <div className="kernel-surface-info" key={mesh.id}><strong>{mesh.status} · {mesh.representation || mesh.kind}</strong><small>{mesh.backend}</small><small>{mesh.face_count} faces · {mesh.triangles.length} triangles · area {mesh.area.toFixed(4)} m²</small>{mesh.volume!==undefined && <small>volume {mesh.volume.toFixed(6)} m³ · {mesh.closed ? 'closed' : 'open'}</small>}{mesh.radius!==undefined && <small>radius {mesh.radius} m · center ({mesh.center.join(', ')}) m</small>}{mesh.axis_length!==undefined && <><small>axis length {mesh.axis_length.toFixed(6)} m · flat caps</small><small>start ({mesh.axis_start.join(', ')}) m · end ({mesh.axis_end.join(', ')}) m</small></>}{mesh.profile_order && <details><summary>Loft input order</summary><ol>{mesh.profile_order.map(id => <li key={id}><button onClick={() => selectInScene(id)}>{selectionInfo[id]?.label || id}</button></li>)}</ol></details>}</div>)}
          {(evaluated?.measurements || []).map(item => <div className="three-measurement" key={item.id}>
              <span>{item.label}</span><strong>{Number(item.value.toFixed(4))} {item.unit}</strong>
            </div>)}
          {geometry?.fixed_topology?.station_count && <div className="three-measurement"><span>Ribs</span><strong>{geometry.fixed_topology.station_count}</strong></div>}
          </>}
        </aside>)}
      </div>
      {groupOpen && <div className="modal-backdrop"><form className="modal" role="dialog" aria-modal="true" aria-labelledby="geometry-group-title" onSubmit={createGroup}>
        <div className="modal-heading"><h2 id="geometry-group-title">Create MT group</h2><button type="button" className="icon-button" title="Close" disabled={groupBusy} onClick={() => setGroupOpen(false)}><X size={16} /></button></div>
        <div className="modal-body"><label className="field"><span>Group name</span><input autoFocus aria-label="Group name" required maxLength={80} pattern="[A-Za-z_][A-Za-z0-9_]*" value={groupName} onChange={event => setGroupName(event.target.value)} /></label>
          <div className="library-path" aria-label="New MT group file">{libraryPreviewPath.split('/').slice(0, 2).join('/')}/library/{groupName || 'GroupName'}.mt</div>
          <p>{selectedObjectIds.length} geometry objects</p>{groupError && <p className="three-group-error" role="alert">{groupError}</p>}</div>
        <div className="modal-actions"><button type="button" className="button" disabled={groupBusy} onClick={() => setGroupOpen(false)}>Cancel</button><button className="button primary" disabled={groupBusy || !canGroup}>{groupBusy ? 'Creating...' : 'Create MT group'}</button></div>
      </form></div>}
    </section>;
}
