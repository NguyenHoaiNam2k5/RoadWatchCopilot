import React, { useRef, useState, useEffect } from 'react';
import { UploadCloud, Terminal, Play, Square, Pause, Moon } from 'lucide-react';

type LogLevel = 'INFO' | 'WARNING' | 'HIGH' | 'EMERGENCY' | 'CUT_IN' | 'L4_CRITICAL' | 'L4_WARNING';
interface LogEntry { msg: string; level: LogLevel; }

const LOG_COLORS: Record<LogLevel, string> = {
  EMERGENCY:   '#ff2d2d',   // Đỏ rực — nguy hiểm tối đa
  L4_CRITICAL: '#ff1744',   // Đỏ tươi — Layer 4 P1 Critical
  HIGH:        '#ff7b00',   // Cam nóng
  L4_WARNING:  '#ff6d00',   // Cam đậm — Layer 4 P2 Warning
  CUT_IN:      '#ffaa00',   // Vàng cam
  WARNING:     '#eab308',   // Vàng
  INFO:        '#9ca3af',   // Xám nhạt
};

export default function App() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [isStartingEdge, setIsStartingEdge] = useState(false);
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [fps, setFps] = useState(0);
  const fpsRef = useRef({ frames: 0, lastTime: performance.now() });
  const wsRef = useRef<WebSocket | null>(null);

  // Latest parsed data for requestAnimationFrame loop
  const latestFrameRef = useRef<{
    image: HTMLImageElement | null;
    metadata: any;
  }>({ image: null, metadata: null });

  const addLog = (msg: string, level: LogLevel = 'INFO') => {
    setLogs((prev) => {
      const newLogs = [...prev, { msg, level }];
      if (newLogs.length > 50) newLogs.shift();
      return newLogs;
    });
  };

  const drawFrame = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const { image, metadata } = latestFrameRef.current;

    // Draw background
    ctx.fillStyle = '#0a0a0f';
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    // FPS calculation
    fpsRef.current.frames++;
    const now = performance.now();
    if (now - fpsRef.current.lastTime >= 1000) {
      setFps(Math.round((fpsRef.current.frames * 1000) / (now - fpsRef.current.lastTime)));
      fpsRef.current.frames = 0;
      fpsRef.current.lastTime = now;
    }

    if (image) {
      // Draw video frame
      ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
    }

      if (metadata) {
      // Draw Bounding Boxes
      metadata.objects.forEach((obj: any) => {
        const [x1, y1, x2, y2] = obj.bbox;
        const scaleX = canvas.width / (image ? image.width : 1280);
        const scaleY = canvas.height / (image ? image.height : 720);
        
        const scaledX = x1 * scaleX;
        const scaledY = y1 * scaleY;
        const width = (x2 - x1) * scaleX;
        const height = (y2 - y1) * scaleY;

        let color = '#eab308'; // LOW (Yellow)
        if (obj.priority === 'EMERGENCY') color = '#ef4444'; // Red
        else if (obj.priority === 'HIGH') color = '#f97316'; // Orange

        if (obj.label === 'speed_sign') {
          color = '#3b82f6'; // Blue for traffic signs
        }

        ctx.strokeStyle = color;
        ctx.lineWidth = obj.is_cut_in ? 4 : 2;
        ctx.strokeRect(scaledX, scaledY, width, height);

        // Draw Label
        ctx.fillStyle = color;
        ctx.font = obj.is_cut_in ? 'bold 16px "JetBrains Mono"' : '14px "JetBrains Mono"';
        
        let label = '';
        if (obj.label === 'speed_sign') {
          const speedVal = (obj.extra_info && obj.extra_info.speed_value) ? obj.extra_info.speed_value : 'Unknown';
          label = `Tốc độ: ${speedVal} km/h | Z:${obj.z_distance.toFixed(1)}m`;
        } else {
          const ttcStr = obj.ttc ? `${obj.ttc.toFixed(1)}s` : 'N/A';
          label = `#${obj.track_id} ${obj.label} | Z:${obj.z_distance.toFixed(1)}m | TTC:${ttcStr}${obj.is_cut_in ? ' | ⚠️ CUT-IN' : ''}`;
        }
        
        ctx.fillText(label, scaledX, scaledY - 5);
      });
    }

    if (isStreaming) {
      requestAnimationFrame(drawFrame);
    }
  };

  useEffect(() => {
    if (isStreaming) {
      requestAnimationFrame(drawFrame);
    }
  }, [isStreaming]);

  const togglePause = async () => {
    try {
      const res = await fetch(`http://${window.location.hostname}:8005/api/pause`, {
        method: 'POST'
      });
      const data = await res.json();
      setIsPaused(data.paused);
      addLog(data.paused ? 'Pipeline Paused' : 'Pipeline Resumed');
    } catch (e) {
      addLog(`Failed to toggle pause: ${e}`, 'WARNING');
    }
  };

  const startEdgeNode = async () => {
    try {
      setIsStartingEdge(true);
      addLog('Sending request to start AI Server...', 'INFO');
      const API_BASE = `http://${window.location.hostname}:8005`;
      const res = await fetch(`${API_BASE}/api/edge/start`, { method: 'POST' });
      const data = await res.json();
      
      if (!res.ok) {
        addLog(`Start failed: ${data.detail || res.statusText}`, 'WARNING');
      } else {
        addLog(`AI Server: ${data.message}`, 'INFO');
      }
    } catch (e) {
      addLog(`Error starting AI Server: ${e}`, 'WARNING');
    } finally {
      setIsStartingEdge(false);
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setIsStreaming(false);
    setIsPaused(false);
    if (wsRef.current) wsRef.current.close();
    setLogs([] as LogEntry[]);
    addLog(`Uploading ${file.name}...`);

    const formData = new FormData();
    formData.append('file', file);

    try {
      // Point to backend port 8005
      const API_BASE = `http://${window.location.hostname}:8005`;
      const WS_BASE = `ws://${window.location.hostname}:8005`;

      const res = await fetch(`${API_BASE}/api/upload`, {
        method: 'POST',
        body: formData,
      });

      if (!res.ok) {
        addLog(`Upload failed: ${res.statusText}`, 'WARNING');
        return;
      }

      const data = await res.json();
      addLog('Upload successful. Connecting to WebSocket...');

      const ws = new WebSocket(`${WS_BASE}${data.stream_url}`);
      ws.binaryType = 'arraybuffer';
      wsRef.current = ws;

      ws.onopen = () => {
        addLog('WebSocket Connected. Waiting for AI frames...');
        setIsStreaming(true);
      };

      ws.onmessage = (event) => {
        const arrayBuffer = event.data;
        const dataView = new DataView(arrayBuffer);
        
        // 1. Parse Metadata Length (4 bytes)
        const metadataLength = dataView.getUint32(0, true);
        
        // 2. Parse JSON
        const metadataBytes = new Uint8Array(arrayBuffer, 4, metadataLength);
        const metadataStr = new TextDecoder().decode(metadataBytes);
        const metadata = JSON.parse(metadataStr);

        // Determine highest severity for this frame
        const hasCutIn = metadata.objects.some((o: any) => o.is_cut_in);
        const hasEmergency = metadata.objects.some((o: any) => o.priority === 'EMERGENCY');
        const hasHigh = metadata.objects.some((o: any) => o.priority === 'HIGH');

        let frameLevel: LogLevel = 'INFO';
        if (hasEmergency) frameLevel = 'EMERGENCY';
        else if (hasHigh) frameLevel = 'HIGH';
        else if (hasCutIn) frameLevel = 'CUT_IN';

        let logStr = `[Frame ${metadata.frame_id}] Objects: ${metadata.objects.length} | Inf: ${metadata.inf_time_ms}ms`;
        if (hasEmergency) logStr += ` | 🔴 EMERGENCY`;
        if (hasHigh && !hasEmergency) logStr += ` | 🟠 HIGH RISK`;
        if (hasCutIn) logStr += ` | ⚠️ CUT-IN (${metadata.objects.filter((o: any) => o.is_cut_in).length})`;
        addLog(logStr, frameLevel);

        // Layer 4 Telemetry
        const l4 = metadata.layer4;
        if (l4 && l4.active_event !== 'none') {
          const isP1 = l4.priority_level === 1;
          const l4Level: LogLevel = isP1 ? 'L4_CRITICAL' : 'L4_WARNING';
          const eventTag = l4.active_event;
          const priorityTag = isP1 ? 'P1 CRITICAL' : 'P2 WARNING';
          const audioIcon = l4.audio_signal === 'urgent_beep' ? '🔊' : l4.audio_signal === 'chime' ? '🔔' : '🔇';

          let l4Str = `${audioIcon} [L4-${eventTag}] ${priorityTag} | Audio: ${l4.audio_signal} | Visual: ${l4.visual_signal}`;
          if (l4.mute_slm) l4Str += ' | SLM MUTED';
          addLog(l4Str, l4Level);

          const warningText = l4.slm_warning || l4.fallback_warning;
          if (warningText) {
            addLog(`💬 "${warningText}"`, l4Level);
          }
        }

        // 3. Parse JPEG
        const imageBytes = new Uint8Array(arrayBuffer, 4 + metadataLength);
        const blob = new Blob([imageBytes], { type: 'image/jpeg' });
        const url = URL.createObjectURL(blob);
        
        const img = new Image();
        img.onload = () => {
          latestFrameRef.current = { image: img, metadata };
          URL.revokeObjectURL(url);
        };
        img.src = url;
      };

      ws.onclose = () => {
        addLog('WebSocket Disconnected.');
        setIsStreaming(false);
      };

      ws.onerror = (err) => {
        console.error(err);
        addLog('WebSocket Error.', 'WARNING');
      };

    } catch (e) {
      addLog(`Error: ${e}`, 'WARNING');
    }
  };

  return (
    <div className="flex flex-col h-screen p-4 gap-4">
      <header className="flex items-center justify-between pb-3 border-b border-white/10">
        <div className="flex items-center gap-3">
          <Moon className="text-white w-5 h-5" fill="currentColor" />
          <h1 className="text-base font-bold text-white tracking-widest uppercase">RoadWatch Copilot</h1>
        </div>
        <div className="flex items-center gap-3">
          <button 
            onClick={startEdgeNode}
            disabled={isStartingEdge}
            className={`cursor-pointer border px-3 py-1.5 text-sm rounded flex items-center gap-2 transition-colors ${isStartingEdge ? 'bg-white/10 border-white/20 text-white/50' : 'bg-green-500/20 border-green-500/50 text-green-400 hover:bg-green-500/30'}`}
          >
            <Play size={16} />
            <span>{isStartingEdge ? 'Starting...' : 'Start AI Server'}</span>
          </button>
          {isStreaming && (
            <button 
              onClick={togglePause}
              className={`cursor-pointer border px-3 py-1.5 text-sm rounded flex items-center gap-2 transition-colors ${isPaused ? 'bg-white/20 border-white text-white hover:bg-white/30' : 'bg-white/5 border-white/30 text-white hover:bg-white/10'}`}
            >
              {isPaused ? <Play size={16} /> : <Pause size={16} />}
              <span>{isPaused ? 'Resume' : 'Pause'}</span>
            </button>
          )}
          <label className="cursor-pointer bg-white/5 hover:bg-white/10 border border-white/30 text-white px-3 py-1.5 text-sm rounded flex items-center gap-2 transition-colors">
            <UploadCloud size={16} />
            <span>Upload Video</span>
            <input type="file" className="hidden" accept="video/*" onChange={handleUpload} />
          </label>
        </div>
      </header>

      <main className="flex-1 flex gap-6 min-h-0">
        <section className="flex-[3] flex flex-col bg-black/50 rounded-lg overflow-hidden relative">
          <div className="absolute top-4 left-4 z-10 flex items-center gap-2 bg-black/80 px-3 py-1 rounded text-sm text-white">
            {isStreaming ? (isPaused ? <Pause size={16} /> : <Play size={16} />) : <Square size={16} />}
            <span>
              {isStreaming ? (isPaused ? 'PAUSED' : 'LIVE INFERENCE') : 'STANDBY'}
            </span>
          </div>
          <div className="absolute top-4 right-4 z-10 bg-black/80 px-3 py-1 rounded text-sm text-white font-mono border border-white/10">
            {fps} FPS
          </div>
          
          <div className="flex-1 flex items-center justify-center p-4">
            <canvas 
              ref={canvasRef} 
              width={1280} 
              height={720}
              className="w-full h-full object-contain max-h-full rounded bg-black"
            />
          </div>
        </section>

        <aside className="flex-[1] flex flex-col bg-black rounded-lg overflow-hidden border border-white/5">
          <div className="bg-black p-3 flex items-center gap-2 border-b border-white/10">
            <Terminal size={18} className="text-white" />
            <h2 className="text-sm font-bold text-white uppercase tracking-wider">AI Telemetry</h2>
          </div>
          <div className="flex-1 p-4 overflow-y-auto text-xs flex flex-col gap-1">
            {logs.map((entry, i) => (
              <div key={i} className="font-mono" style={{ color: LOG_COLORS[entry.level] }}>
                <span style={{ opacity: 0.5 }}>{`>`} </span>
                {entry.level !== 'INFO' && <span className="font-bold">[{entry.level}] </span>}
                {entry.msg}
              </div>
            ))}
          </div>
        </aside>
      </main>
    </div>
  );
}
