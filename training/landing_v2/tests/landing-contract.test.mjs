import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { join } from "node:path";

const read = (path) => readFileSync(join(process.cwd(), path), "utf8");

test("hero explains every audio state without claiming calibrated distance", () => {
  const hero = read("src/components/AdasHero.tsx");
  const scene = read("src/lib/heroScene.ts");

  assert.equal(
    (hero.match(/tl\.to\(state\.voice, \{ alpha: 1/g) ?? []).length,
    3,
    "FCW, cut-in and VRU must each show an active voice warning",
  );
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
  assert.match(app, /Không gửi lệnh tới phanh/);
  assert.match(app, /HUD · KHÔNG ĐỌC SỐ/);
  assert.match(app, /AI20K Build Cohort 3/);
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
