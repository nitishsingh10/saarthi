import asyncio
import os
import sys

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.orchestrator.planner import Planner
from backend.models.router import ModelRouter
from backend.orchestrator.tools.registry import registry

async def run_benchmark():
    print("=== SAARTHI MVP Benchmark ===")
    
    print("\n[1] Testing Model Router...")
    router = ModelRouter()
    
    tests = [
        {"desc": "Simple Logic", "cap": "text", "vision": False},
        {"desc": "Vision Task", "cap": "image_analysis", "vision": True},
        {"desc": "Code Execution", "cap": "code", "vision": False},
    ]
    
    for t in tests:
        try:
            model_id = router.route(required_capability=t["cap"], requires_vision=t["vision"])
            print(f"  {t['desc']} -> Selected Model: {model_id}")
        except Exception as e:
            print(f"  {t['desc']} -> FAILED: {e}")
            
    print("\n[2] Testing Task Understanding...")
    planner = Planner()
    
    goals = [
        "Analyze the logs in error.csv and write a report.",
        "Look at schematic.png and tell me if the valve is open. Also check the manual.",
        "Calculate 15 * 89 and use the knowledge base to find the threshold."
    ]
    
    for g in goals:
        print(f"\n  Prompt: {g}")
        try:
            structured = await planner.understand_task(g)
            print(f"  -> Goal: {structured.goal}")
            print(f"  -> Capabilities: {structured.required_capabilities}")
            print(f"  -> Inputs: {structured.inputs}")
            print(f"  -> Outputs: {structured.required_outputs}")
            
            print("  -> Generating Plan...")
            plan = await planner.generate_plan(structured)
            print(f"  -> Plan steps: {len(plan.steps)}")
            for s in plan.steps:
                print(f"     Step {s.step_id}: {s.capability}")
        except Exception as e:
            print(f"  -> FAILED: {e}")
            
    print("\n[3] Testing Sandbox Security Limits...")
    from backend.orchestrator.sandbox.executor import PythonSandbox
    import tempfile
    
    with tempfile.TemporaryDirectory() as tmpdir:
        sandbox = PythonSandbox(tmpdir)
        
        sandbox_tests = [
            {"desc": "Valid Math", "code": "print(15 * 89)"},
            {"desc": "Banned Import (os)", "code": "import os\nprint('hello')"},
            {"desc": "Banned Call (eval)", "code": "eval('1+1')"}
        ]
        
        for st in sandbox_tests:
            print(f"\n  Test: {st['desc']}")
            res = sandbox.execute(st["code"])
            print(f"  -> Status: {res['status']}")
            if res.get('error'):
                print(f"  -> Error: {res['error']}")
            if res.get('stdout'):
                print(f"  -> Stdout: {res['stdout'].strip()}")

if __name__ == "__main__":
    asyncio.run(run_benchmark())
