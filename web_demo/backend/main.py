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
EDGE_INSTANCE_ID = os.getenv("EDGE_INSTANCE_ID", "")
AWS_REGION = os.getenv("AWS_REGION", "ap-southeast-1")

@app.post("/api/edge/start")
async def start_edge_node():
    if not EDGE_INSTANCE_ID:
        raise HTTPException(status_code=500, detail="Chưa cấu hình EDGE_INSTANCE_ID trên Cloud Node.")
    try:
        import boto3
        ec2 = boto3.client('ec2', region_name=AWS_REGION)
        # Check current status
        response = ec2.describe_instances(InstanceIds=[EDGE_INSTANCE_ID])
        state = response['Reservations'][0]['Instances'][0]['State']['Name']
        
        if state == 'running':
            ec2.reboot_instances(InstanceIds=[EDGE_INSTANCE_ID])
            return {"status": "rebooting", "message": "Đã gửi lệnh KHỞI ĐỘNG LẠI Edge Node. Vui lòng chờ vài phút."}
            
        # Start instance
        ec2.start_instances(InstanceIds=[EDGE_INSTANCE_ID])
        return {"status": "starting", "message": "Đã gửi lệnh BẬT Edge Node. Vui lòng chờ 30s - 1 phút."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi bật Edge Node: {str(e)}")

@app.get("/api/edge/status")
async def check_edge_status():
    if not EDGE_INSTANCE_ID:
        return {"status": "unknown"}
    try:
        import boto3
        ec2 = boto3.client('ec2', region_name=AWS_REGION)
        response = ec2.describe_instances(InstanceIds=[EDGE_INSTANCE_ID])
        state = response['Reservations'][0]['Instances'][0]['State']['Name']
        return {"status": state}
    except Exception:
        return {"status": "error"}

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
