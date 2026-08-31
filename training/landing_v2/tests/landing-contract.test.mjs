import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import test from "node:test";
import { join } from "node:path";

const read = (path) => readFileSync(join(process.cwd(), path), "utf8");

test("hero explains every audio state without claiming calibrated distance", () => {
  const hero = read("src/components/AdasHero.tsx");
  const scene = read("src/lib/heroScene.ts");

  assert.equal(
    (hero.match(/tl\.to\(state\.voice, \{ alpha: 1/g) ?? []).length,
    5,
    "FCW, cut-in, VRU, xe-trước-phanh và sương-mù mỗi cảnh phải có câu ra loa",
  );

  // Cảnh sương mù phải cho thấy hệ VẪN LÀM ĐƯỢC việc, không chỉ hỏng: nhánh
  // làn khoá lại nhưng nhánh vật thể vẫn bám và vẫn phát cảnh báo.
  assert.match(hero, /Nhánh làn đã khoá · nhánh vật thể vẫn bám được/);
  assert.match(hero, /Hai nhánh hỏng khác nhau/);
  assert.match(hero, /tl\.to\(lead, \{ box: 1, duration: 0\.4 \}, 24\.6\)/);
  assert.match(hero, /Ô tô phía trước đang giảm tốc\. Hãy chú ý\./);

  // Tám cảnh, xe con và xe tải xen kẽ. Nhãn phải đúng tên đã quy ước.
  for (const label of ["lane", "detect", "fcw", "cutin", "vru", "blindspot", "distract", "weather"]) {
    assert.match(hero, new RegExp(`tl\\.addLabel\\("${label}"`), label);
  }

  // Cảnh cần cảm biến chưa có PHẢI tự khai báo. Đây là chỗ dễ trôi nhất khi
  // thêm kịch bản: diễn cho đẹp rồi quên nói là hệ chưa làm được.
  assert.match(hero, /KỊCH BẢN MỤC TIÊU/);
  assert.match(hero, /Cần cảm biến sau\/bên/);
  assert.match(hero, /Hệ không biết tài xế đang nhìn đâu/);
  assert.match(hero, /Ngoài tầm nhìn camera trước · không phát được/);
  // Cảnh điểm mù không được vẽ hộp bao: hệ không có gì để bám ở vùng đó.
  assert.doesNotMatch(hero, /tl\.to\(bike, \{ box: 1/);
  assert.match(hero, /Cảnh báo va chạm/);
  assert.match(hero, /Ô tô nhập làn từ bên phải\. Hãy chú ý\./);
  assert.match(hero, /Người đi bộ phía trước; giảm tốc độ\./);
  assert.match(hero, /Đã bám ô tô · chưa phát cảnh báo/);
  assert.doesNotMatch(hero, /Math\.round\(actor\.z\).*m/);
  assert.doesNotMatch(hero, /TTC \$\{/);

  assert.match(scene, /label: "cọc tiêu · lề phải"/);
  assert.match(scene, /ctx\.lineTo\(f\.x \+ f\.w, f\.y \+ f\.h \* 0\.84\)/);
  assert.match(scene, /UI không hiển thị như phép đo mét/);
});

test("landing content follows the active baseline and warning-only boundary", () => {
  const app = read("src/App.tsx");

  assert.match(app, /R0 · TECHNICAL PoC/);
  assert.match(app, /YOLO11n · YOLOP/);
  assert.match(app, /WARNING-ONLY/);
  // Mục "ranh giới an toàn" đã gỡ theo yêu cầu; tuyên bố warning-only giờ chỉ
  // còn ở ô trạng thái và eyebrow của hero, nên khoá đúng hai chỗ đó.
  assert.match(app, /Không gửi lệnh phanh, ga, vô lăng hay ghi dữ liệu lên ECU/);
  assert.match(app, /HUD · KHÔNG ĐỌC SỐ/);
  assert.match(app, /Team P-162 NewbieS · AI20K Build Cohort 3/);
  assert.match(app, /VITE_DEMO_URL/);
  assert.doesNotMatch(app, /href="\/app\/"/);
  assert.doesNotMatch(app, /title: "Nhận vật thể và đo khoảng cách"/);
  assert.doesNotMatch(app, /VẬT THỂ ĐƯỜNG PHỐ · YOLO26s/);
});

test("document exposes professional metadata", () => {
  const html = read("index.html");

  assert.match(html, /<html lang="vi">/);
  assert.match(html, /name="description"/);
  assert.match(html, /property="og:title"/);
  assert.match(html, /name="theme-color"/);
  assert.doesNotMatch(html, /fonts\.googleapis\.com/);
});

test("every spoken line ships a Piper file, and HUD-only lines ship none", () => {
  const app = read("src/App.tsx");
  const manifest = JSON.parse(read("public/voice/manifest.json"));

  assert.match(manifest.provider, /^piper\/vi_VN-vais1000-medium$/);

  const rows = [...app.matchAll(
    /\{ slug: (null|"[a-z]+"), event: "(.*?)", line: "(.*?)", channel: "(.*?)", mode: "(\w+)"/g,
  )].map(([, slug, , line, , mode]) => ({
    slug: slug === "null" ? null : slug.slice(1, -1),
    line,
    mode,
  }));
  assert.equal(rows.length, 9);

  const byText = new Map(manifest.lines.map((l) => [l.text, l]));
  for (const row of rows) {
    if (row.mode === "voice") {
      // Câu ra loa phải có file thật, và file đó phải khớp đúng chuỗi hiển thị
      // — nếu lệch thì trang đang cho nghe một câu khác với câu nó in ra.
      assert.ok(row.slug, `thiếu slug cho câu ra loa: ${row.line}`);
      assert.ok(existsSync(join(process.cwd(), `public/voice/${row.slug}.mp3`)));
      assert.equal(byText.get(row.line)?.slug, row.slug);
    } else {
      // Dòng chỉ hiện trên HUD không được có audio: ranh giới warning-only
      assert.equal(row.slug, null);
      assert.equal(byText.has(row.line), false);
    }
  }
});

test("perception evidence comes from the same clip through both stacks", () => {
  const app = read("src/App.tsx");

  // Ảnh so sánh phải đi theo cặp cùng khung: một bên là bộ đang chạy, một bên
  // là dòng nghiên cứu. Thiếu một nửa thì phần so sánh mất ý nghĩa.
  for (const slug of ["a", "b"]) {
    assert.match(app, new RegExp(`/evidence/tv3-shipping-${slug}\\.jpg`));
    assert.match(app, new RegExp(`/evidence/tv3-research-${slug}\\.jpg`));
  }
  // Cặp ảnh đêm phải giữ nhãn "làn 0%": đó là ca hỏng, không được lặng lẽ bỏ.
  assert.match(app, /làn 0%/);
  assert.match(app, /không phải footage\s*\n?\s*của dự án/);

  for (const file of [
    "tv3-shipping-a.jpg", "tv3-research-a.jpg",
    "tv3-shipping-b.jpg", "tv3-research-b.jpg",
    "tv3-shipping-wide.jpg",
    "night-vn.jpg", "night-marked.jpg",
  ]) {
    assert.ok(existsSync(join(process.cwd(), `public/evidence/${file}`)), file);
  }

  // Dòng nghiên cứu luôn phải mang nhãn chưa triển khai, kể cả khi số của nó
  // đẹp hơn bản đang chạy.
  assert.match(app, /NGHIÊN CỨU/);
  assert.match(app, /chưa qua được cổng biên nên vẫn chưa được triển khai/);
  assert.match(app, /yolo11n · YOLOP/);
});

test("quality-gate ledger matches the snapshot shipped with this folder", () => {
  const fig = read("src/components/Figures.tsx");
  const snap = JSON.parse(read("src/data/gates.json"));

  // Snapshot nằm TRONG thư mục này, không đọc ra ngoài: Dockerfile chỉ copy
  // landing_v2 vào build context, và thư mục còn phải zip gửi người khác test.
  const expect = {
    "rw05_quality_gate_current.json": "fail",
    "rw06_quality_gate_v2.json": "pass",
    "rw07_calibration_gate.json": "blocked",
    "rw11_quality_gate.json": "pass",
  };
  for (const [file, status] of Object.entries(expect)) {
    assert.match(fig, new RegExp(file.replace(/\./g, "\\.")));
    assert.equal(snap.gates[file]?.status, status, file);
  }

  // Cổng trượt và cổng bị chặn phải còn trên trang.
  assert.match(fig, /TRƯỢT/);
  assert.match(fig, /BỊ CHẶN/);
  assert.match(fig, /metric_ttc_alerting_allowed = false/);
  assert.equal(snap.gates["rw07_calibration_gate.json"].metric_ttc_alerting_allowed, false);
  assert.equal(snap.gates["rw10_lane_review_gate_v2.json"].training_blocked, true);

  // Số trên trang phải khớp snapshot, không phải gõ tay rồi trôi dần.
  const rw05 = snap.gates["rw05_quality_gate_current.json"];
  assert.match(read("src/components/Figures.tsx"),
    new RegExp(`recall ${rw05.maneuver_recall.toFixed(2)} \\(${rw05.maneuver_matched_events}/${rw05.maneuver_ground_truth_events}\\)`));

  // Độ trễ ứng viên phải cao hơn bản đang chạy ở cả ba nhánh — đó là lý do
  // baseline ở lại, nên nếu số đảo chiều thì lập luận trên trang sai.
  const rows = [...fig.matchAll(
    /branch: "(.*?)",\s*\n\s*run: "(.*?)", cand: "(.*?)",\s*\n\s*runP50: ([\d.]+), candP50: ([\d.]+), runP95: ([\d.]+), candP95: ([\d.]+)/g,
  )].map(([, branch, run, cand, a1, a2, b1, b2]) => ({
    branch, run, cand, runP50: +a1, candP50: +a2, runP95: +b1, candP95: +b2,
  }));
  assert.equal(rows.length, 3);
  for (const r of rows) {
    assert.ok(r.candP50 > r.runP50, `${r.branch}: ứng viên phải chậm hơn ở p50`);
    assert.ok(r.candP95 > r.runP95, `${r.branch}: ứng viên phải chậm hơn ở p95`);
    // Bội số in trên hình được tính tại chỗ từ hai số này, nên không thể lệch.
    assert.ok(r.candP50 / r.runP50 >= 1.5);
    // Tên model phải in ra thật, không được thay bằng nhãn vai trò.
    assert.ok(r.run.length > 3 && r.cand.length > 3, r.branch);
  }
  assert.match(fig, /yolo11n/);
  assert.match(fig, /yolop_lane_detection_640/);
});

test("snapshot still matches web_demo when the full repo is present", (t) => {
  // Trong Docker và trong bản zip chỉ có landing_v2, nên phép đối chiếu ngược
  // này bỏ qua thay vì đổ. Nó chỉ chạy khi có repo đầy đủ.
  const evalDir = join(process.cwd(), "../../web_demo/evaluation");
  if (!existsSync(evalDir)) {
    t.skip("không có web_demo/evaluation — bỏ qua phép đối chiếu ngược");
    return;
  }
  const snap = JSON.parse(read("src/data/gates.json"));
  for (const [file, entry] of Object.entries(snap.gates)) {
    const raw = readFileSync(join(evalDir, file));
    const sha = createHash("sha256").update(raw).digest("hex");
    assert.equal(sha, entry.sha256,
      `${file} đã đổi — chạy lại tools/snapshot_gates.py rồi cập nhật trang`);
  }
});

test("the 3D block ships self-hosted and runs under a strict CSP", () => {
  const app = read("src/App.tsx");
  const page = read("public/3d/corridor.html");
  const entry = read("public/3d/corridor.js");
  const parts = read("public/3d/roadwatch-parts.js");
  const stage = read("public/3d/three-d-stage.js");

  // Nhúng bằng iframe: three.js không được vào bundle chính, và khối này hỏng
  // thì trang vẫn chạy.
  assert.match(app, /src="\/3d\/corridor\.html"/);
  assert.match(app, /loading="lazy"/);
  assert.match(app, /MÔ HÌNH KHÁI NIỆM · KHÔNG PHẢI ĐẦU RA RUNTIME/);

  // CSP của trang là `script-src 'self'`, không có 'unsafe-inline'. Mọi script
  // inline đều bị chặn — kể cả <script type="importmap">, và import map thì
  // KHÔNG thể để ngoài file. Nên trang không được có script inline nào, và
  // không được còn bare specifier 'three' để phải phân giải.
  assert.doesNotMatch(page, /<script type="importmap"/);
  assert.doesNotMatch(page, /<script(?![^>]*\ssrc=)[^>]*>\s*\S/);
  for (const [name, src] of [["corridor.js", entry], ["roadwatch-parts.js", parts]]) {
    assert.doesNotMatch(src, /from ['"]three['"]/, name);
    assert.match(src, /from ['"]\.\/vendor\/three\/three\.module\.js['"]/, name);
  }
  assert.doesNotMatch(stage.replace(/\/\*[\s\S]*?\*\//g, ""), /import\(['"]three/);

  // Các addon của three (OrbitControls, exporter) TỰ import 'three' bên trong.
  // Không có import map thì chính chúng là chỗ hỏng cuối cùng, và lỗi hiện ra
  // y hệt lỗi ở lớp trên nên rất dễ tưởng đã sửa xong.
  for (const f of ["OrbitControls.js", "OBJExporter.js", "GLTFExporter.js"]) {
    const src = read(`public/3d/vendor/three/addons/${f}`);
    assert.doesNotMatch(src, /from ['"]three['"]/, f);
    assert.match(src, /from ['"]\.\.\/three\.module\.js['"]/, f);
  }

  // Chạy được offline trong Docker và trong bản zip: không đường tải nào ra CDN.
  for (const [name, src] of [["corridor.html", page], ["corridor.js", entry], ["parts", parts]]) {
    assert.doesNotMatch(src, /https?:\/\/(unpkg|cdn|esm|jsdelivr)/i, name);
  }

  for (const f of [
    "public/3d/vendor/three/three.module.js",
    "public/3d/vendor/three/three.core.js",
    "public/3d/vendor/three/LICENSE",
    "public/3d/vendor/three/addons/OrbitControls.js",
    "public/3d/corridor.js",
    "public/3d/roadwatch-parts.js",
    "public/3d/three-d-stage.js",
  ]) {
    assert.ok(existsSync(join(process.cwd(), f)), f);
  }
});


test("nginx allows the same-origin 3D iframe without opening framing to others", () => {
  const conf = read("nginx.conf");

  // frame-ancestors 'none' chặn cả chính mình -> khối 3D thành khung trắng.
  // 'self' vẫn chặn site khác nhúng trang này, đó mới là thứ cần chặn.
  assert.match(conf, /frame-ancestors 'self'/);
  assert.doesNotMatch(conf, /frame-ancestors 'none'/);
  assert.match(conf, /X-Frame-Options "SAMEORIGIN"/);
  assert.doesNotMatch(conf, /X-Frame-Options "DENY"/);
  // Không được nới script-src: ba lỗi eval trong console đến từ tiện ích mở
  // rộng của trình duyệt, không phải từ trang.
  assert.match(conf, /script-src 'self'/);
  assert.doesNotMatch(conf, /unsafe-eval/);
});

test("footer carries the safety boundary and only verifiable facts", () => {
  const app = read("src/App.tsx");
  const footer = app.slice(app.indexOf("<footer"), app.indexOf("</footer>"));

  // Ranh giới cảnh báo-only phải nằm trong chân trang, ở mọi bản build.
  assert.match(footer, /không tự lái, không phanh, không đánh lái/);
  assert.match(footer, /chưa được chứng nhận an toàn/);

  // Repo trong chân trang phải khớp remote thật; PROJECT_BRIEF.md còn trỏ tới
  // org Cohort-2 cũ nên không dùng nó làm nguồn.
  assert.match(app, /AI20K-Build-Phase-Cohort-3\/P-162/);

  // Mọi liên kết trong chân trang phải trỏ tới mục có thật trên trang.
  const navBlock = app.slice(app.indexOf("const FOOTER_NAV"), app.indexOf("const STATUS"));
  for (const [, href] of [...navBlock.matchAll(/"(#[a-z0-9]+)"/g)]) {
    assert.match(app, new RegExp(`id="${href.slice(1)}"`), href);
  }

  // Ngày dựng đến từ vite.config, không phải chuỗi gõ tay rồi để mốc.
  assert.match(footer, /\{__BUILD_DATE__\}/);
  assert.match(read("vite.config.ts"), /__BUILD_DATE__/);
});
