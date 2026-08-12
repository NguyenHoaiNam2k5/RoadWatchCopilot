import './AnalysisPanel.css';

interface AnalysisPanelProps {
  speed: number;
  setSpeed: (val: number) => void;
  volume: number;
  setVolume: (val: number) => void;
  activeSource: string;
  setActiveSource: (val: 'camera' | 'file') => void;
  detailLevel: string;
  setDetailLevel: (val: 'short' | 'detailed') => void;
}

export function AnalysisPanel({
  speed, setSpeed,
  volume, setVolume,
  activeSource, setActiveSource,
  detailLevel, setDetailLevel
}: AnalysisPanelProps) {
  return (
    <section className="analysis-panel custom-scrollbar">
      {/* Video Mini-map / Original */}
      <div className="panel-card">
        <h3 className="label-caps panel-card-title">
          <span className="material-symbols-outlined icon-sm">preview</span>
          Video Gốc
        </h3>
        <div className="raw-video-container">
          <img 
            className="raw-video-feed" 
            alt="Raw Video" 
            src="https://lh3.googleusercontent.com/aida-public/AB6AXuAsa_ck12Kxz6hhTks-vDaYpWziw23zgdru_neVqDluN6uIG4Fj-Q8UOF4i2jB3-BngSBCDyiXbC2gRKZ8PaMHMsHl8un8xxAQw6xdMJ3W_9xfN3ChlSf9WZPzXMbsDzOenIR6CBl6PP3SkhYuUgJk5ou6_5GwdvCSBeyOJtwdL2HbadoRKfO7f2On3EhIuSUmkJJgYXjTRhHeeMq6Bs4MaZc_hPmmc73e97aptCCiAy3URjwsc1aHxNQ" 
          />
          <div className="raw-video-overlay">
            <span className="material-symbols-outlined icon-large">open_in_full</span>
          </div>
        </div>
      </div>

      {/* Source Selection */}
      <div className="panel-card">
        <h3 className="label-caps panel-card-title">
          <span className="material-symbols-outlined icon-sm">input</span>
          Nguồn Phân Tích
        </h3>
        <div className="button-group">
          <button 
            onClick={() => setActiveSource('camera')}
            className={`source-btn telemetry-data ${activeSource === 'camera' ? 'active glow' : ''}`}
          >
            <span className="material-symbols-outlined icon-md">camera</span>
            Camera
          </button>
          <div className={`source-btn file-input-wrapper telemetry-data ${activeSource === 'file' ? 'active glow' : ''}`}>
            <span className="material-symbols-outlined icon-md shrink-0">folder_open</span>
            <span className="truncate">Chọn Video</span>
            <input 
              className="hidden-file-input" 
              type="file" 
              onChange={(e) => {
                if (e.target.files && e.target.files.length > 0) {
                  setActiveSource('file');
                }
              }} 
            />
          </div>
        </div>
      </div>

      {/* Preferences */}
      <div className="panel-card">
        <h3 className="label-caps panel-card-title">
          <span className="material-symbols-outlined icon-sm">notifications_active</span>
          Cài đặt cảnh báo
        </h3>
        
        <div className="preference-row">
          <div className="preference-header">
            <span>Âm lượng (Volume)</span>
            <span className="telemetry-data primary-text">{volume}%</span>
          </div>
          <input 
            className="range-slider" 
            max="100" min="0" type="range" 
            value={volume}
            onChange={(e) => setVolume(Number(e.target.value))}
          />
        </div>
        
        <div className="preference-row">
          <span className="preference-label">Độ chi tiết</span>
          <div className="grid-2-cols">
            <button 
              onClick={() => setDetailLevel('short')}
              className={`toggle-btn ${detailLevel === 'short' ? 'active' : ''}`}
            >
              Ngắn gọn
            </button>
            <button 
              onClick={() => setDetailLevel('detailed')}
              className={`toggle-btn ${detailLevel === 'detailed' ? 'active' : ''}`}
            >
              Chi tiết
            </button>
          </div>
        </div>
      </div>

      {/* Simulator Controls */}
      <div className="panel-card simulator-card">
        <h3 className="label-caps panel-card-title">
          <span className="material-symbols-outlined icon-sm">joystick</span>
          Mô Phỏng (Simulator)
        </h3>
        
        <div className="turn-signal-container">
          <span className="control-label">Xi nhan</span>
          <div className="turn-signal-buttons">
            <button className="signal-btn">
              <span className="material-symbols-outlined icon-xl">chevron_left</span>
            </button>
            <button className="signal-btn">
              <span className="material-symbols-outlined icon-xl">chevron_right</span>
            </button>
          </div>
        </div>
        
        <div className="speed-control-container">
          <div className="speed-control-box">
            <span className="control-label">Tốc độ (Km/h)</span>
            <span className="telemetry-data speed-display primary-text">{speed.toFixed(1)}</span>
            <input 
              className="range-slider mt-8" 
              max="200" min="0" step="0.1" type="range" 
              value={speed}
              onChange={(e) => setSpeed(Number(e.target.value))}
            />
          </div>
        </div>
      </div>
    </section>
  );
}
