/**
 * Hero scene — state, chiếu từ trên xuống, và draw().
 *
 * Camera nhìn thẳng từ trên xuống (bird's-eye), chiếu trực giao: không có
 * chân trời, không hội tụ. Xe chủ đứng yên ở giữa dưới khung, thế giới trôi
 * xuống phía người xem.
 *
 * Trục ngang và trục sâu dùng hai tỉ lệ khác nhau (nén khoảng cách) — đúng
 * quy ước của màn hình ADAS trên xe: bề ngang giữ đúng tỉ lệ để đọc vị trí
 * trong làn, còn chiều sâu nén lại để nhét được ~50m vào khung.
 *
 * draw() CHỈ đọc state và vẽ. Không sửa state, không đụng GSAP.
 * Không vẽ text trong canvas — mọi chữ do lớp DOM ở AdasHero đảm nhiệm.
 */

export const LOOP = 16; // giây; cảnh VRU giữ đủ lâu để đọc hết câu cảnh báo
const LANE_W = 3.5; // bề rộng làn (mét)
const VIEW_DEPTH = 50; // mét nhìn thấy phía trước
/**
 * Hằng số nén chiều sâu. Ánh xạ z → màn hình theo log: đạo hàm bằng 1 tại
 * z = 0 nên vùng quanh xe chủ giữ đúng tỉ lệ thật (xe dài gấp ~2.4 lần bề
 * ngang), càng xa càng nén để nhét đủ VIEW_DEPTH vào khung.
 */
const DEPTH_K = 12;
const SHOULDER = 2.6; // lề đường mỗi bên (mét)
const DASH_PERIOD = 9; // chu kỳ vạch đứt (mét)
const DASH_LEN = 3;
export const WORLD_SPAN = 306; // 34 × DASH_PERIOD → lặp liền mạch trong 14s

/** Chu kỳ lặp của dãy nhà. WORLD_SPAN / 6 nên khớp đúng một vòng cuộn. */
const BUILD_SPAN = 51;

type Block = { x: number; z: number; w: number; d: number; tone: 0 | 1 };

/**
 * Dãy nhà hai bên đường, sinh một lần lúc nạp module bằng LCG có hạt cố định
 * — bố cục phải giống hệt nhau giữa các frame và giữa các lần tải trang.
 */
const BLOCKS: Block[] = (() => {
  let seed = 20260830;
  const rnd = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296);
  const out: Block[] = [];
  for (const side of [-1, 1] as const) {
    let z = rnd() * 5;
    let alt = 0; // tông xen kẽ để hai nhà liền nhau không dính thành một mảng
    while (z < BUILD_SPAN - 5) {
      // Nhà ven đường: mặt tiền hẹp dọc theo đường, chiều sâu lớn vào trong.
      const front = 2.6 + rnd() * 2.4; // mặt tiền (dọc đường)
      const deep = 8 + rnd() * 8; // chiều sâu (vuông góc với đường)
      const inset = 8.6 + rnd() * 1.2; // lùi vào từ tim đường
      out.push({
        x: side * (inset + deep / 2),
        z: z + front / 2,
        w: deep,
        d: front,
        tone: (alt++ % 2) as 0 | 1,
      });
      // thi thoảng có nhà lùi sâu phía sau, so le
      if (rnd() > 0.55) {
        const deep2 = 5 + rnd() * 7;
        out.push({
          x: side * (inset + deep + 1.6 + deep2 / 2),
          z: z + front / 2 + (rnd() - 0.5) * 3,
          w: deep2,
          d: 3 + rnd() * 4,
          tone: rnd() > 0.5 ? 1 : 0,
        });
      }
      // phần lớn nhà xây sát nhau; thi thoảng chừa một con ngõ
      z += front + (rnd() > 0.78 ? 2.5 + rnd() * 3 : 0.35 + rnd() * 0.9);
    }
  }
  return out;
})();

export type Tone = 0 | 1 | 2; // 0 = xanh (đã bám) · 1, 2 = đỏ (nguy hiểm)

export type Actor = {
  id: string;
  kind: "car" | "ped" | "cone";
  x: number; // mét, lệch ngang so với tâm làn chủ
  z: number; // đơn vị không gian nội bộ; UI không hiển thị như phép đo mét
  w: number; // bề ngang (mét)
  len: number; // chiều dài theo hướng đi (mét)
  alpha: number;
  box: number; // 0..1 tiến độ vẽ khung
  tone: Tone;
  label: string;
  labelAlpha: number;
};

/**
 * Cảnh báo bằng giọng nói. Text nằm ở lớp DOM (AdasHero); ở đây chỉ giữ chỉ số
 * câu đang phát, mức hiện/ẩn và tone màu. Biên độ sóng âm suy ra từ
 * `worldOffset` — đã là một giá trị GSAP tween liên tục, nên không cần thêm
 * tween lặp vô hạn làm hỏng độ dài 14s của timeline.
 */
export type Voice = { alpha: number; index: number; status: number; tone: Tone };

export type HeroState = {
  worldOffset: number;
  fade: number;
  trajectory: { curve: number; length: number; tone: Tone; alpha: number };
  ego: { x: number };
  boxes: Actor[];
  hud: { riskAlpha: number };
  voice: Voice;
  captions: number[];
};

export function createState(): HeroState {
  return {
    worldOffset: 0,
    fade: 1,
    trajectory: { curve: 0, length: 1, tone: 0, alpha: 1 },
    ego: { x: 0 },
    boxes: [
      { id: "lead", kind: "car", x: 0, z: 48, w: 1.9, len: 4.5, alpha: 0, box: 0, tone: 0, label: "ô tô phía trước", labelAlpha: 0 },
      { id: "cutin", kind: "car", x: 3.5, z: 26, w: 1.9, len: 4.5, alpha: 0, box: 0, tone: 0, label: "ô tô bên phải", labelAlpha: 0 },
      { id: "ped", kind: "ped", x: 6.6, z: 22, w: 0.62, len: 0.72, alpha: 0, box: 0, tone: 0, label: "người đi bộ", labelAlpha: 0 },
      { id: "cone", kind: "cone", x: 6.2, z: 16, w: 0.68, len: 0.92, alpha: 0, box: 0, tone: 0, label: "cọc tiêu · lề phải", labelAlpha: 0 },
    ],
    hud: { riskAlpha: 0 },
    voice: { alpha: 0, index: 0, status: 0, tone: 0 },
    captions: [1, 0, 0, 0, 0],
  };
}

/* ------------------------------------------------------------ hình học --- */

export type View = {
  cx: number; // tâm đường trên màn
  baseY: number; // đuôi xe chủ
  lat: number; // px trên mét (trục ngang, và trục sâu ở cự ly gần)
  roadW: number; // bề rộng phần xe chạy (px)
  pavedW: number; // kể cả lề đường (px)
};

export function makeView(W: number, H: number): View {
  const baseY = H * 0.88;
  // Chọn lat sao cho đúng VIEW_DEPTH mét lấp kín từ xe chủ tới mép trên.
  const span = DEPTH_K * Math.log(1 + VIEW_DEPTH / DEPTH_K);
  // Trần thứ hai giữ cho khung luôn hiện được >= 23m bề ngang: đường và lề đã
  // chiếm 15.7m, phần còn lại là chỗ cho nhà hai bên. Thiếu trần này thì ở
  // khung hẹp nhà bị đẩy hết ra ngoài mép.
  const lat = Math.min(baseY / span, W / 23);
  return {
    cx: W / 2,
    baseY,
    lat,
    roadW: lat * LANE_W * 3,
    pavedW: lat * (LANE_W * 3 + SHOULDER * 2),
  };
}

/**
 * Khoảng cách thế giới (m) → số pixel tính từ xe chủ lên phía trên.
 * Phía sau xe chủ (z < 0) dùng tuyến tính; hai nhánh khớp cả giá trị lẫn đạo
 * hàm tại z = 0 nên không có nếp gãy.
 */
export function depthPx(z: number, v: View): number {
  if (z < 0) return v.lat * z;
  return v.lat * DEPTH_K * Math.log(1 + z / DEPTH_K);
}

/** Hộp bao vật thể trong toạ độ màn hình — dùng chung cho khung HUD và nhãn DOM. */
/**
 * Hộp bao vật thể trong toạ độ màn hình.
 *
 * Chiếu trực giao nên KÍCH THƯỚC vật thể không đổi theo cự ly — chỉ VỊ TRÍ
 * mới đi qua phép nén depthPx(). Nếu lấy chiều dài bằng hiệu depthPx ở hai
 * đầu thì xe càng xa càng ngắn lại, thành ra có phối cảnh giả ở một hình
 * đáng lẽ không có phối cảnh.
 */
export function footprint(a: Actor, W: number, H: number) {
  const v = makeView(W, H);
  const halfW = (a.w / 2) * v.lat;
  const len = a.len * v.lat;
  const rearY = v.baseY - depthPx(a.z, v);
  return { x: v.cx + a.x * v.lat - halfW, y: rearY - len, w: halfW * 2, h: len };
}

/* ---------------------------------------------------------------- màu ---- */

export type Palette = Record<string, [number, number, number]>;

const TOKENS = [
  "--signal", "--state-alert",
  "--object-marker",
  "--surface-0", "--surface-1", "--surface-2",
  "--surface-3", "--surface-4", "--surface-5", "--road",
  "--car-body", "--car-roof", "--car-edge", "--car-glass",
  "--text-hi", "--text-mid", "--text-low",
];

/** Đọc token màu từ CSS variable rồi quy về RGB để pha alpha tuỳ ý. */
export function readPalette(el: Element): Palette {
  const cs = getComputedStyle(el);
  const probe = document.createElement("canvas");
  probe.width = probe.height = 1;
  const pctx = probe.getContext("2d", { willReadFrequently: true })!;
  const out: Palette = {};
  for (const token of TOKENS) {
    const value = cs.getPropertyValue(token).trim();
    pctx.clearRect(0, 0, 1, 1);
    pctx.fillStyle = "#000";
    pctx.fillStyle = value;
    pctx.fillRect(0, 0, 1, 1);
    const [r, g, b] = pctx.getImageData(0, 0, 1, 1).data;
    out[token] = [r, g, b];
  }
  return out;
}

const rgba = (c: [number, number, number], a: number) =>
  `rgba(${c[0]},${c[1]},${c[2]},${a})`;

function toneColor(p: Palette, tone: Tone): [number, number, number] {
  return tone === 0 ? p["--signal"] : p["--state-alert"];
}

/* ------------------------------------------------------------ gradient --- */

type GradCache = {
  w: number; h: number;
  road: CanvasGradient; // mờ dần về phía xa (mép trên)
  shoulder: CanvasGradient;
  dash: CanvasGradient;
  blockA: CanvasGradient;
  blockB: CanvasGradient;
  haze: CanvasGradient; // sương mờ mép trên
  tail: CanvasGradient; // tan vào màu trang ở mép dưới
  shadow: CanvasGradient; // radial đơn vị, transform cho từng xe
};
let gradCache: GradCache | null = null;

export function invalidateGradients(): void {
  gradCache = null;
}

function ensureGradients(
  ctx: CanvasRenderingContext2D,
  W: number,
  H: number,
  p: Palette,
): GradCache {
  if (gradCache && gradCache.w === W && gradCache.h === H) return gradCache;
  const v = makeView(W, H);

  const road = ctx.createLinearGradient(0, v.baseY, 0, 0);
  road.addColorStop(0, rgba(p["--road"], 1));
  road.addColorStop(0.62, rgba(p["--road"], 0.85));
  road.addColorStop(1, rgba(p["--road"], 0));

  const shoulder = ctx.createLinearGradient(0, v.baseY, 0, 0);
  shoulder.addColorStop(0, rgba(p["--surface-2"], 1));
  shoulder.addColorStop(0.62, rgba(p["--surface-2"], 0.8));
  shoulder.addColorStop(1, rgba(p["--surface-2"], 0));

  const dash = ctx.createLinearGradient(0, v.baseY, 0, 0);
  dash.addColorStop(0, rgba(p["--surface-0"], 1));
  dash.addColorStop(0.6, rgba(p["--surface-0"], 0.9));
  dash.addColorStop(1, rgba(p["--surface-0"], 0));

  const blockA = ctx.createLinearGradient(0, v.baseY, 0, 0);
  blockA.addColorStop(0, rgba(p["--surface-2"], 0.62));
  blockA.addColorStop(0.6, rgba(p["--surface-2"], 0.46));
  blockA.addColorStop(1, rgba(p["--surface-2"], 0));

  const blockB = ctx.createLinearGradient(0, v.baseY, 0, 0);
  blockB.addColorStop(0, rgba(p["--surface-3"], 0.28));
  blockB.addColorStop(0.6, rgba(p["--surface-3"], 0.2));
  blockB.addColorStop(1, rgba(p["--surface-3"], 0));

  const haze = ctx.createLinearGradient(0, 0, 0, H * 0.22);
  haze.addColorStop(0, rgba(p["--surface-0"], 0.9));
  haze.addColorStop(1, rgba(p["--surface-0"], 0));

  const tail = ctx.createLinearGradient(0, H * 0.93, 0, H);
  tail.addColorStop(0, rgba(p["--surface-0"], 0));
  tail.addColorStop(1, rgba(p["--surface-0"], 1));

  const shadow = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
  shadow.addColorStop(0, rgba(p["--surface-3"], 0.5));
  shadow.addColorStop(1, rgba(p["--surface-3"], 0));

  gradCache = { w: W, h: H, road, shoulder, dash, blockA, blockB, haze, tail, shadow };
  return gradCache;
}

/* ----------------------------------------------------------------- vẽ ---- */

export function draw(
  ctx: CanvasRenderingContext2D,
  state: HeroState,
  W: number,
  H: number,
  p: Palette,
): void {
  const v = makeView(W, H);
  const g = ensureGradients(ctx, W, H, p);
  const halfRoad = v.roadW / 2;

  // Nền tô đục và KHÔNG chịu state.fade, nếu không crossfade sẽ mờ về màu
  // nền canvas thay vì về màu trang.
  ctx.fillStyle = rgba(p["--surface-0"], 1);
  ctx.fillRect(0, 0, W, H);

  ctx.save();
  ctx.globalAlpha = state.fade;

  /* --- 1. Nhà dân hai bên, cuộn cùng thế giới ----------------------------- */
  drawBlocks(ctx, state, v, g);

  /* --- 2. Lề đường rồi mặt đường: dải dọc, mờ dần về phía xa -------------- */
  ctx.fillStyle = g.shoulder;
  ctx.fillRect(v.cx - v.pavedW / 2, 0, v.pavedW, H);
  ctx.fillStyle = g.road;
  ctx.fillRect(v.cx - halfRoad, 0, v.roadW, H);

  /* --- 3. Vạch làn đứt, cuộn xuống theo worldOffset ----------------------- */
  const phase = state.worldOffset % DASH_PERIOD;
  const dashW = Math.max(1.5, 0.16 * v.lat);
  ctx.fillStyle = g.dash;
  ctx.beginPath();
  for (const lx of [-LANE_W / 2, LANE_W / 2]) {
    const px = v.cx + lx * v.lat - dashW / 2;
    for (let i = 0; i < 16; i++) {
      const z0 = i * DASH_PERIOD - phase;
      const yTop = v.baseY - depthPx(z0 + DASH_LEN, v);
      const yBot = v.baseY - depthPx(z0, v);
      if (yTop > H || yBot < -20) continue;
      ctx.rect(px, yTop, dashW, yBot - yTop);
    }
  }
  ctx.fill();

  // mép đường
  ctx.fillStyle = rgba(p["--surface-3"], 0.85);
  const edgeW = Math.max(1.5, 0.1 * v.lat);
  ctx.fillRect(v.cx - halfRoad, 0, edgeW, H);
  ctx.fillRect(v.cx + halfRoad - edgeW, 0, edgeW, H);

  /* --- 4. Trajectory: dải từ xe chủ chạy lên ------------------------------ */
  drawTrajectory(ctx, state, v, p);

  /* --- 5. Vật thể xung quanh (xa vẽ trước) -------------------------------- */
  const sorted = [...state.boxes].sort((a, b) => b.z - a.z);
  for (const actor of sorted) {
    if (actor.alpha <= 0.001) continue;
    drawActor(ctx, actor, W, H, v, p, g);
  }

  /* --- 6. Xe chủ ---------------------------------------------------------- */
  drawCarTop(
    ctx,
    v.cx + state.ego.x * v.lat,
    v.baseY,
    (1.9 / 2) * v.lat,
    4.6 * v.lat,
    p,
    "dark",
    g,
  );

  /* --- 7. HUD: khung bao (chữ nằm ở lớp DOM) ------------------------------ */
  for (const actor of sorted) {
    if (actor.box <= 0.001) continue;
    drawBox(ctx, actor, W, H, p);
  }

  // sương mờ ở mép trên — giới hạn tầm nhìn
  ctx.fillStyle = g.haze;
  ctx.fillRect(0, 0, W, H * 0.22);

  // tan vào màu trang ở mép dưới, tránh cạnh cắt cứng ở ranh giới section
  ctx.fillStyle = g.tail;
  ctx.fillRect(0, H * 0.93, W, H * 0.07);

  ctx.restore();
}

/**
 * Hai lượt tô, mỗi tông một path — giữ số lần đổi fillStyle ở mức 2 mỗi frame
 * thay vì một lần cho mỗi khối.
 */
function drawBlocks(
  ctx: CanvasRenderingContext2D,
  state: HeroState,
  v: View,
  g: GradCache,
) {
  const phase = state.worldOffset % BUILD_SPAN;
  for (const tone of [0, 1] as const) {
    ctx.fillStyle = tone === 0 ? g.blockA : g.blockB;
    ctx.beginPath();
    for (const b of BLOCKS) {
      if (b.tone !== tone) continue;
      for (let r = 0; r < 3; r++) {
        const zc = b.z + r * BUILD_SPAN - phase;
        const zNear = zc - b.d / 2;
        const zFar = zc + b.d / 2;
        if (zFar < -14 || zNear > VIEW_DEPTH + 10) continue;
        const yTop = v.baseY - depthPx(zFar, v);
        const yBot = v.baseY - depthPx(zNear, v);
        ctx.rect(v.cx + (b.x - b.w / 2) * v.lat, yTop, b.w * v.lat, yBot - yTop);
      }
    }
    ctx.fill();
  }
}

function drawActor(
  ctx: CanvasRenderingContext2D,
  a: Actor,
  W: number,
  H: number,
  v: View,
  p: Palette,
  g: GradCache,
) {
  const f = footprint(a, W, H);
  ctx.save();
  ctx.globalAlpha *= a.alpha;

  if (a.kind === "car") {
    drawCarTop(ctx, f.x + f.w / 2, f.y + f.h, f.w / 2, f.h, p, "light", g);
  } else if (a.kind === "ped") {
    // Nhìn từ trên: vai là ellipse, đầu là hình tròn ở giữa.
    const cx = f.x + f.w / 2;
    const cy = f.y + f.h / 2;
    const r = Math.max(2, (a.w / 2) * v.lat);
    ctx.fillStyle = rgba(p["--surface-4"], 0.9);
    ctx.beginPath();
    ctx.ellipse(cx, cy, r * 1.15, r * 0.72, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = rgba(p["--surface-5"], 1);
    ctx.beginPath();
    ctx.arc(cx, cy, r * 0.6, 0, Math.PI * 2);
    ctx.fill();
  } else {
    // Cọc tiêu được vẽ thành silhouette tam giác có vạch trắng thay vì
    // một chấm tròn. Màu cam mô tả bản thân vật thể; khung xanh/đỏ
    // mới là trạng thái theo dõi/nguy hiểm của RoadWatch.
    const cx = f.x + f.w / 2;
    const cy = f.y + f.h / 2;
    ctx.fillStyle = rgba(p["--object-marker"], 0.96);
    ctx.beginPath();
    ctx.moveTo(cx, f.y);
    ctx.lineTo(f.x + f.w, f.y + f.h * 0.84);
    ctx.lineTo(f.x + f.w * 0.82, f.y + f.h);
    ctx.lineTo(f.x + f.w * 0.18, f.y + f.h);
    ctx.lineTo(f.x, f.y + f.h * 0.84);
    ctx.closePath();
    ctx.fill();
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(cx, f.y);
    ctx.lineTo(f.x + f.w, f.y + f.h * 0.84);
    ctx.lineTo(f.x + f.w * 0.82, f.y + f.h);
    ctx.lineTo(f.x + f.w * 0.18, f.y + f.h);
    ctx.lineTo(f.x, f.y + f.h * 0.84);
    ctx.closePath();
    ctx.clip();
    ctx.fillStyle = rgba(p["--surface-0"], 0.92);
    ctx.fillRect(f.x, cy - f.h * 0.09, f.w, Math.max(2, f.h * 0.18));
    ctx.restore();
    ctx.strokeStyle = rgba(p["--surface-5"], 0.45);
    ctx.lineWidth = 1;
    ctx.strokeRect(f.x + f.w * 0.08, f.y + f.h * 0.88, f.w * 0.84, Math.max(2, f.h * 0.12));
  }
  ctx.restore();
}

/**
 * Xe nhìn từ trên xuống. Đầu xe hướng lên. Dựng theo lớp dọc thân:
 * bóng → thân → nắp ca-pô → kính lái → nóc → kính sau → đèn hậu → gương.
 */
function drawCarTop(
  ctx: CanvasRenderingContext2D,
  cx: number,
  rearY: number,
  halfW: number,
  len: number,
  p: Palette,
  skin: "light" | "dark",
  g: GradCache,
) {
  // Mọi xe cùng sơn trắng, kính đen. `skin` chỉ còn điều chỉnh độ đậm viền:
  // xe chủ viền rõ hơn một chút để tách khỏi nền ở mép dưới khung.
  const bodyC = p["--car-body"];
  const roofC = p["--car-roof"];
  const glassC = p["--car-glass"];
  const edgeC = p["--car-edge"];
  const edgeW = skin === "dark" ? 1.6 : 1.2;
  const frontY = rearY - len;
  const at = (t: number) => frontY + len * t; // t: 0 = đầu xe, 1 = đuôi

  // bóng đổ quanh xe
  ctx.save();
  ctx.translate(cx, frontY + len / 2);
  ctx.scale(halfW * 1.9, len * 0.72);
  ctx.fillStyle = g.shadow;
  ctx.beginPath();
  ctx.arc(0, 0, 1, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  const simple = halfW < 7 || len < 16;

  // thân — tô trắng rồi kẻ viền để silhouette không tan vào mặt đường
  ctx.fillStyle = rgba(bodyC, 1);
  roundRect(ctx, cx - halfW, frontY, halfW * 2, len, Math.min(halfW * 0.42, len * 0.16));
  ctx.fill();
  ctx.strokeStyle = rgba(edgeC, 1);
  ctx.lineWidth = edgeW;
  ctx.stroke();

  if (simple) {
    ctx.fillStyle = rgba(p["--state-alert"], 0.9);
    ctx.fillRect(cx - halfW * 0.8, at(0.9), Math.max(1.2, halfW * 0.55), Math.max(1.2, len * 0.07));
    ctx.fillRect(cx + halfW * 0.25, at(0.9), Math.max(1.2, halfW * 0.55), Math.max(1.2, len * 0.07));
    return;
  }

  // gương chiếu hậu nhô hai bên
  ctx.fillStyle = rgba(bodyC, 1);
  const mW = halfW * 0.2;
  const mH = len * 0.05;
  ctx.fillRect(cx - halfW - mW * 0.75, at(0.3), mW, mH);
  ctx.fillRect(cx + halfW - mW * 0.25, at(0.3), mW, mH);

  // nóc: dải sáng ở giữa thân
  ctx.fillStyle = rgba(roofC, 1);
  roundRect(ctx, cx - halfW * 0.8, at(0.3), halfW * 1.6, len * 0.34, Math.min(halfW * 0.24, len * 0.08));
  ctx.fill();

  // kính lái và kính sau
  ctx.fillStyle = rgba(glassC, 0.92);
  roundRect(ctx, cx - halfW * 0.76, at(0.19), halfW * 1.52, len * 0.13, len * 0.04);
  ctx.fill();
  roundRect(ctx, cx - halfW * 0.74, at(0.66), halfW * 1.48, len * 0.12, len * 0.04);
  ctx.fill();

  // đèn hậu ở mép đuôi
  const lampW = halfW * 0.5;
  const lampH = Math.max(1.5, len * 0.05);
  for (const lx of [cx - halfW * 0.86, cx + halfW * 0.36]) {
    ctx.fillStyle = rgba(p["--state-alert"], 0.22);
    roundRect(ctx, lx - lampW * 0.12, at(0.88) - lampH * 0.5, lampW * 1.24, lampH * 2.2, lampH * 0.6);
    ctx.fill();
    ctx.fillStyle = rgba(p["--state-alert"], 0.95);
    roundRect(ctx, lx, at(0.9), lampW, lampH, lampH * 0.45);
    ctx.fill();
  }
}

/** Khung bao kiểu ngoặc góc, vẽ dần theo actor.box (0..1). */
function drawBox(
  ctx: CanvasRenderingContext2D,
  a: Actor,
  W: number,
  H: number,
  p: Palette,
) {
  const f = footprint(a, W, H);
  const pad = Math.max(3, f.w * 0.12);
  const x0 = f.x - pad;
  const y0 = f.y - pad;
  const bw = f.w + pad * 2;
  const bh = f.h + pad * 2;
  const c = toneColor(p, a.tone);
  const arm = Math.min(bw, bh) * 0.34 * a.box;

  ctx.save();
  ctx.globalAlpha *= a.alpha;
  ctx.strokeStyle = rgba(c, 0.95);
  ctx.lineWidth = 1.6;
  ctx.lineCap = "square";
  ctx.beginPath();
  ctx.moveTo(x0, y0 + arm); ctx.lineTo(x0, y0); ctx.lineTo(x0 + arm, y0);
  ctx.moveTo(x0 + bw - arm, y0); ctx.lineTo(x0 + bw, y0); ctx.lineTo(x0 + bw, y0 + arm);
  ctx.moveTo(x0 + bw, y0 + bh - arm); ctx.lineTo(x0 + bw, y0 + bh); ctx.lineTo(x0 + bw - arm, y0 + bh);
  ctx.moveTo(x0 + arm, y0 + bh); ctx.lineTo(x0, y0 + bh); ctx.lineTo(x0, y0 + bh - arm);
  ctx.stroke();

  ctx.globalAlpha *= 0.1 * a.box;
  ctx.fillStyle = rgba(c, 1);
  ctx.fillRect(x0, y0, bw, bh);
  ctx.restore();
}

function drawTrajectory(
  ctx: CanvasRenderingContext2D,
  state: HeroState,
  v: View,
  p: Palette,
) {
  const t = state.trajectory;
  if (t.alpha <= 0.001 || t.length <= 0.001) return;
  const zMax = 46 * t.length;
  const c = toneColor(p, t.tone);
  const STEPS = 24;

  const left: [number, number][] = [];
  const right: [number, number][] = [];
  for (let i = 0; i <= STEPS; i++) {
    const u = i / STEPS;
    const z = u * zMax;
    const cx = state.ego.x + t.curve * u * u; // uốn dần, gốc luôn thẳng
    const halfWidth = 0.95 * (1 - u * 0.3);
    const y = v.baseY - depthPx(z, v);
    left.push([v.cx + (cx - halfWidth) * v.lat, y]);
    right.push([v.cx + (cx + halfWidth) * v.lat, y]);
  }

  const grad = ctx.createLinearGradient(0, v.baseY, 0, v.baseY - depthPx(zMax, v));
  grad.addColorStop(0, rgba(c, 0.5));
  grad.addColorStop(0.55, rgba(c, 0.26));
  grad.addColorStop(1, rgba(c, 0));

  ctx.save();
  ctx.globalAlpha *= t.alpha;
  ctx.beginPath();
  ctx.moveTo(left[0][0], left[0][1]);
  for (const q of left) ctx.lineTo(q[0], q[1]);
  for (let i = right.length - 1; i >= 0; i--) ctx.lineTo(right[i][0], right[i][1]);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();

  const edge = ctx.createLinearGradient(0, v.baseY, 0, v.baseY - depthPx(zMax, v));
  edge.addColorStop(0, rgba(c, 0.9));
  edge.addColorStop(1, rgba(c, 0));
  ctx.strokeStyle = edge;
  ctx.lineWidth = 1.5;
  ctx.lineJoin = "round";
  for (const side of [left, right]) {
    ctx.beginPath();
    ctx.moveTo(side[0][0], side[0][1]);
    for (const q of side) ctx.lineTo(q[0], q[1]);
    ctx.stroke();
  }
  ctx.restore();
}

function roundRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  const rr = Math.max(0, Math.min(r, w / 2, h / 2));
  ctx.beginPath();
  ctx.moveTo(x + rr, y);
  ctx.arcTo(x + w, y, x + w, y + h, rr);
  ctx.arcTo(x + w, y + h, x, y + h, rr);
  ctx.arcTo(x, y + h, x, y, rr);
  ctx.arcTo(x, y, x + w, y, rr);
  ctx.closePath();
}
