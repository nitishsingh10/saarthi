import os
import ast
import json
import logging
import subprocess
import tempfile
from typing import Dict, Any

logger = logging.getLogger("saarthi.sandbox")

class SandboxSecurityError(Exception):
    pass

class PythonSandbox:
    def __init__(self, workspace_dir: str):
        self.workspace_dir = os.path.abspath(workspace_dir)
        os.makedirs(self.workspace_dir, exist_ok=True)
        # Use the same python interpreter as the SAARTHI app (which has pandas installed)
        self.python_bin = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../venv/bin/python"))
        if not os.path.exists(self.python_bin):
            # fallback to system python if venv not found
            self.python_bin = "python3"

    def _static_analysis(self, code: str):
        """Analyze the AST to ban dangerous imports and functions."""
        banned_imports = {'socket', 'subprocess', 'os', 'sys', 'pty', 'urllib', 'http', 'requests'}
        banned_calls = {'eval', 'exec', 'compile', 'open', 'globals', 'locals'}
        
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            raise SandboxSecurityError(f"Syntax error in generated code: {e}")

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split('.')[0] in banned_imports:
                        raise SandboxSecurityError(f"Import of {alias.name} is banned for security.")
            elif isinstance(node, ast.ImportFrom):
                if node.module and node.module.split('.')[0] in banned_imports:
                    raise SandboxSecurityError(f"Import from {node.module} is banned for security.")
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in banned_calls:
                    raise SandboxSecurityError(f"Function call to {node.func.id} is banned for security.")

    def _create_sandbox_profile(self) -> str:
        """Create a macOS Seatbelt sandbox profile."""
        profile_path = os.path.join(self.workspace_dir, ".sandbox.sb")
        # macOS Sandbox Profile (Scheme 1)
        # We allow default read, but deny network. We also restrict write to only workspace.
        # However, Python requires writing to /tmp or /var/folders sometimes.
        # To keep it simple and robust, we deny outbound network.
        profile = f"""
(version 1)
(allow default)
(deny network-outbound)
"""
        with open(profile_path, "w") as f:
            f.write(profile)
        return profile_path

    def execute(self, code: str, timeout: int = 30) -> Dict[str, Any]:
        """Execute the python code securely inside the workspace."""
        try:
            self._static_analysis(code)
        except SandboxSecurityError as e:
            return {"status": "error", "error": str(e)}

        script_path = os.path.join(self.workspace_dir, "script.py")
        with open(script_path, "w") as f:
            f.write(code)

        sb_profile = self._create_sandbox_profile()

        # Build command: Use sandbox-exec to drop network.
        cmd = ["sandbox-exec", "-f", sb_profile, self.python_bin, "script.py"]

        try:
            result = subprocess.run(
                cmd,
                cwd=self.workspace_dir,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            return {
                "status": "success" if result.returncode == 0 else "error",
                "stdout": result.stdout,
                "stderr": result.stderr,
                "exit_code": result.returncode
            }
            
        except subprocess.TimeoutExpired:
            return {
                "status": "error",
                "error": f"Execution timed out after {timeout} seconds."
            }
        except Exception as e:
            return {
                "status": "error",
                "error": f"Sandbox execution failed: {e}"
            }
