"""Kernel operation packages.

Each module here may define:

    KERNEL_OPS = {'opName': (inputs, outputs, routing, implementation, description), ...}   # same row shape as geometry_kernel.KERNEL
    BUILDERS = {'spec_op': make_function, ...}                                              # build-spec ops for geometry_kernel._BUILDERS
    EXTENDS = {'existingOp': ({'newInput': 'Type', ...}, wrap)}                             # optional inputs added to an operation
                                                                                            # already defined: wrap(impl) -> new impl
    EXTENDS = {'existingOp': ({'newInput': 'Type'}, wrap, {'newOutput': 'Type'})}           # ... and outputs: wrap(impl) then returns a dict

EXTENDS keeps an operation's name (and so every saved model that uses it) while giving it more options: the inputs are added to its contract
and routing, and wrap(impl) returns the implementation that reads them. The new inputs must be optional in the classes (defaults that keep
today's result), and the wrapped implementation must give the same build spec when they are left at those defaults.

geometry_kernel loads the modules in ORDER (below) just before it freezes OPERATION_NAMES, so a new feature
package adds operations in its own file instead of editing the shared KERNEL table: add the file, then its name at the end of ORDER.
The order matters: EXTENDS wrappers of one operation are applied in it. It is the old file-name order of the p<number>_ files,
kept when they were renamed after what they do (2026-12-07); a module missing from ORDER, or listed and missing, stops the import. A name already in KERNEL or _BUILDERS is refused,
so two packages can never silently replace each other's operations.

Modules are imported while geometry_kernel is still finishing its own import: import helpers from it at module level only if they are
defined above the KERNEL table (all helpers are), and import anything else inside functions.
"""

ORDER = (
    'model_options', 'tool_options', 'assemble_options', 'model_options_more', 'insert_options', 'sheet_options', 'sketch_options',
    'surface_options', 'surface_fillet', 'up_to_body_fillets', 'wrap_profile', 'construct', 'model_tools', 'axis_picks', 'direction_from',
    'sheet_more', 'turned_fasteners', 'colour', 'flex', 'shaped_tube', 'junction_blend', 'subd', 'exchange', 'surfaces', 'finish',
    'mesh_tools', 'spiral', 'part_tools', 'knurl_indent', 'radiate_mid', 'tab_slot', 'topology', 'subd_outline', 'move_to_touch', 'component_copies', 'sketch',
    'joints_motion', 'repair', 'make', 'sheet_convert', 'menu_operations', 'kernel_gaps', 'mate_set', 'extrude_unified',
    'hole_positions', 'part_feature_options', 'weld_types', 'coordinate_system', 'sheet_closed_corner', 'round3_features', 'construction_inputs',
    'picked_frames', 'trade_parts', 'frame_tools', 'sheet_joints', 'trade_joints', 'measured_value', 'face_marks', 'face_distance', 'wiring', 'plastics', 'piping',
    'region_picks', 'part_link', 'weld_joint', 'mate_inside', 'on_layout', 'joint_strength', 'surface_move', 'design_curves', 'skin_band', 'split_case', 'picture_plane', 'curve_net', 'curve_shape', 'skin_texture', 'scan_tools',
)
