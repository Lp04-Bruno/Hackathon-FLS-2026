import asyncio
import os
from backend.models import ChatRequest
from backend.routes import chat

async def main():
    try:
        req = ChatRequest(message="Connect to https://github.com/tiangolo/fastapi")
        res = await chat(req)
        print("Result:", res)
    except Exception as e:
        print("Exception:", repr(e))

asyncio.run(main())
