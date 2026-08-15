import pytest
from fastapi.testclient import TestClient
from pathlib import Path
from app import app

client = TestClient(app)

def test_index_page():
    response = client.get("/")
    assert response.status_code == 200

def test_upload_invalid_file():
    response = client.post("/api/upload", files={"file": ("test.txt", b"dummy")})
    assert response.status_code == 400
    assert "Vui lòng tải lên file video hợp lệ" in response.json()["detail"]

def test_upload_valid_file():
    dummy_path = Path(__file__).parent / "dummy.mp4"
    if not dummy_path.exists():
        pytest.skip("dummy.mp4 not found")
        
    with dummy_path.open("rb") as f:
        response = client.post("/api/upload", files={"file": ("dummy.mp4", f, "video/mp4")})
        
    assert response.status_code == 200
    data = response.json()
    assert "video_url" in data
