import os
import base64
import json
import logging
from typing import Optional

from backend.models.manager import ModelManager, GenerationRequest
from backend.multimodal.schemas import Evidence

logger = logging.getLogger("saarthi.multimodal.vision")

class VisionAnalyzer:
    def __init__(self, model_manager: ModelManager, vision_model_name: str = "moondream"):
        self.manager = model_manager
        self.vision_model_name = vision_model_name

    async def analyze_image(self, image_path: str, instruction: str) -> Optional[Evidence]:
        if not os.path.exists(image_path):
            logger.error(f"Vision analysis failed: Image not found at {image_path}")
            return None

        try:
            with open(image_path, "rb") as image_file:
                encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
        except Exception as e:
            logger.error(f"Failed to read image {image_path}: {e}")
            return None

        prompt = f"""You are an expert technical visual analyzer.
Analyze the following image based on this instruction: {instruction}

You MUST return your analysis as a valid JSON object matching exactly this schema:
{{
  "description": "A detailed description of the image content",
  "observations": ["observation 1", "observation 2", ...],
  "confidence": <float between 0.0 and 1.0>
}}

Return ONLY the JSON. No markdown, no introductory text."""

        request = GenerationRequest(
            prompt=prompt,
            temperature=0.1,
            images=[encoded_string],
            model=self.vision_model_name
        )

        try:
            response = await self.manager.generate_text(request)
            result_text = response.text.strip()
            
            # Remove potential markdown wrappers
            if result_text.startswith("```json"):
                result_text = result_text[7:]
            if result_text.startswith("```"):
                result_text = result_text[3:]
            if result_text.endswith("```"):
                result_text = result_text[:-3]
                
            data = json.loads(result_text.strip())
            
            # Construct Evidence
            return Evidence(
                evidence_id=f"vision_{os.path.basename(image_path)}",
                source_id=image_path,
                source_type="image",
                content=data,
                evidence_type="observation",
                confidence=data.get("confidence", 0.9)
            )
            
        except json.JSONDecodeError as e:
            logger.error(f"Vision model returned invalid JSON: {response.text}")
            return None
        except Exception as e:
            logger.error(f"Vision generation failed: {e}")
            return None
