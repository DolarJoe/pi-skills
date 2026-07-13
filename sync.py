#!/usr/bin/env python3
"""Sync E-infra models to ~/.pi/agent/models.json from the /v1/model/info API."""

import json
import os
import sys
import urllib.request
import urllib.error

MODELS_PATH = os.path.expanduser("~/.pi/agent/models.json")
AGENTS_DIR = os.path.expanduser("~/.pi/agent/agents")
API_URL = "https://llm.ai.e-infra.cz/v1/model/info"
TOKEN = os.environ.get("E_INFRA_API_TOKEN", "")

if not TOKEN:
    print("Error: E_INFRA_API_TOKEN not set.", file=sys.stderr)
    sys.exit(1)

print("Fetching models from E-infra API...")

req = urllib.request.Request(
    API_URL,
    headers={
        "Accept": "application/json, text/event-stream",
        "x-litellm-api-key": f"Bearer {TOKEN}",
    },
)

try:
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read())
except urllib.error.URLError as e:
    print(f"Error fetching models: {e}", file=sys.stderr)
    sys.exit(1)

if "data" not in data:
    print("Error: unexpected API response format", file=sys.stderr)
    sys.exit(1)

# Deduplicate by model_name, keeping first entry
seen = {}
for entry in data["data"]:
    name = entry.get("model_name")
    if name and name not in seen:
        info = entry.get("model_info") or {}
        seen[name] = {
            "model_name": name,
            "capabilities": info.get("capabilities") or [],
            "context_size": info.get("context_size"),
            "model_source": info.get("model_source"),
            "quantization": info.get("quantization"),
        }

# Map to pi format
models = []
for m in seen.values():
    caps = m["capabilities"]
    name = m["model_name"]

    # Skip non-chat models (embeddings, whisper, reranker)
    if "chat" not in caps:
        continue

    # Reasoning: detect from model name
    reasoning = any(kw in name.lower() for kw in ["thinking", "thinker"])

    # Multimodal
    multimodal = "multimodal" in caps

    pi_model = {
        "id": name,
        "name": name.replace("-", " ").title().replace("Qwen", "Qwen").replace("Glm", "GLM").replace("Kimi", "Kimi").replace("Gpt", "GPT"),
        "input": ["text", "image"] if multimodal else ["text"],
        "reasoning": reasoning,
    }

    if m["context_size"] is not None:
        pi_model["contextWindow"] = m["context_size"]

    models.append(pi_model)

# Sort for stable output
models.sort(key=lambda x: x["id"])

# Load existing config to preserve provider settings
existing = {}
if os.path.exists(MODELS_PATH):
    try:
        with open(MODELS_PATH) as f:
            existing = json.load(f)
    except (json.JSONDecodeError, IOError):
        print("Warning: could not read existing models.json, starting fresh", file=sys.stderr)

# Preserve existing provider config or use defaults
provider_config = existing.get("providers", {}).get("E-infra", {})
new_provider = {
    "baseUrl": provider_config.get("baseUrl", "https://llm.ai.e-infra.cz/v1/"),
    "api": provider_config.get("api", "openai-completions"),
    "apiKey": provider_config.get("apiKey", ""),
    "models": models,
}

output = {"providers": {"E-infra": new_provider}}

with open(MODELS_PATH, "w") as f:
    json.dump(output, f, indent=2)
    f.write("\n")

print(f"Wrote {len(models)} models to {MODELS_PATH}")
for m in models:
    ctx = m.get("contextWindow", "?")
    img = "🖼️ " if "image" in m.get("input", []) else "   "
    think = "🧠" if m.get("reasoning") else "  "
    print(f"  {think} {img} {m['id']:<30} {ctx:>10,} tokens")

# Validate subagent model references
model_ids = {m["id"] for m in models}
mismatches = []
if os.path.isdir(AGENTS_DIR):
    for filename in sorted(os.listdir(AGENTS_DIR)):
        if not filename.endswith(".md"):
            continue
        path = os.path.join(AGENTS_DIR, filename)
        try:
            with open(path) as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("model:"):
                        ref = line.split(":", 1)[1].strip()
                        if ref.startswith("E-infra/"):
                            submodel = ref.split("/", 1)[1]
                            if submodel not in model_ids:
                                mismatches.append((filename, ref))
                        break
        except OSError:
            continue

if mismatches:
    print("\nWarning: subagents reference unavailable models:")
    for filename, ref in mismatches:
        print(f"  - {filename}: {ref}")
    print("Update model references in ~/.pi/agent/agents/ to match synced models.")
