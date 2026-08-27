import json
from typing import Optional, List, Dict, Any
import structlog

from pydantic import ValidationError

from backend.orchestrator.schemas import ExecutionPlan, PlanStep, StructuredTask
from backend.orchestrator.tools.registry import registry
from backend.models.service import get_model_manager
from backend.models.manager import GenerationRequest

logger = structlog.get_logger("saarthi.orchestrator.planner")


class Planner:
    """Understands tasks, and generates/validates execution plans using the local LLM."""
    
    def __init__(self):
        self.manager = get_model_manager()

    async def understand_task(self, raw_prompt: str, workspace_files: List[str] = None) -> StructuredTask:
        """Parse natural language into a StructuredTask."""
        workspace_context = f"Available files in workspace: {', '.join(workspace_files)}" if workspace_files else "No files in workspace."
        tool_list = ", ".join([tool.name for tool in registry.get_all_tools()])
        
        system_prompt = f"""You are the SAARTHI Task Understanding Engine.
Your job is to convert a user's raw prompt into a structured task representation.
Do NOT create an execution plan yet. Just extract the goal, constraints, required capabilities, and expected outputs.

AVAILABLE CAPABILITIES: {tool_list}

{workspace_context}

Return a JSON object strictly matching this schema:
{{
  "goal": "<string summarizing the task>",
  "inputs": ["<list of file names or data sources mentioned>"],
  "constraints": ["<list of any constraints or rules>"],
  "required_outputs": ["<list of expected final deliverables>"],
  "required_capabilities": ["<list of capability names needed>"],
  "risk_level": "<low|medium|high>"
}}

EXAMPLE VALID OUTPUT:
{{
  "goal": "Write a report based on error.csv",
  "inputs": ["error.csv"],
  "constraints": [],
  "required_outputs": ["report.docx"],
  "required_capabilities": ["analyze_dataset", "generate_report"],
  "risk_level": "low"
}}
"""
        request = GenerationRequest(
            prompt=raw_prompt,
            system_prompt=system_prompt,
            temperature=0.1,
            response_format="json"
        )
        
        try:
            response = await self.manager.generate_text(request)
            data = json.loads(self._extract_json(response.text))
            return StructuredTask.model_validate(data)
        except Exception as e:
            logger.error("Failed to understand task, falling back to raw goal", error=str(e))
            # Fallback
            return StructuredTask(goal=raw_prompt)

    async def generate_plan(self, task: StructuredTask, context_memory: Optional[str] = None) -> ExecutionPlan:
        """Generate an execution plan for a given StructuredTask."""
        
        tool_descriptions = registry.format_tools_for_llm()
        
        system_prompt = f"""You are the SAARTHI orchestrator. Your job is to break down the structured task into a structured execution plan.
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
5. If the inputs mention an image, use `analyze_image`.
6. If the inputs mention tabular data (CSV) use `analyze_dataset`.
8. DO NOT use python execution unless specifically requested or if it's the only way to solve the math constraint.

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
    }}
  ]
}}
"""

        max_retries = 3
        last_error = None
        
        for attempt in range(max_retries):
            prompt = f"Goal: {task.goal}\nConstraints: {task.constraints}\nInputs: {task.inputs}\nOutputs: {task.required_outputs}\n\n"
            if context_memory:
                prompt += f"Prior Context/Errors:\n{context_memory}\n\n"
            if last_error:
                prompt += f"WARNING: Your previous attempt failed validation with error: {last_error}\nYou must fix this error and strictly use ONLY the available capabilities.\n\n"
                
            prompt += "Generate the JSON plan:"
            
            request = GenerationRequest(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.1 + (attempt * 0.1),
                response_format="json"
            )
            
            response = await self.manager.generate_text(request)
            plan_text = self._extract_json(response.text)
            
            try:
                plan_data = json.loads(plan_text)
                
                # If the LLM returned just a list of steps instead of a dict with "steps"
                if isinstance(plan_data, list):
                    plan_data = {"steps": plan_data}
                elif isinstance(plan_data, dict) and "steps" not in plan_data and "step_id" in plan_data:
                    plan_data = {"steps": [plan_data]}
                    
                plan = ExecutionPlan.model_validate(plan_data)
                self._validate_plan_semantics(plan)
                return plan
                
            except json.JSONDecodeError as e:
                logger.error("Planner output was not valid JSON", attempt=attempt, error=str(e))
                last_error = f"Invalid JSON output. Ensure you return ONLY valid JSON array inside 'steps'."
            except ValidationError as e:
                logger.error("Planner output failed schema validation", attempt=attempt, error=str(e))
                last_error = f"JSON schema invalid. Follow the PLAN SCHEMA exactly. Error: {e}"
            except ValueError as e:
                logger.error("Planner output failed semantic validation", attempt=attempt, error=str(e))
                last_error = str(e)
                
        raise ValueError(f"Failed to generate a valid plan after {max_retries} attempts. Last error: {last_error}")

    def _extract_json(self, text: str) -> str:
        text = text.strip()
        start_idx = text.find('{')
        end_idx = text.rfind('}')
        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            return text[start_idx:end_idx+1]
        if text.startswith("```json"):
            text = text[7:]
        elif text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        return text.strip()
            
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
                    
                try:
                    tool.input_schema.model_validate(step.arguments)
                except ValidationError as e:
                    raise ValueError(f"Invalid arguments for tool '{step.capability}' in step {step.step_id}: {e}")
            
            for dep in step.dependencies:
                if dep >= step.step_id:
                    raise ValueError(f"Step {step.step_id} has a future/cyclic dependency on step {dep}.")
                if dep not in step_ids:
                    raise ValueError(f"Step {step.step_id} depends on unknown step {dep}.")
