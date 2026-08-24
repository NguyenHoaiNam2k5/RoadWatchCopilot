import os
import sys
import shutil
import time
from pathlib import Path
from contextlib import asynccontextmanager
import asyncio
import uuid

from fastapi import FastAPI, UploadFile, File, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

def touch_activity():
    try:
        Path("/edge_agent/last_activity.txt").write_text(str(time.time()))
    except Exception:
        pass

# Create necessary directories
BASE_DIR = Path(__file__).parent.resolve()
EDGE_AGENT_DIR = BASE_DIR.parent
DATA_DIR = EDGE_AGENT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

if str(EDGE_AGENT_DIR) not in sys.path:
    sys.path.insert(0, str(EDGE_AGENT_DIR))

yolopv2_dir = EDGE_AGENT_DIR / "src" / "Layer1" / "vendor" / "YOLOPv2"
if str(yolopv2_dir) not in sys.path:
    sys.path.insert(0, str(yolopv2_dir))

from src.Layer1.perception import PerceptionModel
from src.pipeline_async import RealtimePipeline

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Initializing AI Models...")
    # Fix paths
    weights_path = EDGE_AGENT_DIR / "src" / "Layer1" / "module_yolopv2" / "data" / "weights" / "yolopv2.pt"
    yolopv2_dir = EDGE_AGENT_DIR / "src" / "Layer1" / "vendor" / "YOLOPv2"
    
    try:
        model = PerceptionModel(weights_path=str(weights_path), yolopv2_dir=str(yolopv2_dir), device='cuda')
        app.state.pipeline = RealtimePipeline(model=model, max_fps=30.0)
        print("✅ AI Models initialized successfully on CUDA (GPU).")
    except Exception as e:
        print(f"⚠️ CUDA initialization failed: {e}")
        print("🔄 Falling back to CPU mode...")
        try:
            model = PerceptionModel(weights_path=str(weights_path), yolopv2_dir=str(yolopv2_dir), device='cpu')
            app.state.pipeline = RealtimePipeline(model=model, max_fps=30.0)
            print("✅ AI Models initialized successfully on CPU (fallback).")
        except Exception as e2:
            print(f"❌ CPU fallback also failed: {e2}")
            app.state.pipeline = None
        
    yield
    print("Shutting down AI Models...")
    if hasattr(app.state, "pipeline") and app.state.pipeline:
        app.state.pipeline.stop()

app = FastAPI(title="Edge Agent Backend", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # For dev, allow all
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/edge/input")
async def upload_video(file: UploadFile = File(...)):
    touch_activity()
    if not app.state.pipeline:
        raise HTTPException(status_code=500, detail="AI Pipeline không sẵn sàng.")
        
    if not file.filename.endswith((".mp4", ".avi", ".m4v", ".mov")):
        raise HTTPException(status_code=400, detail="Vui lòng tải lên file video hợp lệ (.mp4, .avi, etc)")

    # create unique filename
    input_path = DATA_DIR / f"{uuid.uuid4()}_{file.filename}"

    with input_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        app.state.pipeline.start(str(input_path.resolve()))
        return {"stream_url": "/edge/stream"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi khởi động pipeline: {str(e)}")

@app.post("/edge/pause")
async def toggle_pause():
    touch_activity()
    if not app.state.pipeline:
        raise HTTPException(status_code=500, detail="AI Pipeline không sẵn sàng.")
    is_paused = app.state.pipeline.toggle_pause()
    return {"paused": is_paused}

@app.websocket("/edge/stream")
async def websocket_stream(websocket: WebSocket):
    touch_activity()
    await websocket.accept()
    pipeline = app.state.pipeline
    if not pipeline or not pipeline.is_running:
        await websocket.close()
        return

    try:
        while pipeline and pipeline.is_running:
            payload = await asyncio.to_thread(pipeline.get_jpeg_frame, 1.0)
            if payload is None:
                if not pipeline._inference_thread.is_alive() and pipeline.result_queue.empty():
                    break
                await asyncio.sleep(0.01)
                continue
            
            # Send multiplexed binary data (Length + JSON + JPEG)
            await websocket.send_bytes(payload)
            
    except WebSocketDisconnect:
        print("Client disconnected")
    except Exception as e:
        print(f"WebSocket error: {e}")
    finally:
        try:
            await websocket.close()
        except:
            pass

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8001, reload=False)
