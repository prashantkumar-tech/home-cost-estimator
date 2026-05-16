import json
from pathlib import Path
from models.schemas import ProjectSpec, ProjectType, MaterialEstimate, LineItem

_TABLES = json.loads((Path(__file__).parent.parent / "data" / "cost_tables.json").read_text())


def estimate_materials(spec: ProjectSpec) -> MaterialEstimate:
    if spec.project_type == ProjectType.PAINTING:
        return _painting_materials(spec)
    return _cleaning_materials(spec)


def _painting_materials(spec: ProjectSpec) -> MaterialEstimate:
    p = spec.painting
    pt = _TABLES["painting"]
    paint_cost_per_sqft = pt["paint_cost_per_sqft"][p.paint_grade.value]
    supplies_per_sqft = pt["supplies_cost_per_sqft"]

    paint_total = round(p.sq_footage * paint_cost_per_sqft * p.num_coats, 2)
    supplies_total = round(p.sq_footage * supplies_per_sqft, 2)

    items = [
        LineItem(description=f"{p.paint_grade.value.capitalize()} paint",
                 unit="sqft", quantity=p.sq_footage,
                 unit_cost=paint_cost_per_sqft * p.num_coats,
                 total=paint_total),
        LineItem(description="Brushes, tape, drop cloths, primer",
                 unit="sqft", quantity=p.sq_footage,
                 unit_cost=supplies_per_sqft,
                 total=supplies_total),
    ]
    return MaterialEstimate(line_items=items, subtotal=round(paint_total + supplies_total, 2))


def _cleaning_materials(spec: ProjectSpec) -> MaterialEstimate:
    c = spec.cleaning
    ct = _TABLES["cleaning"]
    supplies_flat = ct["supplies_flat"][c.cleaning_type.value]
    items = [
        LineItem(description="Cleaning supplies", unit="flat", quantity=1,
                 unit_cost=supplies_flat, total=supplies_flat),
    ]
    total = float(supplies_flat)

    if c.has_carpet:
        cost = ct["add_ons"]["carpet_per_room"] * c.num_rooms
        items.append(LineItem(description="Carpet treatment", unit="room",
                              quantity=c.num_rooms,
                              unit_cost=ct["add_ons"]["carpet_per_room"],
                              total=cost))
        total += cost

    if c.has_oven:
        cost = ct["add_ons"]["oven"]
        items.append(LineItem(description="Oven cleaning", unit="flat",
                              quantity=1, unit_cost=cost, total=cost))
        total += cost

    if c.has_windows:
        windows = max(4, c.num_rooms)
        cost = ct["add_ons"]["windows_per_window"] * windows
        items.append(LineItem(description="Window cleaning", unit="window",
                              quantity=windows,
                              unit_cost=ct["add_ons"]["windows_per_window"],
                              total=cost))
        total += cost

    return MaterialEstimate(line_items=items, subtotal=round(total, 2))
