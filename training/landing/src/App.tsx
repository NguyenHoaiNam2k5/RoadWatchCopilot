import { useRef } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";
import AdasHero from "@/components/AdasHero";
import FullscreenToggle from "@/components/FullscreenToggle";

gsap.registerPlugin(useGSAP);

const REPO = "https://github.com/AI20K-Build-Phase-Cohort-3/P-162";
const CONFIGURED_DEMO_URL = import.meta.env.VITE_DEMO_URL?.trim();
const DEMO_URL = CONFIGURED_DEMO_URL || "#evidence";
const HAS_TECHNICAL_DEMO = Boolean(CONFIGURED_DEMO_URL);

const NAV_ITEMS = [
  ["Năng lực", "#capabilities"],
  ["Giọng nói", "#voice"],
  ["Bằng chứng", "#evidence"],
  ["An toàn", "#safety"],
  ["Hỏi đáp", "#faq"],
];

/** Vì sao làm — ba sức ép cụ thể, không phải khẩu hiệu. */
const PRESSURES = [
  {
    id: "traffic",
    tag: "GIAO THÔNG HỖN HỢP",
    body: "Xe máy len giữa dòng, người băng ngang ngoài vạch, xe tạt đầu từ cả hai bên. RoadWatch ưu tiên đúng những tình huống thường gặp trong giao thông hỗn hợp tại Việt Nam.",
  },
  {
    id: "fatigue",
    tag: "MỆT MỎI VÌ CẢNH BÁO",
    body: "Một tiếng bíp không cho biết chuyện gì đang xảy ra ở đâu. Tài xế phải liếc màn hình để hiểu, và khi bíp quá nhiều lần vô cớ thì họ bắt đầu bỏ qua cả những lần đúng.",
  },
  {
    id: "offline",
    tag: "KHÔNG TRÔNG CHỜ VÀO SÓNG",
    body: "Cảnh báo va chạm không được phép phụ thuộc vào chất lượng mạng. Toàn bộ đường ra quyết định của RoadWatch chạy tại chỗ; đám mây chỉ dùng để phát lại và đánh giá.",
  },
];

const CAPABILITIES = [
  {
    id: "lane",
    index: "01",
    tag: "LANE & DRIVABLE AREA",
    title: "Hiểu cấu trúc làn",
    body: "Dò vạch làn và vùng chạy được theo từng khung hình, làm mượt độ lệch theo thời gian rồi chỉ phát LDW khi bằng chứng ổn định. Khi chất lượng làn xuống thấp, cảnh báo tự khoá thay vì đoán bừa.",
  },
  {
    id: "range",
    index: "02",
    tag: "DETECTION & TRACKING",
    title: "Nhận diện và theo dõi tương đối",
    body: "Mỗi đối tượng trong tầm nhìn được đóng khung, gán track ID và theo dõi qua nhiều khung hình. Khi hộp bao phóng nhanh, quỹ đạo xung đột và bằng chứng thời gian đủ mạnh, hệ thống mới nâng mức cảnh báo. Đây là ước tính theo ảnh, không phải phép đo mét.",
  },
  {
    id: "predict",
    index: "03",
    tag: "MOTION & VRU",
    title: "Theo dõi xu hướng, ưu tiên người dễ tổn thương",
    body: "Cảnh báo gắn với chuyển động có xung đột chứ không gắn với sự tồn tại. Người đứng trên lề chỉ được bám; chỉ khi vector chuyển động cắt vào ego path thì mức độ mới lên đỏ. Xe làn bên được theo dõi trước khi chạm vạch để nhận biết cut-in.",
  },
  {
    id: "sign",
    index: "04",
    tag: "TRAFFIC SIGN",
    title: "Đọc biển báo Việt Nam",
    body: "Một model tìm biển, một model đọc con số tốc độ — tách đôi vì biển nhỏ cần độ phân giải khác với việc nhận dạng chữ số. Khi hai biển tốc độ không gắn được vào làn của mình, hệ thống nói rõ là chưa chắc thay vì chọn đại một giới hạn.",
  },
];

/** Catalog vNext — banner và loa cùng dùng canonical message. */
const ALERTS = [
  { event: "Va chạm phía trước · nguy cấp", line: "Cảnh báo va chạm", channel: "BÍP KHẨN + GIỌNG NÓI", mode: "voice", danger: true },
  { event: "Người đi bộ cắt vào quỹ đạo", line: "Người đi bộ phía trước; giảm tốc độ.", channel: "GIỌNG NÓI", mode: "voice", danger: true },
  { event: "Xe nhập làn từ bên phải", line: "Ô tô nhập làn từ bên phải. Hãy chú ý.", channel: "GIỌNG NÓI", mode: "voice", danger: false },
  { event: "Cắt ngang trước mũi xe", line: "Xe máy cắt ngang từ bên trái.", channel: "GIỌNG NÓI", mode: "voice", danger: false },
  { event: "Xe trước giảm tốc nhanh", line: "Ô tô phía trước đang giảm tốc. Hãy chú ý.", channel: "GIỌNG NÓI", mode: "voice", danger: false },
  { event: "Lệch làn đã xác nhận", line: "Cảnh báo lệch làn bên trái.", channel: "GIỌNG NÓI", mode: "voice", danger: false },
  { event: "Biển giới hạn tốc độ đã gắn làn", line: "Giới hạn 80 ki-lô-mét/giờ phía trước.", channel: "GIỌNG NÓI", mode: "voice", danger: false },
  { event: "Biển cấm đi vào chưa rõ hướng", line: "Biển cấm đi vào; kiểm tra hướng.", channel: "HUD · CHỜ XÁC NHẬN HƯỚNG", mode: "conditional", danger: false },
  { event: "Nhiều biển tốc độ, chưa gắn được làn", line: "Nhiều biển giới hạn tốc độ; xem làn mình.", channel: "HUD · KHÔNG ĐỌC SỐ", mode: "hud", danger: false },
];

const PIPELINE = [
  { step: "01", name: "Khung hình", body: "Video dashcam hoặc camera trước, giải mã và chuẩn hoá." },
  { step: "02", name: "Nhận thức", body: "Ba nhánh chuyên biệt: vật thể đường phố, biển báo, làn và vùng chạy được." },
  { step: "03", name: "Bằng chứng thời gian", body: "Track ID, lịch sử hộp bao, vote lớp, tốc độ giãn nở và vận tốc ngang." },
  { step: "04", name: "Đánh giá rủi ro", body: "Va chạm trước, người dễ tổn thương, tạt đầu, cắt ngang, lệch làn, biển báo." },
  { step: "05", name: "Alert Governor", body: "Xếp hạng mức độ, chờ đủ khung xác nhận, chống trùng, cooldown, một câu tại một thời điểm." },
  { step: "06", name: "Đầu ra", body: "Banner HUD, câu nói tiếng Việt, và gói bằng chứng để kỹ sư truy ngược." },
];

const STATUS = [
  {
    label: "MỨC SẴN SÀNG",
    value: "R0 · TECHNICAL PoC",
    body: "Demo nghiên cứu có bằng chứng; chưa được chứng nhận cho xe thật.",
  },
  {
    label: "LÕI CẢNH BÁO",
    value: "OFFLINE · EDGE-FIRST",
    body: "Perception, rule engine và Piper không cần cloud trong đường cảnh báo.",
  },
  {
    label: "BASELINE ĐANG DÙNG",
    value: "YOLO11n · YOLOP",
    body: "Biển báo Phase 2 và Piper Việt; model mới chỉ thay khi vượt safety gate.",
  },
  {
    label: "RANH GIỚI",
    value: "WARNING-ONLY",
    body: "Không gửi lệnh phanh, ga, vô lăng hay ghi dữ liệu lên ECU.",
  },
];

const METRICS = [
  {
    id: "promotion",
    tag: "OBJECT PROMOTION · LOCKED EVENT REGRESSION",
    rows: [
      ["Event recall baseline", "0.800"],
      ["V3 Full candidate", "0.600"],
      ["FAR baseline", "3.08/phút"],
      ["FAR candidate", "3.85/phút"],
    ],
    note: "Candidate bị loại; YOLO11n tiếp tục là baseline. mAP tăng không đủ để thay model.",
  },
  {
    id: "sign",
    tag: "BIỂN BÁO VIỆT NAM · PHASE 2 ĐÃ PROMOTE",
    rows: [
      ["Precision", "0.9585"],
      ["Recall", "0.9665"],
      ["mAP@50", "0.9874"],
      ["Speed top-1", "0.9825"],
    ],
    note: "Detector và bộ đọc số tốc độ được đánh giá riêng; arbitration vẫn chặn biển mâu thuẫn.",
  },
  {
    id: "cloud",
    tag: "PUBLIC REPLAY · CLOUD RUN CPU · WARM ACCEPTANCE",
    rows: [
      ["E2E P50", "56.26 ms"],
      ["E2E P95", "77.23 ms"],
      ["Khung đã xử lý", "57 / 15 giây"],
      ["Runtime", "ONNX · CPU"],
    ],
    note: "Đây là mặt phát lại/đánh giá trên cloud, không phải benchmark Jetson hay xe thật.",
  },
  {
    id: "tts",
    tag: "GIỌNG NÓI · PIPER TIẾNG VIỆT · CPU",
    rows: [
      ["Tổng hợp P50", "110 ms"],
      ["Tổng hợp P95", "158 ms"],
      ["Câu đã cache", "≈ 0 ms"],
      ["Câu canonical", "149/149"],
    ],
    note: "Chạy ngoại tuyến. Ứng viên giọng tự nhiên hơn đang chờ hội đồng nghe.",
  },
];

const AUDIENCES = [
  {
    tag: "TÀI XẾ",
    title: "Nhận đúng một câu, đúng thời điểm",
    body: "HUD tối giản và cảnh báo tiếng Việt nêu đối tượng, hướng và hành động; tình huống an toàn không bị đọc lặp.",
  },
  {
    tag: "KỸ SƯ ADAS",
    title: "Truy ngược từ cảnh báo tới khung hình",
    body: "Dashboard hiển thị track, risk proxy, latency, lifecycle audio và suppression reason để chẩn đoán có bằng chứng.",
  },
  {
    tag: "HỘI ĐỒNG / ĐỐI TÁC",
    title: "Xem được cả năng lực lẫn giới hạn",
    body: "Bản web phát lại video, báo rõ model active/candidate và không đánh tráo demo cloud thành bằng chứng an toàn trên xe.",
  },
];

const FAQS = [
  {
    q: "RoadWatch có tự phanh hoặc đánh lái không?",
    a: "Không. Sản phẩm chỉ nhận thức và cảnh báo; không có lệnh điều khiển ga, phanh, vô lăng hay ECU.",
  },
  {
    q: "Mất Internet thì còn cảnh báo không?",
    a: "Có trong profile edge/local: model ONNX, Risk Engine, Alert Governor và Piper đều chạy tại chỗ. Cloud chỉ phục vụ phát lại, chấm điểm và demo.",
  },
  {
    q: "Các con số khoảng cách và TTC có phải đo thật không?",
    a: "Chưa. Khi chưa calibration camera và telemetry tin cậy, RoadWatch chỉ dùng image-space proxy như hộp bao phóng to và quỹ đạo xung đột; UI phải ghi rõ đây là ước tính.",
  },
  {
    q: "Vì sao hệ thống thấy vật thể nhưng vẫn im lặng?",
    a: "Phát hiện không đồng nghĩa với nguy hiểm. RoadWatch chờ bằng chứng qua nhiều frame, kiểm tra quỹ đạo/làn, chống trùng và cooldown để giảm alert fatigue.",
  },
  {
    q: "Sản phẩm đã sẵn sàng cho xe thật chưa?",
    a: "Chưa. RoadWatch hiện ở mức R0/Technical PoC. Jetson Orin vật lý, camera/CAN OEM, calibration, closed-course và safety review vẫn là các gate bắt buộc.",
  },
];

const PLANES = [
  {
    id: "edge",
    tag: "BIÊN · NGOẠI TUYẾN",
    title: "Đường cảnh báo được thiết kế để chạy tại chỗ",
    body: "ONNX Runtime với nhiều execution provider: CPU, DirectML trên laptop AMD, CUDA/TensorRT trên máy NVIDIA, hướng tới ARM64 cho Jetson Orin. Mất mạng không làm mất cảnh báo.",
  },
  {
    id: "hmi",
    tag: "HMI TRÊN XE",
    title: "Mô phỏng giao diện màn hình xe",
    body: "Ứng dụng Android Automotive phát lại và mô phỏng hợp đồng dữ liệu xe ở chế độ chỉ đọc. Chưa nối Camera HAL hay API của hãng — phần đó cần quyền OEM.",
  },
  {
    id: "cloud",
    tag: "MẶT ĐÁNH GIÁ",
    title: "Phát lại và chấm điểm",
    body: "Bản web công khai để tải video, phát lại, chấm nhãn và chạy hồi quy. Cố ý nằm ngoài đường cảnh báo, nên đám mây không bao giờ là điểm chết của an toàn.",
  },
];

const BOUNDARIES = [
  "Không gửi lệnh tới phanh, chân ga, vô lăng hay bất kỳ ECU nào.",
  "Không ghi lên CAN/OBD; adapter trong tương lai cũng chỉ đọc.",
  "Không dùng mô hình ngôn ngữ để phát cảnh báo nguy cấp hay đổi ngưỡng khi đang chạy.",
  "Không công bố TTC theo giây tuyệt đối khi chưa hiệu chỉnh camera và chưa có tốc độ xe tin cậy.",
  "Một khung hình đơn lẻ không đủ để phát cảnh báo.",
  "Chất lượng làn xuống thấp thì khoá cảnh báo lệch làn thay vì đoán.",
];

/** Lề ngang và nhịp dọc co theo bề rộng màn, để trang lấp đầy mọi kích thước. */
const PAD = "px-[clamp(1.5rem,3.2vw,5.5rem)]";
const MICRO = "text-[clamp(0.6875rem,0.62vw,0.9rem)]";
const H2 = "text-[clamp(1.75rem,3.3vw,4.5rem)] font-bold leading-[1.02] tracking-[-0.025em]";
const BODY = "text-[clamp(1rem,1.22vw,1.85rem)] font-light leading-relaxed text-text-mid";
const SECTION = "py-[clamp(3.5rem,5.5vw,9rem)]";

export default function App() {
  const rootRef = useRef<HTMLElement>(null);

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(
        {
          reduced: "(prefers-reduced-motion: reduce)",
          full: "(prefers-reduced-motion: no-preference)",
        },
        (self) => {
          const targets = gsap.utils.toArray<HTMLElement>("[data-reveal]");
          // Giảm chuyển động: hiện thẳng, không nạp cả ScrollTrigger.
          if (self.conditions!.reduced) {
            gsap.set(targets, { opacity: 1, y: 0 });
            return;
          }
          gsap.registerPlugin(ScrollTrigger);
          // opacity + transform: không chạm layout nên không sinh CLS.
          gsap.set(targets, { opacity: 0, y: 26 });
          ScrollTrigger.batch(targets, {
            start: "top 86%",
            once: true,
            onEnter: (batch) =>
              gsap.to(batch, {
                opacity: 1,
                y: 0,
                duration: 0.7,
                ease: "power2.out",
                stagger: 0.1,
                overwrite: true,
              }),
          });
        },
      );
      return () => mm.kill();
    },
    { scope: rootRef },
  );

  return (
    <main ref={rootRef} className="min-h-screen bg-background text-foreground">
      {/* ==================== HERO ==================== */}
      <section
        id="hero"
        className="relative flex h-screen w-full flex-col overflow-hidden"
      >
        <AdasHero />

        <header className={`relative z-20 flex items-center justify-between gap-8 pr-[clamp(5rem,7vw,8rem)] ${PAD} pt-[clamp(1.5rem,2.4vw,3rem)]`}>
          <a href="#hero" className="shrink-0 text-[clamp(1.05rem,1.3vw,1.85rem)] tracking-[-0.02em] text-foreground no-underline">
            <strong className="font-bold">RoadWatch</strong>
            <span className="font-light text-text-mid"> Copilot</span>
          </a>

          <nav aria-label="Điều hướng chính" className="hidden items-center gap-[clamp(1rem,1.6vw,2.25rem)] lg:flex">
            {NAV_ITEMS.map(([label, href]) => (
              <a
                key={href}
                href={href}
                className={`font-mono ${MICRO} tracking-[0.12em] text-text-mid no-underline transition-colors hover:text-signal`}
              >
                {label.toUpperCase()}
              </a>
            ))}
            <a
              href={DEMO_URL}
              className={`border border-signal px-4 py-2 font-mono ${MICRO} tracking-[0.12em] text-signal no-underline transition-colors hover:bg-signal hover:text-background`}
            >
              {HAS_TECHNICAL_DEMO ? "MỞ DEMO" : "XEM BẰNG CHỨNG"}
            </a>
          </nav>
        </header>

        <div className={`pointer-events-none relative z-10 mt-[clamp(3.5rem,10vh,8rem)] ${PAD}`}>
          <div className="max-w-[min(34rem,82vw)]">
            <div className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
              EDGE AI · CẢNH BÁO TIẾNG VIỆT · WARNING-ONLY
            </div>
            <h1 className="mt-4 text-[clamp(2.55rem,5.2vw,6.5rem)] font-light leading-[0.9] tracking-[-0.035em]">
              Nhìn đường.
              <br />
              <span className="font-bold text-signal">Nói đúng lúc.</span>
            </h1>
            <p className="mt-5 max-w-[36ch] text-[clamp(0.95rem,1.12vw,1.4rem)] font-light leading-relaxed text-text-mid">
              Trợ lý cảnh báo cho camera trước, hiểu giao thông hỗn hợp
              Việt Nam và phát câu nói ngay trên xe mà không cần mạng.
            </p>
            <div className="pointer-events-auto mt-7 flex flex-wrap items-center gap-4">
              <a
                href="#capabilities"
                className={`border border-signal bg-signal px-5 py-3 font-mono ${MICRO} tracking-[0.12em] text-background no-underline transition-opacity hover:opacity-85`}
              >
                KHÁM PHÁ HỆ THỐNG
              </a>
              <a
                href={DEMO_URL}
                className={`border border-border bg-background/70 px-5 py-3 font-mono ${MICRO} tracking-[0.12em] text-foreground no-underline transition-colors hover:border-signal hover:text-signal`}
              >
                {HAS_TECHNICAL_DEMO ? "MỞ DEMO KỸ THUẬT →" : "XEM BẰNG CHỨNG →"}
              </a>
            </div>
          </div>
        </div>

        <FullscreenToggle />
      </section>

      {/* ==================== TUYÊN NGÔN ==================== */}
      <section
        id="statement"
        className={`${PAD} pb-[clamp(3rem,5vw,7rem)] pt-[clamp(3.5rem,6vw,9rem)]`}
      >
        <h2 className="max-w-[19ch] font-light leading-[0.92] tracking-[-0.03em] text-[clamp(2.5rem,7.4vw,8rem)]">
          Từ camera tới <span className="font-bold text-signal">bằng chứng</span>
          <br />
          và <span className="font-bold text-signal">một câu nói</span>
        </h2>
        <p className="mt-[clamp(1.25rem,1.8vw,2.5rem)] max-w-[36ch] text-[clamp(1.125rem,1.45vw,2.125rem)] font-light leading-snug text-text-mid">
          Nhận thức thời gian thực cho xe chạy đường Việt Nam — làn, phương
          tiện, người đi bộ, biển báo — rồi cảnh báo bằng một câu tiếng Việt
          ngắn, phát ngay trên xe, không cần mạng.
        </p>
      </section>

      {/* ==================== TRẠNG THÁI SẢN PHẨM ==================== */}
      <section aria-label="Trạng thái sản phẩm" className={`border-t border-border ${PAD}`}>
        <div className="grid md:grid-cols-2 xl:grid-cols-4">
          {STATUS.map((item, index) => (
            <div
              key={item.label}
              data-reveal
              className={`py-[clamp(1.5rem,2.4vw,3rem)] md:px-6 ${index > 0 ? "border-t border-border md:border-l md:border-t-0" : ""}`}
            >
              <div className={`font-mono ${MICRO} tracking-[0.14em] text-text-low`}>
                {item.label}
              </div>
              <div className="mt-3 font-mono text-[clamp(1rem,1.2vw,1.45rem)] text-signal">
                {item.value}
              </div>
              <p className={`mt-3 ${MICRO} leading-relaxed text-text-mid`}>{item.body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ==================== VẤN ĐỀ ==================== */}
      <section id="why" className={`border-t border-border ${PAD} ${SECTION}`}>
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
          VÌ SAO
        </div>
        <h2 data-reveal className={`mt-3 max-w-[18ch] ${H2}`}>
          Tiếng bíp không nói được điều gì
        </h2>
        <div className="mt-[clamp(2.5rem,4vw,5rem)] grid gap-x-[clamp(2rem,3.5vw,5rem)] gap-y-[clamp(2rem,3vw,3.5rem)] md:grid-cols-3">
          {PRESSURES.map((item) => (
            <div key={item.id} data-reveal className="border-t border-border pt-5">
              <div className={`font-mono ${MICRO} tracking-[0.18em] text-signal`}>
                {item.tag}
              </div>
              <p className={`mt-4 ${BODY}`}>{item.body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ==================== NĂNG LỰC ==================== */}
      <section id="capabilities" className={`border-t border-border ${PAD}`}>
        {CAPABILITIES.map((cap) => (
          <article
            key={cap.id}
            data-reveal
            className="grid grid-cols-1 gap-x-[clamp(2rem,3.5vw,5rem)] gap-y-5 border-b border-border py-[clamp(3.5rem,5.5vw,9rem)] md:grid-cols-[clamp(3rem,3.6vw,6rem)_1fr_clamp(17rem,25.5vw,44rem)] md:items-start"
          >
            <div className={`font-mono ${MICRO} leading-none text-signal`}>
              {cap.index}
            </div>
            <div>
              <div className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
                {cap.tag}
              </div>
              <h2 className={`mt-3 max-w-[16ch] ${H2}`}>{cap.title}</h2>
            </div>
            <p className={`${BODY} md:pt-2`}>{cap.body}</p>
          </article>
        ))}
      </section>

      {/* ==================== NGƯỜI DÙNG ==================== */}
      <section id="audiences" className={`border-t border-border ${PAD} ${SECTION}`}>
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
          MỘT SẢN PHẨM · BA GÓC NHÌN
        </div>
        <h2 data-reveal className={`mt-3 max-w-[18ch] ${H2}`}>
          Cảnh báo cho người lái, bằng chứng cho kỹ sư
        </h2>
        <div className="mt-[clamp(2.5rem,4vw,5rem)] grid gap-x-[clamp(2rem,3.5vw,5rem)] gap-y-[clamp(2rem,3vw,3.5rem)] md:grid-cols-3">
          {AUDIENCES.map((item) => (
            <article key={item.tag} data-reveal className="border-t border-border pt-5">
              <div className={`font-mono ${MICRO} tracking-[0.18em] text-signal`}>
                {item.tag}
              </div>
              <h3 className="mt-4 text-[clamp(1.15rem,1.55vw,2rem)] font-light leading-snug">
                {item.title}
              </h3>
              <p className={`mt-4 ${BODY}`}>{item.body}</p>
            </article>
          ))}
        </div>
      </section>

      {/* ==================== GIỌNG NÓI ==================== */}
      <section id="voice" className={`${PAD} ${SECTION}`}>
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
          CẢNH BÁO GIỌNG NÓI · PIPER TIẾNG VIỆT · NGOẠI TUYẾN
        </div>
        <h2 data-reveal className={`mt-3 max-w-[16ch] ${H2}`}>
          Một câu thay cho một tiếng bíp
        </h2>
        <p data-reveal className={`mt-6 max-w-[52ch] ${BODY}`}>
          Mỗi cảnh báo là một câu nói rõ đối tượng, vị trí và hành động cần làm,
          để tài xế xử lý mà không phải rời mắt khỏi đường. Banner trên màn hình
          và câu phát ra loa lấy từ cùng một chuỗi — màn hình không thể ghi một
          đằng còn loa đọc một nẻo.
        </p>

        <div className="mt-[clamp(2.5rem,4vw,5rem)] border-t border-border">
          {ALERTS.map((a) => (
            <div
              key={a.event}
              data-reveal
              className="grid grid-cols-1 gap-2 border-b border-border py-[clamp(1rem,1.4vw,1.75rem)] md:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)_minmax(8rem,0.55fr)] md:items-baseline md:gap-x-[clamp(1.5rem,2.6vw,3.5rem)]"
            >
              <div className={`flex items-center gap-3 font-mono ${MICRO} tracking-[0.14em] text-text-low`}>
                <span
                  className={
                    "inline-block size-1.5 shrink-0 rounded-full " +
                    (a.danger ? "bg-state-alert" : "bg-signal")
                  }
                />
                {a.event.toUpperCase()}
              </div>
              <div
                className={
                  "text-[clamp(1.0625rem,1.35vw,2rem)] font-light leading-snug " +
                  (a.danger ? "text-state-alert" : "text-foreground")
                }
              >
                “{a.line}”
              </div>
              <div
                className={
                  `font-mono ${MICRO} tracking-[0.12em] ` +
                  (a.mode === "voice"
                    ? "text-signal"
                    : a.mode === "conditional"
                      ? "text-text-mid"
                      : "text-text-low")
                }
              >
                {a.channel}
              </div>
            </div>
          ))}
        </div>

        <p data-reveal className={`mt-[clamp(2rem,3vw,3.5rem)] max-w-[52ch] ${BODY}`}>
          Một cổng duy nhất được quyền mở loa. Nó xếp hạng mức độ, chờ đủ khung
          xác nhận, chặn câu trùng, giữ khoảng nghỉ giữa hai lần nói, và tại mỗi
          thời điểm chỉ cho đúng một câu phát ra.{" "}
          <span className="text-foreground">
            Mọi tình huống nguy hiểm trong hero đều hiện rõ câu đang phát;
            tình huống an toàn hiển thị lý do kênh loa đang im lặng.
          </span>
        </p>
      </section>

      {/* ==================== LUỒNG XỬ LÝ ==================== */}
      <section id="pipeline" className={`border-t border-border ${PAD} ${SECTION}`}>
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
          LUỒNG XỬ LÝ
        </div>
        <h2 data-reveal className={`mt-3 max-w-[18ch] ${H2}`}>
          Từ khung hình tới câu nói
        </h2>
        <div className="mt-[clamp(2.5rem,4vw,5rem)] border-t border-border">
          {PIPELINE.map((s) => (
            <div
              key={s.step}
              data-reveal
              className="grid grid-cols-1 gap-2 border-b border-border py-[clamp(1.25rem,1.8vw,2.25rem)] md:grid-cols-[clamp(3rem,3.6vw,6rem)_clamp(9rem,14vw,20rem)_1fr] md:items-baseline md:gap-x-[clamp(2rem,3.5vw,5rem)]"
            >
              <div className={`font-mono ${MICRO} leading-none text-signal`}>{s.step}</div>
              <div className="text-[clamp(1.0625rem,1.35vw,2rem)] font-light leading-snug">
                {s.name}
              </div>
              <p className={BODY}>{s.body}</p>
            </div>
          ))}
        </div>
        <p data-reveal className={`mt-[clamp(2rem,3vw,3.5rem)] max-w-[52ch] ${BODY}`}>
          Mỗi cảnh báo truy ngược được tới tận khung hình sinh ra nó: vật thể
          nào, track nào, điểm rủi ro bao nhiêu, vì sao được phát hay vì sao bị
          chặn. Kỹ sư sửa được thứ mình giải thích được.
        </p>
      </section>

      {/* ==================== SỐ ĐO ==================== */}
      <section id="evidence" className={`border-t border-border ${PAD} ${SECTION}`}>
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
          SỐ ĐO
        </div>
        <h2 data-reveal className={`mt-3 max-w-[18ch] ${H2}`}>
          Những gì đã đo được
        </h2>
        <div className="mt-[clamp(2.5rem,4vw,5rem)] grid gap-x-[clamp(2rem,3.5vw,5rem)] gap-y-[clamp(2.5rem,3.5vw,4rem)] md:grid-cols-2">
          {METRICS.map((m) => (
            <div key={m.id} data-reveal className="border-t border-border pt-5">
              <div className={`font-mono ${MICRO} leading-relaxed tracking-[0.14em] text-signal`}>
                {m.tag}
              </div>
              <dl className="mt-5">
                {m.rows.map(([k, v]) => (
                  <div
                    key={k}
                    className="flex items-baseline justify-between gap-4 border-b border-border py-2.5"
                  >
                    <dt className={`font-mono ${MICRO} tracking-[0.1em] text-text-mid`}>
                      {k}
                    </dt>
                    <dd className="font-mono text-[clamp(1rem,1.15vw,1.6rem)] tabular-nums">
                      {v}
                    </dd>
                  </div>
                ))}
              </dl>
              <p className={`mt-4 font-mono ${MICRO} leading-relaxed text-text-low`}>
                {m.note}
              </p>
            </div>
          ))}
        </div>
        <p
          data-reveal
          className={`mt-[clamp(2.5rem,3.5vw,4rem)] max-w-[64ch] font-mono ${MICRO} leading-relaxed tracking-[0.06em] text-text-low`}
        >
          Toàn bộ số đo lấy trên tập val nội bộ và video kiểm thử của nhóm, trên
          phần cứng phát triển. Đây chưa phải kết quả trên xe thật, chưa qua thử
          nghiệm đường đóng có ground truth vật lý, và chưa được chứng nhận theo
          bất kỳ tiêu chuẩn an toàn nào.
        </p>
      </section>

      {/* ==================== TRIỂN KHAI ==================== */}
      <section id="deploy" className={`border-t border-border ${PAD} ${SECTION}`}>
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
          TRIỂN KHAI
        </div>
        <h2 data-reveal className={`mt-3 max-w-[18ch] ${H2}`}>
          Một lõi, ba mặt triển khai
        </h2>
        <div className="mt-[clamp(2.5rem,4vw,5rem)] border-t border-border">
          {PLANES.map((p) => (
            <div
              key={p.id}
              data-reveal
              className="grid grid-cols-1 gap-2 border-b border-border py-[clamp(1.75rem,2.6vw,3rem)] md:grid-cols-[clamp(9rem,14vw,20rem)_1fr] md:items-baseline md:gap-x-[clamp(2rem,3.5vw,5rem)]"
            >
              <div className={`font-mono ${MICRO} tracking-[0.18em] text-signal`}>
                {p.tag}
              </div>
              <div>
                <div className="text-[clamp(1.0625rem,1.35vw,2rem)] font-light leading-snug">
                  {p.title}
                </div>
                <p className={`mt-3 max-w-[52ch] ${BODY}`}>{p.body}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* ==================== RANH GIỚI AN TOÀN ==================== */}
      <section id="safety" className={`border-t border-border ${PAD} ${SECTION}`}>
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-state-alert`}>
          RANH GIỚI AN TOÀN
        </div>
        <h2 data-reveal className={`mt-3 max-w-[18ch] ${H2}`}>
          RoadWatch chỉ cảnh báo
        </h2>
        <p data-reveal className={`mt-6 max-w-[52ch] ${BODY}`}>
          Hệ thống không thay thế người lái và không được thiết kế để làm việc
          đó. Ranh giới dưới đây là lựa chọn kỹ thuật có chủ ý, không phải hạn
          chế tạm thời của bản thử nghiệm.
        </p>
        <ul className="mt-[clamp(2rem,3vw,3.5rem)] border-t border-border">
          {BOUNDARIES.map((b) => (
            <li
              key={b}
              data-reveal
              className="flex items-baseline gap-4 border-b border-border py-[clamp(0.875rem,1.2vw,1.5rem)]"
            >
              <span aria-hidden="true" className="font-mono text-state-alert">
                —
              </span>
              <span className="text-[clamp(1rem,1.22vw,1.85rem)] font-light leading-relaxed">
                {b}
              </span>
            </li>
          ))}
        </ul>
      </section>

      {/* ==================== FAQ ==================== */}
      <section id="faq" className={`border-t border-border ${PAD} ${SECTION}`}>
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
          HỎI ĐÁP
        </div>
        <h2 data-reveal className={`mt-3 max-w-[18ch] ${H2}`}>
          Trước khi mở demo
        </h2>
        <div className="mt-[clamp(2.5rem,4vw,5rem)] border-t border-border">
          {FAQS.map((item, index) => (
            <details key={item.q} data-reveal className="group border-b border-border">
              <summary className="flex cursor-pointer list-none items-start justify-between gap-6 py-[clamp(1.25rem,1.8vw,2.25rem)] marker:content-none">
                <span className="flex gap-[clamp(1rem,2vw,2.5rem)]">
                  <span className={`shrink-0 font-mono ${MICRO} text-signal`}>
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <span className="text-[clamp(1.0625rem,1.5vw,2rem)] font-light leading-snug">
                    {item.q}
                  </span>
                </span>
                <span aria-hidden="true" className="font-mono text-signal transition-transform group-open:rotate-45">
                  +
                </span>
              </summary>
              <p className={`max-w-[58ch] pb-[clamp(1.5rem,2.4vw,3rem)] pl-[clamp(2.5rem,5vw,7rem)] ${BODY}`}>
                {item.a}
              </p>
            </details>
          ))}
        </div>
      </section>

      {/* ==================== CTA ==================== */}
      <section id="cta" className={`border-t border-border ${PAD} py-[clamp(6rem,9vw,14rem)]`}>
        <a
          data-reveal
          href={DEMO_URL}
          className="group inline-flex flex-col gap-3 no-underline"
        >
          <span className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
            {HAS_TECHNICAL_DEMO ? "SITE KỸ THUẬT" : "BẰNG CHỨNG KỸ THUẬT"}
          </span>
          <span className="flex items-baseline gap-[clamp(1rem,1.6vw,2.5rem)] text-[clamp(2rem,5.2vw,6.5rem)] font-light leading-none tracking-[-0.02em] transition-colors group-hover:text-signal">
            {HAS_TECHNICAL_DEMO
              ? "Mở bảng điều khiển trực tiếp"
              : "Xem số đo và giới hạn đã công bố"}
            <span
              aria-hidden="true"
              className="text-signal transition-transform duration-300 group-hover:translate-x-2"
            >
              →
            </span>
          </span>
          <span className="mt-[clamp(0.5rem,1vw,1.5rem)] max-w-[56ch] text-[clamp(1rem,1.22vw,1.85rem)] font-light text-text-mid">
            {HAS_TECHNICAL_DEMO
              ? "Luồng video trực tiếp, nhật ký sự kiện, số liệu từng khung hình và câu cảnh báo phát ra theo thời gian thực."
              : "Bản standalone trình bày các kết quả đã đo, quyết định giữ baseline và ranh giới an toàn của bản thử nghiệm."}
          </span>
        </a>

        <div
          data-reveal
          className={`mt-[clamp(2.5rem,4vw,5rem)] grid gap-x-[clamp(2rem,3.5vw,5rem)] gap-y-5 border-t border-border pt-6 font-mono ${MICRO} tracking-[0.12em] md:grid-cols-[1fr_1fr_auto]`}
        >
          {HAS_TECHNICAL_DEMO ? (
            <>
              <div>
                <div className="text-text-low">DRIVER HUD</div>
                <div className="mt-2 text-foreground">driver · driver123</div>
              </div>
              <div>
                <div className="text-text-low">ENGINEER DASHBOARD</div>
                <div className="mt-2 text-foreground">engineer · engineer123</div>
              </div>
            </>
          ) : (
            <>
              <div>
                <div className="text-text-low">GÓI CHẠY</div>
                <div className="mt-2 text-foreground">Docker · static · standalone</div>
              </div>
              <div>
                <div className="text-text-low">DASHBOARD</div>
                <div className="mt-2 text-foreground">Chưa cấu hình cho bản chia sẻ này</div>
              </div>
            </>
          )}
          <a
            href={REPO}
            target="_blank"
            rel="noreferrer"
            className="self-end text-text-mid no-underline transition-colors hover:text-signal"
          >
            MÃ NGUỒN TRÊN GITHUB →
          </a>
        </div>
        {HAS_TECHNICAL_DEMO && (
          <p data-reveal className={`mt-4 font-mono ${MICRO} leading-relaxed text-text-low`}>
            Tài khoản chỉ dùng cho demo; triển khai ngoài phòng lab phải thay secret và thông tin mặc định.
          </p>
        )}
      </section>

      <footer className={`border-t border-border ${PAD} py-[clamp(2rem,2.6vw,3.5rem)]`}>
        <div
          className={`flex flex-col gap-3 font-mono ${MICRO} leading-relaxed text-text-low md:flex-row md:justify-between`}
        >
          <p>
            Chỉ hỗ trợ cảnh báo — không tự lái, phanh hoặc đánh lái. Bản thử
            nghiệm kỹ thuật, chưa được chứng nhận an toàn.
          </p>
          <p className="shrink-0">RoadWatch Copilot · Team P-162 · AI20K Build Cohort 3</p>
        </div>
      </footer>
    </main>
  );
}
