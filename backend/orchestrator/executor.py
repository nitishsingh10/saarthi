import json
import os
from typing import Optional, List, Dict, Any
import structlog
import time

from sqlalchemy.orm import Session
from pydantic import BaseModel

from backend.orchestrator.schemas import ExecutionPlan, PlanStep, Observation
from backend.orchestrator.models import AgentTask
from backend.orchestrator.tools.registry import registry
from backend.orchestrator.planner import Planner
from backend.audit.service import log_event

logger = structlog.get_logger("saarthi.orchestrator.executor")


class Executor:
    """State machine that executes an ExecutionPlan step-by-step."""
    
    def __init__(self, db: Session, user_id: str, task: AgentTask, workspace_dir: Optional[str] = None):
        self.db = db
        self.user_id = user_id
        self.task = task
        self.workspace_dir = workspace_dir
        self.planner = Planner()
        
    async def run(self):
        """Main execution loop."""
        if not self.task.plan:
            logger.error("Executor started with empty plan.", task_id=self.task.id)
            self._update_task_status("FAILED", result="Task has no plan.")
            return

        try:
            plan = ExecutionPlan.model_validate(self.task.plan)
        except Exception as e:
            self._update_task_status("FAILED", result=f"Plan structure invalid: {e}")
            return
            
        self._update_task_status("RUNNING")
        
        while self.task.status == "RUNNING":
            next_step = self._get_next_ready_step(plan)
            
            if not next_step:
                if self._all_steps_completed(plan):
                    self._complete_task(plan)
                elif self._any_step_failed(plan):
                    # We have a failure. Try to replan.
                    await self._handle_failure_and_replan(plan)
                else:
                    # Deadlock (circular deps or unknown state)
                    self._update_task_status("FAILED", result="Task deadlocked. No steps can proceed.")
                break
                
            # Execute step
            await self._execute_step(next_step, plan)
            
            # Persist plan state
            self.task.plan = plan.model_dump()
            self.db.commit()

    def _get_next_ready_step(self, plan: ExecutionPlan) -> Optional[PlanStep]:
        """Find the next pending step whose dependencies are successfully met."""
        completed_ids = {s.step_id for s in plan.steps if s.status == "success"}
        
        for step in plan.steps:
            if step.status == "pending":
                # Check if all deps are met
                if all(dep in completed_ids for dep in step.dependencies):
                    return step
        return None

    def _all_steps_completed(self, plan: ExecutionPlan) -> bool:
        return all(s.status == "success" for s in plan.steps)
        
    def _any_step_failed(self, plan: ExecutionPlan) -> bool:
        return any(s.status == "failed" for s in plan.steps)

    async def _execute_step(self, step: PlanStep, plan: ExecutionPlan):
        """Execute a single step and update its status."""
        logger.info("Executing step", step_id=step.step_id, action=step.action_type)
        step.status = "running"
        self.task.plan = plan.model_dump()
        self.db.commit()
        
        start_time = time.time()
        
        try:
            if step.action_type == "tool":
                observation = await self._execute_tool(step)
            else:
                raise ValueError(f"Unknown action_type {step.action_type}")
                
            step.status = "success"
            step.result = observation.result
            
            # Add to working memory
            mem = list(self.task.working_memory)
            mem.append({
                "step_id": step.step_id,
                "tool": step.capability,
                "result": observation.result
            })
            self.task.working_memory = mem
            
            log_event(
                self.db, action="TOOL_COMPLETED", resource_type="task",
                user_id=self.user_id, resource_id=self.task.id,
                details={"tool": step.capability, "step_id": step.step_id},
                success=True
            )
            
        except Exception as e:
            logger.error("Step failed", step_id=step.step_id, error=str(e))
            step.status = "failed"
            step.error = str(e)
            step.attempts += 1
            
            log_event(
                self.db, action="TOOL_FAILED", resource_type="task",
                user_id=self.user_id, resource_id=self.task.id,
                details={"tool": step.capability, "step_id": step.step_id, "error": str(e)},
                success=False
            )

    async def _execute_tool(self, step: PlanStep) -> Observation:
        tool = registry.get_tool(step.capability)
        if not tool:
            raise ValueError(f"Tool {step.capability} not found in registry.")
            
        # Permission check would happen here in a full implementation, integrating with auth rules
        # e.g., if "READ_KNOWLEDGE" in tool.required_permissions, check user roles.
        
        # Inject dynamic working memory if arguments use templates (MVP: just simple execution)
        # Note: A real implementation might parse step.arguments for references like "{{step_1.result}}"
        # For this MVP, we assume the planner passes explicit strings or handles context via RAG.
        
        args_obj = tool.input_schema.model_validate(step.arguments)
        
        start = time.time()
        result_obj = await tool.execute(args_obj, self.task.user_id, workspace_dir=self.workspace_dir)
        latency = (time.time() - start) * 1000
        
        return Observation(
            step_id=step.step_id,
            status="success",
            tool=tool.name,
            result=result_obj.model_dump(),
            latency_ms=latency
        )

    async def _handle_failure_and_replan(self, plan: ExecutionPlan):
        """Attempts to replan based on failures."""
        logger.info("Attempting to replan after failure", task_id=self.task.id)
        
        # Build context from current plan execution
        context = f"The previous plan failed.\nOriginal Goal: {self.task.description}\n"
        for s in plan.steps:
            if s.status == "success":
                context += f"- Step {s.step_id} ({s.capability}) SUCCEEDED.\n"
            elif s.status == "failed":
                context += f"- Step {s.step_id} ({s.capability}) FAILED: {s.error}\n"
                
        context += "Please generate a NEW plan to achieve the goal, avoiding the previous errors or trying alternative approaches."
        
        try:
            self.task.status = "PLANNING"
            self.db.commit()
            
            workspace_files = []
            if self.workspace_dir and os.path.exists(self.workspace_dir):
                workspace_files = [f for f in os.listdir(self.workspace_dir) if os.path.isfile(os.path.join(self.workspace_dir, f))]
            
            structured_task = await self.planner.understand_task(self.task.title, workspace_files)
            new_plan = await self.planner.generate_plan(structured_task, context_memory=context)
            self.task.plan = new_plan.model_dump()
            self.task.status = "RUNNING"
            self.db.commit()
            
            log_event(
                self.db, action="PLAN_RECREATED", resource_type="task",
                user_id=self.user_id, resource_id=self.task.id,
                success=True
            )
            
        except Exception as e:
            logger.error("Replanning failed", task_id=self.task.id, error=str(e))
            self._update_task_status("FAILED", result=f"Replanning failed: {e}")

    def _complete_task(self, plan: ExecutionPlan):
        """Extract final result and complete task."""
        # The final result is usually the output of the last step, particularly 'generate_report'.
        final_result = None
        artifact_links = []
        
        for step in plan.steps:
            if step.status == "success" and step.result:
                # Collect artifact download links from any step
                if isinstance(step.result, dict):
                    if "path_reference" in step.result and "filename" in step.result:
                        artifact_links.append({
                            "filename": step.result["filename"],
                            "path": step.result["path_reference"],
                            "type": step.result.get("type", "")
                        })
        
        # Extract the main text result from the last successful step
        for step in reversed(plan.steps):
            if step.status == "success" and step.result:
                if step.capability == "generate_report" and isinstance(step.result, dict) and "report_text" in step.result:
                    final_result = step.result["report_text"]
                    break
                elif step.capability in ("generate_text_file", "generate_pdf") and isinstance(step.result, dict):
                    final_result = f"Generated file: {step.result.get('filename', 'unknown')}"
                    break
                elif isinstance(step.result, dict) and "result" in step.result:
                    final_result = str(step.result["result"])
                    break
        
        # Append artifact download section to result
        if artifact_links:
            links_text = "\n\n---\n**Generated Files:**\n"
            for link in artifact_links:
                links_text += f"- [{link['filename']}]({link['path']})\n"
            if final_result:
                final_result += links_text
            else:
                final_result = "Task completed." + links_text
        
        self._update_task_status("COMPLETED", result=final_result or "Task completed without explicit final output.")
        
        log_event(
            self.db, action="TASK_COMPLETED", resource_type="task",
            user_id=self.user_id, resource_id=self.task.id,
            success=True
        )

    def _update_task_status(self, status: str, result: Optional[str] = None):
        self.task.status = status
        if result:
            self.task.result = result
        self.db.commit()
