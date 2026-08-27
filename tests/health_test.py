import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.config import get_settings

settings = get_settings()

def check_models():
    try:
        from backend.models.service import get_model_manager
        manager = get_model_manager()
        if manager.provider is None:
            return "NOT CONFIGURED - provider is None"
        
        # Test ollama connectivity directly
        import requests
        res = requests.get(f"{settings.model_host}/api/tags", timeout=2)
        if res.status_code != 200:
            return "NOT CONFIGURED - Ollama API unreachable"
            
        return "operational"
    except Exception as e:
        return f"NOT CONFIGURED - {str(e)}"

def check_knowledge():
    try:
        from backend.knowledge.vector_store import get_vector_store
        store = get_vector_store()
        # Ping chroma
        store.client.heartbeat()
        return "operational"
    except Exception as e:
        return f"NOT CONFIGURED - {str(e)}"

def check_tools():
    try:
        from backend.orchestrator.tools.registry import registry
        tools = registry.get_all_tools()
        if len(tools) == 0:
            return "NOT CONFIGURED - 0 tools registered"
        return f"operational ({len(tools)} tools)"
    except Exception as e:
        return f"NOT CONFIGURED - {str(e)}"

def check_sandbox():
    try:
        from backend.orchestrator.sandbox.executor import PythonSandbox
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = PythonSandbox(tmpdir)
            res = sandbox.execute("print(1)")
            if res.get("status") == "success":
                return "operational"
            else:
                return f"NOT CONFIGURED - Sandbox execution failed: {res.get('error')}"
    except Exception as e:
        return f"NOT CONFIGURED - {str(e)}"

if __name__ == "__main__":
    print(f"Models: {check_models()}")
    print(f"Knowledge: {check_knowledge()}")
    print(f"Tools: {check_tools()}")
    print(f"Sandbox: {check_sandbox()}")
