import argparse
import asyncio
import json
import logging
import time
from pathlib import Path

import websockets
from pydantic import TypeAdapter

from edge_agent.src.contracts import Layer1_PerceptionOutput, Layer2_KinematicsOutput, Layer3_DecisionOutput
from edge_agent.src.Layer2.layer2_pipeline import run_layer2_frames, Layer2PipelineConfig
from edge_agent.src.Layer3.decision_matrix import PriorityDecisionMatrix
from edge_agent.src.layer4.orchestrator import Layer4Orchestrator
from edge_agent.src.layer4.event_gate import EventGate
from edge_agent.src.layer4.slm_backend import FakeSLMBackend
from edge_agent.src.layer4.tts_backend import FakeTTSBackend
from edge_agent.src.layer4.audio_arbiter import AudioArbiter, FakeAudioPlayer
from edge_agent.src.layer4.templates import FALLBACK_WARNINGS
from edge_agent.src.main import WordTokenCounter

logger = logging.getLogger(__name__)

async def run_pipeline(l1_json_path: Path, ws_url: str, fps: float = 30.0,
                       offline: bool = False, video_source: Path = None,
                       output_log: Path = None, output_video: Path = None):
    l1_frames = []
    with l1_json_path.open("r") as f:
        if l1_json_path.suffix == '.jsonl':
            for line in f:
                if line.strip():
                    l1_frames.append(json.loads(line))
        else:
            l1_frames = json.load(f)
            
    config = Layer2PipelineConfig(
        iou_threshold=0.5,
        tlc_warning_seconds=1.5
    )
    
    decision_matrix = PriorityDecisionMatrix(fcw_ttc_threshold=1.0, warning_ttc_threshold=2.5)
    
    # Init Layer 4
    slm_backend = FakeSLMBackend(FALLBACK_WARNINGS["FCW"])
    tts_backend = FakeTTSBackend()
    player = FakeAudioPlayer(block=False)
    audio_arbiter = AudioArbiter(player)
    
    orchestrator = Layer4Orchestrator(
        event_gate=EventGate(),
        token_counter=WordTokenCounter(),
        slm_backend=slm_backend,
        tts_backend=tts_backend,
        audio_arbiter=audio_arbiter,
        output_dir=Path("edge_agent/artifacts/layer4"),
        urgent_wav_path=None
    )
    
    frame_interval = 1.0 / fps

    ws = None
    if not offline:
        ws = await websockets.connect(ws_url)
        logger.info(f"Connected to Dashboard at {ws_url}")
    else:
        logger.info("Running in offline mode. WebSockets disabled.")

    log_file = None
    if output_log:
        output_log.parent.mkdir(parents=True, exist_ok=True)
        log_file = output_log.open("w")

    try:
        # Process frame by frame
        for i in range(len(l1_frames)):
            start_time = time.time()
            
            # Layer 1 Data
            current_l1 = l1_frames[:i+1]
            
            # Layer 2 Processing
            l2_output_dicts = run_layer2_frames(current_l1, config)
            latest_l2_dict = l2_output_dicts[-1]
            
            # Parse to Pydantic
            l2_model = TypeAdapter(Layer2_KinematicsOutput).validate_python(latest_l2_dict)
            
            # Layer 3 Processing
            l3_model = decision_matrix.process(l2_model)
            
            # Layer 4 Processing (Asynchronous hook)
            await orchestrator.on_l3_frame(l3_model)
            
            # Send Telemetry
            telemetry_data = l3_model.model_dump_json()
            if ws:
                await ws.send(telemetry_data)
            
            if log_file:
                log_file.write(telemetry_data + "\n")
            
            logger.info(f"Frame {l3_model.frame_metadata.frame_id} processed. TTC: {l3_model.passthrough_context.ttc_closest:.2f}s")
            
            if not offline:
                elapsed = time.time() - start_time
                sleep_time = max(0.0, frame_interval - elapsed)
                await asyncio.sleep(sleep_time)
    finally:
        if ws:
            await ws.close()
        if log_file:
            log_file.close()

    await orchestrator.drain()
    await orchestrator.shutdown()

    if offline and video_source and output_video and output_log:
        logger.info(f"Invoking offline renderer...")
        import subprocess
        import sys
        cmd = [
            sys.executable,
            "-m", "edge_agent.src.offline_renderer",
            "--video", str(video_source),
            "--log", str(output_log),
            "--out", str(output_video)
        ]
        subprocess.run(cmd, check=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("data/mock/L1_out_scenario_approaching_car.json"))
    parser.add_argument("--ws-url", type=str, default="ws://localhost:8001/api/v1/ws/telemetry")
    parser.add_argument("--fps", type=float, default=30.0)
    parser.add_argument("--offline", action="store_true", help="Run in offline mode without WebSockets")
    parser.add_argument("--video-source", type=Path, help="Raw video for rendering (offline mode)")
    parser.add_argument("--output-log", type=Path, help="Path to save Layer 3 telemetry log")
    parser.add_argument("--output-video", type=Path, help="Path to save final rendered video (offline mode)")
    args = parser.parse_args()
    
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_pipeline(
        args.input, args.ws_url, args.fps,
        offline=args.offline,
        video_source=args.video_source,
        output_log=args.output_log,
        output_video=args.output_video
    ))

if __name__ == "__main__":
    main()
