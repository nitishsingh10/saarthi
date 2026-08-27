import os
import hashlib
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone

from sqlalchemy.orm import Session
from fastapi import UploadFile

from backend.config import get_settings
from backend.knowledge.models import Document
from backend.knowledge.parsing import get_parser
from backend.knowledge.chunking import CharacterChunker
from backend.knowledge.vector_store import get_vector_store
from backend.models.service import get_model_manager
from backend.models.manager import GenerationRequest
from backend.knowledge.prompt_builder import build_rag_prompt
import structlog

logger = structlog.get_logger("saarthi.knowledge.service")


def compute_file_hash(file_path: str) -> str:
    """Compute SHA-256 hash of a file."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


async def ingest_document(
    file: UploadFile,
    owner_id: str,
    db: Session,
) -> Document:
    """
    Full pipeline to ingest a document:
    1. Save original file
    2. Parse and Extract text
    3. Chunk
    4. Embed
    5. Store Vectors
    6. Record Metadata
    """
    settings = get_settings()
    
    # 1. Setup storage and record initial DB entry
    os.makedirs(settings.document_storage_path, exist_ok=True)
    
    # Create DB record in QUEUED state
    doc_record = Document(
        filename=file.filename,
        file_type=file.filename.split('.')[-1].lower(),
        owner_id=owner_id,
        status="PROCESSING",
        document_hash="PENDING_" + str(datetime.now().timestamp()), # Temp hash
        source_path="", 
    )
    db.add(doc_record)
    db.commit()
    db.refresh(doc_record)
    
    file_path = os.path.join(settings.document_storage_path, f"{doc_record.id}_{file.filename}")
    doc_record.source_path = file_path
    
    try:
        # Save file to disk
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
            
        # Compute true hash to prevent duplicates
        doc_hash = compute_file_hash(file_path)
        
        # Check for duplicates
        existing = db.query(Document).filter(
            Document.document_hash == doc_hash,
            Document.owner_id == owner_id,
            Document.status == "COMPLETED"
        ).first()
        
        if existing:
            # Cleanup temp file and fail
            os.remove(file_path)
            db.delete(doc_record)
            db.commit()
            raise ValueError(f"Document already exists (ID: {existing.id})")
            
        doc_record.document_hash = doc_hash
        
        # Skip parsing/embedding for datasets and images
        if doc_record.file_type in ['csv', 'xlsx', 'png', 'jpg', 'jpeg']:
            doc_record.status = "COMPLETED"
            db.commit()
            db.refresh(doc_record)
            logger.info("Saved raw file (skipped embedding)", doc_id=doc_record.id, type=doc_record.file_type)
            return doc_record
        
        # 2. Parse
        parser = get_parser(file.filename)
        parsed_doc = parser.parse(file_path)
        
        # Update metadata
        doc_record.page_count = len(parsed_doc.pages)
        if "Title" in parsed_doc.metadata:
            doc_record.title = parsed_doc.metadata["Title"]
            
        # 3. Chunk
        chunker = CharacterChunker(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap
        )
        chunks = chunker.chunk_document(parsed_doc)
        doc_record.chunk_count = len(chunks)
        
        if not chunks:
            raise ValueError("No text could be extracted from the document.")
            
        # 4. Embed
        model_manager = get_model_manager()
        chunk_texts = [c.text for c in chunks]
        
        logger.info(f"Generating embeddings for {len(chunks)} chunks", doc_id=doc_record.id)
        embeddings = await model_manager.embed_batch(
            texts=chunk_texts,
            model=settings.embedding_model_name
        )
        
        if not embeddings or len(embeddings) != len(chunks):
            raise RuntimeError("Failed to generate embeddings for all chunks.")
            
        # 5. Store Vectors
        vector_store = get_vector_store()
        vector_store.add_chunks(
            document_id=doc_record.id,
            owner_id=owner_id,
            embeddings=embeddings,
            chunks=chunks,
            document_metadata={"filename": file.filename, **parsed_doc.metadata}
        )
        
        # 6. Mark Complete
        doc_record.status = "COMPLETED"
        db.commit()
        db.refresh(doc_record)
        
        logger.info("Document ingestion complete", doc_id=doc_record.id, chunks=len(chunks))
        return doc_record
        
    except Exception as e:
        logger.error("Document ingestion failed", doc_id=doc_record.id, error=str(e))
        doc_record.status = "FAILED"
        doc_record.error_message = str(e)
        db.commit()
        raise


async def search_knowledge(
    query: str,
    owner_id: str,
    top_k: int = 5,
    document_id: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Search the vector store for evidence matching the query, scoped to the owner.
    """
    settings = get_settings()
    model_manager = get_model_manager()
    
    # Embed the query
    query_embedding = await model_manager.embed_text(
        text=query,
        model=settings.embedding_model_name
    )
    
    if not query_embedding:
        raise RuntimeError("Failed to generate query embedding.")
        
    # Search vector store
    vector_store = get_vector_store()
    results = vector_store.search(
        query_embedding=query_embedding,
        owner_id=owner_id,
        top_k=top_k,
        document_id=document_id
    )
    
    return results


async def generate_rag_answer(
    query: str,
    owner_id: str,
    top_k: int = 5,
    temperature: float = 0.3
) -> Dict[str, Any]:
    """
    Full RAG pipeline:
    1. Search evidence
    2. Build grounded prompt
    3. Generate answer
    """
    import time
    start_time = time.time()
    
    # 1. Search
    evidence = await search_knowledge(query, owner_id, top_k)
    retrieval_latency = (time.time() - start_time) * 1000
    
    # 2. Build prompt
    prompt = build_rag_prompt(query, evidence)
    
    # 3. Generate answer
    model_manager = get_model_manager()
    
    request = GenerationRequest(
        prompt=prompt,
        temperature=temperature
    )
    
    response = await model_manager.generate_text(request)
    
    return {
        "answer": response.text,
        "sources": evidence,
        "retrieval_latency_ms": retrieval_latency,
        "generation_latency_ms": response.latency_ms,
        "model": response.model
    }
