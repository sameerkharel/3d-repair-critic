"""Headless Blender 5.2 probe for 3D-RepairCritic v2.0 (BVH + Rigid-Body + Cloth Telemetry).
Usage:
  blender -b scene.blend --python blender_probe.py -- --out /tmp/probe_out --sim-frames 32
"""
import bpy, sys, os, json, argparse
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--sim-frames", type=int, default=32)
    p.add_argument("--res", type=int, default=288)
    p.add_argument("--samples", type=int, default=12)
    return p.parse_args(argv)

def world_bvh(obj, dg):
    eo = obj.evaluated_get(dg)
    mesh = eo.to_mesh()
    mat = eo.matrix_world
    verts = [mat @ v.co for v in mesh.vertices]
    polys = [p.vertices[:] for p in mesh.polygons]
    bvh = BVHTree.FromPolygons(verts, polys)
    eo.to_mesh_clear()
    return bvh

def world_bbox_z(obj, dg):
    eo = obj.evaluated_get(dg)
    mat = eo.matrix_world
    zs = [(mat @ Vector(c)).z for c in eo.bound_box]
    return round(min(zs), 3), round(max(zs), 3)

def add_probe_cam(name, loc, target):
    cd = bpy.data.cameras.new(name)
    cd.lens = 40.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - co.location).to_track_quat('-Z', 'Y').to_euler()
    return co

def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = args.samples
    scene.render.resolution_x = args.res
    scene.render.resolution_y = args.res
    scene.render.image_settings.file_format = 'PNG'

    meshes = [o for o in scene.objects if o.type == 'MESH' and not o.hide_render]
    dg0 = bpy.context.evaluated_depsgraph_get()
    non_floor = [o for o in meshes if "floor" not in o.name.lower() and "ground" not in o.name.lower()] or meshes
    all_pts = []
    for o in non_floor:
        eo = o.evaluated_get(dg0)
        all_pts.extend([eo.matrix_world @ Vector(c) for c in eo.bound_box])
    center = sum(all_pts, Vector((0, 0, 0))) / max(len(all_pts), 1)
    radius = max((p - center).length for p in all_pts) if all_pts else 1.0
    dist = max(radius * 2.4, 1.8)

    cams = {
        "V1": add_probe_cam("Critic_V1", (center.x + dist*0.55, center.y - dist*0.85, center.z + dist*0.45), center),
        "V2": add_probe_cam("Critic_V2", (center.x - dist*0.65, center.y - dist*0.75, center.z + dist*0.55), center),
    }

    f_mid = max(2, args.sim_frames // 2)
    steps = [("t0", 1), ("t50", f_mid), ("t100", max(3, args.sim_frames))]
    telemetry = {"mode": "full_telemetry", "parts": sorted([o.name for o in non_floor]), "frames": {}}

    cur_f = 1
    for t_label, target_f in steps:
        for f in range(cur_f, target_f + 1):
            scene.frame_set(f)
        cur_f = target_f
        dg = bpy.context.evaluated_depsgraph_get()

        bvhs = {o.name: world_bvh(o, dg) for o in non_floor[:25]}
        names = list(bvhs.keys())
        overlaps = []
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                if bvhs[names[i]].overlap(bvhs[names[j]]):
                    overlaps.append(f"{names[i]}<->{names[j]}")

        objs_info = {}
        for o in non_floor[:25]:
            z0, z1 = world_bbox_z(o, dg)
            has_cloth = any(m.type == 'CLOTH' for m in o.modifiers)
            info = {"bbox_z": [z0, z1]}
            if has_cloth:
                info["is_cloth"] = True
                info["center_z"] = round((z0 + z1) / 2.0, 3)
            objs_info[o.name] = info

        telemetry["frames"][t_label] = {"bvh_overlaps": overlaps[:15], "objects": objs_info}
        for v_label, cam in cams.items():
            scene.camera = cam
            scene.render.filepath = os.path.join(args.out, f"{v_label}_{t_label}.png")
            bpy.ops.render.render(write_still=True)

    with open(os.path.join(args.out, "telemetry.json"), "w") as f:
        json.dump(telemetry, f, indent=2)

if __name__ == "__main__":
    main()
