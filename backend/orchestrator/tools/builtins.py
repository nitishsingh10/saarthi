import os
import json
import logging
import pandas as pd
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from backend.orchestrator.tools.registry import BaseTool, registry
from backend.knowledge.service import search_knowledge
from backend.models.service import get_model_manager
from backend.models.manager import GenerationRequest
from backend.multimodal.vision.analyzer import VisionAnalyzer
from backend.orchestrator.sandbox.executor import PythonSandbox
from backend.multimodal.schemas import Evidence

from docx import Document

logger = logging.getLogger("saarthi.tools")

# ─────────────────────────────────────────────────────────────
# 1. search_knowledge
# ─────────────────────────────────────────────────────────────
class SearchKnowledgeInput(BaseModel):
    query: str = Field(..., description="The query to search for in the local knowledge base.")
    top_k: int = Field(5, description="Number of results to return.")

class SearchKnowledgeOutput(BaseModel):
    results: List[Dict[str, Any]] = Field(description="List of retrieved text chunks and their metadata.")

class SearchKnowledgeTool(BaseTool):
    name = "search_knowledge"
    description = "Searches the authenticated user's local knowledge base for evidence."
    input_schema = SearchKnowledgeInput
    output_schema = SearchKnowledgeOutput
    required_permissions = ["READ_KNOWLEDGE"]
    
    async def execute(self, arguments: SearchKnowledgeInput, owner_id: str, workspace_dir: Optional[str] = None) -> SearchKnowledgeOutput:
        results = await search_knowledge(
            query=arguments.query,
            owner_id=owner_id,
            top_k=arguments.top_k
        )
        return SearchKnowledgeOutput(results=results)

# ─────────────────────────────────────────────────────────────
# 2. calculate
# ─────────────────────────────────────────────────────────────
class CalculateInput(BaseModel):
    expression: str = Field(..., description="Mathematical expression to evaluate (e.g. '15 * 0.45').")

class CalculateOutput(BaseModel):
    result: float = Field(..., description="The evaluated result.")

class CalculateTool(BaseTool):
    name = "calculate"
    description = "Evaluates a basic mathematical expression securely."
    input_schema = CalculateInput
    output_schema = CalculateOutput
    required_permissions = ["USE_CALCULATOR"]
    
    async def execute(self, arguments: CalculateInput, owner_id: str, workspace_dir: Optional[str] = None) -> CalculateOutput:
        allowed_chars = "0123456789+-*/(). "
        if any(c not in allowed_chars for c in arguments.expression):
            raise ValueError("Expression contains invalid characters. Only basic math allowed.")
        try:
            res = eval(arguments.expression, {"__builtins__": None}, {})
            return CalculateOutput(result=float(res))
        except Exception as e:
            raise ValueError(f"Failed to calculate expression: {e}")

# ─────────────────────────────────────────────────────────────
# 3. generate_report
# ─────────────────────────────────────────────────────────────
class GenerateReportInput(BaseModel):
    title: str = Field(..., description="Title of the report.")
    context: str = Field(..., description="The information, evidence, and calculations to base the report on.")
    instructions: str = Field(..., description="Specific instructions on how to format or structure the report.")

class GenerateReportOutput(BaseModel):
    report_text: str = Field(..., description="The generated Markdown report text.")
    artifact_path: Optional[str] = Field(None, description="Path to the generated .docx file.")

class GenerateReportTool(BaseTool):
    name = "generate_report"
    description = "Generates a structured report or summary using the local LLM, and creates a .docx artifact."
    input_schema = GenerateReportInput
    output_schema = GenerateReportOutput
    required_permissions = ["GENERATE_DOCUMENT"]
    
    async def execute(self, arguments: GenerateReportInput, owner_id: str, workspace_dir: Optional[str] = None) -> GenerateReportOutput:
        manager = get_model_manager()
        
        system_prompt = """You are a technical report generator for SAARTHI. Output strictly well-formatted Markdown.
CRITICAL RULES:
1. You MUST clearly distinguish between hard EVIDENCE (facts retrieved from tools/context) and INFERENCE (your conclusions or analysis).
2. Explicitly cite the sources or tool outputs used for your evidence.
3. If information is missing or uncertain, state this clearly under an "Uncertainties" or "Limitations" section.
"""
        prompt = f"Instructions:\n{arguments.instructions}\n\nContext / Data:\n{arguments.context}\n\nGenerate the structured report for '{arguments.title}':"
        
        req = GenerationRequest(prompt=prompt, system_prompt=system_prompt)
        res = await manager.generate_text(req)
        report_text = res.text
        
        artifact_path = None
        if workspace_dir:
            try:
                doc = Document()
                doc.add_heading(arguments.title, 0)
                for line in report_text.split("\n"):
                    if line.startswith("## "):
                        doc.add_heading(line[3:], level=2)
                    elif line.startswith("### "):
                        doc.add_heading(line[4:], level=3)
                    elif line.strip():
                        doc.add_paragraph(line)
                
                artifact_path = os.path.join(workspace_dir, f"{arguments.title.replace(' ', '_')}.docx")
                doc.save(artifact_path)
            except Exception as e:
                logger.error(f"Failed to save .docx report: {e}")
                
        return GenerateReportOutput(report_text=report_text, artifact_path=artifact_path)

# ─────────────────────────────────────────────────────────────
# 4. analyze_image
# ─────────────────────────────────────────────────────────────
class AnalyzeImageInput(BaseModel):
    image_filename: str = Field(..., description="Filename of the image in the workspace.")
    instruction: str = Field(..., description="Instruction on what to extract from the image.")

class AnalyzeImageOutput(BaseModel):
    description: str = Field(..., description="Description of the image.")
    observations: List[str] = Field(..., description="List of observations.")
    confidence: float = Field(..., description="Confidence score.")

class AnalyzeImageTool(BaseTool):
    name = "analyze_image"
    description = "Analyzes an image using the local vision model."
    input_schema = AnalyzeImageInput
    output_schema = AnalyzeImageOutput
    required_permissions = []
    
    async def execute(self, arguments: AnalyzeImageInput, owner_id: str, workspace_dir: Optional[str] = None) -> AnalyzeImageOutput:
        if not workspace_dir:
            raise ValueError("Workspace directory required for image analysis.")
            
        image_path = os.path.join(workspace_dir, arguments.image_filename)
        if not os.path.exists(image_path):
            # Fallback to general storage for MVP if not in workspace
            image_path = os.path.join("storage", arguments.image_filename)
            
        manager = get_model_manager()
        analyzer = VisionAnalyzer(manager, vision_model_name="moondream")
        evidence = await analyzer.analyze_image(image_path, arguments.instruction)
        
        if not evidence:
            raise ValueError("Vision analysis failed to return evidence.")
            
        return AnalyzeImageOutput(
            description=evidence.content.get("description", ""),
            observations=evidence.content.get("observations", []),
            confidence=evidence.confidence
        )

# ─────────────────────────────────────────────────────────────
# 5. analyze_dataset
# ─────────────────────────────────────────────────────────────
class AnalyzeDatasetInput(BaseModel):
    dataset_filename: str = Field(..., description="Filename of the CSV/XLSX in the workspace.")
    query: str = Field(..., description="The query or analysis to perform (e.g. 'find average temperature').")

class AnalyzeDatasetOutput(BaseModel):
    summary: Dict[str, Any] = Field(..., description="Statistical summary or aggregation results.")

class AnalyzeDatasetTool(BaseTool):
    name = "analyze_dataset"
    description = "Analyzes a structured dataset (CSV/XLSX) to extract statistics or filter data deterministically."
    input_schema = AnalyzeDatasetInput
    output_schema = AnalyzeDatasetOutput
    required_permissions = []
    
    async def execute(self, arguments: AnalyzeDatasetInput, owner_id: str, workspace_dir: Optional[str] = None) -> AnalyzeDatasetOutput:
        if not workspace_dir:
            raise ValueError("Workspace directory required for dataset analysis.")
            
        file_path = os.path.join(workspace_dir, arguments.dataset_filename)
        if not os.path.exists(file_path):
            file_path = os.path.join("storage", arguments.dataset_filename)
            
        try:
            if file_path.endswith('.csv'):
                df = pd.read_csv(file_path)
            elif file_path.endswith('.xlsx'):
                df = pd.read_excel(file_path)
            else:
                raise ValueError("Unsupported file format. Must be CSV or XLSX.")
                
            # Expose schema and stats to the agent
            schema = {col: str(dtype) for col, dtype in df.dtypes.items()}
            stats = df.describe(include='all').to_dict()
            sample = df.head(3).to_dict(orient="records")
            
            return AnalyzeDatasetOutput(summary={
                "schema": schema,
                "statistics": stats,
                "sample_rows": sample,
                "total_rows": len(df)
            })
            
        except Exception as e:
            raise ValueError(f"Dataset analysis failed: {e}")

# ─────────────────────────────────────────────────────────────
# 6. execute_python
# ─────────────────────────────────────────────────────────────
class ExecutePythonInput(BaseModel):
    code: str = Field(..., description="Python code to execute.")

class ExecutePythonOutput(BaseModel):
    status: str = Field(..., description="Execution status (success or error).")
    stdout: str = Field(..., description="Standard output from the script.")
    stderr: str = Field(..., description="Standard error from the script.")

class ExecutePythonTool(BaseTool):
    name = "execute_python"
    description = "Executes Python code in a secure sandboxed environment without network access."
    input_schema = ExecutePythonInput
    output_schema = ExecutePythonOutput
    required_permissions = ["EXECUTE_CODE"]
    risk_level = "HIGH"
    
    async def execute(self, arguments: ExecutePythonInput, owner_id: str, workspace_dir: Optional[str] = None) -> ExecutePythonOutput:
        if not workspace_dir:
            raise ValueError("Workspace directory required for sandboxed execution.")
            
        sandbox = PythonSandbox(workspace_dir)
        result = sandbox.execute(arguments.code)
        
        return ExecutePythonOutput(
            status=result["status"],
            stdout=result.get("stdout", ""),
            stderr=result.get("stderr", "")
        )

# Register all built-ins
registry.register(SearchKnowledgeTool())
registry.register(CalculateTool())
registry.register(GenerateReportTool())
registry.register(AnalyzeImageTool())
registry.register(AnalyzeDatasetTool())
registry.register(ExecutePythonTool())
