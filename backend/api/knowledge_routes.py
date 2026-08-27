import uuid
from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from sqlalchemy.orm import Session
import structlog

from backend.database import get_db
from backend.auth.dependencies import get_current_user
from backend.auth.models import User
from backend.knowledge.models import Document
from backend.knowledge.schemas import (
    DocumentResponse, 
    DocumentListResponse,
    SearchRequest,
    SearchResponse,
    AskRequest,
    AskResponse,
    Evidence,
    EvidenceMetadata
)
from backend.knowledge.service import ingest_document, search_knowledge, generate_rag_answer


logger = structlog.get_logger("saarthi.api.knowledge")
router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post("/documents", response_model=DocumentResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Upload a document to the knowledge base.
    The document will be ingested synchronously for this MVP, but could be pushed to a background task.
    """
    allowed_types = [
        "application/pdf", 
        "text/plain", 
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/csv",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "image/png",
        "image/jpeg"
    ]
    
    allowed_exts = ('.pdf', '.txt', '.docx', '.csv', '.xlsx', '.png', '.jpg', '.jpeg')
    if file.content_type not in allowed_types and not file.filename.lower().endswith(allowed_exts):
        raise HTTPException(status_code=400, detail=f"Unsupported file type. Only {allowed_exts} are allowed.")
        
    try:
        doc = await ingest_document(file, current_user.id, db)
        return doc
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        logger.error("Upload failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to ingest document: {str(e)}")


@router.get("/documents", response_model=DocumentListResponse)
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all documents owned by the current user."""
    docs = db.query(Document).filter(Document.owner_id == current_user.id).all()
    return {"items": docs, "total": len(docs)}


@router.get("/documents/{doc_id}/status", response_model=DocumentResponse)
def get_document_status(
    doc_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get the status of a specific document."""
    doc = db.query(Document).filter(
        Document.id == doc_id,
        Document.owner_id == current_user.id
    ).first()
    
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
        
    return doc


@router.delete("/documents/{doc_id}")
def delete_document(
    doc_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a document and its associated vector chunks."""
    doc = db.query(Document).filter(
        Document.id == doc_id,
        Document.owner_id == current_user.id
    ).first()
    
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
        
    from backend.knowledge.vector_store import get_vector_store
    
    try:
        # Delete from vector store
        get_vector_store().delete_document(doc_id, current_user.id)
        
        # Delete physical file
        import os
        if doc.source_path and os.path.exists(doc.source_path):
            os.remove(doc.source_path)
            
        # Delete from DB
        db.delete(doc)
        db.commit()
        
        return {"status": "success", "detail": "Document deleted"}
    except Exception as e:
        logger.error("Delete failed", doc_id=doc_id, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to delete document completely")


@router.post("/search", response_model=SearchResponse)
async def search(
    request: SearchRequest,
    current_user: User = Depends(get_current_user)
):
    """Search the knowledge base without generating an answer."""
    import time
    start = time.time()
    
    try:
        results = await search_knowledge(
            query=request.query,
            owner_id=current_user.id,
            top_k=request.top_k
        )
        
        latency = (time.time() - start) * 1000
        
        formatted_results = []
        for r in results:
            meta = r["metadata"]
            formatted_results.append(
                Evidence(
                    text=r["text"],
                    metadata=EvidenceMetadata(
                        document_id=meta.get("document_id", ""),
                        filename=meta.get("filename", ""),
                        page_number=meta.get("page_number"),
                        chunk_id=meta.get("chunk_id", ""),
                        score=r["score"]
                    )
                )
            )
            
        return SearchResponse(
            query=request.query,
            results=formatted_results,
            latency_ms=latency
        )
    except Exception as e:
        logger.error("Search failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/ask", response_model=AskResponse)
async def ask(
    request: AskRequest,
    current_user: User = Depends(get_current_user)
):
    """Retrieve relevant evidence and generate a grounded answer."""
    request_id = str(uuid.uuid4())
    logger.info("RAG query received", request_id=request_id, user_id=current_user.id)
    
    try:
        result = await generate_rag_answer(
            query=request.query,
            owner_id=current_user.id,
            top_k=request.top_k,
            temperature=request.temperature
        )
        
        # Format sources
        sources = []
        for r in result["sources"]:
            meta = r["metadata"]
            sources.append(
                Evidence(
                    text=r["text"],
                    metadata=EvidenceMetadata(
                        document_id=meta.get("document_id", ""),
                        filename=meta.get("filename", ""),
                        page_number=meta.get("page_number"),
                        chunk_id=meta.get("chunk_id", ""),
                        score=r.get("score", 0.0)
                    )
                )
            )
            
        logger.info(
            "RAG generation complete",
            request_id=request_id,
            sources_count=len(sources),
            latency=result["generation_latency_ms"]
        )
            
        return AskResponse(
            query=request.query,
            answer=result["answer"],
            sources=sources,
            generation_latency_ms=result["generation_latency_ms"],
            retrieval_latency_ms=result["retrieval_latency_ms"],
            model=result["model"]
        )
    except Exception as e:
        logger.error("RAG ask failed", request_id=request_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")


from pydantic import BaseModel, Field
from typing import List as TypingList
from fastapi.responses import Response
from datetime import datetime

class ExportPDFRequest(BaseModel):
    query: str = Field(..., description="The original question")
    answer: str = Field(..., description="The RAG answer text")
    sources: TypingList[str] = Field(default=[], description="Source citations")

@router.post("/export-pdf")
async def export_pdf(
    request: ExportPDFRequest,
    current_user: User = Depends(get_current_user),
):
    """Generate and return a PDF from a RAG response."""
    try:
        from fpdf import FPDF

        pdf = FPDF()
        pdf.add_page()

        # Title
        pdf.set_font("Helvetica", "B", 16)
        pdf.cell(0, 10, "SAARTHI Knowledge Base Report", ln=True, align="C")
        pdf.ln(3)

        # Timestamp
        pdf.set_font("Helvetica", "I", 9)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(0, 5, f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} by {current_user.username}", ln=True, align="C")
        pdf.ln(8)
        pdf.set_text_color(0, 0, 0)

        # Question
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Question", ln=True)
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(190, 6, request.query)
        pdf.ln(6)

        # Answer
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Answer", ln=True)
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(190, 6, request.answer)
        pdf.ln(6)

        # Sources
        if request.sources:
            pdf.set_font("Helvetica", "B", 12)
            pdf.cell(0, 8, "Sources", ln=True)
            pdf.set_font("Helvetica", "I", 10)
            for src in request.sources:
                pdf.multi_cell(190, 5, f"- {src}")

        pdf_bytes = pdf.output(dest='S')

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": "attachment; filename=saarthi_response.pdf"
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF export failed: {str(e)}")
