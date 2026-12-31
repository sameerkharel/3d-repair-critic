"""3d-critic-mcp (v2.0): Smart Dual-Pass 3D/Physics Verification Sidecar for Blender MCP & CAD Agents.
Powered by sameerkharel/3D-RepairCritic-4B-v2.0-GSPO-GGUF (9-class taxonomy + Smart Dual-Pass + 0.0% false alarms).
"""
import base64, io, json, os, re, subprocess, tempfile, urllib.request
from PIL import Image, ImageDraw
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("3d-critic-mcp")

CRITIC_URL   = os.environ.get("CRITIC_API_URL", "http://127.0.0.1:8080/v1/chat/completions")
BLENDER_BIN  = os.environ.get("BLENDER_BIN", "blender")
PROBE_SCRIPT = os.path.join(os.path.dirname(__file__), "blender_probe.py")
VISUAL_ONLY_DEFECTS = {"structure.part_rotation", "structure.detached_part"}

SCHEMA_V2 = """Return ONLY valid JSON matching this exact schema (no markdown, no extra text):
{
  "has_defect": true/false,
  "findings": [
    {
      "defect_type": "structure.floating_object | structure.mesh_interpenetration | structure.part_rotation | structure.detached_part | kinematics.reversed_motion | kinematics.joint_axis_error | kinematics.joint_anchor_offset | physics.instability_topple | physics.cloth_instability",
      "affected_part": "part_name",
      "evidence_tiles": ["V1_t0", ...],
      "diagnosis": "short factual explanation",
      "repair_hint": "actionable fix"
    }
  ]
}
If the scene has no defects, return {"has_defect": false, "findings": []}."""

PROMPT_IMG = (
    "You are 3D-RepairCritic, a strict 3D scene, kinematics, and physics verifier.\n"
    "Mode: image_only (no scene telemetry provided).\n"
    "Inspect the 3x2 labeled contact sheet (views V1, V2 across motion/physics steps t0, t50, t100) purely visually.\n"
    "Use canonical visual part names: 'door', 'drawer', 'handle', 'cloth', or 'tabletop_prop'.\n" + SCHEMA_V2
)
PROMPT_PARTIAL = (
    "You are 3D-RepairCritic, a strict 3D scene, kinematics, and physics verifier.\n"
    "Mode: partial_telemetry (only scene part names provided — detect all defects visually).\n"
    "Inspect the 3x2 labeled contact sheet (views V1, V2 across t0, t50, t100) and map any visual defects to exact part names.\n" + SCHEMA_V2
)
PROMPT_FULL = (
    "You are 3D-RepairCritic, a strict 3D scene, kinematics, and physics verifier.\n"
    "Mode: full_telemetry (visual contact sheet + Blender BVH/physics telemetry).\n"
    "Cross-check the 3x2 labeled contact sheet with the Scene Telemetry JSON and output exact numeric/axis repair hints.\n" + SCHEMA_V2
)

def stitch_contact_sheet(probe_dir: str) -> bytes:
    tw, th = 288, 288
    grid = [["V1_t0", "V1_t50", "V1_t100"], ["V2_t0", "V2_t50", "V2_t100"]]
    sheet = Image.new("RGB", (tw * 3, th * 2), (20, 20, 20))
    draw = ImageDraw.Draw(sheet)
    for r, row in enumerate(grid):
        for c, tag in enumerate(row):
            tile = Image.open(os.path.join(probe_dir, f"{tag}.png")).convert("RGB").resize((tw, th))
            x0, y0 = c * tw, r * th
            sheet.paste(tile, (x0, y0))
            draw.rectangle([x0 + 3, y0 + 3, x0 + 74, y0 + 22], fill=(15, 15, 20))
            draw.text((x0 + 7, y0 + 6), tag, fill=(255, 255, 100))
            draw.rectangle([x0, y0, x0 + tw - 1, y0 + th - 1], outline=(230, 230, 230), width=1)
    buf = io.BytesIO()
    sheet.save(buf, format="JPEG", quality=92)
    return buf.getvalue()

def call_local_critic(jpeg_bytes: bytes, prompt_text: str) -> str:
    b64 = base64.b64encode(jpeg_bytes).decode("utf-8")
    payload = {
        "model": "3d-repair-critic-v2",
        "temperature": 0.0,
        "repeat_penalty": 1.0,
        "max_tokens": 640,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                {"type": "text", "text": prompt_text},
            ],
        }],
    }
    req = urllib.request.Request(
        CRITIC_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()

def _parse(raw: str) -> dict:
    clean = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    try:
        obj = json.loads(clean)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    return {"has_defect": False, "findings": []}

@mcp.tool()
def verify_blender_scene(blend_path: str, mode: str = "dual", sim_frames: int = 32) -> str:
    """Inspect a .blend file across 2 views and 3 motion/physics frames using local 3D-RepairCritic-4B-v2.0-GSPO.
    Returns strict JSON with detected 3D/kinematic/rigid-body/cloth defects and surgical repair hints.
    mode:
      - 'dual' (recommended): Pass 1 Full Telemetry + Pass 2 Pure-Visual check for tilted/detached parts.
      - 'full': Single-pass Full Telemetry.
      - 'partial': Part names only (pure visual detection).
      - 'image_only': Zero telemetry (pure visual).
    """
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [
            BLENDER_BIN, "-b", blend_path, "--python-exit-code", "1",
            "--python", PROBE_SCRIPT, "--",
            "--out", tmp, "--sim-frames", str(sim_frames),
        ]
        subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        sheet_bytes = stitch_contact_sheet(tmp)
        with open(os.path.join(tmp, "telemetry.json")) as f:
            telemetry = json.load(f)

    if mode == "image_only":
        return call_local_critic(sheet_bytes, PROMPT_IMG)
    if mode == "partial":
        return call_local_critic(sheet_bytes, PROMPT_PARTIAL + "\n\nScene Part List JSON:\n" + json.dumps({"parts": telemetry["parts"]}))

    raw1 = call_local_critic(sheet_bytes, PROMPT_FULL + "\n\nScene Telemetry JSON:\n" + json.dumps(telemetry))
    obj1 = _parse(raw1)
    if mode == "full" or obj1.get("has_defect"):
        return raw1

    # Smart Dual-Pass: catch telemetry-invisible visual defects (part_rotation / detached_part)
    raw2 = call_local_critic(sheet_bytes, PROMPT_IMG)
    obj2 = _parse(raw2)
    vis = [f for f in obj2.get("findings", []) if isinstance(f, dict) and f.get("defect_type") in VISUAL_ONLY_DEFECTS]
    return json.dumps({"has_defect": True, "findings": vis}) if vis else raw1

if __name__ == "__main__":
    mcp.run()
