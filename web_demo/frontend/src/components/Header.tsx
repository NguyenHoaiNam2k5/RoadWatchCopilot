import './Header.css';

export function Header() {
  return (
    <header className="app-header">
      <div className="header-left">
        <span className="brand-logo headline-lg">RoadWatch Copilot</span>
        <nav className="header-nav">
          <a href="#">Dashboard</a>
          <a href="#">Lịch sử</a>
          <a href="#">Hiệu chỉnh</a>
          <a href="#">Cài đặt</a>
        </nav>
      </div>
      <div className="header-right">
        <button className="icon-btn">
          <span className="material-symbols-outlined fill-icon">notifications</span>
        </button>
        <button className="icon-btn">
          <span className="material-symbols-outlined fill-icon">account_circle</span>
        </button>
      </div>
    </header>
  );
}
