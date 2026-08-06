# 📜 Bộ Nguyên Tắc Lập Trình (Team Guidelines)
**Dự án:** RoadWatch Copilot  
**Quy mô team:** 4 thành viên  

Tài liệu này quy định các chuẩn mực làm việc chung của toàn bộ team nhằm đảm bảo dự án phát triển mượt mà, hạn chế xung đột code (conflict) và đáp ứng chính xác các yêu cầu từ Ban Tổ Chức (BTC) AI20K.

> [!IMPORTANT]
> Tất cả các thành viên bắt buộc phải đọc kỹ và tuân thủ tuyệt đối các nguyên tắc dưới đây trước khi bắt đầu viết dòng code đầu tiên.

---

## 📌 PHẦN 1: Quản Lý Source Code (Git & GitHub)

### 1. Cấu trúc nhánh (Branching Model)
Dự án áp dụng mô hình Git Flow rút gọn với 3 cấp độ nhánh để đảm bảo luồng code luôn ổn định:

- **`main` (hoặc `master`)**: Nhánh code chạy thực tế (Production-ready). **Tuyệt đối không push trực tiếp** lên nhánh này.
- **`develop`**: Nhánh hội tụ code của cả team để test tích hợp. Chỉ nhận code thông qua Pull Request (PR).
- **`feat/*`, `fix/*`, `refactor/*`**: Nhánh làm việc cá nhân, được tách ra từ `develop`.
  - *Ví dụ:* `feat/yolo-tracking`, `fix/camera-stream`

### 2. Tiêu chuẩn Commit Message
Team sử dụng chuẩn **Conventional Commits** kèm theo tiền tố thư mục (Monorepo) để dễ dàng tracking code đang được sửa ở service nào.

**Cú pháp:**
```text
<loại_commit>(<thư_mục>): <mô_tả_ngắn_gọn>
```

**Các loại commit (Type):**
- `feat`: Tính năng mới
- `fix`: Sửa lỗi
- `refactor`: Tái cấu trúc code (không đổi logic)
- `docs`: Cập nhật tài liệu

**Ví dụ thực tế:**
- `feat(edge): thêm model nhận diện biển báo`
- `fix(web): lỗi tràn viền dashboard`
- `docs(core): update tài liệu API`

**Quy tắc đánh dấu Version (Bắt buộc):**
Mỗi lần kết thúc một phiên làm việc hoặc chạy thử code (dù **thành công hay thất bại**), bạn bắt buộc phải commit và ghi kèm version tăng dần tính từ `v1` ở cuối commit message. Việc này giúp team theo dõi được quá trình fix bug tốn bao nhiêu lần thử.
- *Ví dụ hoàn thành:* `feat(edge): tích hợp xong YOLOv8 - v1`
- *Ví dụ thất bại (lưu tạm):* `fix(edge): đang debug lỗi load model ONNX - v2`
- *Ví dụ sửa lại:* `fix(edge): sửa thành công lỗi model ONNX - v3`

### 3. Bảo mật thông tin nhạy cảm
> [!WARNING]
> **Tuyệt đối không bao giờ** commit file `.env` lên GitHub (đặc biệt là các file chứa LangSmith API Key, OpenAI Key, v.v.).

- Chỉ cập nhật các keys/variables mới vào file `.env.example`.
- File `.env.example` sẽ được push lên để các thành viên khác lấy làm mẫu và tự cấu hình `.env` trên máy cá nhân.

---

## 📌 PHẦN 2: Quy Trình Code & Kiểm Thử

### 4. Môi trường chuẩn: Ubuntu
Để đảm bảo tính đồng nhất giữa môi trường dev và thiết bị biên (Jetson Orin Nano), toàn bộ hệ thống, chức năng, và các script build phải được thiết kế, lập trình và chạy thành công trên nền tảng hệ điều hành **Ubuntu** (hoặc WSL2 trên Windows).

### 5. Kỷ luật "Code đến đâu - Test đến đó"
Chất lượng hệ thống được đặt lên hàng đầu. Tuyệt đối không để lại bug sang ngày hôm sau hay đẩy trách nhiệm test cho người khác.
- Mọi tính năng mới **bắt buộc** phải đi kèm Test Case.
- Quy trình chuẩn: `Code xong → Chạy Test → Fix lỗi ngay lập tức`.

### 6. Kiểm tra chéo toàn hệ thống (Integration Test)
Trước khi tạo Pull Request (PR) gộp code cá nhân vào nhánh `develop`, người dev **bắt buộc phải chạy thử toàn bộ hệ thống** để đảm bảo module của mình không làm "sập" các module khác (vd: Backend làm lỗi Frontend).

> [!TIP]
> **Lệnh kiểm tra:**
> ```bash
> make run-demo
> # hoặc
> docker compose up --build
> ```

### 6.1. Quy tắc cấu trúc Docker cho AI Training
> [!IMPORTANT]
> Đối với việc phát triển và huấn luyện mô hình trong thư mục `training/`:
> - **Kiến trúc Modular:** Mỗi bài toán (ví dụ: nhận diện biển báo, phân tích hành vi) phải được tách thành một thư mục con riêng biệt.
> - **Cách ly môi trường:** Mỗi module **PHẢI CÓ `Dockerfile` và `requirements.txt` độc lập**. Tuyệt đối không dùng chung một Dockerfile khổng lồ ở thư mục gốc để tránh xung đột thư viện. Xem chi tiết tại `training/README.md`.

---

## 📌 PHẦN 3: Quản Lý Tài Nguyên & Yêu Cầu BTC

### 7. Quản lý Dữ liệu lớn nghiêm ngặt
Để tránh làm phình to repository, dự án áp dụng chính sách cấm push dữ liệu lớn. Các định dạng này đã được cấu hình tự động chặn trong `.gitignore`.

- **Danh sách cấm:** `.pt`, `.onnx` (Models), `.mp4`, `.avi` (Video Test), file Data lớn.
- **Cách xử lý:** Mọi tài nguyên này phải được upload lên **Thư mục Google Drive Dự Án**, sau đó tải về máy cá nhân để chạy cục bộ.

### 8. Kỷ luật cập nhật Worklog
Không đợi đến cuối tuần hay khi kết thúc dự án mới viết báo cáo. Bất cứ khi nào hoàn thành xong một task/tính năng, thành viên phải cập nhật ngay lập tức tiến độ vào file `docs/WORKLOG.md`.

### 9. Báo cáo sử dụng AI minh bạch (AI Usage Logging)
> [!IMPORTANT]
> Đây là yêu cầu bắt buộc để chấm điểm từ Ban Tổ Chức (BTC). Mọi hành vi thiếu minh bạch sẽ ảnh hưởng nghiêm trọng đến điểm số của toàn team.

- **Auto-logging:** Mọi thành viên ngay sau khi clone repo phải chạy lệnh dưới đây một lần duy nhất để kích hoạt hệ thống tracking tự động:
  ```bash
  bash scripts/setup_hooks.sh
  ```
- **Manual-logging:** Nếu sử dụng ChatGPT hoặc các web tool bên ngoài (không hỗ trợ auto-track), **bắt buộc** phải chạy lệnh log thủ công trước khi push code:
  ```bash
  bash scripts/_pyrun.sh scripts/log_manual.py --tool chatgpt --prompt "câu hỏi của bạn"
  ```
