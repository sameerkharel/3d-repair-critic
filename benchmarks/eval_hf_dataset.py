"""Reproducible benchmark evaluator for 3D-RepairCritic on both public Hugging Face test splits.
Usage:
  python benchmarks/eval_hf_dataset.py --dataset sameerkharel/3D-RepairCritic-RealMesh-Cloth-Dataset --mode image_only
  python benchmarks/eval_hf_dataset.py --dataset sameerkharel/3D-RepairCritic-Dataset --mode full
"""
import argparse, json, re, torch
from collections import defaultdict
from PIL import Image
from datasets import load_dataset
from unsloth import FastVisionModel

IMG_SIZE = (864, 576)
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
PROMPT_FULL = (
    "You are 3D-RepairCritic, a strict 3D scene, kinematics, and physics verifier.\n"
    "Mode: full_telemetry (visual contact sheet + Blender BVH/physics telemetry).\n"
    "Cross-check the 3x2 labeled contact sheet with the Scene Telemetry JSON and output exact numeric/axis repair hints.\n" + SCHEMA_V2
)

def set_f1(p, g):
    if not p and not g: return 1.0
    if not p or not g:  return 0.0
    tp = len(p & g)
    pr, rc = tp / len(p), tp / len(g)
    return 2 * pr * rc / (pr + rc) if (pr + rc) else 0.0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model",   default="sameerkharel/3D-RepairCritic-4B-v2.0-GSPO")
    ap.add_argument("--dataset", default="sameerkharel/3D-RepairCritic-RealMesh-Cloth-Dataset")
    ap.add_argument("--mode",    choices=["image_only", "full"], default="image_only")
    args = ap.parse_args()

    ds = load_dataset(args.dataset, split="test")
    model, tokenizer = FastVisionModel.from_pretrained(args.model, load_in_4bit=False)
    FastVisionModel.for_inference(model)

    f1_sum = exact = clean_tot = clean_fp = 0
    for i, row in enumerate(ds):
        img = row["contact_sheet"].convert("RGB").resize(IMG_SIZE, Image.BICUBIC)
        gt = json.loads(row["ground_truth_verdict"])
        prompt = PROMPT_IMG if args.mode == "image_only" else (PROMPT_FULL + "\n\nScene Telemetry JSON:\n" + row["telemetry_full"])
        msgs = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": prompt}]}]
        txt = tokenizer.apply_chat_template(msgs, add_generation_prompt=True, enable_thinking=False)
        inp = tokenizer(img, txt, add_special_tokens=False, return_tensors="pt").to("cuda")
        with torch.no_grad():
            out = model.generate(**inp, max_new_tokens=300, do_sample=False)
        raw = tokenizer.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True).strip()
        try:
            pred = json.loads(raw)
        except Exception:
            pred = None
        gt_ts = {x["defect_type"] for x in gt["findings"]}
        if not gt["has_defect"]:
            clean_tot += 1
        if isinstance(pred, dict) and isinstance(pred.get("findings"), list):
            p_ts = {str(x.get("defect_type", "")) for x in pred["findings"] if isinstance(x, dict)}
            f1_sum += set_f1(p_ts, gt_ts)
            if pred.get("has_defect") == gt["has_defect"] and p_ts == gt_ts:
                exact += 1
            if (not gt["has_defect"]) and pred.get("has_defect"):
                clean_fp += 1
        if (i + 1) % 20 == 0 or (i + 1) == len(ds):
            print(f"[{i+1}/{len(ds)}] running Macro-F1: {100*f1_sum/(i+1):.1f}%", flush=True)

    n = len(ds)
    print(f"\nDONE ({args.dataset} | {args.mode} | n={n}):")
    print(f"  Defect Macro-F1:      {100*f1_sum/n:.1f}%")
    print(f"  Exact Defect Match:   {100*exact/n:.1f}%")
    print(f"  Clean False Alarms:   {100*clean_fp/max(clean_tot,1):.1f}%")

if __name__ == "__main__":
    main()
