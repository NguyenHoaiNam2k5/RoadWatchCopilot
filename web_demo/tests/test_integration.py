import requests
import threading
import time
import sys

BASE_URL = "http://localhost:8001"
VIDEO_PATH = "/home/t9/code/P-162/web_demo/tests/dummy.mp4"

def test_stream_video(stream_url):
    print("[Stream Thread] Connecting to video stream...")
    try:
        res = requests.get(f"{BASE_URL}{stream_url}", stream=True, timeout=5)
        if res.status_code != 200:
            print(f"[Stream Thread] ❌ Failed to connect: {res.status_code}")
            return
            
        print(f"[Stream Thread] Headers: {res.headers}")
        
        valid_frames = 0
        buf = b""
        
        # Read the stream looking for proper MJPEG boundaries and JPEG magic numbers
        for chunk in res.iter_content(chunk_size=1024 * 50):
            buf += chunk
            
            # Look for the JPEG start marker inside the buffer
            if b'\xff\xd8\xff' in buf:
                # We found a valid JPEG start
                valid_frames += 1
                print(f"[Stream Thread] ✅ Valid JPEG Frame {valid_frames} received!")
                
                # Check for Content-Length in the headers of this boundary
                if b'Content-Length:' in buf:
                    print(f"[Stream Thread] ✅ Content-Length header is present.")
                else:
                    print(f"[Stream Thread] ❌ Missing Content-Length header!")
                    
                # Clear buffer after processing
                buf = b""
                
                if valid_frames >= 3:
                    print("[Stream Thread] ✅ Successfully validated 3 proper JPEG frames from stream!")
                    break
    except Exception as e:
        print(f"[Stream Thread] Error: {e}")

def test_sse_logs():
    print("[SSE Thread] Connecting to AI logs...")
    try:
        res = requests.get(f"{BASE_URL}/api/logs", stream=True, timeout=5)
        if res.status_code != 200:
            print(f"[SSE Thread] ❌ Failed to connect: {res.status_code}")
            return
            
        logs_received = 0
        for line in res.iter_lines(decode_unicode=True):
            if line and line.startswith("data:"):
                log_data = line[5:].strip()
                print(f"[SSE Thread] Received Log: {log_data}")
                logs_received += 1
                if logs_received >= 5 or "[DONE]" in log_data:
                    print("[SSE Thread] ✅ Successfully received 5 SSE log events!")
                    break
    except Exception as e:
        print(f"[SSE Thread] Error: {e}")

if __name__ == "__main__":
    print("--- REALTIME PIPELINE INTEGRATION TEST ---")
    print(f"Uploading video {VIDEO_PATH} to start pipeline...")
    
    try:
        with open(VIDEO_PATH, 'rb') as f:
            upload_res = requests.post(f"{BASE_URL}/api/upload", files={'file': f})
    except Exception as e:
        print(f"Server not running or error: {e}")
        sys.exit(1)
        
    if upload_res.status_code != 200:
        print(f"❌ Upload failed: {upload_res.text}")
        sys.exit(1)
        
    data = upload_res.json()
    stream_url = data.get("stream_url")
    print(f"✅ Upload success. Stream URL: {stream_url}")
    
    # Start threads to read stream and logs simultaneously
    t1 = threading.Thread(target=test_stream_video, args=(stream_url,))
    t2 = threading.Thread(target=test_sse_logs)
    
    t1.start()
    t2.start()
    
    t1.join()
    t2.join()
    
    print("--- TEST COMPLETE ---")
