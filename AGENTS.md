# EM Data agent rules

## Mục tiêu
- Duy trì Productivity Report cho `EM_06` / `EM_07` tại `http://127.0.0.1:8765/`.
- Nguồn dữ liệu là WorkLog `.dat`; website đọc qua API FastAPI, không dùng SQLite/OEE DB.

## Bắt buộc
- Trả lời và giao diện bằng tiếng Việt; ngắn gọn, trực diện.
- Không sửa `productivity_app/`.
- Không dùng PowerShell `Get-Content`, `-replace`, `Set-Content` cho file UTF-8; dùng tool read/edit/write.
- Không commit nếu người dùng chưa yêu cầu.
- Ngày sản xuất tính `07:10 → 07:10`. Record `00:00–07:09` thuộc ngày trước đó.
- `WorkTime` âm trong `(-86400, 0)` được cộng `86400`, flag vẫn giữ lại.
- Ngưỡng đôi là `>650`; divisor theo tổng chi tiết của ngày sản xuất.
- Panel Dừng máy dùng chung `state.hourDay` từ “Chi tiết theo giờ”, lọc gap `>= 3 phút`, hiển thị `start_at → end_at · duration`.
- Không thêm tính năng ngoài phạm vi yêu cầu; ưu tiên tận dụng helper/API có sẵn.
- Khi xuất dữ liệu theo ca, dùng các cột `may`, `ngay`, `ca`, `thoi_gian_may_chay`, `thoi_gian_may_dung`, `san_luong_thuc_te`; `san_luong_thuc_te` là `WorkCount`, không thay bằng `pairs`.
- Ca 1 từ 07:00–14:00; Ca 2 từ 14:00–22:00; Ca 3 từ 22:00–07:00 hôm sau; `ngay` của ca 3 là ngày bắt đầu ca, không thay đổi ngày sản xuất `07:10 → 07:10`.

## Lệnh verify
- Python: `& "C:\Users\LEAN20\Documents\EM_Data\productivity_app\.venv\Scripts\python.exe" -m pytest worklog_analysis/tests productivity_web/tests -q`
- JS syntax: `node --check productivity_web\static\app.js`
- Browser QA: `node "C:\Users\LEAN20\.claude\skills\browser-automation\browser.mjs" "http://127.0.0.1:8765/" --wait ".kpi" --script "C:\Users\LEAN20\AppData\Local\Temp\opencode\qa_productivity_web.mjs"`
- Hallmark lint: `node "C:\Users\LEAN20\.agents\skills\hallmark\scripts\sloplint.mjs" productivity_web\static --genre modern-minimal --scope app --render --url "http://127.0.0.1:8765/" --kept`

## Tools đã cài
- Ponytail OpenCode plugin: `@dietrichgebert/ponytail`, cài global qua `opencode plugin @dietrichgebert/ponytail -g`. Chế độ làm việc: `full` — smallest complete change, đọc code trước khi sửa, mỗi logic có test nhỏ.
- Hallmark skill: `~/.agents/skills/hallmark`, cài qua `npx skills add nutlope/hallmark -g --agent opencode`. Scope cho dự án này: app screen, redesign UI/CSS only; giữ nguyên endpoint, ID, handler, filter, logic production-day và Dừng máy.
- Browser render cho Hallmark cần `CHROME_PATH` trỏ tới Chromium có sẵn trong hệ thống.

## Kiểm tra trước khi bàn giao
- `pytest` xanh, `node --check` OK.
- Browser QA: 0 console error, 0 failed request, desktop/mobile không overflow.
- Đổi ngày ở “Chi tiết theo giờ” phải đổi cả bảng Dừng máy.
- Giữ `.hallmark/compare.html` khi chạy Hallmark redesign; không xóa artifact so sánh.
