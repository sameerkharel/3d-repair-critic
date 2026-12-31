# 3D-RepairCritic (`0.8B` / `2B` / `4B` — Vision-RLVR + Verifier-Driven RSI)

[![License: Apache 2.0](assets/badges/license.svg)](LICENSE)
[![HuggingFace: 0.8B / 2B / 4B](assets/badges/family.svg)](https://huggingface.co/sameerkharel)
[![Edge GGUF: 702MB to 3.5GB](assets/badges/gguf.svg)](https://huggingface.co/sameerkharel/3D-RepairCritic-2B-RSI-GGUF)
[![Blender: 5.2 LTS](assets/badges/blender.svg)](https://www.blender.org/)
[![MCP: 3d-critic-mcp](assets/badges/mcp.svg)](mcp_server/README.md)
[![v4.0 OmniMotion: 98.0% CPU F1](assets/badges/v4_omnimotion.svg)](https://huggingface.co/sameerkharel/3D-RepairCritic-3B-v4.0-OmniMotion-GGUF)

**A complete 3-size (`0.8B` / `2B` / `4B`) open-weight multimodal Vision-RLVR (`GSPO` + Verifier-Driven `RSI`) critic family that catches 3D structural, kinematic, rigid-body, and cloth-physics bugs in agentic Blender & CAD loops—achieving up to `97.5%` Pure Image-Only F1, `100.0%` Full-Telemetry F1, `81.8%` 1-turn live Blender 5.2 repair, and `0.0%` clean-scene false alarms.**

---

## Complete 3-Size Model Family (`n = 280` Locked Unseen Scenes: `200` Procedural + `80` Real `ReplicaCAD` & Cloth)

| Model | Local Size (`Q4_K_M + BF16-mmproj`) | Target Hardware | Real+Cloth Img-Only | Real+Cloth Full | Proc 200 Img-Only | Proc 200 Full | Clean False Alarms |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| [**`3D-RepairCritic-0.8B-RSI`**](https://huggingface.co/sameerkharel/3D-RepairCritic-0.8B-RSI) ([GGUF](https://huggingface.co/sameerkharel/3D-RepairCritic-0.8B-RSI-GGUF)) | **`702 MB`** *(506 MB + 196 MB)* | **Plain Laptop CPU / Edge** | 67.5% | **93.8%** | 64.3% | 77.2% | 0.0% / 4.4% |
| [**`3D-RepairCritic-2B-RSI`**](https://huggingface.co/sameerkharel/3D-RepairCritic-2B-RSI) ([GGUF](https://huggingface.co/sameerkharel/3D-RepairCritic-2B-RSI-GGUF)) | **`1.99 GB`** *(1.32 GB + 671 MB)* | **4 GB GPU / MacBook (Sweet Spot!)** | **93.8%** | **98.8%** | **88.3%** | **96.8%** | **0.0% (All 4!)** |
| [**`3D-RepairCritic-4B-v2.0-GSPO`**](https://huggingface.co/sameerkharel/3D-RepairCritic-4B-v2.0-GSPO) ([GGUF](https://huggingface.co/sameerkharel/3D-RepairCritic-4B-v2.0-GSPO-GGUF)) | **`3.50 GB`** *(2.82 GB + 676 MB)* | **6 GB GPU / Flagship** | **97.5%** | **100.0%** | **94.2%** | **98.2%** | **0.0% (All 4!)** |

*Untouched Base `Qwen3.5-4B` baseline on the same 200 procedural scenes: `12.0%` Image-Only F1 (`91.1%` false alarms) and `17.2%` Full Telemetry F1 (`88.9%` false alarms).*

---

## Scaling Law & Verifier-Driven RSI Discovery (`Gen 0 -> Gen 4B`)

Using headless **Blender 5.2 LTS** (Cycles + Bullet Rigid-Body Physics + Cloth Simulation + World-Space BVH) as an un-hackable external physics oracle, we trained our `0.8B` and `2B` models via multi-generation **Verifier-Driven Recursive Self-Improvement (`RSI`)**:

1. **Autonomous Self-Diagnosis & Oracle Synthesis (`Gen 1 -> Gen 2 -> Gen 3`):** Each generation audits its own training errors, identifies its 3 lowest-recall defect classes, invokes headless Blender 5.2 to synthesize fresh targeted hard scenes, and optimizes via Qwen's **`GSPO`** (`importance_sampling_level="sequence"`).
2. **Diagnosing & Curing GRPO Zero-Advantage Mode Collapse (`Gen 2–3 -> Gen 4A/4B`):** On `2B`, `Gen 2` collapsed `P(clean | image_only)` to `0%`, causing all `G=4` rollouts on clean scenes to tie (`std(r) = 0 -> zero gradient`) throughout `Gen 3` (`50.0%` / `64.0%` Image-Only F1). A **45-step SFT Re-Anchor (`Gen 4A`)** restored rollout variance (`50% -> 86.9%`, `0.0%` FP), and a **50-step Strictly Balanced 50/50 Vision GSPO (`Gen 4B`)** pushed `2B` to **`93.8%` / `98.8%` / `88.3%` / `96.8%` with `0.0%` false alarms across all 4 modes**!

![2B Gen 4B Zero-Advantage Escape & 3-Size Family Scaling Law](assets/rsi_2b_and_family_scaling.png)

| `2B-RSI` Generation (`n = 280` Unseen) | Real+Cloth Img-Only (FP%) | Real+Cloth Full (FP%) | Proc 200 Img-Only (FP%) | Proc 200 Full (FP%) |
| :--- | :---: | :---: | :---: | :---: |
| `Gen 0`: Untouched `Qwen3.5-2B` | 26.2% *(21.4%)* | 6.2% *(28.6%)* | 19.4% *(20.0%)* | 24.3% *(37.8%)* |
| `Gen 1`: Balanced High-Res SFT | 38.8% *(0.0%)* | 88.3% *(0.0%)* | 42.2% *(0.0%)* | 83.7% *(0.0%)* |
| `Gen 2`: RSI-1 GSPO *(Zero-Advantage Collapse)* | 49.2% *(100.0%)* | 98.3% *(0.0%)* | 63.5% *(100.0%)* | 89.8% *(0.0%)* |
| `Gen 3`: RSI-2 50/50 Oracle *(trapped `std=0`)* | 50.0% *(100.0%)* | 95.8% *(0.0%)* | 64.0% *(100.0%)* | 90.3% *(0.0%)* |
| `Gen 4A`: 45-Step SFT Re-Anchor *(Trap Broken!)* | 86.9% *(0.0%)* | 94.6% *(0.0%)* | 81.1% *(0.0%)* | 93.4% *(0.0%)* |
| **`Gen 4B`: + Strictly Balanced 50/50 GSPO (Final)** | **93.8% (0.0%)** | **98.8% (0.0%)** | **88.3% (0.0%)** | **96.8% (0.0%)** |

---

## Live Closed-Loop Blender 5.2 Agent Repair Proof

A coding agent (`Qwen3.5-4B`) repairing **11 live broken Blender 5.2 scenes + 1 Clean "Do-No-Harm" Trap**, verified mathematically by headless Blender BVH collisions, Bullet rigid-body gravity, and Cloth physics:

| Live Blender 5.2 Repair Condition | Broken Scenes Repaired | Clean Scene Preserved | Total Tokens |
| :--- | :---: | :---: | :---: |
| 1. Blind Coding Agent *(No Critic)* | 7/11 (63.6%) | Yes | 236 |
| 2. Coding Agent + Untouched Base `Qwen3.5-4B` Critic | 7/11 (63.6%) | **No (Broke it)** | 3,312 |
| **3. Coding Agent + `3D-RepairCritic-4B-v2.0-GSPO` (Dual-Pass)** | **9/11 (81.8%)** *(all 9 in 1 turn!)* | **Yes (0 edits)** | **1,910 (-42% vs Base)** |

---

## Visual Examples (`3x2` Multi-View Motion/Physics Contact Sheets)

| Real `ReplicaCAD` Fridge — Reversed Door (`kinematics.reversed_motion`) | Blender 5.2 Cloth — Missing Collision (`physics.cloth_instability`) | Multi-Defect Hard Mode (2 Simultaneous Bugs) |
| :---: | :---: | :---: |
| ![Fridge Reversed](assets/showcase_real_fridge_reversed.jpg) | ![Cloth Bug](assets/showcase_cloth_instability.jpg) | ![Hard 2-Bug](assets/showcase_hard_2bug.jpg) |

---


---

## v4.0 OmniMotion Upgrade (Dense DAG Clutter + 4 Rigged Character Classes + `tilt_deg` Probe!)

* **[`3D-RepairCritic-3B-v4.0-OmniMotion-GGUF`](https://huggingface.co/sameerkharel/3D-RepairCritic-3B-v4.0-OmniMotion-GGUF)** (`3.1 GB` `Q4_K_M + F16-mmproj`, **pure CPU `-ngl 0`, `0.0 GB VRAM`**): Trained on [`sameerkharel/3D-RepairCritic-OmniMotion-v4-Dataset`](https://huggingface.co/datasets/sameerkharel/3D-RepairCritic-OmniMotion-v4-Dataset) (`1,000` train + `40` locked test across dense 6–11 prop DAG clutter, cloth, and 4 rigged character animation defect classes: `character.foot_hover_or_slide`, `character.wall_or_prop_clipping`, `character.hand_contact_miss`, `character.joint_pop_or_rom_break`).
* **Pure-CPU Gate-2 Results (`n = 40`):** **`98.0%` Macro-F1** (vs. `49.1%` `2B-RSI`), **`95.0%` exact defect-set match (`38/40`)**, **`0.0%` clean false alarms (`0/20`)**, and **`100.0%` (`18/18`) recall across all 4 rigged character classes** (`87.5%` Macro-F1 / `0.0%` clean FP on held-out `RealMesh+Cloth`).
* **Upgraded `mcp_server/blender_probe.py`:** Now emits parent-relative Support-Graph DAG `gap_above_surface_m`, `actor_telemetry`, and rigid-prop `tilt_deg` (`>= 8.0°`, zero noise on clean upright props).
* **Unified 4-Tool Agentic Stack:** Integrated into **[`ZeroLoop-3D-MCP v1.0`](https://github.com/sameerkharel/zeroloop-3d-mcp)** alongside [`WorldDirector-3B-v2-GSPO`](https://huggingface.co/sameerkharel/WorldDirector-3B-v2-GSPO-GGUF) (`-92.4%` Frontier BPE tokens across 12 live Blender 5.2 tasks).

---

## v3.0 Frontier Expansion (Rigged Characters, Shaders, Active Macro Zoom & Co-Evolved Generator!)

* **[`3D-RepairCritic-2B-v3.0-Active`](https://huggingface.co/sameerkharel/3D-RepairCritic-2B-v3.0-Active):** Expands to **14 defect classes** (`rigging.inverted_joint_bend`, `rigging.foot_penetration`, `rigging.detached_limb`, `rendering.inverted_normals`, `rendering.z_fighting` + 5x macro `zoom_in`), scoring **`100.0%` Full Telemetry F1 (`0.0%` false alarms)** across 100 unseen Omni-3D scenes!
* **[`3D-SceneCoder-2B-Blender52`](https://huggingface.co/sameerkharel/3D-SceneCoder-2B-Blender52):** Co-evolved Blender 5.2 Python generator jumping 1-shot execution **`41.7% -> 100.0%`**, 1-shot physically valid creation **`0.0% -> 58.3%`** (`100%` on unseen Rigid-Body, Cloth & Rigged Walking Characters!), with **`-53.3%` fewer tokens**!
* **[`3D-RepairCritic-Omni3D-Active-Dataset`](https://huggingface.co/datasets/sameerkharel/3D-RepairCritic-Omni3D-Active-Dataset):** 400 verified scenes (`2,520` scenes total across all 3 datasets!).

| Rigged Character — Inverted Knee | Cluttered Room — Inside-Out Normals | 5x Active `zoom_in` Macro Crop |
| :---: | :---: | :---: |
| ![Inverted Knee](assets/v3_rigged_inverted_knee.jpg) | ![Inverted Normals](assets/v3_room_inverted_normals.jpg) | ![Macro Handle](assets/v3_macro_handle_zoom.jpg) |

---

## 60-Second Quick Start (`3d-critic-mcp` for Claude Code / Cursor / Blender MCP)

### 1. Pick Your Local Model Size & Launch `llama-server` ($0 API cost!)
```bash
# Option A: Sweet-Spot 2B (1.99 GB total — 98.8% Real+Cloth / 96.8% Proc / 0.0% FP!)
llama-server -hf sameerkharel/3D-RepairCritic-2B-RSI-GGUF:Q4_K_M --port 8080

# Option B: Flagship 4B (3.50 GB total — 100.0% Real+Cloth / 98.2% Proc / 0.0% FP!)
llama-server -hf sameerkharel/3D-RepairCritic-4B-v2.0-GSPO-GGUF:Q4_K_M --port 8080

# Option C: Ultra-Tiny 0.8B CPU Edge (702 MB total — runs on plain laptop CPU!)
llama-server -hf sameerkharel/3D-RepairCritic-0.8B-RSI-GGUF:Q4_K_M --port 8080
```

### 2. Install `3d-critic-mcp` & Register in Claude Code / Cursor
```bash
git clone https://github.com/sameerkharel/3d-repair-critic.git
cd 3d-repair-critic
pip install -r mcp_server/requirements.txt
```

```json
{
  "mcpServers": {
    "3d-critic-mcp": {
      "command": "python",
      "args": ["/absolute/path/to/3d-repair-critic/mcp_server/server.py"],
      "env": {
        "BLENDER_BIN": "blender",
        "CRITIC_API_URL": "http://127.0.0.1:8080/v1/chat/completions"
      }
    }
  }
}
```

### Public Datasets & Standalone CLI
* **Procedural PBR 3D Dataset (1,800 scenes):** [sameerkharel/3D-RepairCritic-Dataset](https://huggingface.co/datasets/sameerkharel/3D-RepairCritic-Dataset)
* **Real `ReplicaCAD` Furniture + Cloth Dataset (320 scenes):** [sameerkharel/3D-RepairCritic-RealMesh-Cloth-Dataset](https://huggingface.co/datasets/sameerkharel/3D-RepairCritic-RealMesh-Cloth-Dataset)

```bash
python infer.py --image assets/showcase_real_fridge_reversed.jpg --mode image_only
python benchmarks/eval_hf_dataset.py --dataset sameerkharel/3D-RepairCritic-RealMesh-Cloth-Dataset --mode image_only
```

---

## License & Attributions
* **Code & Model Weights:** Apache-2.0 ([LICENSE](LICENSE)).
* **Base Models:** `Qwen3.5-0.8B`, `Qwen3.5-2B`, and `Qwen3.5-4B` (Apache-2.0) trained via `Unsloth` (`GRPOTrainer` + `GSPO`).
* **Real Furniture Assets:** `3D-RepairCritic-RealMesh-Cloth-Dataset` uses CC-BY-4.0 furniture URDFs/GLBs from **ReplicaCAD** (`ai-habitat/ReplicaCAD_dataset`, Meta AI Habitat, Szot et al., NeurIPS 2021).
* **Inspiration:** Defect taxonomy & multi-view joint-sweep verification inspired by **SeeFixBench** (Dec 2026).

## Citation
```bibtex
@misc{kharel20263drepaircritic,
  title        = {3D-RepairCritic (0.8B / 2B / 4B): Open-Weight Multimodal Vision-RLVR & Verifier-Driven RSI Critics for Agentic 3D, Kinematics, and Physics Verification},
  author       = {Kharel, Sameer},
  year         = {2026},
  month        = {December},
  publisher    = {GitHub & Hugging Face},
  howpublished = {\url{https://github.com/sameerkharel/3d-repair-critic}}
}
```
