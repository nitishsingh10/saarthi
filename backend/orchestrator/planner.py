import json
from typing import Optional, List, Dict, Any
import structlog

from pydantic import ValidationError

from backend.orchestrator.schemas import ExecutionPlan, PlanStep
from backend.orchestrator.tools.registry import registry
from backend.models.service import get_model_manager
from backend.models.manager import GenerationRequest

logger = structlog.get_logger("saarthi.orchestrator.planner")


class Planner:
    """Generates and validates execution plans using the local LLM."""
    
    def __init__(self):
        self.manager = get_model_manager()

    async def generate_plan(self, goal: str, context_memory: Optional[str] = None) -> ExecutionPlan:
        """Generate an execution plan for a given goal."""
        
        tool_descriptions = registry.format_tools_for_llm()
        
        system_prompt = f"""You are the SAARTHI orchestrator. Your job is to break down the user's goal into a structured execution plan.
You must return a JSON object with a single "steps" array containing the plan.

AVAILABLE CAPABILITIES:
{tool_descriptions}

PLAN SCHEMA:
Each step in the "steps" array MUST have the following structure:
{{
  "step_id": <int>,
  "description": "<string describing what this step does>",
  "action_type": "tool",
  "capability": "<exact name of the tool to use>",
  "arguments": {{ <JSON object matching the tool's Input Schema> }},
  "dependencies": [<array of step_ids that must complete before this step>]
}}

RULES:
1. Do NOT use capabilities that are not in the AVAILABLE CAPABILITIES list.
2. The output MUST be valid JSON and ONLY JSON. No markdown wrappers.
3. Every step must have a unique step_id starting from 1.
4. If a step relies on the output of a previous step, include the previous step's ID in the dependencies array.
5. If the user goal mentions an image, use `analyze_image`.
6. If the user goal mentions tabular data or statistics on a CSV/XLSX, use `analyze_dataset`.
7. If the user goal requires complex algorithms, custom logic, or executing python code, use `execute_python`.

EXAMPLE VALID OUTPUT:
{{
  "steps": [
    {{
      "step_id": 1,
      "description": "Search for documentation",
      "action_type": "tool",
      "capability": "search_knowledge",
      "arguments": {{ "query": "vibration threshold", "top_k": 3 }},
      "dependencies": []
    }},
    {{
      "step_id": 2,
      "description": "Write report",
      "action_type": "tool",
      "capability": "generate_report",
      "arguments": {{ "context": "Data from step 1", "instructions": "Summarize it" }},
      "dependencies": [1]
    }}
  ]
}}
"""

        max_retries = 3
        last_error = None
        
        for attempt in range(max_retries):
            prompt = f"Goal: {goal}\n\n"
            if context_memory:
                prompt += f"Prior Context/Errors:\n{context_memory}\n\n"
            if last_error:
                prompt += f"WARNING: Your previous attempt failed validation with error: {last_error}\nYou must fix this error and strictly use ONLY the available capabilities.\n\n"
                
            prompt += "Generate the JSON plan:"
            
            request = GenerationRequest(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.1 + (attempt * 0.1),  # Slightly increase temperature on retries
                response_format="json"
            )
            
            response = await self.manager.generate_text(request)
            logger.info("Raw LLM output", text=response.text)
            plan_text = response.text.strip()
            
            # Extract JSON block even if there is conversational text
            start_idx = plan_text.find('{')
            end_idx = plan_text.rfind('}')
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                plan_text = plan_text[start_idx:end_idx+1]
            else:
                # Fallback to naive stripping
                if plan_text.startswith("```json"):
                    plan_text = plan_text[7:]
                elif plan_text.startswith("```"):
                    plan_text = plan_text[3:]
                if plan_text.endswith("```"):
                    plan_text = plan_text[:-3]
                
            plan_text = plan_text.strip()
            
            try:
                plan_data = json.loads(plan_text)
                # Pydantic will validate the schema
                plan = ExecutionPlan.model_validate(plan_data)
                
                # Further validation: check capabilities and dependencies
                self._validate_plan_semantics(plan)
                
                return plan
                
            except json.JSONDecodeError as e:
                logger.error("Planner output was not valid JSON", attempt=attempt, error=str(e), raw_text=plan_text)
                last_error = f"Invalid JSON output. Ensure you return ONLY valid JSON array inside 'steps'."
            except ValidationError as e:
                logger.error("Planner output failed schema validation", attempt=attempt, error=str(e))
                last_error = f"JSON schema invalid. Follow the PLAN SCHEMA exactly. Error: {e}"
            except ValueError as e:
                logger.error("Planner output failed semantic validation", attempt=attempt, error=str(e))
                last_error = str(e)
                
        raise ValueError(f"Failed to generate a valid plan after {max_retries} attempts. Last error: {last_error}")
            
    def _validate_plan_semantics(self, plan: ExecutionPlan):
        """Validates that tools exist and dependencies are logically sound."""
        step_ids = set()
        for step in plan.steps:
            if step.step_id in step_ids:
                raise ValueError(f"Duplicate step_id {step.step_id} found in plan.")
            step_ids.add(step.step_id)
            
            if step.action_type == "tool":
                if not step.capability:
                    raise ValueError(f"Step {step.step_id} is missing a capability.")
                    
                tool = registry.get_tool(step.capability)
                if not tool:
                    raise ValueError(f"Step {step.step_id} requests unknown capability '{step.capability}'.")
                    
                # Validate the arguments against the tool's input schema
                try:
                    tool.input_schema.model_validate(step.arguments)
                except ValidationError as e:
                    raise ValueError(f"Invalid arguments for tool '{step.capability}' in step {step.step_id}: {e}")
            
            # Validate dependencies
            for dep in step.dependencies:
                if dep >= step.step_id:
                    raise ValueError(f"Step {step.step_id} has a future/cyclic dependency on step {dep}.")
                if dep not in step_ids:
                    raise ValueError(f"Step {step.step_id} depends on unknown step {dep}.")
