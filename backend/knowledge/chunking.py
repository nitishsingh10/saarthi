import re
from typing import List

from backend.knowledge.parsing import ParsedDocument


class Chunk:
    def __init__(self, text: str, chunk_index: int, page_number: int = None):
        self.text = text
        self.chunk_index = chunk_index
        self.page_number = page_number


class CharacterChunker:
    """A simple chunker that splits by characters with overlap, respecting paragraph boundaries where possible."""
    
    def __init__(self, chunk_size: int = 512, chunk_overlap: int = 64):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_document(self, doc: ParsedDocument) -> List[Chunk]:
        chunks = []
        chunk_idx = 0
        
        for page in doc.pages:
            page_text = page.text
            
            # Very basic text cleaning
            page_text = re.sub(r'\n+', '\n', page_text).strip()
            
            if not page_text:
                continue
                
            start = 0
            while start < len(page_text):
                end = start + self.chunk_size
                
                # If we're not at the end of the text, try to find a sensible boundary
                if end < len(page_text):
                    # Try to find a paragraph break
                    boundary = page_text.rfind('\n', start, end)
                    if boundary == -1 or boundary <= start + (self.chunk_size // 2):
                        # Try to find a sentence break
                        boundary = page_text.rfind('. ', start, end)
                    
                    if boundary != -1 and boundary > start + (self.chunk_size // 2):
                        end = boundary + 1  # Include the boundary character
                
                chunk_text = page_text[start:end].strip()
                if chunk_text:
                    chunks.append(Chunk(
                        text=chunk_text,
                        chunk_index=chunk_idx,
                        page_number=page.page_number
                    ))
                    chunk_idx += 1
                
                # Move start forward, accounting for overlap
                start = end - self.chunk_overlap
                
                # Prevent infinite loops if overlap is messed up
                if start <= 0 or end - start <= 0:
                    start = end
                    
        return chunks
