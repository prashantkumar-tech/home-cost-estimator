import json
from pathlib import Path
from openai import OpenAI
from models.schemas import ProjectSpec, ProjectType, CostEstimate, CritiqueResult
from utils import fill_prompt

_PROMPT = (Path(__file__).parent.parent / "prompts" / "critique.txt").read_text()
_TABLES = json.loads((Path(__file__).parent.parent / "data" / "cost_tables.json").read_text())
_CLIENT = OpenAI()


def _get_benchmarks(spec: ProjectSpec) -> str:
    if spec.project_type == ProjectType.PAINTING:
        b = _TABLES["painting"]["benchmarks"]
        surface = "interior" if spec.painting.interior else "exterior"
        key_low = f"{surface}_per_sqft_low"
        key_high = f"{surface}_per_sqft_high"
        return f"${b[key_low]}–${b[key_high]} per sqft total cost"
    else:
        ct = spec.cleaning.cleaning_type.value
        b = _TABLES["cleaning"]["benchmarks"]
        return f"${b[f'{ct}_per_sqft_low']}–${b[f'{ct}_per_sqft_high']} per sqft total cost"


def _get_sqft(spec: ProjectSpec) -> float:
    if spec.project_type == ProjectType.PAINTING:
        return spec.painting.sq_footage
    return spec.cleaning.sq_footage


def critique(spec: ProjectSpec, estimate: CostEstimate) -> CritiqueResult:
    sq_footage = _get_sqft(spec)
    cost_per_sqft = round(estimate.mid / sq_footage, 2) if sq_footage else 0

    prompt = fill_prompt(
        _PROMPT,
        project_type=spec.project_type.value,
        benchmarks=_get_benchmarks(spec),
        city=spec.city,
        low=estimate.low,
        mid=estimate.mid,
        high=estimate.high,
        sq_footage=sq_footage,
        cost_per_sqft=cost_per_sqft,
    )
    response = _CLIENT.chat.completions.create(
        model="gpt-4.1-mini",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    data = json.loads(response.choices[0].message.content)
    return CritiqueResult(**data)
