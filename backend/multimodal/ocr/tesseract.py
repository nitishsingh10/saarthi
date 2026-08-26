import os
import logging
from typing import Optional
import pytesseract
from PIL import Image

logger = logging.getLogger("saarthi.multimodal.ocr")

class OCREngine:
    def extract_text(self, image_path: str) -> Optional[str]:
        raise NotImplementedError

class TesseractOCR(OCREngine):
    def __init__(self):
        # We assume tesseract is installed in the system PATH.
        # Check if pytesseract can find it.
        try:
            self.version = pytesseract.get_tesseract_version()
            logger.info(f"Initialized Tesseract OCR engine version {self.version}")
        except Exception as e:
            logger.warning(f"Tesseract not found or accessible: {e}")
            self.version = None

    def get_status(self) -> dict:
        if self.version:
            return {"status": "READY", "version": str(self.version)}
        return {"status": "UNAVAILABLE", "version": None}

    def extract_text(self, image_path: str) -> Optional[str]:
        if not self.version:
            logger.error("Attempted OCR but Tesseract is not available.")
            return None
            
        if not os.path.exists(image_path):
            logger.error(f"Image not found for OCR: {image_path}")
            return None
            
        try:
            image = Image.open(image_path)
            text = pytesseract.image_to_string(image)
            return text.strip()
        except Exception as e:
            logger.error(f"OCR extraction failed on {image_path}: {e}")
            return None
