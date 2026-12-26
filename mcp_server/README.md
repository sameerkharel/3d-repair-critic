# 3d-critic-mcp (v2.0 — Smart Dual-Pass)

Drop-in **Model Context Protocol (MCP)** verification sidecar powered by [**sameerkharel/3D-RepairCritic-4B-v2.0-GSPO-GGUF**](https://huggingface.co/sameerkharel/3D-RepairCritic-4B-v2.0-GSPO-GGUF) (**94.2%–97.5% Image-Only F1 | 98.2%–100.0% Full Telemetry F1 | 81.8% 1-Turn Live Blender Repair | 0.0% False Alarms**).

## 60-Second Setup
1. Start your local 4B critic server via `llama.cpp`:
```bash
llama-server -hf sameerkharel/3D-RepairCritic-4B-v2.0-GSPO-GGUF:Q4_K_M --port 8080
```

2. Install Python dependencies:
```bash
pip install -r requirements.txt
```

3. Add `3d-critic-mcp` to Claude Code / Cursor / Windsurf MCP config:
```json
{
  "mcpServers": {
    "3d-critic-mcp": {
      "command": "python",
      "args": ["/path/to/mcp_server/server.py"],
      "env": {
        "BLENDER_BIN": "blender",
        "CRITIC_API_URL": "http://127.0.0.1:8080/v1/chat/completions"
      }
    }
  }
}
```
