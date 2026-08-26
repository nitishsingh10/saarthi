import os
import uuid
import logging
import tempfile
from typing import List, Dict, Any

from pypdf import PdfReader
from pdf2image import convert_from_path

from backend.multimodal.ocr.tesseract import TesseractOCR
from backend.multimodal.schemas import Evidence

logger = logging.getLogger("saarthi.multimodal.pdf")

class PDFProcessor:
    def __init__(self, storage_dir: str):
        self.ocr_engine = TesseractOCR()
        self.storage_dir = storage_dir
        # Ensure we have a place to store intermediate rendered pages
        self.temp_render_dir = os.path.join(self.storage_dir, "temp_render")
        os.makedirs(self.temp_render_dir, exist_ok=True)

    def process_pdf(self, file_path: str, document_id: str) -> List[Evidence]:
        """
        Process a PDF page by page.
        If a page has native text, extract it.
        If a page has no text, render it and run OCR.
        """
        evidence_list = []
        
        try:
            reader = PdfReader(file_path)
            num_pages = len(reader.pages)
            
            logger.info(f"Processing PDF {document_id} with {num_pages} pages.")
            
            for i, page in enumerate(reader.pages):
                page_num = i + 1
                text = page.extract_text()
                
                # Check if it's likely a scanned page
                if not text or len(text.strip()) < 50:
                    logger.info(f"Page {page_num} of {document_id} has insufficient native text. Running OCR.")
                    ocr_text = self._ocr_page(file_path, page_num)
                    
                    if ocr_text and len(ocr_text.strip()) > 0:
                        evidence_list.append(Evidence(
                            evidence_id=f"{document_id}_p{page_num}",
                            source_id=document_id,
                            source_type="pdf",
                            page=page_num,
                            content=ocr_text,
                            evidence_type="text",
                            confidence=0.8, # OCR is slightly less confident
                            metadata={"extraction_method": "ocr"}
                        ))
                else:
                    # Native text extraction
                    evidence_list.append(Evidence(
                        evidence_id=f"{document_id}_p{page_num}",
                        source_id=document_id,
                        source_type="pdf",
                        page=page_num,
                        content=text.strip(),
                        evidence_type="text",
                        confidence=1.0,
                        metadata={"extraction_method": "native_pdf"}
                    ))
                    
        except Exception as e:
            logger.error(f"Failed to process PDF {file_path}: {e}")
            
        return evidence_list

    def _ocr_page(self, file_path: str, page_num: int) -> str:
        """Render a specific page to an image and run OCR."""
        try:
            # pdf2image pages list is 1-indexed for first_page and last_page
            images = convert_from_path(file_path, first_page=page_num, last_page=page_num)
            if not images:
                return ""
                
            image = images[0]
            temp_image_path = os.path.join(self.temp_render_dir, f"temp_{uuid.uuid4().hex}.png")
            image.save(temp_image_path, "PNG")
            
            # Run OCR
            text = self.ocr_engine.extract_text(temp_image_path)
            
            # Cleanup
            if os.path.exists(temp_image_path):
                os.remove(temp_image_path)
                
            return text or ""
            
        except Exception as e:
            logger.error(f"Error rendering/OCR page {page_num} of {file_path}: {e}")
            return ""
