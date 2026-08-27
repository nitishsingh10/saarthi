import inspect
from abc import ABC, abstractmethod
from typing import Dict, Any, Type, Optional

from pydantic import BaseModel, ValidationError

class BaseTool(ABC):
    """Abstract base class for all agentic tools."""
    name: str
    description: str
    version: str = "1.0.0"
    input_schema: Type[BaseModel]
    output_schema: Type[BaseModel]
    required_permissions: list[str] = []
    risk_level: str = "LOW"  # LOW, MEDIUM, HIGH

    @abstractmethod
    async def execute(self, arguments: BaseModel, owner_id: str, workspace_dir: Optional[str] = None) -> BaseModel:
        """Execute the tool safely and return a validated output."""
        pass


class ToolRegistry:
    """Registry to maintain all registered capabilities."""
    
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}
        
    def register(self, tool: BaseTool):
        if tool.name in self._tools:
            raise ValueError(f"Tool {tool.name} is already registered.")
        self._tools[tool.name] = tool
        
    def get_tool(self, name: str) -> Optional[BaseTool]:
        return self._tools.get(name)
        
    def get_all_tools(self) -> list[BaseTool]:
        return list(self._tools.values())
        
    def format_tools_for_llm(self) -> str:
        """Format the registered tools into a schema description string for the LLM."""
        lines = []
        for name, tool in self._tools.items():
            lines.append(f"Tool: {name}")
            lines.append(f"Description: {tool.description}")
            
            # Serialize the input schema
            schema_json = tool.input_schema.model_json_schema()
            lines.append(f"Input Schema: {schema_json}")
            lines.append("---")
        return "\n".join(lines)


# Global instance
registry = ToolRegistry()

# Import builtins to register them
import backend.orchestrator.tools.builtins
import backend.orchestrator.tools.generators
