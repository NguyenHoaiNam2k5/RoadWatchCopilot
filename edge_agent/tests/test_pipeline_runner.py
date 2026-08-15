import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock

from edge_agent.src.pipeline_runner import run_pipeline

@pytest.mark.asyncio
async def test_pipeline_runner_mock_data():
    """
    Test pipeline_runner against the mock JSON file to ensure it doesn't crash
    due to validation errors (like missing lanes).
    """
    # We will mock the websocket client so it doesn't try to connect to a real server
    with patch("edge_agent.src.pipeline_runner.websockets.connect", new_callable=AsyncMock) as mock_connect:
        mock_ws = AsyncMock()
        # Mock async context manager for websockets
        mock_connect.return_value = mock_ws
        mock_ws.send = AsyncMock()
        
        # Test running the pipeline for just 1 frame by mocking asyncio.sleep 
        # to raise an exception, or by mocking the while True loop.
        # However, run_pipeline doesn't have a max_frames argument.
        # Let's mock the asyncio.sleep to break the loop after 1 iteration.
        
        class BreakLoopException(Exception):
            pass
            
        async def mock_sleep(duration):
            raise BreakLoopException()
            
        with patch("edge_agent.src.pipeline_runner.asyncio.sleep", new=mock_sleep):
            try:
                from pathlib import Path
                import os
                # Use the existing mock JSON file
                project_root = Path(__file__).parent.parent.parent
                await run_pipeline(
                    l1_json_path=project_root / "data/mock/L1_out_scenario_approaching_car.json",
                    ws_url="ws://dummy"
                )
            except BreakLoopException:
                pass # Expected
            except Exception as e:
                pytest.fail(f"Pipeline runner crashed unexpectedly: {e}")

@pytest.mark.asyncio
async def test_pipeline_runner_jsonl_data():
    """
    Test pipeline_runner against a temporary JSONL file to ensure the new
    .jsonl parsing logic works correctly without crashing.
    """
    with patch("edge_agent.src.pipeline_runner.websockets.connect", new_callable=AsyncMock) as mock_connect:
        mock_ws = AsyncMock()
        mock_connect.return_value = mock_ws
        mock_ws.send = AsyncMock()

        class BreakLoopException(Exception):
            pass

        async def mock_sleep(duration):
            raise BreakLoopException()

        with patch("edge_agent.src.pipeline_runner.asyncio.sleep", new=mock_sleep):
            import tempfile
            import json
            import os
            from pathlib import Path
            from edge_agent.src.contracts import Layer1_PerceptionOutput, FrameMetadata, SceneUnderstanding, Lanes

            # Create a mock Layer1 output
            mock_l1 = Layer1_PerceptionOutput(
                frame_metadata=FrameMetadata(frame_id=1, timestamp=0.1),
                scene_understanding=SceneUnderstanding(weather="clear", lighting="day"),
                objects=[],
                lanes=Lanes(left_lane=[[0.0, 0.0], [0.0, 1.0]], right_lane=[[1.0, 0.0], [1.0, 1.0]])
            )

            # Create a temporary JSONL file
            fd, path = tempfile.mkstemp(suffix=".jsonl")
            try:
                with os.fdopen(fd, 'w') as f:
                    f.write(mock_l1.model_dump_json() + '\n')
                    f.write(mock_l1.model_dump_json() + '\n')
                
                try:
                    await run_pipeline(
                        l1_json_path=Path(path),
                        ws_url="ws://dummy"
                    )
                except BreakLoopException:
                    pass # Expected
                except Exception as e:
                    pytest.fail(f"Pipeline runner crashed on JSONL input: {e}")
            finally:
                os.remove(path)

                
        # If we got here, it successfully processed at least one frame
        # and sent it via websocket.
        assert mock_ws.send.called, "Websocket send was never called"
