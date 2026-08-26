from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class PlanStep(BaseModel):
    step_id: int
    description: str
    action_type: str = Field(..., description="'tool' or 'reasoning'")
    capability: Optional[str] = None
    arguments: Dict[str, Any] = Field(default_factory=dict)
    dependencies: List[int] = Field(default_factory=list)
    status: str = Field(default="pending", description="pending, running, success, failed, cancelled")
    result: Optional[Any] = None
    error: Optional[str] = None
    attempts: int = 0


class ExecutionPlan(BaseModel):
    steps: List[PlanStep]


class ToolRequest(BaseModel):
    capability: str
    arguments: Dict[str, Any]


class Observation(BaseModel):
    step_id: int
    status: str
    tool: Optional[str] = None
    result: Optional[Any] = None
    error: Optional[str] = None
    latency_ms: Optional[float] = None
