import './VideoSection.css';

interface VideoSectionProps {
  speed: number;
}

export function VideoSection({ speed }: VideoSectionProps) {
  return (
    <section className="video-section">
      <div className="video-background">
        <img 
          className="main-video-feed" 
          alt="Main Feed" 
          src="https://lh3.googleusercontent.com/aida-public/AB6AXuAAy1pYFYDFResaNXe_zalQam5Z7-Os1n1raekRIU1y_3EYuUGoVb6r11L_lUu4zEq9LxkqGZqkHwSSNTD2vk4i-uklyd3PISkrjQNh_ttFEr-n9ySHnnq6akzc98B8OFOvi2cKAWTu0-blR2pPTulr6EKSsko5baZDngfsbiSFHXhlQBd-iNntv7mppNLJmHcIHmepuFGEUr-bOshEoduQrHcZv-cYHPKKOD9qZxndXUCPrwLfacO14A" 
        />
        <div className="hud-overlay-gradient"></div>
      </div>
      
      {/* HUD Elements */}
      <div className="hud-elements-container">
        <div className="glass-panel telemetry-hud">
          <div className="hud-row speed-row">
            <span className="material-symbols-outlined icon-sm">speed</span>
            <span className="telemetry-data">{speed.toFixed(1)} KM/H</span>
          </div>
          <div className="hud-row lane-row">
            <span className="material-symbols-outlined icon-sm">route</span>
            <span className="telemetry-data">LANE KEEP ON</span>
          </div>
        </div>
        <div className="glass-panel alert-hud alert-pulse">
          <div className="hud-row alert-row">
            <span className="material-symbols-outlined icon-sm">warning</span>
            <span className="label-caps">PROXIMITY ALERT</span>
          </div>
        </div>
      </div>
      
      {/* Center Crosshair/Focus */}
      <div className="crosshair-container">
        <div className="crosshair">
          <div className="crosshair-dot"></div>
          <div className="crosshair-line top"></div>
          <div className="crosshair-line bottom"></div>
          <div className="crosshair-line left"></div>
          <div className="crosshair-line right"></div>
        </div>
      </div>
    </section>
  );
}
