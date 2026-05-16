import json
from pathlib import Path
from openai import OpenAI
from models.schemas import ProjectSpec, LaborEstimate, MaterialEstimate, CostEstimate
from utils import fill_prompt

_PROMPT = (Path(__file__).parent.parent / "prompts" / "synthesis.txt").read_text()
_CLIENT = OpenAI()


def synthesize(spec: ProjectSpec, labor: LaborEstimate, materials: MaterialEstimate) -> CostEstimate:
    line_items_str = "; ".join(
        f"{item.description}: ${item.total}" for item in materials.line_items
    )
    prompt = fill_prompt(
        _PROMPT,
        project_type=spec.project_type.value,
        city=spec.city,
        hours=labor.hours,
        hourly_rate=labor.hourly_rate,
        labor_subtotal=labor.subtotal,
        materials_subtotal=materials.subtotal,
        line_items=line_items_str,
    )
    response = _CLIENT.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    data = json.loads(response.choices[0].message.content)
    return CostEstimate(
        project_type=spec.project_type,
        city=spec.city,
        labor=labor,
        materials=materials,
        low=data["low"],
        mid=data["mid"],
        high=data["high"],
        summary=data["summary"],
    )
