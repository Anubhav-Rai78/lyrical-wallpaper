#!/usr/bin/env python3
"""Dummy WebSocket server for Spike S2."""
import asyncio
import json
import time
import websockets

async def handler(ws):
    for i in range(1, 100):
        payload = {"seq": i, "ts": round(time.monotonic(), 2), "line": f"Spike S2 tick #{i}"}
        await ws.send(json.dumps(payload))
        await asyncio.sleep(1.0)

async def main():
    async with websockets.serve(handler, "127.0.0.1", 18765):
        await asyncio.Future()

if __name__ == "__main__":
    asyncio.run(main())
