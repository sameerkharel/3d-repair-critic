"""Headless Blender 5.2 probe for 3D-RepairCritic v2.0 (Aligned Telemetry Schema: BVH + Support Surface + Rigid-Body + Cloth).
Usage:
  blender -b scene.blend --python blender_probe.py -- --out /tmp/probe_out --sim-frames 32
"""
import bpy, sys, os, json, math, argparse
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SUPPORT_HINTS = ("table_top", "table", "workbench", "bench", "counter", "desk", "cabinet_top")
ACTOR_HINTS = (
    "bodyskin", "eyessclera", "eyesiris", "hivis", "workpants", "workboots",
    "safetyhardhat", "haircap", "simready", "char_body", "labcoat",
    "eyebrows", "workshophair", "eye_sclera", "eye_iris", "eye_pupil",
    "workshirt", "mechanicjacket", "leatherbelt", "brassbuckle", "crewcollar",
)

def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--sim-frames", type=int, default=32)
    p.add_argument("--res", type=int, default=288)
    p.add_argument("--samples", type=int, default=12)
    p.add_argument("--engine", choices=["cycles", "eevee"], default="cycles")
    return p.parse_args(argv)

def world_bvh(obj, dg, shrink=0.0):
    eo = obj.evaluated_get(dg)
    mesh = eo.to_mesh()
    mat = eo.matrix_world
    verts = [mat @ v.co for v in mesh.vertices]
    if shrink > 0.0 and verts:
        ctr = sum(verts, Vector((0, 0, 0))) / len(verts)
        verts = [ctr + (v - ctr) * (1.0 - shrink) for v in verts]
    polys = [p.vertices[:] for p in mesh.polygons]
    bvh = BVHTree.FromPolygons(verts, polys)
    eo.to_mesh_clear()
    return bvh

def world_bbox(obj, dg):
    eo = obj.evaluated_get(dg)
    mat = eo.matrix_world
    pts = [mat @ Vector(c) for c in eo.bound_box]
    xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
    return (min(xs), max(xs)), (min(ys), max(ys)), (round(min(zs), 3), round(max(zs), 3))

def add_probe_cam(name, loc, target):
    cd = bpy.data.cameras.new(name)
    cd.lens = 40.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - co.location).to_track_quat('-Z', 'Y').to_euler()
    return co

def root_group(obj):
    if any(m.type == 'ARMATURE' and m.object for m in obj.modifiers):
        arm = next(m.object for m in obj.modifiers if m.type == 'ARMATURE' and m.object)
        return f"arm:{arm.name}"
    cur = obj
    while cur.parent is not None:
        cur = cur.parent
    return f"root:{cur.name}"

def is_actor_mesh(obj):
    ln = obj.name.lower()
    if any(m.type == 'CLOTH' for m in obj.modifiers):
        return False
    return any(h in ln for h in ACTOR_HINTS) or any(m.type == 'ARMATURE' for m in obj.modifiers)

def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)
    scene = bpy.context.scene
    if args.engine == "eevee":
        scene.render.engine = 'BLENDER_EEVEE'
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = max(4, args.samples)
    else:
        scene.render.engine = 'CYCLES'
        scene.cycles.samples = args.samples
    scene.render.resolution_x = args.res
    scene.render.resolution_y = args.res
    scene.render.image_settings.file_format = 'PNG'

    meshes = [o for o in scene.objects if o.type == 'MESH' and not o.hide_render]
    dg0 = bpy.context.evaluated_depsgraph_get()
    non_floor = [
        o for o in meshes
        if "floor" not in o.name.lower()
        and "ground" not in o.name.lower()
        and "backdrop" not in o.name.lower()
        and "wall" not in o.name.lower()
    ] or meshes

    # Identify primary supporting surface: if a non-actor cloth object exists (e.g. tablecloth_01),
    # prefer the support table directly underneath it; otherwise pick the first matching support!
    support_cands = [
        o for o in non_floor
        if any(h in o.name.lower() for h in SUPPORT_HINTS)
        and "leg" not in o.name.lower()
        and not any(m.type == 'CLOTH' for m in o.modifiers)
    ]
    cloth_cands = [o for o in non_floor if any(m.type == 'CLOTH' for m in o.modifiers) and not any(m.type == 'ARMATURE' for m in o.modifiers)]
    surface_obj = None
    if cloth_cands and support_cands:
        (cx0, cx1), (cy0, cy1), _ = world_bbox(cloth_cands[0], dg0)
        ccx, ccy = 0.5 * (cx0 + cx1), 0.5 * (cy0 + cy1)
        best_d = 1e9
        for sc_o in support_cands:
            (sx0, sx1), (sy0, sy1), _ = world_bbox(sc_o, dg0)
            scx, scy = 0.5 * (sx0 + sx1), 0.5 * (sy0 + sy1)
            d = (ccx - scx) ** 2 + (ccy - scy) ** 2
            if d < best_d:
                best_d = d
                surface_obj = sc_o
    elif support_cands:
        surface_obj = support_cands[0]
    surface_name = surface_obj.name if surface_obj else None
    surface_xy = None
    surface_z = None
    if surface_obj:
        sx, sy, sz = world_bbox(surface_obj, dg0)
        surface_xy = (sx, sy)
        surface_z = sz[1]

    all_pts = []
    for o in non_floor:
        eo = o.evaluated_get(dg0)
        all_pts.extend([eo.matrix_world @ Vector(c) for c in eo.bound_box])
    center = sum(all_pts, Vector((0, 0, 0))) / max(len(all_pts), 1)
    radius = max((p - center).length for p in all_pts) if all_pts else 1.0
    dist = max(radius * 2.35, 1.8)

    # Keep V1/V2 strictly inside walled rooms so a side/back wall never blocks the probe camera!
    wall_objs_cam = [o for o in meshes if "wall" in o.name.lower()]
    room_xmin, room_xmax, room_ymin, room_ymax = -1e6, 1e6, -1e6, 1e6
    for wo in wall_objs_cam:
        (wx0, wx1), (wy0, wy1), _ = world_bbox(wo, dg0)
        wcx, wcy = 0.5 * (wx0 + wx1), 0.5 * (wy0 + wy1)
        if (wx1 - wx0) < (wy1 - wy0):  # Left/Right wall along Y
            if wcx < center.x:
                room_xmin = max(room_xmin, wx1 + 0.18)
            else:
                room_xmax = min(room_xmax, wx0 - 0.18)
        else:  # Back/Front wall along X
            if wcy > center.y:
                room_ymax = min(room_ymax, wy0 - 0.18)
            else:
                room_ymin = max(room_ymin, wy1 + 0.18)

    def clamp_cam(loc):
        return (
            max(room_xmin, min(room_xmax, loc[0])),
            max(room_ymin, min(room_ymax, loc[1])),
            loc[2],
        )

    cams = {
        "V1": add_probe_cam("Critic_V1", clamp_cam((center.x + dist*0.55, center.y - dist*0.85, center.z + dist*0.42)), center),
        "V2": add_probe_cam("Critic_V2", clamp_cam((center.x - dist*0.65, center.y - dist*0.75, center.z + dist*0.52)), center),
    }

    has_cloth_any = any(any(m.type == 'CLOTH' for m in o.modifiers) for o in non_floor)
    f_mid = max(2, args.sim_frames // 2)
    steps = [("t0", 1), ("t50", f_mid), ("t100", max(3, args.sim_frames))]
    telemetry = {
        "archetype": "cloth_table" if has_cloth_any else "workbench_scene",
        "surface_name": surface_name or "floor",
        "surface_z": surface_z if surface_z is not None else 0.0,
        "parts": sorted([o.name for o in non_floor if not is_actor_mesh(o)])[:20],
        "frames": {},
    }

    # Filter out actor internal sub-meshes from pairwise prop BVH noise; track actor meshes separately!
    probe_objs = [o for o in non_floor if not is_actor_mesh(o)][:20]
    actor_objs = [o for o in non_floor if is_actor_mesh(o)]
    arm_objs = [o for o in scene.objects if o.type == 'ARMATURE' and not o.hide_render]
    wall_objs = [o for o in meshes if "wall" in o.name.lower()]
    groups = {o.name: root_group(o) for o in probe_objs}
    prev_foot_xy = {}

    cur_f = 1
    for t_label, target_f in steps:
        for f in range(cur_f, target_f + 1):
            scene.frame_set(f)
        cur_f = target_f
        dg = bpy.context.evaluated_depsgraph_get()

        # Slight 1.5% inward shrink avoids false coplanar touching hits while catching true interpenetration!
        bvhs = {o.name: world_bvh(o, dg, shrink=0.015) for o in probe_objs}
        bboxes = {o.name: world_bbox(o, dg) for o in probe_objs}
        names = list(bvhs.keys())
        overlaps = []
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                nA, nB = names[i], names[j]
                if groups[nA] == groups[nB]:
                    continue
                if bvhs[nA].overlap(bvhs[nB]):
                    overlaps.append(f"{nA}<->{nB}")

        objs_info = {}
        for o in probe_objs:
            (x0, x1), (y0, y1), (z0, z1) = bboxes[o.name]
            has_cloth = any(m.type == 'CLOTH' for m in o.modifiers)
            if o == surface_obj:
                continue
            info = {"bbox_z": [z0, z1]}
            if has_cloth and surface_z is not None:
                cz = round((z0 + z1) / 2.0, 3)
                diff = round(cz - surface_z, 3)
                info["center_z_minus_surface_m"] = diff
                if surface_xy:
                    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
                    over_surf = (surface_xy[0][0] - 0.1 <= cx <= surface_xy[0][1] + 0.1 and surface_xy[1][0] - 0.1 <= cy <= surface_xy[1][1] + 0.1)
                    if over_surf and diff < -0.15:
                        tag = f"{o.name}<->{surface_name}_passthrough"
                        if tag not in overlaps:
                            overlaps.append(tag)
            elif surface_z is not None and surface_xy is not None:
                cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
                # Support-Graph DAG parent resolution: check explicit support_parent custom prop first,
                # otherwise find highest stacked object whose XY footprint covers (cx, cy) underneath o!
                dag_parent = None
                explicit_par = o.get("support_parent")
                if explicit_par and explicit_par in bboxes and explicit_par != o.name:
                    dag_parent = explicit_par
                else:
                    best_par_z = surface_z
                    for cand in probe_objs:
                        if cand == o or cand == surface_obj:
                            continue
                        if any(m.type == 'CLOTH' for m in cand.modifiers):
                            continue
                        (cx0, cx1), (cy0, cy1), (cz0, cz1) = bboxes[cand.name]
                        if cx0 - 0.015 <= cx <= cx1 + 0.015 and cy0 - 0.015 <= cy <= cy1 + 0.015:
                            if cz1 <= z0 + 0.012 and cz1 > best_par_z and cz0 < z0:
                                best_par_z = cz1
                                dag_parent = cand.name

                if dag_parent is not None and dag_parent != surface_name:
                    par_top_z = bboxes[dag_parent][2][1]
                    info["gap_above_surface_m"] = round(z0 - par_top_z, 3)
                    info["support_parent"] = dag_parent
                else:
                    over_surf = (surface_xy[0][0] <= cx <= surface_xy[0][1] and surface_xy[1][0] <= cy <= surface_xy[1][1])
                    if over_surf:
                        info["gap_above_surface_m"] = round(z0 - surface_z, 3)
            # Upright tilt check (only emitted when >=8.0 deg so clean upright scenes stay zero-noise!)
            if not has_cloth:
                eo_t = o.evaluated_get(dg)
                up_w = (eo_t.matrix_world.to_3x3().normalized() @ Vector((0.0, 0.0, 1.0))).normalized()
                tilt_deg = round(math.degrees(math.acos(max(-1.0, min(1.0, up_w.z)))), 1)
                if tilt_deg >= 8.0:
                    info["tilt_deg"] = tilt_deg
            objs_info[o.name] = info

        frame_entry = {"bvh_overlaps": overlaps[:15], "objects": objs_info}

        # Actor / Character Motion Telemetry (only included when a character rig/mesh exists in scene)
        if actor_objs:
            wall_bvhs = {w.name: world_bvh(w, dg, shrink=0.0) for w in wall_objs}
            supp_bvhs = {s.name: bvhs[s.name] for s in support_cands if s.name in bvhs}
            actor_wall_clips = []
            actor_supp_clips = []
            boot_min_z_mm = None
            for ao in actor_objs:
                _, _, (az0, _) = world_bbox(ao, dg)
                if "boot" in ao.name.lower() or "foot" in ao.name.lower():
                    boot_min_z_mm = round(az0 * 1000.0, 1) if boot_min_z_mm is None else min(boot_min_z_mm, round(az0 * 1000.0, 1))
                abvh = world_bvh(ao, dg, shrink=0.005)
                for wn, wbvh in wall_bvhs.items():
                    if abvh.overlap(wbvh):
                        actor_wall_clips.append(f"{ao.name}<->{wn}")
                for sn, sbvh in supp_bvhs.items():
                    if abvh.overlap(sbvh):
                        actor_supp_clips.append(f"{ao.name}<->{sn}")

            foot_slide_mm = 0.0
            hand_prop_gap_mm = None
            held_prop_name = None
            rom_violations = []
            if arm_objs:
                arm = arm_objs[0]
                pbs = arm.pose.bones
                # Foot XY slide while grounded (boot_min_z_mm <= 35mm)
                for fb in ("LeftFoot", "RightFoot"):
                    if fb in pbs:
                        fp = arm.matrix_world @ pbs[fb].head
                        if fb in prev_foot_xy and (boot_min_z_mm is None or boot_min_z_mm <= 35.0):
                            d_mm = ((fp.x - prev_foot_xy[fb][0]) ** 2 + (fp.y - prev_foot_xy[fb][1]) ** 2) ** 0.5 * 1000.0
                            foot_slide_mm = max(foot_slide_mm, round(d_mm, 1))
                        prev_foot_xy[fb] = (fp.x, fp.y)

                # Hand-to-held-prop gap (for any prop tagged `held_by_hand` custom property!)
                held_cands = [o for o in probe_objs if o.get("held_by_hand")]
                if held_cands and "RightHand" in pbs:
                    ho = held_cands[0]
                    held_prop_name = ho.name
                    p_hand = (arm.matrix_world @ pbs["RightHandMiddle3"].head) if "RightHandMiddle3" in pbs else (arm.matrix_world @ pbs["RightHand"].head)
                    (hx0, hx1), (hy0, hy1), (hz0, hz1) = bboxes[ho.name]
                    # Shortest distance from finger pocket to prop AABB
                    cx = max(hx0, min(hx1, p_hand.x))
                    cy = max(hy0, min(hy1, p_hand.y))
                    cz = max(hz0, min(hz1, p_hand.z))
                    gap_m = ((p_hand.x - cx) ** 2 + (p_hand.y - cy) ** 2 + (p_hand.z - cz) ** 2) ** 0.5
                    hand_prop_gap_mm = round(gap_m * 1000.0, 1)

                # Anatomical ROM / extreme hinge-angle check on Elbows & Knees (catches hyperextension / snap!)
                for j_par, j_mid, j_ch in [
                    ("RightArm", "RightForeArm", "RightHand"),
                    ("LeftArm", "LeftForeArm", "LeftHand"),
                    ("RightLeg", "RightShin", "RightFoot"),
                    ("LeftLeg", "LeftShin", "LeftFoot"),
                ]:
                    if j_par in pbs and j_mid in pbs and j_ch in pbs:
                        p0 = arm.matrix_world @ pbs[j_par].head
                        p1 = arm.matrix_world @ pbs[j_mid].head
                        p2 = arm.matrix_world @ pbs[j_ch].head
                        v1 = (p1 - p0).normalized()
                        v2 = (p2 - p1).normalized()
                        # Check local bone rotation magnitude relative to rest (catches unnatural backward bend > 145 deg!)
                        q_mag_deg = round(pbs[j_mid].rotation_quaternion.angle * 57.2958, 1)
                        if q_mag_deg > 135.0 or v1.dot(v2) < -0.92:
                            rom_violations.append({"bone": j_mid, "rot_deg": q_mag_deg})

            frame_entry["actor_telemetry"] = {
                "boot_min_z_mm": boot_min_z_mm,
                "foot_slide_mm": foot_slide_mm,
                "actor_wall_overlaps": actor_wall_clips[:10],
                "actor_support_overlaps": actor_supp_clips[:10],
                "held_prop": held_prop_name,
                "hand_prop_gap_mm": hand_prop_gap_mm,
                "rom_violations": rom_violations,
            }

        telemetry["frames"][t_label] = frame_entry
        for v_label, cam in cams.items():
            scene.camera = cam
            scene.render.filepath = os.path.join(args.out, f"{v_label}_{t_label}.png")
            bpy.ops.render.render(write_still=True)

    with open(os.path.join(args.out, "telemetry.json"), "w") as f:
        json.dump(telemetry, f, indent=2)

if __name__ == "__main__":
    main()
