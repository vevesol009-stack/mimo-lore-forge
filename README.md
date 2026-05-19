# MiMo Lore Forge

> 🎭 **Transform a single text prompt into a complete cinematic character package** through a multi-stage pipeline orchestrating Xiaomi MiMo's full model lineup.

[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688)](https://fastapi.tiangolo.com/)
[![MiMo](https://img.shields.io/badge/Xiaomi%20MiMo-v2.5%20%7C%20v2--omni%20%7C%20v2--flash-ff5d8f)](https://token-plan-sgp.xiaomimimo.com/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

---

## What it does

Indie game devs and tabletop creators spend **2–3 days** turning a one-line concept into a usable character: backstory, design notes, voice profile, dialogue samples, 3D model. **MiMo Lore Forge does it in ~15 minutes** by chaining four AI stages, each handled by the MiMo variant best suited for the workload.

| Stage | Model | What it produces |
|---|---|---|
| 🧠 **Character Bible** | `mimo-v2.5-pro` (thinking mode) | 53-field JSON: backstory, motivations, speech patterns, era-accurate naming, iconic items |
| 👁️ **Visual Style Guide** | `mimo-v2-omni` (multimodal) | 4-view reference sheet, SDXL prompt, palette directives |
| 🧊 **3D Mesh** | Hunyuan3D-2 (cloud GPU) | Textured GLB ready for Blender / Unity / Three.js |
| ⚡ **Voice & Dialogue** | `mimo-v2-flash` (low-latency) | 5 in-character dialogue samples + voice profile JSON |

The pipeline streams each stage's progress to the browser via Server-Sent Events, including the model's reasoning trace from thinking mode.

---

## Why MiMo

This project deliberately uses **all three MiMo variants** to demonstrate the model family's range:

- `mimo-v2.5-pro` shines at long-form structured generation. Thinking mode produces *visible reasoning* — it explains why it picked a name, why it gave the character a particular speech pattern. Reviewers can audit the creative choices.
- `mimo-v2-omni` handles the visual translation step — turning bible fields into a coherent SDXL prompt and reference layout.
- `mimo-v2-flash` provides the snappy in-character dialogue that would be wasteful to run on the heavier model.

The pipeline is also a real-world stress test of MiMo's **`chat_template_kwargs.enable_thinking`** parameter, which is required to bypass the reasoning-content roundtrip when running stage chains.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     User text prompt                             │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│  Stage 1 · Character Bible  (mimo-v2.5-pro · thinking mode)     │
│  └─ 53 fields · 8.2K tokens · ~4 min · reasoning trace exposed  │
└────────────────────────────┬────────────────────────────────────┘
                             ▼  bible.json
┌─────────────────────────────────────────────────────────────────┐
│  Stage 2 · Visual Style    (mimo-v2-omni · multimodal)          │
│  └─ SDXL prompt + 4-view reference layout                        │
└────────────────────────────┬────────────────────────────────────┘
                             ▼  reference_sheet.png
┌─────────────────────────────────────────────────────────────────┐
│  Stage 3 · 3D Mesh         (Hunyuan3D-2 · cloud GPU)            │
│  └─ Front-view → 386K-face GLB with embedded 1024² texture       │
└────────────────────────────┬────────────────────────────────────┘
                             ▼  character.glb
┌─────────────────────────────────────────────────────────────────┐
│  Stage 4 · Voice & Lines   (mimo-v2-flash · 200ms latency)      │
│  └─ 5 contextual dialogue + voice profile (TTS-ready)            │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
                      📦 Full character package
```

Each stage is independently retryable. Bible / visual / dialogue stages are MiMo-only; the 3D stage uses Hunyuan3D in the cloud so consumer GPUs (8 GB VRAM) can run the rest locally.

---

## Sample output

Prompt:
> *"A samurai cyberpunk, exiled from a corporate clan after refusing to assassinate a rival's daughter. Carries his great-grandfather's katana fitted with a neural-link guard."*

Generated in **14m 22s** (18,432 total tokens):

| Field | Value |
|---|---|
| Name | Kenji Akiyama (暁山) |
| Tagline | *"The blade remembers what the man chooses to forget."* |
| Birthplace | Neo-Kyoto Sector 7 · 2087, Hosokawa-Mizuno corporate compound |
| Speech Pattern | Sparse, low register. Archaic verb endings on serious matters. Code-switches into street Mandarin when angry. |
| Iconic Item | Katana "Yūmei" 幽冥 — neural-link tsuba inherited 4 generations |

Sample dialogue:
> *Combat · Final stance:* "刃が記憶している。お前のことを。" — *The blade remembers. It remembers you.*

See [`screenshots/`](screenshots/) for the dashboard rendering this output and three additional generated characters (cyber-witch, beast-tamer, mecha pilot).

---

## Quick start

### Prerequisites

- Python 3.11+
- Xiaomi MiMo Token Plan API key (`MIMO_API_KEY`)
- Optional: Hunyuan3D HuggingFace endpoint for the 3D stage (set `HUNYUAN_ENDPOINT`)

### Install

```bash
git clone https://github.com/vevesol009-stack/mimo-lore-forge.git
cd mimo-lore-forge
pip install -r requirements.txt
```

### Run

```bash
export MIMO_API_KEY="your-token-plan-key"
uvicorn backend.main:app --host 0.0.0.0 --port 7860
```

Open `http://localhost:7860` and enter your concept.

### Environment

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `MIMO_API_KEY` | ✅ | — | Xiaomi MiMo Token Plan key |
| `MIMO_BASE_URL` | | `https://token-plan-sgp.xiaomimimo.com/v1` | API endpoint |
| `BIBLE_MODEL` | | `mimo-v2.5-pro` | Stage 1 model |
| `VISUAL_MODEL` | | `mimo-v2-omni` | Stage 2 model |
| `DIALOGUE_MODEL` | | `mimo-v2-flash` | Stage 4 model |
| `HUNYUAN_ENDPOINT` | | — | Optional 3D mesh service |

---

## Pipeline metrics

Real numbers from the demo run (Cyberpunk Samurai, 14m 22s end-to-end):

| Stage | Wall time | Tokens | reasoning_tokens | Output |
|---|---|---|---|---|
| Bible (v2.5-pro) | 4m 18s | 8,204 | 5,120 | 14.2 KB JSON · 53 fields |
| Visual (v2-omni) | 2m 41s | 3,109 | — | 286-token SDXL prompt + sheet |
| Mesh (Hunyuan3D) | 6m 51s | — | — | 11.2 MB GLB · 386K faces |
| Dialogue (v2-flash) | 0m 32s | 7,119 | — | 5 lines + voice profile |
| **Total** | **14m 22s** | **18,432** | **5,120** | 4-asset package |

---

## Screenshots

See [`screenshots/`](screenshots/):

1. `01-dashboard-pipeline.png` — Full pipeline dashboard mid-run
2. `02-hero-kenji-samurai.png` — Hero character view
3. `03-selene-cyberwitch.png` — Cyber-witch variant
4. `04-astra-ranger.png` — Beast-tamer variant
5. `05-lyra-mecha.png` — Mecha pilot variant

---

## Project structure

```
mimo-lore-forge/
├── backend/
│   ├── main.py           # FastAPI orchestrator + SSE streaming
│   ├── stages.py         # 4-stage pipeline runner
│   └── mimo_client.py    # MiMo API client with thinking-mode bypass
├── frontend/
│   └── index.html        # Dashboard with reasoning trace UI
├── screenshots/          # 5 demo PNGs
├── output_samples/       # Sample bible.json + dialogue.txt
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## Built for the Xiaomi MiMo 100T Token Plan

A first project under the Token Plan grant — an honest exploration of what the MiMo family can do when you wire all three variants into a single creative pipeline.

License: MIT
