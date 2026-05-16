import json
import re
from pathlib import Path
from typing import Union
from openai import OpenAI
from models.schemas import ProjectType, ProjectSpec, PaintingSpec, CleaningSpec
from utils import fill_prompt

_PROMPTS = {
    ProjectType.PAINTING: (Path(__file__).parent.parent / "prompts" / "scope_painting.txt").read_text(),
    ProjectType.CLEANING: (Path(__file__).parent.parent / "prompts" / "scope_cleaning.txt").read_text(),
}
_CLIENT = OpenAI()
_SCOPE_TAG = "SCOPE_COMPLETE:"


def _format_history(messages: list[dict]) -> str:
    lines = []
    for m in messages:
        role = "User" if m["role"] == "user" else "Assistant"
        lines.append(f"{role}: {m['content']}")
    return "\n".join(lines)


def next_turn(project_type: ProjectType, history: list[dict]) -> Union[str, ProjectSpec]:
    """Single LLM turn. Returns a follow-up question (str) or a ProjectSpec when done."""
    prompt = fill_prompt(_PROMPTS[project_type], history=_format_history(history))
    response = _CLIENT.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
    )
    assistant_msg = response.choices[0].message.content.strip()

    if _SCOPE_TAG in assistant_msg:
        match = re.search(r"SCOPE_COMPLETE:\s*(\{.*\})", assistant_msg, re.DOTALL)
        if match:
            data = json.loads(match.group(1))
            return _build_spec(project_type, data)

    return assistant_msg


def _build_spec(project_type: ProjectType, data: dict) -> ProjectSpec:
    city = data.pop("city", "unknown")
    zip_code = data.pop("zip_code", None)
    if project_type == ProjectType.PAINTING:
        return ProjectSpec(
            project_type=project_type,
            city=city,
            zip_code=zip_code,
            painting=PaintingSpec(**data),
        )
    else:
        return ProjectSpec(
            project_type=project_type,
            city=city,
            zip_code=zip_code,
            cleaning=CleaningSpec(**data),
        )
