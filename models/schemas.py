from enum import Enum
from typing import Literal, Optional
from pydantic import BaseModel, Field


class ProjectType(str, Enum):
    PAINTING = "painting"
    CLEANING = "cleaning"


class SurfaceCondition(str, Enum):
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"


class PaintGrade(str, Enum):
    BUDGET = "budget"
    STANDARD = "standard"
    PREMIUM = "premium"


class CleaningType(str, Enum):
    REGULAR = "regular"
    DEEP = "deep"
    MOVE = "move"


class PaintingSpec(BaseModel):
    interior: bool = True
    sq_footage: float = Field(..., gt=0)
    num_coats: int = Field(2, ge=1, le=4)
    condition: SurfaceCondition = SurfaceCondition.FAIR
    paint_grade: PaintGrade = PaintGrade.STANDARD


class CleaningSpec(BaseModel):
    sq_footage: float = Field(..., gt=0)
    num_rooms: int = Field(..., ge=1)
    cleaning_type: CleaningType = CleaningType.REGULAR
    has_carpet: bool = False
    has_oven: bool = False
    has_windows: bool = False


class ProjectSpec(BaseModel):
    project_type: ProjectType
    city: str
    zip_code: Optional[str] = None
    painting: Optional[PaintingSpec] = None
    cleaning: Optional[CleaningSpec] = None


class LineItem(BaseModel):
    description: str
    unit: str
    quantity: float
    unit_cost: float
    total: float


class LaborEstimate(BaseModel):
    hours: float
    hourly_rate: float
    subtotal: float
    confidence: float = Field(..., ge=0.0, le=1.0)
    notes: str = ""


class MaterialEstimate(BaseModel):
    line_items: list[LineItem]
    subtotal: float
    notes: str = ""


class CostEstimate(BaseModel):
    project_type: ProjectType
    city: str
    labor: LaborEstimate
    materials: MaterialEstimate
    low: float
    mid: float
    high: float
    summary: str


class CritiqueResult(BaseModel):
    validated: bool
    flags: list[str] = []
    adjusted_low: Optional[float] = None
    adjusted_mid: Optional[float] = None
    adjusted_high: Optional[float] = None
    explanation: str = ""


class TurnResult(BaseModel):
    status: Literal["question", "awaiting_review", "complete"]
    question: Optional[str] = None
    estimate: Optional[CostEstimate] = None
    critique: Optional[CritiqueResult] = None
    trace_path: Optional[str] = None
