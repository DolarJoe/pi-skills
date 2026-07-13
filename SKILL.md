---
name: e-infra-models-sync
description: Sync ~/.pi/agent/models.json with all available models from the E-infra LLM API. Fetches model metadata (context window, capabilities, multimodal/reasoning) and regenerates the config. Run whenever E-infra adds new models or when model config is stale.
---

# E-infra Models Sync

Fetches the latest models from the E-infra `/v1/model/info` API and updates
`~/.pi/agent/models.json` with accurate metadata: context window, image support,
and reasoning capability.

## Prerequisites

Requires `E_INFRA_API_TOKEN` in the environment:

```bash
export E_INFRA_API_TOKEN="your-token-here"
```

## Usage

```bash
python3 ~/.agents/skills/e-infra-models-sync/sync.py
```

Or from within this skill directory:

```bash
python3 sync.py
```

The script:
1. Fetches all models via `/v1/model/info`
2. Skips non-chat models (embeddings, whisper, reranker)
3. Auto-detects reasoning (from "thinking"/"thinker" in name) and multimodal support
4. Preserves existing provider config (baseUrl, apiKey)
5. Writes sorted models to `~/.pi/agent/models.json`
6. Validates subagent model references in `~/.pi/agent/agents/*.md` and warns if any point to unavailable models

When done, reload with `/model` or restart pi to pick up the new models.
