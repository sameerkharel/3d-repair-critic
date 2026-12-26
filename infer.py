"""Standalone inference CLI for sameerkharel/3D-RepairCritic-4B-v2.0-GSPO.
Examples:
  python infer.py --image assets/showcase_real_fridge_reversed.jpg --mode image_only
  python infer.py --image contact_sheet.jpg --telemetry telemetry.json --mode dual
"""
import argparse, json, re, torch
from PIL import Image
from unsloth import FastVisionModel

IMG_SIZE = (864, 576)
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

def run_once(model, tokenizer, img, prompt):
    msgs = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": prompt}]}]
    txt = tokenizer.apply_chat_template(msgs, add_generation_prompt=True, enable_thinking=False)
    inp = tokenizer(img, txt, add_special_tokens=False, return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(**inp, max_new_tokens=320, do_sample=False)
    return tokenizer.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True).strip()

def parse_json(raw):
    clean = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(clean)
    except Exception:
        return {"has_defect": False, "findings": [], "raw": raw}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="sameerkharel/3D-RepairCritic-4B-v2.0-GSPO")
    ap.add_argument("--image", required=True, help="Path to 3x2 labeled contact sheet")
    ap.add_argument("--telemetry", default=None, help="Optional path to telemetry JSON")
    ap.add_argument("--mode", choices=["image_only", "partial", "full", "dual"], default="image_only")
    args = ap.parse_args()

    model, tokenizer = FastVisionModel.from_pretrained(args.model, load_in_4bit=False)
    FastVisionModel.for_inference(model)
    img = Image.open(args.image).convert("RGB").resize(IMG_SIZE, Image.BICUBIC)
    telem = json.load(open(args.telemetry)) if args.telemetry else None

    if args.mode == "image_only" or telem is None:
        print(run_once(model, tokenizer, img, PROMPT_IMG))
        return

    if args.mode == "partial":
        print(run_once(model, tokenizer, img, PROMPT_PARTIAL + "\n\nScene Part List JSON:\n" + json.dumps(telem)))
        return

    # Full or Smart Dual-Pass
    raw1 = run_once(model, tokenizer, img, PROMPT_FULL + "\n\nScene Telemetry JSON:\n" + json.dumps(telem))
    obj1 = parse_json(raw1)
    if args.mode == "full" or obj1.get("has_defect"):
        print(raw1)
        return

    # Pass 2 visual safety check strictly for telemetry-invisible visual defects
    raw2 = run_once(model, tokenizer, img, PROMPT_IMG)
    obj2 = parse_json(raw2)
    vis = [f for f in obj2.get("findings", []) if isinstance(f, dict) and f.get("defect_type") in VISUAL_ONLY_DEFECTS]
    print(json.dumps({"has_defect": True, "findings": vis}) if vis else raw1)

if __name__ == "__main__":
    main()
