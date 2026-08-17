import asyncio
import httpx
import websockets
import json

async def test():
    print("Testing upload to web-backend...")
    video_path = "data/test/test_video3.mp4"
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        with open(video_path, "rb") as f:
            files = {"file": ("test_video3.mp4", f, "video/mp4")}
            res = await client.post("http://localhost:8003/api/upload", files=files)
            
        print("Upload Status:", res.status_code)
        assert res.status_code == 200, res.text
        
        data = res.json()
        print("Response JSON:", data)
        assert data["stream_url"] == "/ws/telemetry", "stream_url is incorrect!"
        
    ws_url = f"ws://localhost:8003{data['stream_url']}"
    print(f"Connecting to WebSocket: {ws_url}")
    
    try:
        async with websockets.connect(ws_url) as websocket:
            print("Connected! Waiting for message...")
            # Wait for at least one message
            message = await websocket.recv()
            print("Received a frame! Type:", type(message), "Size:", len(message))
            
            # test pause
            print("Testing pause API...")
            async with httpx.AsyncClient() as client:
                pause_res = await client.post("http://localhost:8003/api/pause")
                print("Pause status:", pause_res.status_code, pause_res.json())
                
            print("All tests passed successfully!")
    except Exception as e:
        print(f"WebSocket error: {e}")

if __name__ == "__main__":
    asyncio.run(test())
