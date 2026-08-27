import os
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
import structlog
from datetime import datetime

from backend.orchestrator.tools.registry import BaseTool
from backend.orchestrator.artifacts import ArtifactManager
from backend.database import SessionLocal
from backend.audit.service import log_event

logger = structlog.get_logger("saarthi.tools.generators")


# --- TEXT FILE GENERATION ---

class GenerateTextFileInput(BaseModel):
    title: str = Field(description="The title of the text file.")
    content: str = Field(description="The full content of the text document.")
    filename: str = Field(description="The desired filename, e.g., 'summary.txt'")


class GenerateTextFileOutput(BaseModel):
    artifact_id: str
    filename: str
    type: str
    path_reference: str


class GenerateTextFileTool(BaseTool):
    """
    Generates a plaintext document (.txt) and saves it as a secure artifact.
    Use this to save summaries, extracted text, code, notes, or text reports as downloadable .txt files.
    """
    name = "generate_text_file"
    description = "Generates a real downloadable .txt file artifact from provided content. Use this when the user wants a text file output."
    input_schema = GenerateTextFileInput
    output_schema = GenerateTextFileOutput

    async def execute(self, arguments: GenerateTextFileInput, owner_id: str, workspace_dir: Optional[str] = None) -> GenerateTextFileOutput:
        content = arguments.content
        filename = arguments.filename
        if not filename.endswith(".txt"):
            filename += ".txt"

        # Derive task_id from workspace_dir path: .../storage/tasks/<task_id>/workspace
        task_id = None
        if workspace_dir:
            parts = workspace_dir.replace("\\", "/").rstrip("/").split("/")
            # Expected: [..., "storage", "tasks", "<task_id>", "workspace"]
            if len(parts) >= 2 and parts[-1] == "workspace":
                task_id = parts[-2]

        if not task_id:
            raise ValueError("Cannot determine task_id from workspace directory.")

        with SessionLocal() as db:
            log_event(db, action="ARTIFACT_CREATION_STARTED", resource_type="artifact",
                      user_id=owner_id, resource_id=task_id,
                      details={"message": f"Starting generation of {filename}"})
            manager = ArtifactManager(db)

            try:
                artifact = manager.create_artifact(
                    task_id=task_id,
                    user_id=owner_id,
                    filename=filename,
                    content=content.encode("utf-8"),
                    file_type="text/plain"
                )
                log_event(db, action="TEXT_FILE_GENERATED", resource_type="artifact",
                          user_id=owner_id, resource_id=artifact.id,
                          details={"filename": filename})

                return GenerateTextFileOutput(
                    artifact_id=artifact.id,
                    filename=artifact.filename,
                    type="text/plain",
                    path_reference=f"/api/tasks/{task_id}/workspace/{artifact.filename}"
                )
            except Exception as e:
                log_event(db, action="ARTIFACT_CREATION_FAILED", resource_type="artifact",
                          user_id=owner_id, resource_id=task_id,
                          details={"error": str(e)}, success=False)
                raise


# --- PDF GENERATION ---

class PDFSection(BaseModel):
    heading: str = Field(description="Section heading")
    content: str = Field(description="Paragraph content for this section")


class GeneratePDFInput(BaseModel):
    title: str = Field(description="Main title of the PDF document")
    sections: List[PDFSection] = Field(description="Sections of the document")
    sources: List[str] = Field(default=[], description="List of source files or references used")
    filename: str = Field(description="The desired filename, e.g., 'report.pdf'")


class GeneratePDFOutput(BaseModel):
    artifact_id: str
    filename: str
    type: str
    path_reference: str


class GeneratePDFTool(BaseTool):
    """
    Generates a professionally structured PDF document and saves it as a secure artifact.
    Use this to create formal reports, technical summaries, analyses, or any downloadable PDF output.
    """
    name = "generate_pdf"
    description = "Generates a real downloadable .pdf file artifact with structured sections. Use this when the user wants a PDF report or document."
    input_schema = GeneratePDFInput
    output_schema = GeneratePDFOutput

    async def execute(self, arguments: GeneratePDFInput, owner_id: str, workspace_dir: Optional[str] = None) -> GeneratePDFOutput:
        filename = arguments.filename
        if not filename.endswith(".pdf"):
            filename += ".pdf"

        title = arguments.title
        sections = arguments.sections
        sources = arguments.sources

        # Derive task_id from workspace_dir path
        task_id = None
        if workspace_dir:
            parts = workspace_dir.replace("\\", "/").rstrip("/").split("/")
            if len(parts) >= 2 and parts[-1] == "workspace":
                task_id = parts[-2]

        if not task_id:
            raise ValueError("Cannot determine task_id from workspace directory.")

        with SessionLocal() as db:
            log_event(db, action="ARTIFACT_CREATION_STARTED", resource_type="artifact",
                      user_id=owner_id, resource_id=task_id,
                      details={"message": f"Starting PDF generation of {filename}"})
            manager = ArtifactManager(db)

            try:
                from fpdf import FPDF

                pdf = FPDF()
                pdf.add_page()

                # Title
                pdf.set_font("Helvetica", "B", 18)
                pdf.cell(0, 10, title, ln=True, align="C")
                pdf.ln(5)

                # Timestamp
                pdf.set_font("Helvetica", "I", 10)
                pdf.set_text_color(100, 100, 100)
                date_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                pdf.cell(0, 5, f"Generated by SAARTHI at {date_str}", ln=True, align="C")
                pdf.ln(10)

                # Reset Color
                pdf.set_text_color(0, 0, 0)

                # Sections
                for sec in sections:
                    if isinstance(sec, dict):
                        heading = sec.get("heading", "")
                        content_text = sec.get("content", "")
                    else:
                        heading = sec.heading
                        content_text = sec.content

                    pdf.set_font("Helvetica", "B", 14)
                    pdf.cell(0, 8, heading, ln=True)
                    pdf.set_font("Helvetica", "", 11)
                    pdf.multi_cell(190, 6, content_text)
                    pdf.ln(5)

                # Sources
                if sources:
                    pdf.ln(5)
                    pdf.set_font("Helvetica", "B", 12)
                    pdf.cell(0, 8, "Sources / Evidence", ln=True)
                    pdf.set_font("Helvetica", "I", 10)
                    for src in sources:
                        pdf.multi_cell(190, 5, f"- {src}")

                # Get bytes
                pdf_bytes = pdf.output(dest='S')

                artifact = manager.create_artifact(
                    task_id=task_id,
                    user_id=owner_id,
                    filename=filename,
                    content=pdf_bytes,
                    file_type="application/pdf"
                )

                log_event(db, action="PDF_GENERATED", resource_type="artifact",
                          user_id=owner_id, resource_id=artifact.id,
                          details={"filename": filename})

                return GeneratePDFOutput(
                    artifact_id=artifact.id,
                    filename=artifact.filename,
                    type="application/pdf",
                    path_reference=f"/api/tasks/{task_id}/workspace/{artifact.filename}"
                )
            except Exception as e:
                log_event(db, action="ARTIFACT_CREATION_FAILED", resource_type="artifact",
                          user_id=owner_id, resource_id=task_id,
                          details={"error": str(e)}, success=False)
                raise


from backend.orchestrator.tools.registry import registry
registry.register(GenerateTextFileTool())
registry.register(GeneratePDFTool())
