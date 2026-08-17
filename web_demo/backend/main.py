import os
import httpx
import asyncio
from fastapi import FastAPI, UploadFile, File, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import websockets

app = FastAPI(title="Cloud Web Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In docker-compose, edge_agent will be accessible at http://edge-agent:8001
EDGE_AGENT_URL = os.getenv("EDGE_AGENT_URL", "http://localhost:8001")
EDGE_AGENT_WS_URL = EDGE_AGENT_URL.replace("http://", "ws://").replace("https://", "wss://")

@app.post("/api/upload")
async def upload_video(file: UploadFile = File(...)):
    """
    Nhận video từ web frontend và forward sang Edge Agent (giả lập thao tác trên xe).
    """
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            # Forward the file to the edge agent
            files = {"file": (file.filename, file.file, file.content_type)}
            response = await client.post(f"{EDGE_AGENT_URL}/edge/input", files=files)
            
            if response.status_code != 200:
                raise HTTPException(status_code=response.status_code, detail=response.text)
                
            data = response.json()
            if "stream_url" in data:
                # Rewrite stream_url so the frontend connects to our proxy
                data["stream_url"] = "/ws/telemetry"
            return data
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=f"Không thể kết nối đến Edge Agent: {e}")

@app.post("/api/pause")
async def toggle_pause():
    """Forward yêu cầu pause sang Edge Agent."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(f"{EDGE_AGENT_URL}/edge/pause")
            if response.status_code != 200:
                raise HTTPException(status_code=response.status_code, detail=response.text)
            return response.json()
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail=f"Không thể kết nối đến Edge Agent: {e}")

@app.websocket("/ws/telemetry")
async def websocket_telemetry(websocket: WebSocket):
    """
    WebSocket proxy: 
    - Nhận dữ liệu từ WebSocket của Edge Agent
    - Bơm lại cho trình duyệt (Web Frontend)
    """
    await websocket.accept()
    edge_ws_url = f"{EDGE_AGENT_WS_URL}/edge/stream"
    
    try:
        async with websockets.connect(edge_ws_url) as edge_ws:
            # Vòng lặp nhận dữ liệu từ edge_agent và gửi cho client
            while True:
                try:
                    # Edge Agent gửi binary payload (Length + JSON + JPEG)
                    message = await edge_ws.recv()
                    # Forward nguyên bản binary payload sang browser
                    await websocket.send_bytes(message)
                except websockets.ConnectionClosed:
                    print("Edge Agent closed the connection.")
                    break
    except websockets.InvalidURI:
        print("Invalid URI cho Edge Agent WebSocket")
    except Exception as e:
        print(f"Lỗi proxy WebSocket: {e}")
    finally:
        try:
            await websocket.close()
        except:
            pass

if __name__ == "__main__":
    import uvicorn
    # Backend web nội bộ chạy ở port 8005
    uvicorn.run("main:app", host="0.0.0.0", port=8005, reload=True)
