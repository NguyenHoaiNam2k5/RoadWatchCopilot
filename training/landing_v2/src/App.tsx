import { useRef } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";
import AdasHero from "@/components/AdasHero";
import FullscreenToggle from "@/components/FullscreenToggle";
import { ActiveStack, ArchitectureDiagram, GateChart, MediaBand, ShippingAccuracy } from "@/components/Figures";

gsap.registerPlugin(useGSAP);

const REPO = "https://github.com/AI20K-Build-Phase-Cohort-3/P-162";
const CONFIGURED_DEMO_URL = import.meta.env.VITE_DEMO_URL?.trim();
const DEMO_URL = CONFIGURED_DEMO_URL || "#evidence";
const HAS_TECHNICAL_DEMO = Boolean(CONFIGURED_DEMO_URL);

const NAV_ITEMS = [
  ["Kiến trúc", "#architecture"],
  ["Nhận thức", "#perception"],
  ["Bằng chứng", "#evidence"],
  ["An toàn", "#safety"],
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

      {/* ==================== DẢI: ĐẦU VÀO ==================== */}
      <MediaBand
        src="/evidence/camera-mount.jpg"
        alt="Camera hành trình gắn sau kính lái, nhìn từ trong khoang xe"
        bg="var(--band-night)"
        position="72% 60%"
      >
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-on-dark-mid`}>
          ĐẦU VÀO
        </div>
        <h2 data-reveal className={`mt-3 max-w-[15ch] ${H2} text-on-dark`}>
          Một camera, không thêm cảm biến
        </h2>
        <p data-reveal className="mt-6 max-w-[40ch] text-[clamp(1rem,1.22vw,1.85rem)] font-light leading-relaxed text-on-dark-mid">
          Toàn bộ nhận thức dựng từ một luồng hình 30 khung mỗi giây. Không
          radar, không lidar, không cần sửa gì trên xe.
        </p>
      </MediaBand>

      {/* ==================== KIẾN TRÚC ==================== */}
      <section id="architecture" className={`border-t border-border ${PAD} ${SECTION}`}>
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
          KIẾN TRÚC
        </div>
        <h2 data-reveal className={`mt-3 max-w-[18ch] ${H2}`}>
          Bốn tầng, một chiều dữ liệu
        </h2>
        <p data-reveal className={`mt-5 max-w-[46ch] ${BODY}`}>
          Đường ra quyết định khẩn cấp nằm trọn ở Tầng 3 và không đi qua mô hình
          ngôn ngữ. Tầng 4 chạy nền, chỉ chỉnh ngưỡng và nói.
        </p>
        <div data-reveal className="mt-[clamp(2.5rem,4vw,5rem)] overflow-x-auto">
          <div className="min-w-[680px]">
            <ArchitectureDiagram />
          </div>
        </div>
      </section>

      {/* ==================== NHẬN THỨC ==================== */}
      <section id="perception" className={`border-t border-border ${PAD} ${SECTION}`}>
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
          TẦNG 1 · NHẬN THỨC
        </div>
        <h2 data-reveal className={`mt-3 max-w-[20ch] ${H2}`}>
          Bốn mô hình rời, một vòng lặp
        </h2>

        <figure data-reveal className="m-0 mt-[clamp(2.5rem,4vw,5rem)]">
          <img
            src="/evidence/layer1-street.jpg"
            alt="Đầu ra Tầng 1 trên phố Việt Nam: hộp bao phương tiện, vạch làn và vùng chạy được"
            className="-mx-[clamp(1.5rem,3.2vw,5.5rem)] w-[calc(100%+2*clamp(1.5rem,3.2vw,5.5rem))] max-w-none"
            loading="lazy"
            width={1280}
            height={720}
          />
          <figcaption className={`mt-3 font-mono ${MICRO} leading-relaxed text-text-low`}>
            Đầu ra Tầng 1 của edge agent (module YOLOPv2) trên một khung
            test_video_01_hd: hộp bao phương tiện, vạch làn, vùng chạy được.
          </figcaption>
        </figure>

        <div data-reveal className={`mt-[clamp(3rem,5vw,6rem)] font-mono ${MICRO} tracking-[0.14em] text-text-low`}>
          DÒNG NGHIÊN CỨU · CHƯA TRIỂN KHAI
        </div>
        <div className="mt-6 grid gap-[clamp(1.5rem,2.5vw,3rem)] rounded-lg bg-surface-2 p-[clamp(1.25rem,2vw,2.5rem)] md:grid-cols-2">
          <figure data-reveal className="m-0">
            <img
              src="/evidence/lane-frames.jpg"
              alt="Phân vùng làn và vùng chạy được trên sáu khung hình liên tiếp"
              className="w-full rounded-sm"
              loading="lazy"
              width={1400}
              height={562}
            />
            <figcaption className={`mt-3 font-mono ${MICRO} leading-relaxed text-text-low`}>
              sem_yolo26s giữ vùng làn ổn định qua các khung. Đây là ứng viên đang
              thử, không phải nhánh làn đang chạy.
            </figcaption>
          </figure>
          <figure data-reveal className="m-0">
            <img
              src="/evidence/sign-detections.jpg"
              alt="Biển báo Việt Nam nhận diện được, kèm điểm tin cậy"
              className="w-full rounded-sm"
              loading="lazy"
              width={1360}
              height={800}
            />
            <figcaption className={`mt-3 font-mono ${MICRO} leading-relaxed text-text-low`}>
              yolo26s-signs trên biển thật, kèm điểm tin cậy. Bản đang chạy là
              roadwatch_detector_v2, không phải model này.
            </figcaption>
          </figure>
        </div>

        <div data-reveal className="mt-[clamp(3rem,5vw,6rem)]">
          <h3 className={`font-mono ${MICRO} tracking-[0.14em] text-text-low`}>
            BỘ MODEL ĐANG CHẠY
          </h3>
          <div className="mt-6">
            <ActiveStack />
          </div>
        </div>
      </section>

      {/* ==================== DẢI: PHẦN CỨNG ==================== */}
      <MediaBand
        src="/evidence/jetson-orin.jpg"
        alt="Module NVIDIA Jetson Orin, nền tảng tính toán mục tiêu cho bản chạy trên xe"
        bg="var(--band-black)"
        position="76% center"
      >
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-on-dark-mid`}>
          NỀN TẢNG MỤC TIÊU
        </div>
        <h2 data-reveal className={`mt-3 max-w-[14ch] ${H2} text-on-dark`}>
          Chạy tại chỗ, không cần mạng
        </h2>
        <p data-reveal className="mt-6 max-w-[40ch] text-[clamp(1rem,1.22vw,1.85rem)] font-light leading-relaxed text-on-dark-mid">
          Đường cảnh báo nhắm tới NVIDIA Jetson Orin NX trên xe. Hiện dự án còn
          chạy trên máy trạm; Jetson vật lý là bước kế tiếp, chưa phải hiện trạng.
        </p>
      </MediaBand>

      {/* ==================== BẰNG CHỨNG ==================== */}
      <section id="evidence" className={`border-t border-border ${PAD} ${SECTION}`}>
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-text-low`}>
          BẰNG CHỨNG
        </div>
        <h2 data-reveal className={`mt-3 max-w-[18ch] ${H2}`}>
          Những gì đã đo được
        </h2>
        <div data-reveal className="mt-[clamp(2.5rem,4vw,5rem)] overflow-x-auto">
          <div className="min-w-[560px]">
            <ShippingAccuracy />
          </div>
        </div>
        <h3 data-reveal className={`mt-[clamp(3rem,5vw,6rem)] font-mono ${MICRO} tracking-[0.14em] text-text-low`}>
          CỔNG KIỂM ĐỊNH MODEL
        </h3>
        <div data-reveal className="mt-6 overflow-x-auto">
          <div className="min-w-[560px]">
            <GateChart />
          </div>
        </div>
        <figure data-reveal className="m-0 mt-[clamp(3rem,5vw,6rem)]">
          <img
            src="/evidence/sign-classes.jpg"
            alt="Bảng 27 lớp biển báo Việt Nam kèm số mẫu mỗi lớp"
            className="w-full rounded-sm"
            loading="lazy"
            width={880}
            height={676}
          />
          <figcaption className={`mt-3 font-mono ${MICRO} leading-relaxed text-text-low`}>
            27 lớp biển báo trong tập huấn luyện, kèm số mẫu mỗi lớp. Phân bố lệch
            rõ — lớp hiếm còn ít mẫu và đó là giới hạn hiện tại.
          </figcaption>
        </figure>
      </section>


      {/* ==================== GIỌNG NÓI ==================== */}
      <MediaBand
        src="/evidence/voice-cabin.jpg"
        alt="Khoang lái với dải sóng âm hiển thị trên màn hình trung tâm"
        bg="var(--band-night)"
        position="68% center"
      >
        <div data-reveal className={`font-mono ${MICRO} tracking-[0.18em] text-on-dark-mid`}>
          CẢNH BÁO GIỌNG NÓI · PIPER TIẾNG VIỆT · NGOẠI TUYẾN
        </div>
        <h2 data-reveal className={`mt-3 max-w-[16ch] ${H2} text-on-dark`}>
          Một câu thay cho một tiếng bíp
        </h2>
        <p data-reveal className="mt-6 max-w-[44ch] text-[clamp(1rem,1.22vw,1.85rem)] font-light leading-relaxed text-on-dark-mid">
          Mỗi cảnh báo nói rõ đối tượng, vị trí và hành động cần làm, để tài xế
          xử lý mà không rời mắt khỏi đường. Banner trên màn hình và câu phát ra
          loa lấy từ cùng một chuỗi.
        </p>
      </MediaBand>

      <section id="voice" className={`${PAD} ${SECTION}`}>
        <div className="border-t border-border">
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
