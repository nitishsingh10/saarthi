from abc import ABC, abstractmethod
from typing import Dict, List, Any
import os

from pypdf import PdfReader
from docx import Document


class ParsedPage:
    def __init__(self, page_number: int, text: str):
        self.page_number = page_number
        self.text = text


class ParsedDocument:
    def __init__(self, metadata: Dict[str, Any], pages: List[ParsedPage]):
        self.metadata = metadata
        self.pages = pages
        self.text = "\n".join([page.text for page in pages])


class DocumentParser(ABC):
    """Abstract base class for document parsers."""
    
    @abstractmethod
    def parse(self, file_path: str) -> ParsedDocument:
        pass


class PDFParser(DocumentParser):
    def parse(self, file_path: str) -> ParsedDocument:
        pages = []
        metadata = {}
        
        with open(file_path, "rb") as f:
            reader = PdfReader(f)
            if reader.metadata:
                metadata = {k: v for k, v in reader.metadata.items()}
            
            for i, page in enumerate(reader.pages):
                text = page.extract_text()
                if text:
                    pages.append(ParsedPage(page_number=i+1, text=text))
                    
        return ParsedDocument(metadata=metadata, pages=pages)


class TXTParser(DocumentParser):
    def parse(self, file_path: str) -> ParsedDocument:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
            
        # Treat entire text document as "Page 1"
        return ParsedDocument(
            metadata={},
            pages=[ParsedPage(page_number=1, text=text)]
        )


class DOCXParser(DocumentParser):
    def parse(self, file_path: str) -> ParsedDocument:
        doc = Document(file_path)
        
        # Word docs don't natively expose pages via python-docx easily,
        # so we extract paragraphs and treat the whole doc as "Page 1".
        # We could chunk by paragraphs though.
        text = "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
        
        return ParsedDocument(
            metadata={},
            pages=[ParsedPage(page_number=1, text=text)]
        )


def get_parser(filename: str) -> DocumentParser:
    """Factory to get the appropriate parser based on file extension."""
    ext = os.path.splitext(filename)[1].lower()
    
    if ext == ".pdf":
        return PDFParser()
    elif ext == ".txt":
        return TXTParser()
    elif ext in [".docx", ".doc"]:
        return DOCXParser()
    else:
        raise ValueError(f"Unsupported file type: {ext}")
