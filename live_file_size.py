bl_info = {
    "name": "Live File Size",
    "author": "Nana Beniako",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "Status Bar (bottom right)",
    "description": "Shows the .blend size in the status bar, estimated live between saves",
    "category": "System",
}

import os
import time

import bpy
from bpy.app.handlers import persistent

TYPE_BYTES = {
    'FLOAT': 4, 'INT': 4,
    'BOOLEAN': 0,  # selection/sharp flags are usually stored as a single value
    'INT8': 1, 'FLOAT_VECTOR': 12,
    'FLOAT2': 8, 'FLOAT_COLOR': 16, 'BYTE_COLOR': 4, 'QUATERNION': 16,
    'FLOAT4X4': 64, 'INT32_2D': 8, 'INT16_2D': 4, 'STRING': 256,
}
MIN_INTERVAL = 2.0
NEW_FILE_BYTES = 500_000  # UI, brushes and settings in every file
TYPICAL_COMPRESSION = 0.35

# disk: size at last save/load (None = never saved)
# geo, packed: estimated bytes in memory at that moment; ratio: compression
_base = {"disk": None, "geo": 0, "packed": 0, "ratio": 1.0}
_label = ""


def _saved_ids(collection):
    """Local data only: linked data and zero-user orphans are not written."""
    return (i for i in collection if i.library is None and i.users)


def _attributes_bytes(data, sizes):
    return sum(sizes.get(a.domain, 0) * TYPE_BYTES.get(a.data_type, 4)
               for a in data.attributes)


def _estimate():
    """Return (compressible bytes, packed file bytes)."""
    d = bpy.data
    geo = 0
    packed = 0

    for me in _saved_ids(d.meshes):
        nv, ne, nf, nl = (len(me.vertices), len(me.edges),
                          len(me.polygons), len(me.loops))
        geo += 3000 + nf * 4 + _attributes_bytes(
            me, {'POINT': nv, 'EDGE': ne, 'FACE': nf, 'CORNER': nl})
        if me.shape_keys:
            geo += len(me.shape_keys.key_blocks) * nv * 12

    for cu in _saved_ids(d.hair_curves):
        np, nc = len(cu.points), len(cu.curves)
        geo += 2000 + nc * 4 + _attributes_bytes(cu, {'POINT': np, 'CURVE': nc})

    for pc in _saved_ids(d.pointclouds):
        geo += 2000 + _attributes_bytes(pc, {'POINT': len(pc.points)})

    for cu in _saved_ids(d.curves):
        geo += 2000 + sum(len(s.bezier_points) * 72 + len(s.points) * 36
                          for s in cu.splines)

    for ob in _saved_ids(d.objects):
        geo += 1500 + len(ob.modifiers) * 500
        if ob.type == 'MESH' and ob.data:
            for m in ob.modifiers:
                if m.type == 'MULTIRES' and m.total_levels:
                    side = 2 ** (m.total_levels - 1) + 1
                    geo += len(ob.data.loops) * side * side * 12

    trees = list(_saved_ids(d.node_groups))
    for coll in (d.materials, d.worlds, d.lights, d.scenes):
        trees += [i.node_tree for i in _saved_ids(coll)
                  if getattr(i, "node_tree", None)]
    geo += sum(800 + (len(n.inputs) + len(n.outputs)) * 600
               for t in trees for n in t.nodes)

    for im in _saved_ids(d.images):
        geo += 2000
        packed += sum(p.packed_file.size for p in im.packed_files if p.packed_file)
    for coll in (d.sounds, d.fonts, d.volumes):
        packed += sum(i.packed_file.size for i in _saved_ids(coll) if i.packed_file)

    return geo, packed


def _is_compressed(path):
    with open(path, "rb") as f:
        head = f.read(4)
    return head == b"\x28\xb5\x2f\xfd" or head[:2] == b"\x1f\x8b"


def _rebase():
    geo, packed = _estimate()
    _base.update(disk=None, geo=geo, packed=packed, ratio=1.0)
    path = bpy.data.filepath
    try:
        disk = os.path.getsize(path)
        compressed = _is_compressed(path)
    except OSError:
        return
    _base["disk"] = disk
    if compressed:
        # Learn the ratio from this file; small files lean on the typical value.
        ratio = ((disk - packed + TYPICAL_COMPRESSION * 10_000_000)
                 / (geo + 10_000_000))
        _base["ratio"] = min(1.0, max(0.1, ratio))


def _format(n):
    for unit in ("B", "KB", "MB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit != "MB" else f"{n:.1f} MB"
        n /= 1024
    return f"{n:.2f} GB"


def _current_label():
    disk = _base["disk"]
    if disk is not None and not bpy.data.is_dirty:
        return _format(disk)
    geo, packed = _estimate()
    if disk is None:
        if bpy.context.preferences.filepaths.use_file_compression:
            geo *= TYPICAL_COMPRESSION
        return "~" + _format(NEW_FILE_BYTES + geo + packed) + " (unsaved)"
    size = disk + (geo - _base["geo"]) * _base["ratio"] + packed - _base["packed"]
    return f"~{_format(max(size, 0))} (saved {_format(disk)})"


def _redraw_status_bar():
    wm = bpy.context.window_manager
    for win in wm.windows if wm else ():
        # Clearing the status text redraws the bar; leave running tools' hints alone.
        if len(win.modal_operators):
            continue
        with bpy.context.temp_override(window=win):
            win.workspace.status_text_set(None)


def _tick():
    global _label
    if bpy.app.is_job_running('RENDER'):
        return MIN_INTERVAL
    start = time.perf_counter()
    label = _current_label()
    cost = time.perf_counter() - start
    if label != _label:
        _label = label
        _redraw_status_bar()
    # Heavy scenes are checked less often, so this never uses over ~2% of time.
    return max(MIN_INTERVAL, cost * 50)


@persistent
def _on_file_event(*_args):
    global _label
    _rebase()
    _label = _current_label()


def _first_run():
    _on_file_event()
    _redraw_status_bar()


def _draw(self, _context):
    if _label:
        self.layout.label(text=_label, icon='FILE_BLEND')


def register():
    bpy.types.STATUSBAR_HT_header.append(_draw)
    bpy.app.handlers.load_post.append(_on_file_event)
    bpy.app.handlers.save_post.append(_on_file_event)
    bpy.app.timers.register(_first_run, first_interval=0.1)
    bpy.app.timers.register(_tick, first_interval=1.0, persistent=True)


def unregister():
    for fn in (_tick, _first_run):
        if bpy.app.timers.is_registered(fn):
            bpy.app.timers.unregister(fn)
    bpy.app.handlers.save_post.remove(_on_file_event)
    bpy.app.handlers.load_post.remove(_on_file_event)
    bpy.types.STATUSBAR_HT_header.remove(_draw)


if __name__ == "__main__":
    register()
