/**
 * Hình minh hoạ: sơ đồ kiến trúc và đồ thị.
 *
 * Số liệu lấy nguyên từ artifact thật trong repo, không làm tròn cho đẹp:
 *  - cấu hình đang chạy: web_demo/configs/runtime.json
 *  - hồ sơ model và kết quả cổng kiểm định: web_demo/configs/model_registry.json
 * Chỉ dùng số của hệ ĐANG CHẠY. Số của dòng nghiên cứu yolo26s cố ý không đưa
 * vào đây để tránh đánh tráo ứng viên thành bản triển khai.
 * Sơ đồ bám đúng docs/ARCHITECTURE.md.
 *
 * Quy ước màu: độ lớn chỉ dùng MỘT tông (signal). Giá trị thứ hai của cùng một
 * phép đo (p95) mã hoá bằng VỊ TRÍ — vạch đánh dấu — chứ không bằng sắc độ thứ
 * hai, vì hai sắc độ đủ gần để phân biệt sẽ không đạt ngưỡng tương phản.
 * Đỏ là màu trạng thái (ngưỡng/khẩn cấp), không bao giờ dùng làm series.
 */

const MONO = "font-mono text-[11px] tracking-[0.08em]";

/* ------------------------------------------------------- sơ đồ kiến trúc --- */

type LayerProps = { y: number; h: number; n: string; title: string; sub: string };

function LayerBox({ y, h, n, title, sub }: LayerProps) {
  return (
    <g>
      <rect x={40} y={y} width={820} height={h} rx={10}
        fill="var(--surface-2)" stroke="var(--surface-3)" />
      <text x={62} y={y + 26} className={MONO} fill="var(--text-low)">TẦNG {n}</text>
      <text x={62} y={y + 50} fontSize={19} fontWeight={700} fill="var(--text-hi)">{title}</text>
      <text x={62} y={y + 72} fontSize={14} fill="var(--text-mid)">{sub}</text>
    </g>
  );
}

function Flow({ y, label }: { y: number; label: string }) {
  return (
    <g>
      <path d={`M450 ${y} L450 ${y + 30}`} stroke="var(--signal)" strokeWidth={2}
        markerEnd="url(#arrow)" />
      <text x={466} y={y + 20} className={MONO} fill="var(--text-low)">{label}</text>
    </g>
  );
}

export function ArchitectureDiagram() {
  return (
    <svg viewBox="0 0 900 730" className="h-auto w-full" role="img"
      aria-label="Sơ đồ bốn tầng: nhận thức, động học, ma trận quyết định, SLM bất đồng bộ">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6"
          markerHeight="6" orient="auto-start-reverse">
          <path d="M0 0 L10 5 L0 10 z" fill="var(--signal)" />
        </marker>
        <marker id="arrowRed" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6"
          markerHeight="6" orient="auto-start-reverse">
          <path d="M0 0 L10 5 L0 10 z" fill="var(--state-alert)" />
        </marker>
        <marker id="arrowDim" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6"
          markerHeight="6" orient="auto-start-reverse">
          <path d="M0 0 L10 5 L0 10 z" fill="var(--text-low)" />
        </marker>
      </defs>

      {/* nguồn vào */}
      <rect x={330} y={6} width={240} height={34} rx={17}
        fill="var(--surface-0)" stroke="var(--surface-3)" />
      <text x={450} y={28} textAnchor="middle" className={MONO} fill="var(--text-mid)">
        CAMERA · 30 FPS
      </text>
      <Flow y={40} label="" />

      {/* Tầng 1 */}
      <LayerBox y={78} h={150} n="1" title="Perception · các mô hình rời"
        sub="Bốn ONNX độc lập, chạy so le theo chu kỳ khung — chưa hợp nhất backbone" />
      {[
        ["yolo11n · vật thể · 1/1", 62],
        ["yolop · làn · 1/2", 336],
        ["detector_v2 + digits · 1/5", 610],
      ].map(([t, x]) => (
        <g key={t as string}>
          <rect x={x as number} y={164} width={228} height={44} rx={7}
            fill="var(--surface-0)" stroke="var(--signal)" strokeOpacity={0.45} />
          <text x={(x as number) + 114} y={191} textAnchor="middle" fontSize={13}
            fill="var(--text-hi)">{t}</text>
        </g>
      ))}
      <Flow y={228} label="hộp bao · đường cong làn · nhãn biển báo" />

      {/* Tầng 2 */}
      <LayerBox y={266} h={92} n="2" title="Kinematics Engine"
        sub="CPU C++ · ByteTrack · TTC · phát hiện tạt đầu" />
      <Flow y={358} label="ID xe · khoảng cách pinhole · TTC · cờ tạt đầu" />

      {/* Tầng 3 */}
      <LayerBox y={396} h={118} n="3" title="Priority & Decision Matrix"
        sub="Rule-based · phản xạ cứng, không phụ thuộc suy luận AI" />
      <rect x={470} y={450} width={368} height={46} rx={7}
        fill="var(--surface-0)" stroke="var(--state-alert)" />
      <text x={654} y={470} textAnchor="middle" fontSize={13} fontWeight={700}
        fill="var(--state-alert)">FCW · TTC &lt; 1.0s → BÍP 0ms</text>
      <text x={654} y={487} textAnchor="middle" className={MONO} fill="var(--text-mid)">
        PHÁT CỜ MUTE, CHẶN TẦNG 4
      </text>
      <Flow y={514} label="gói JSON ngữ cảnh" />

      {/* Tầng 4 */}
      <LayerBox y={552} h={100} n="4" title="Asynchronous SLM"
        sub="Luồng nền 1–2s · không chặn 30 FPS của Tầng 1 và 2" />

      {/* phản hồi ngưỡng động về Tầng 3 */}
      <path d="M40 602 L20 602 L20 456 L40 456" fill="none" stroke="var(--text-low)"
        strokeWidth={1.6} strokeDasharray="5 4" markerEnd="url(#arrowDim)" />
      <text x={12} y={529} className={MONO} fill="var(--text-low)"
        transform="rotate(-90 12 529)" textAnchor="middle">NGƯỠNG TTC ĐỘNG</text>

      {/* ra loa — ô loa canh tâm 450 để trùng trục dòng chảy chính;
          mũi tên xanh cắm vào cạnh trên, mũi tên đỏ cắm vào cạnh phải */}
      <path d="M838 496 L878 496 L878 694 L583 694" fill="none"
        stroke="var(--state-alert)" strokeWidth={2} markerEnd="url(#arrowRed)" />
      <path d="M450 652 L450 670" fill="none" stroke="var(--signal)"
        strokeWidth={2} markerEnd="url(#arrow)" />
      <rect x={325} y={676} width={250} height={36} rx={18}
        fill="var(--surface-0)" stroke="var(--surface-3)" />
      <text x={450} y={699} textAnchor="middle" className={MONO} fill="var(--text-mid)">
        LOA · BÍP + TTS VIỆT
      </text>
    </svg>
  );
}

/* ------------------------------------------------------------- đồ thị ----- */

/** Bộ model thực sự được nạp — thông tin định danh, nên trình bày dạng danh sách. */
const STACK = [
  ["Vật thể đường phố", "yolo11n.onnx", "baseline COCO, 6 lớp người dùng đường"],
  ["Làn + vùng chạy được", "YOLOP + twinlitenetplus_medium.onnx", "vùng chạy được cập nhật mỗi 4 khung"],
  ["Biển báo", "roadwatch_detector_v2.onnx", "kèm bộ đọc số tốc độ riêng"],
  ["Giọng nói", "vi_VN-vais1000-medium.onnx", "Piper, chạy tại chỗ"],
];

export function ActiveStack() {
  return (
    <ul className="m-0 list-none border-t border-border p-0">
      {STACK.map(([role, file, note]) => (
        <li key={file}
          className="grid grid-cols-1 gap-1 border-b border-border py-4 md:grid-cols-[clamp(9rem,13vw,15rem)_1fr_1fr] md:items-baseline md:gap-x-8">
          <span className="text-[clamp(0.95rem,1.05vw,1.35rem)]">{role}</span>
          <code className="font-mono text-[clamp(0.6875rem,0.62vw,0.9rem)] text-signal">{file}</code>
          <span className="font-mono text-[clamp(0.6875rem,0.62vw,0.9rem)] text-text-low">{note}</span>
        </li>
      ))}
    </ul>
  );
}

/** Kết quả cổng kiểm định. Đỏ là TRẠNG THÁI trượt, luôn kèm nhãn chữ. */
const GATES = [
  { name: "Biển báo phase 2", metric: 0.9874, pass: true, note: "được duyệt · đang chạy" },
  { name: "Vật thể v1.1", metric: 0.5124, pass: false, note: "trượt cổng recall theo mốc thời gian" },
  { name: "Vật thể v2", metric: 0.4876, pass: false, note: "trượt cổng tĩnh và cổng sự kiện" },
];

export function GateChart() {
  const W = 760, left = 210, rowH = 60, H = GATES.length * rowH + 16;
  const sx = (v: number) => left + v * (W - left - 210);
  return (
    <figure className="m-0">
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img"
        aria-label="mAP@50 của từng ứng viên model và kết quả cổng kiểm định">
        <line x1={left} y1={4} x2={left} y2={H - 12} stroke="var(--surface-3)" strokeWidth={1} />
        {GATES.map((g, i) => {
          const y = 8 + i * rowH;
          const c = g.pass ? "var(--signal)" : "var(--state-alert)";
          return (
            <g key={g.name}>
              <text x={0} y={y + 20} fontSize={13} fill="var(--text-hi)">{g.name}</text>
              <text x={0} y={y + 38} className={MONO} fill={c}>
                {g.pass ? "✓ DUYỆT" : "✕ TRƯỢT"}
              </text>
              <rect x={left} y={y + 8} width={Math.max(2, sx(g.metric) - left)} height={20}
                rx={4} fill={c} fillOpacity={g.pass ? 1 : 0.35} />
              <text x={sx(g.metric) + 10} y={y + 23} className={MONO} fill="var(--text-mid)">
                mAP@50 {g.metric.toFixed(3)}
              </text>
              <text x={left} y={y + 44} className={MONO} fill="var(--text-low)">{g.note}</text>
            </g>
          );
        })}
      </svg>
      <figcaption className="mt-3 font-mono text-[clamp(0.6875rem,0.62vw,0.9rem)] leading-relaxed text-text-low">
        Chỉ nhánh biển báo qua được cổng. Vật thể đường phố vì vậy vẫn chạy bằng
        baseline COCO nguyên bản, không phải model tự huấn luyện. Nguồn:{" "}
        <code>web_demo/configs/model_registry.json</code>.
      </figcaption>
    </figure>
  );
}

/** Độ chính xác của phần ĐANG CHẠY — nhánh biển báo. */
const SHIPPING = [
  ["Bộ dò biển · mAP@50", 0.98741],
  ["Bộ dò biển · mAP@50-95", 0.83217],
  ["Bộ đọc số tốc độ · top-1", 0.98254],
];

export function ShippingAccuracy() {
  const W = 760, left = 260, rowH = 34, H = SHIPPING.length * rowH + 12;
  const sx = (v: number) => left + v * (W - left - 90);
  return (
    <figure className="m-0">
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img"
        aria-label="Độ chính xác của nhánh biển báo đang chạy">
        <line x1={left} y1={4} x2={left} y2={H - 8} stroke="var(--surface-3)" strokeWidth={1} />
        {SHIPPING.map(([label, v], i) => {
          const y = 8 + i * rowH;
          return (
            <g key={label as string}>
              <text x={0} y={y + 15} fontSize={13} fill="var(--text-hi)">{label}</text>
              <rect x={left} y={y} width={Math.max(2, sx(v as number) - left)} height={20}
                rx={4} fill="var(--signal)" />
              <text x={sx(v as number) + 10} y={y + 15} className={MONO} fill="var(--text-mid)">
                {(v as number).toFixed(3)}
              </text>
            </g>
          );
        })}
      </svg>
      <figcaption className="mt-3 font-mono text-[clamp(0.6875rem,0.62vw,0.9rem)] leading-relaxed text-text-low">
        Đo trên tập val nội bộ của nhánh biển báo, chưa phải điều kiện triển khai.
        Nguồn: <code>web_demo/configs/model_registry.json</code>.
      </figcaption>
    </figure>
  );
}

/* --------------------------------------------------------- dải ảnh ------- */

type BandProps = {
  src: string;
  alt: string;
  /** Nền dải — đặt bằng màu trội ở mép ảnh để không thấy đường ráp. */
  bg: string;
  /** Vị trí cắt, đẩy chủ thể sang phía đối diện với khối chữ. */
  position?: string;
  children: React.ReactNode;
};

/**
 * Dải ảnh tràn viền, chữ đè lên qua lớp scrim.
 *
 * Ba thứ khiến ảnh trông như một phần của trang chứ không phải bị dán vào:
 *  1. nền section trùng màu trội ở mép ảnh — không còn cạnh hình chữ nhật
 *  2. ảnh tràn hết chiều ngang, không viền, không bo góc
 *  3. scrim chuyển dần từ nền sang trong suốt, nên chữ nằm trên vùng đã tối
 *     mà mắt không đọc ra một lớp phủ riêng
 */
export function MediaBand({ src, alt, bg, position = "center", children }: BandProps) {
  return (
    <section className="relative isolate overflow-hidden" style={{ background: bg }}>
      <img
        src={src}
        alt={alt}
        loading="lazy"
        className="absolute inset-0 size-full object-cover"
        style={{ objectPosition: position }}
      />
      <div
        className="absolute inset-0"
        style={{
          background:
            `linear-gradient(100deg, ${bg} 0%, color-mix(in oklab, ${bg} 88%, transparent) 34%, ` +
            `color-mix(in oklab, ${bg} 30%, transparent) 62%, transparent 86%)`,
        }}
      />
      <div className="relative px-[clamp(1.5rem,3.2vw,5.5rem)] py-[clamp(5rem,11vw,13rem)]">
        {children}
      </div>
    </section>
  );
}
