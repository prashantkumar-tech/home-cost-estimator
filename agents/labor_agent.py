import json
from pathlib import Path
from models.schemas import ProjectSpec, ProjectType, LaborEstimate

_TABLES = json.loads((Path(__file__).parent.parent / "data" / "cost_tables.json").read_text())


def _get_rate(project_type: ProjectType, city: str) -> float:
    rates = _TABLES["labor_rates"][project_type.value]
    normalized = city.lower().strip()
    for key, rate in rates["metro"].items():
        if key in normalized or normalized in key:
            return float(rate)
    return float(rates["default"])


def estimate_labor(spec: ProjectSpec) -> LaborEstimate:
    rate = _get_rate(spec.project_type, spec.city)

    if spec.project_type == ProjectType.PAINTING:
        p = spec.painting
        surface = "interior" if p.interior else "exterior"
        base = _TABLES["painting"]["hours_per_sqft"][surface][p.condition.value]
        coat_mult = _TABLES["painting"]["coats_multiplier"][str(p.num_coats)]
        hours = p.sq_footage * base * coat_mult
    else:
        c = spec.cleaning
        base = _TABLES["cleaning"]["base_hours"][c.cleaning_type.value]
        room_add = _TABLES["cleaning"]["room_add_hours"][c.cleaning_type.value]
        hours = c.sq_footage * base + c.num_rooms * room_add

    subtotal = round(hours * rate, 2)
    return LaborEstimate(
        hours=round(hours, 2),
        hourly_rate=rate,
        subtotal=subtotal,
        confidence=0.80,
        notes=f"Rate for {spec.city}: ${rate}/hr",
    )
