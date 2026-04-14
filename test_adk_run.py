import asyncio
import httpx

async def test():
    async with httpx.AsyncClient() as client:
        # We need to start the adk api_server in the background first, or test the remote server
        res = await client.post("https://researcher-n5nucwj4fa-uc.a.run.app/run", json={"message": "TEST Bose Headphones", "session_id": "test-session"}, timeout=20.0)
        print("STATUS:", res.status_code)
        print("BODY:", res.text)

asyncio.run(test())
