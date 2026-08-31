# ADAS Landing Page

Trang cổng chào. Khách xem ~8 giây rồi bấm sang site kỹ thuật thật.
Mục tiêu: gây ấn tượng + cho hiểu sơ hệ thống ADAS của nhóm làm được gì.
Đây KHÔNG phải công cụ visualize dữ liệu. Mọi con số chỉ để trang trí.

## Stack — không tự thêm gì ngoài danh sách này
- Vite 8 + React 19 + TypeScript
- Tailwind v4 (@tailwindcss/vite), shadcn/ui: base = Base UI, style = Vega
- GSAP + @gsap/react cho MỌI animation
- Hero là Canvas 2D thuần

## Cấm
- three.js, react-three-fiber, Motion/framer-motion, Lottie, Rive
- state management, router, form library
- localStorage / sessionStorage
- font Inter, Roboto, Open Sans, system-ui
- gradient tím-xanh, lưới 3 card đều nhau, glassmorphism mặc định

## Hướng thẩm mỹ
Nghĩ về: đây là màn hình của một hệ thống nhận thức đang chạy, không phải trang SaaS.
- Nền tối gần đen. Một màu nhấn duy nhất cho trajectory.
- Heading dùng sans hình học; số liệu và nhãn detection dùng mono.
- Chênh lệch weight lớn (300 vs 700). Nhảy size >= 2.5x.
- Chuyển động phải giải thích được điều gì đó về hệ thống. Không thì bỏ.

## Ngân sách — kiểm tra trước khi báo xong
- JS <= 120KB gzip
- Hero vẽ frame đầu trong <= 2s trên 4G mô phỏng
- 60fps khi throttle CPU 4x

## Bắt buộc
- gsap.matchMedia() cho prefers-reduced-motion: tắt loop, hiện frame tĩnh cảnh 1
- Dừng rAF khi tab ẩn (visibilitychange) và khi hero ra khỏi viewport (IntersectionObserver)
- Mọi màu qua CSS variable trong globals.css, không hardcode hex trong component