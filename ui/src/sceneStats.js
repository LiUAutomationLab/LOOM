// The status bar's model counts (bodies, volume, size) come from the 3D scene as `mt-scene-stats`. A model with nothing to draw has no scene,
// so nothing was sent and the bar kept the counts of the model before it: a new, empty assembly read "3 bodies, 146,800 mm3, 140 x 110 x 30 mm"
// (hands-on HA-02, 2026-12-08). ThreeWireframe sends these instead when it shows no scene.

// Nothing on screen: no points, curves or solids.
export const sceneIsEmpty = renderData => !(renderData?.points?.size || renderData?.segments?.length || renderData?.meshes?.length || renderData?.pictures?.length);

// What the status bar is told while no scene is drawn: no counts while the model is still loading, else none of anything.
export const emptySceneStats = loading => (loading ? null : { bodies: 0, volume: 0, size: null });
