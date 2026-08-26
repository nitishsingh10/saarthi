from typing import Optional, Any
from pydantic import BaseModel, Field

class Evidence(BaseModel):
    """
    Normalized schema representing extracted knowledge, observations, or calculated data.
    Allows the agent to reason over a unified format rather than raw tool outputs.
    """
    evidence_id: str = Field(description="Unique identifier for this piece of evidence")
    source_id: str = Field(description="The original source ID (e.g., document ID, image path, dataset path)")
    source_type: str = Field(description="Type of source (e.g., 'pdf', 'image', 'dataset', 'calculation')")
    page: Optional[int] = Field(default=None, description="Page number, if applicable")
    content: Any = Field(description="The extracted text, structured observation, or numeric measurement")
    evidence_type: str = Field(description="Type of evidence (e.g., 'text', 'observation', 'measurement')")
    confidence: float = Field(default=1.0, description="Confidence score of the extraction/observation")
    metadata: dict = Field(default_factory=dict, description="Additional context metadata")
