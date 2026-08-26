import os
from typing import List, Dict, Any, Optional

import chromadb
from chromadb.config import Settings

from backend.config import get_settings


class VectorStore:
    def __init__(self):
        settings = get_settings()
        
        # Ensure directory exists
        os.makedirs(settings.vector_db_path, exist_ok=True)
        
        # Initialize ChromaDB in persistent mode
        self.client = chromadb.PersistentClient(
            path=settings.vector_db_path,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # We use a single collection and filter by owner_id and document_id for access control
        self.collection = self.client.get_or_create_collection(
            name="saarthi_knowledge",
            metadata={"description": "SAARTHI Knowledge Base Collection"}
        )

    def add_chunks(
        self,
        document_id: str,
        owner_id: str,
        embeddings: List[List[float]],
        chunks: List['Chunk'],
        document_metadata: Dict[str, Any]
    ):
        """Add document chunks and their embeddings to the vector store."""
        ids = [f"{document_id}_{chunk.chunk_index}" for chunk in chunks]
        documents = [chunk.text for chunk in chunks]
        
        metadatas = []
        for chunk in chunks:
            meta = {
                "document_id": document_id,
                "owner_id": owner_id,
                "chunk_id": f"{document_id}_{chunk.chunk_index}",
                "chunk_index": chunk.chunk_index,
                "filename": document_metadata.get("filename", "unknown"),
            }
            if chunk.page_number is not None:
                meta["page_number"] = chunk.page_number
            metadatas.append(meta)

        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas
        )

    def delete_document(self, document_id: str, owner_id: str):
        """Delete all chunks associated with a document_id and owner_id."""
        self.collection.delete(
            where={
                "$and": [
                    {"document_id": document_id},
                    {"owner_id": owner_id}
                ]
            }
        )

    def search(
        self, 
        query_embedding: List[float], 
        owner_id: str, 
        top_k: int = 5,
        document_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Search the vector database, strictly filtering by owner_id."""
        
        where_filter = {"owner_id": owner_id}
        if document_id:
            where_filter = {
                "$and": [
                    {"owner_id": owner_id},
                    {"document_id": document_id}
                ]
            }
            
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter,
            include=["documents", "metadatas", "distances"]
        )
        
        # Format results
        formatted_results = []
        if results and results['ids'] and len(results['ids']) > 0:
            ids = results['ids'][0]
            docs = results['documents'][0]
            metas = results['metadatas'][0]
            distances = results['distances'][0]
            
            for i in range(len(ids)):
                # Convert distance to a similarity score (approximate for L2)
                # Chroma uses L2 distance by default. 
                # Smaller distance = higher similarity.
                distance = distances[i]
                score = max(0.0, 1.0 - (distance / 2.0))
                
                formatted_results.append({
                    "id": ids[i],
                    "text": docs[i],
                    "metadata": metas[i],
                    "score": score
                })
                
        return formatted_results


# Global instance
_vector_store = None

def get_vector_store() -> VectorStore:
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
    return _vector_store
