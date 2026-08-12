import { useState } from 'react';
import { Header } from './components/Header';
import { VideoSection } from './components/VideoSection';
import { AnalysisPanel } from './components/AnalysisPanel';
import './App.css';

function App() {
  const [speed, setSpeed] = useState(85.4);
  const [volume, setVolume] = useState(75);
  const [activeSource, setActiveSource] = useState<'camera' | 'file'>('camera');
  const [detailLevel, setDetailLevel] = useState<'short' | 'detailed'>('short');

  return (
    <div className="app-container">
      <Header />

      {/* Main Layout */}
      <div className="main-layout">
        <main className="app-main">
          
          <VideoSection speed={speed} />

          <AnalysisPanel 
            speed={speed} 
            setSpeed={setSpeed}
            volume={volume}
            setVolume={setVolume}
            activeSource={activeSource}
            setActiveSource={setActiveSource}
            detailLevel={detailLevel}
            setDetailLevel={setDetailLevel}
          />
          
        </main>
      </div>
    </div>
  );
}

export default App;
