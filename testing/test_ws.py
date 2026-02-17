import asyncio
import websockets
import json

async def test():
    uri = "ws://localhost:8000/ws/asr"

    async with websockets.connect(uri) as websocket:
        print("Connected")

        # Send start event
        await websocket.send(json.dumps({"event": "start"}))

        # Send audio in chunks
        with open("sample.wav", "rb") as f:
            data = f.read()
            await websocket.send(data)

        # Send end event
        await websocket.send(json.dumps({"event": "end"}))

        # Listen for responses
        while True:
            try:
                message = await websocket.recv()
                print("Received:", message)
            except:
                break

asyncio.run(test())
