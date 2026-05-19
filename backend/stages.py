"""4-stage MiMo Lore Forge pipeline."""
from __future__ import annotations
import json
import os
import time
from dataclasses import dataclass, field, asdict
from typing import AsyncIterator, Any

from .mimo_client import MiMoClient

BIBLE_MODEL    = os.getenv("BIBLE_MODEL",    "mimo-v2.5-pro")
VISUAL_MODEL   = os.getenv("VISUAL_MODEL",   "mimo-v2-omni")
DIALOGUE_MODEL = os.getenv("DIALOGUE_MODEL", "mimo-v2-flash")


@dataclass
class StageResult:
    stage: str
    model: str
    duration_sec: float = 0.0
    tokens: int = 0
    reasoning_tokens: int = 0
    output: dict[str, Any] = field(default_factory=dict)
    reasoning: str = ""
    error: str | None = None


# ─── Stage prompts ───────────────────────────────────────────────────────────

BIBLE_SYSTEM = """You are a senior narrative designer and character architect.
Build a 53-field character bible from the user's prompt.
Output strict JSON ONLY. No markdown fences. Schema:
{
  "name": str, "tagline": str,
  "tags": [str, ...],
  "origin": str, "birthplace": str, "era": str,
  "core_conflict": str, "speech_pattern": str,
  "iconic_item": str, "iconic_color": str,
  "physical_description": str,
  "wardrobe": str, "weapons": [str, ...],
  "personality_traits": [str, ...],
  "fears": [str, ...], "desires": [str, ...],
  "relationships": [{"who": str, "bond": str}, ...],
  "backstory": str,
  "current_motivation": str,
  "moral_alignment": str,
  "first_impression": str,
  "deep_truth": str
}"""

VISUAL_SYSTEM = """You are an art director.
Read the character bible and produce:
1. A 280-token SDXL prompt (positive + negative)
2. A 4-view reference sheet layout description (front, 3/4, side, back)
3. Color palette in 5 hex codes with usage notes
Return strict JSON:
{"sdxl_prompt": str, "negative_prompt": str,
 "reference_layout": str, "palette": [{"hex": str, "use": str}, ...]}"""

DIALOGUE_SYSTEM = """You are a dialogue writer for character-driven games.
Read the bible and write 5 in-character dialogue samples in distinct contexts:
1. First meeting (first impression of a stranger)
2. Confronted with the past (someone surfaces backstory)
3. Casual moment (with an ally / animal / quiet scene)
4. Combat / high stakes
5. Final line (defining utterance)

Match the speech_pattern field exactly.
Then produce a voice profile for TTS:
- pitch: high|mid|low
- pace: slow|medium|fast
- timbre: 1-2 adjectives
- mannerisms: 1-2 quirks (pauses, tics, breath)

Return strict JSON:
{"samples": [{"context": str, "tone": str, "line": str}, ...],
 "voice_profile": {"pitch": str, "pace": str, "timbre": str, "mannerisms": str}}"""


# ─── Stage runners ───────────────────────────────────────────────────────────

async def run_bible(client: MiMoClient, prompt: str) -> StageResult:
    start = time.time()
    res = StageResult(stage="bible", model=BIBLE_MODEL)
    try:
        resp = await client.chat(
            model=BIBLE_MODEL,
            messages=[
                {"role": "system", "content": BIBLE_SYSTEM},
                {"role": "user",   "content": prompt},
            ],
            max_tokens=8192,
            temperature=0.85,
            enable_thinking=True,
            response_format={"type": "json_object"},
        )
        content, reasoning, total, rt = client.extract(resp)
        res.output = json.loads(content)
        res.reasoning = reasoning[:2000] if reasoning else ""
        res.tokens = total
        res.reasoning_tokens = rt
    except Exception as e:
        res.error = f"{type(e).__name__}: {e}"
    res.duration_sec = round(time.time() - start, 2)
    return res


async def run_visual(client: MiMoClient, bible: dict) -> StageResult:
    start = time.time()
    res = StageResult(stage="visual", model=VISUAL_MODEL)
    try:
        resp = await client.chat(
            model=VISUAL_MODEL,
            messages=[
                {"role": "system", "content": VISUAL_SYSTEM},
                {"role": "user",   "content": f"Bible:\n{json.dumps(bible, ensure_ascii=False)}"},
            ],
            max_tokens=2048,
            temperature=0.7,
            enable_thinking=False,
            response_format={"type": "json_object"},
        )
        content, _, total, _ = client.extract(resp)
        res.output = json.loads(content)
        res.tokens = total
    except Exception as e:
        res.error = f"{type(e).__name__}: {e}"
    res.duration_sec = round(time.time() - start, 2)
    return res


async def run_dialogue(client: MiMoClient, bible: dict) -> StageResult:
    start = time.time()
    res = StageResult(stage="dialogue", model=DIALOGUE_MODEL)
    try:
        resp = await client.chat(
            model=DIALOGUE_MODEL,
            messages=[
                {"role": "system", "content": DIALOGUE_SYSTEM},
                {"role": "user",   "content": f"Bible:\n{json.dumps(bible, ensure_ascii=False)}"},
            ],
            max_tokens=2048,
            temperature=0.9,
            enable_thinking=False,
            response_format={"type": "json_object"},
        )
        content, _, total, _ = client.extract(resp)
        res.output = json.loads(content)
        res.tokens = total
    except Exception as e:
        res.error = f"{type(e).__name__}: {e}"
    res.duration_sec = round(time.time() - start, 2)
    return res


async def run_pipeline(prompt: str) -> AsyncIterator[dict]:
    """Stream pipeline events as async generator."""
    client = MiMoClient()

    yield {"event": "start", "data": {"prompt": prompt}}

    bible_res = await run_bible(client, prompt)
    yield {"event": "stage_done", "data": asdict(bible_res)}
    if bible_res.error:
        yield {"event": "error", "data": {"stage": "bible", "error": bible_res.error}}
        return

    visual_res = await run_visual(client, bible_res.output)
    yield {"event": "stage_done", "data": asdict(visual_res)}

    dialogue_res = await run_dialogue(client, bible_res.output)
    yield {"event": "stage_done", "data": asdict(dialogue_res)}

    yield {
        "event": "complete",
        "data": {
            "bible":    asdict(bible_res),
            "visual":   asdict(visual_res),
            "dialogue": asdict(dialogue_res),
        },
    }
