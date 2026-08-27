import httpx
import asyncio

async def test_ask():
    async with httpx.AsyncClient(timeout=120.0) as client:
        # Login
        resp = await client.post("http://localhost:8000/api/auth/login", json={"username": "testadmin", "password": "your-secure-password"})
        if resp.status_code != 200:
            print("Login failed:", resp.text)
            return
        token = resp.json()["access_token"]
        
        # Ask
        resp = await client.post(
            "http://localhost:8000/api/knowledge/ask",
            headers={"Authorization": f"Bearer {token}"},
            json={"query": "What is in the resume?"}
        )
        print("Ask Response:", resp.status_code)
        print(resp.text)

if __name__ == "__main__":
    asyncio.run(test_ask())
