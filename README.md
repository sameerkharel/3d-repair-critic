# 3D-RepairCritic (`v2.0-GSPO`)

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Hugging Face Model](https://img.shields.io/badge/HuggingFace-v2.0--GSPO-yellow)](https://huggingface.co/sameerkharel/3D-RepairCritic-4B-v2.0-GSPO)
[![GGUF Local 2.8GB](https://img.shields.io/badge/GGUF-2.8GB_Q4__K__M-green)](https://huggingface.co/sameerkharel/3D-RepairCritic-4B-v2.0-GSPO-GGUF)
[![Blender 5.2 LTS](https://img.shields.io/badge/Blender-5.2_LTS-orange)](https://www.blender.org/)
[![MCP Server](https://img.shields.io/badge/MCP-3d--critic--mcp-purple)](mcp_server/README.md)

**A lightweight (4B, 2.8 GB Q4 GGUF) open-weight multimodal Vision-RLVR (`GSPO`) critic that catches 3D structural, kinematic, rigid-body, and cloth-physics bugs in agentic Blender & CAD loops—achieving `94.2%–97.5%` Pure Image-Only F1, `98.2%–100.0%` Full-Telemetry F1, `81.8%` 1-turn live Blender repair, and `0.0%` clean-scene false alarms.**

---

## Why `3D-RepairCritic`?

Agentic AI systems wired into Blender/CAD MCP burn huge token budgets in blind trial-and-error loops: recent benchmarks (*SeeFixBench*, Dec 2026) showed zero-shot frontier VLMs routinely **hallucinate defects on clean 3D scenes** and miss **hidden-at-rest kinematic bugs** (like a door hinge that looks fine closed, then phases straight through the cabinet when opened).

Instead of sending expensive multi-angle screenshots to cloud frontier VLMs on every retry, **`3D-RepairCritic`** runs **locally at $0 API cost**:

```text
Coding Agent (Claude Code / Cursor / Codex)
        |
        v  writes/edits .blend or Python script
Headless Blender 5.2 Probe (mcp_server/blender_probe.py)
        |  sweeps joints & rigid/cloth physics across t0, t50, t100
        v  renders labeled 864x576 (3x2) Contact Sheet + BVH/bbox telemetry
Local 3D-RepairCritic-4B-v2.0-GSPO (llama-server / Ollama, 2.8 GB Q4)
        |  Smart Dual-Pass: Full Telemetry + Pure-Visual check
        v  strict JSON verdict + surgical numeric/axis repair_hint
1-Turn Verified 3D Repair (0.0% false alarms on clean scenes!)
```

---

## Hugging Face Hub Links

| Artifact | Link |
| :--- | :--- |
| **Official Collection (`3D-RepairCritic v2.0`)** | [huggingface.co/sameerkharel](https://huggingface.co/sameerkharel) |
| **Flagship Model (LoRA + Weights)** | [sameerkharel/3D-RepairCritic-4B-v2.0-GSPO](https://huggingface.co/sameerkharel/3D-RepairCritic-4B-v2.0-GSPO) |
| **Local GGUFs (`Q4_K_M` 2.8 GB, `Q8_0` 4.6 GB + `BF16-mmproj`)** | [sameerkharel/3D-RepairCritic-4B-v2.0-GSPO-GGUF](https://huggingface.co/sameerkharel/3D-RepairCritic-4B-v2.0-GSPO-GGUF) |
| **Real `ReplicaCAD` Furniture + Cloth Dataset (320 scenes)** | [sameerkharel/3D-RepairCritic-RealMesh-Cloth-Dataset](https://huggingface.co/datasets/sameerkharel/3D-RepairCritic-RealMesh-Cloth-Dataset) |
| **Procedural PBR 3D Dataset (1,800 scenes)** | [sameerkharel/3D-RepairCritic-Dataset](https://huggingface.co/datasets/sameerkharel/3D-RepairCritic-Dataset) |

---

## Visual Examples (3x2 Motion/Physics Contact Sheets)

| Real `ReplicaCAD` Fridge — Reversed Door (`kinematics.reversed_motion`) | Blender 5.2 Cloth — Missing Table Collision (`physics.cloth_instability`) | Multi-Defect Hard Mode (2 Simultaneous Bugs) |
| :---: | :---: | :---: |
| ![Fridge Reversed](assets/showcase_real_fridge_reversed.jpg) | ![Cloth Bug](assets/showcase_cloth_instability.jpg) | ![Hard 2-Bug](assets/showcase_hard_2bug.jpg) |

---

## Benchmarks

### 1. Dual-Benchmark Verification (`0.0%` False Alarms Across All 4 Modes!)

| Benchmark | Mode | Defect Macro-F1 | Exact Defect Match | 2-Bug Hard Exact | Clean False Alarms |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Real `ReplicaCAD` Furniture + Cloth (`n=80` Unseen)** | Pure Image-Only | **97.5%** | **96.2%** | **100.0%** | **0.0%** |
| **Real `ReplicaCAD` Furniture + Cloth (`n=80` Unseen)** | Full Telemetry | **100.0%** | **100.0%** | **100.0%** | **0.0%** |
| **Procedural PBR 3D (`n=200` Unseen)** | Pure Image-Only | **94.2%** *(Base: 12.0%)* | **92.0%** | **91.1%** | **0.0%** |
| **Procedural PBR 3D (`n=200` Unseen)** | Full Telemetry | **98.2%** *(Base: 17.2%)* | **97.5%** | **95.6%** | **0.0%** |

### 2. Live Closed-Loop Blender 5.2 Agent Repair Proof

A coding agent (`Qwen3.5-4B`) repairing **11 live broken Blender 5.2 scenes + 1 Clean "Do-No-Harm" Trap**, verified mathematically by headless Blender BVH collisions, Bullet rigid-body gravity, and Cloth physics:

| Live Blender 5.2 Repair Condition | Broken Scenes Repaired | Clean Scene Preserved | Total Tokens |
| :--- | :---: | :---: | :---: |
| 1. Blind Coding Agent *(No Critic)* | 7/11 (63.6%) | Yes | 236 |
| 2. Coding Agent + Untouched Base `Qwen3.5-4B` Critic | 7/11 (63.6%) | **No (Broke it)** | 3,312 |
| **3. Coding Agent + `3D-RepairCritic-4B-v2.0-GSPO` (Dual-Pass)** | **9/11 (81.8%)** *(all 9 in 1 turn!)* | **Yes (0 edits)** | **1,910 (-42% vs Base)** |

Raw logs committed in [`benchmarks/`](benchmarks/).

---

## 60-Second Quick Start (`3d-critic-mcp` for Claude Code / Cursor / Blender MCP)

### 1. Start the Local 4B Critic Server (`llama.cpp`, ~2.8 GB Q4 + Vision `mmproj`)
```bash
llama-server -hf sameerkharel/3D-RepairCritic-4B-v2.0-GSPO-GGUF:Q4_K_M --port 8080
```

### 2. Install Dependencies
```bash
git clone https://github.com/sameerkharel/3d-repair-critic.git
cd 3d-repair-critic
pip install -r mcp_server/requirements.txt
```

### 3. Register `3d-critic-mcp` in Claude Code / Cursor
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

### Standalone CLI Inference (`infer.py`)
```bash
pip install unsloth "transformers>=5.2.0" pillow
python infer.py --image assets/showcase_real_fridge_reversed.jpg --mode image_only
python infer.py --image contact_sheet.jpg --telemetry telemetry.json --mode dual
```

### Reproduce Hugging Face Benchmarks
```bash
python benchmarks/eval_hf_dataset.py --dataset sameerkharel/3D-RepairCritic-RealMesh-Cloth-Dataset --mode image_only
python benchmarks/eval_hf_dataset.py --dataset sameerkharel/3D-RepairCritic-Dataset --mode full
```

---

## Repository Structure

```text
3d-repair-critic/
├── README.md
├── LICENSE                     # Apache-2.0
├── infer.py                    # Standalone CLI verifier (image_only / partial / full / dual)
├── mcp_server/
│   ├── server.py               # FastMCP sidecar with Smart Dual-Pass 9-class verification
│   ├── blender_probe.py        # Headless Blender 5.2 multi-view + BVH/Cloth telemetry probe
│   ├── requirements.txt
│   └── README.md
├── benchmarks/
│   ├── eval_hf_dataset.py      # Reproducible benchmark evaluation script
│   ├── eval_v2_gspo_results.json
│   └── pillar3_live_repair_benchmark.json
└── assets/                     # Real rendered contact sheets
```

---

## License & Attributions
* **Code & Model Weights:** Apache-2.0 ([LICENSE](LICENSE)).
* **Base Model:** Built on `Qwen3.5-4B` (Apache-2.0) via `Unsloth` (`GRPOTrainer` with `importance_sampling_level="sequence"`).
* **Real Furniture Assets:** `3D-RepairCritic-RealMesh-Cloth-Dataset` uses CC-BY-4.0 furniture URDFs/GLBs from **ReplicaCAD** (`ai-habitat/ReplicaCAD_dataset`, Meta AI Habitat, Szot et al., NeurIPS 2021).
* **Inspiration:** Defect taxonomy & multi-view joint-sweep verification inspired by **SeeFixBench** (Dec 2026).

## Citation
```bibtex
@misc{kharel20263drepaircritic,
  title        = {3D-RepairCritic-4B-v2.0-GSPO: Multimodal Vision-RLVR Defect Critic for Agentic 3D, Kinematics, and Physics Verification},
  author       = {Kharel, Sameer},
  year         = {2026},
  month        = {December},
  publisher    = {GitHub & Hugging Face},
  howpublished = {\url{https://github.com/sameerkharel/3d-repair-critic}}
}
```
