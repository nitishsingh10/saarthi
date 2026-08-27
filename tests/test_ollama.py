import asyncio
from backend.models.service import get_model_manager
from backend.models.manager import GenerationRequest
import httpx

async def main():
    manager = get_model_manager()
    req = GenerationRequest(prompt="Hello, world!", temperature=0.0)
    try:
        resp = await manager.generate_text(req)
        print("Success:", resp.text)
    except Exception as e:
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
