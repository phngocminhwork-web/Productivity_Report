# EM Data agent rules

## Mục tiêu
- Duy trì Productivity Report cho các nhóm máy `Cắt` (`EM_01`–`EM_10`, `ATOM_01`–`ATOM_13`), `Auto Marking` (`AM_01`–`AM_03`), và `Laser Punching` (`LP_01`–`LP_05`) tại `http://127.0.0.1:8765/` và Vercel `https://productivity-report-chi.vercel.app/`.
- Nguồn dữ liệu ưu tiên các file SQLite `.db` trong `EM_DATA_ROOT` (`_find_db` ưu tiên `<MACHINE_ID>_Component.db` như `EM_06_Component.db`, `EM_07_Component.db`, rồi mới đến `<MACHINE_ID>.db`, `Auto Marking 02.db`, `Auto Marking 03.db`) đọc read-only (`?mode=ro`); fallback về WorkLog `.dat` hoặc JSON tĩnh (`productivity_web/data/auto_marking_*.json`).
- Các máy `EM_*` (trừ `EM_06`, `EM_07`) dùng `worklog_analysis/awc_to_db.py` đọc trực tiếp `MachineInfo.db` (`done_info` + `cuttime_info`, gồm cả phiên `cuttime_info` chưa khớp `done_info` dạng `AWC-CUT` với `pieces = 0`, fallback `cut_s = done_usedseconds * max(done_cnt, 1)`, `feed_mm = 0.0`) sang schema `cycles` (`pieces = done_cnt * layer`, lấy `part_name` làm `model`); tất cả máy `Cắt` (gồm `EM_02`) đều quy đổi `pairs`.
- Client PC sync: `scripts/ClientFileSync.bat` và `scripts/client_sync/Sync_EM_01.bat`..`Sync_EM_10.bat` tạo Scheduled Task chạy ẩn mỗi phút (highest privilege, trigger at logon) copy `C:\TroCutCAD\AWCPrograms\MachineInfo.db` sang `\\192.168.43.90\Server_Data\EM_01.db`..`EM_10.db` (riêng `EM_06`, `EM_07` sync sang `EM_06_Component.db`, `EM_07_Component.db`).
- Giao diện chính là Next.js static export (`productivity_frontend/` → `productivity_frontend/out/`, đồng bộ `index.html` và `_next/` ra thư mục gốc cho Vercel; `productivity_web/static/` là fallback khi không có `out/`).
- Tài liệu tổng quan cho GitHub nằm tại `README.md` (tiếng Anh: kiến trúc Factory Server/Cloudflare Worker/KV, đồng bộ client PC, quy ước ca/ngày sản xuất, API và lệnh kiểm thử).

## Factory Server & Proxy
- Trên máy factory server (`192.168.43.90` / `LEAN20`), Scheduled Task `FactoryAPIServer-ProductivityReport` tự chạy lúc đăng nhập: `uvicorn` trên `127.0.0.1:8765` (`EM_DATA_ROOT=C:\Users\LEAN20\Documents\EM_Data\Server_Data`) + Cloudflare Quick Tunnel + cập nhật upstream vào Cloudflare Worker `factory-api` (`https://factory-api.phngocminh-work.workers.dev`).
- Vercel đọc live qua `FACTORY_API_URL` + `FACTORY_API_KEY` (proxy mode trong `productivity_web/app.py`, giữ `User-Agent: Mozilla/5.0` và `Accept-Encoding: gzip` để nhận/giải nén response nén từ tunnel; `FACTORY_API_TIMEOUT=4`, `FACTORY_OFFLINE_COOLDOWN=15`); `app.py` bật `GZipMiddleware(minimum_size=1024, compresslevel=4)`, cache in-memory TTL 30s cho cả local mode (theo `mtime_ns` của `.db`) và proxy mode (`machines`, `bao_cao_ca.csv`, `report`), trả `Cache-Control: public, max-age=0, s-maxage=30, stale-while-revalidate=30` cho dữ liệu live (`no-store` cho `/api/health` và offline fallback) và `public, max-age=31536000, immutable` cho `/_next/static/*` (cùng rule `headers` trong `vercel.json`).
- Khi Factory Server offline, proxy mode ưu tiên tải snapshot từ **Cloudflare KV** trên Worker `factory-api` (`GET /snapshot/<key>` qua `kv_get()` kèm cache TTL 60s, `kv_offline_until` không kích hoạt khi gặp `404`, `snapshot_source: "kv"` trong `app.py`), rồi mới fallback về `productivity_web/data/snapshots/` (`machines.json` + `<MACHINE_ID>.json.gz`, ưu tiên `synced_at` từ `machines.json`) và `.db`/`auto_marking_*.json` cũ (thư mục gốc repo không còn lưu `EM_02.db`, `EM_06.db`, `EM_07.db`, `bao_cao_ca.csv`).
- Worker `factory-api` (`scripts/factory_worker/worker.mjs`, `scripts/factory_worker/metadata.json`) bind KV `SNAPSHOT_KV` (`PRODUCTIVITY_SNAPSHOT_KV`, namespace `c80ba15e2c604506ae6695058f66a9b8`) cho 2 route `PUT/GET /snapshot/:key` (xác thực `X-API-Key`, allowlist `machines.json`, `bao_cao_ca.csv`, `^[A-Z0-9_]+\.json\.gz$`).
- Đồng bộ snapshot từ `LEAN20` qua `scripts/sync_static_snapshot.py --upload` (`scripts/sync_static_snapshot.ps1 -Upload`, SHA-256 bỏ qua `synced_at` + `.upload_manifest.json`, `User-Agent: Mozilla/5.0` tránh Cloudflare 1010) theo task `FactorySnapshotKV-ProductivityReport` (`scripts/install_kv_snapshot_task.ps1`, `12:00` và `16:20`, Thứ Hai–Thứ Bảy), hoặc `-Push` khi cần đẩy vào git.
- Lưu ý trên máy `192.168.43.90`: cổng `8765` do Factory API Server giữ; không chạy thêm instance local cùng cổng; `FACTORY_API_KEY` đặt ở scope **User** (`SA\lean20`), cố tình **không** đặt `FACTORY_API_URL` ở Machine/User scope (chỉ truyền trong process của task snapshot) để `uvicorn` không tự proxy ngược vào Worker.

## Bắt buộc
- Trả lời và giao diện bằng tiếng Việt; ngắn gọn, trực diện.
- Không sửa `productivity_app/`.
- Không dùng PowerShell `Get-Content`, `-replace`, `Set-Content` cho file UTF-8; dùng tool read/edit/write.
- Không commit nếu người dùng chưa yêu cầu.
- Ngày sản xuất tính `07:10 → 07:10`. Record `00:00–07:09` thuộc ngày trước đó.
- `WorkTime` âm trong `(-86400, 0)` được cộng `86400`, flag vẫn giữ lại.
- Ngưỡng đôi là `>650`; divisor theo tổng chi tiết của ngày sản xuất.
- Panel Dừng máy dùng `state.stopDay` (`#stopDay`, hỗ trợ `Tất cả ngày`), lọc gap `>= 3 phút`, hiển thị `start_at → end_at · duration`; mục “Chi tiết theo giờ” tổng hợp theo bộ lọc ngày/phạm vi ở `FilterDeck`, không dùng dropdown ngày riêng.
- Không thêm tính năng ngoài phạm vi yêu cầu; ưu tiên tận dụng helper/API có sẵn.
- Khi xuất dữ liệu theo ca, dùng các cột `may`, `ngay`, `ca`, `thoi_gian_may_chay`, `thoi_gian_may_dung`, `san_luong_thuc_te`; `san_luong_thuc_te` là `WorkCount`, không thay bằng `pairs`.
- Xuất dữ liệu theo ca (`bao_cao_ca.csv`): Ca 1 từ 07:00–14:00; Ca 2 từ 14:00–22:00; Ca 3 từ 22:00–07:00 hôm sau; `ngay` của ca 3 là ngày bắt đầu ca, không thay đổi ngày sản xuất `07:10 → 07:10`.
- Filter Phạm vi (`window`): `full` (`3 ca`), `two_shifts` (`2 ca`: `Ngày 07:10–19:10`, `Đêm 19:10–07:10`), `admin` (`Hành chính 07:10–16:10`); mặc định trên UI (`defaultWindowForMachine`) là `admin` cho `EM_01`, `EM_06`–`EM_10` và `full` cho `EM_02`–`EM_05` cùng các máy khác; lọc theo `RecordTime`, giữ nguyên divisor đôi theo tổng chi tiết của cả ngày sản xuất, và trả payload rỗng (`200 OK`) khi phạm vi hợp lệ không có record.
- Khi chọn filter `3 ca` (`full`), giao diện web thể hiện theo 3 ca (`shifts_3`): `Ca 1 06:00–14:00`, `Ca 2 14:00–22:00`, `Ca 3 22:00–06:00`; khi chọn `2 ca` (`two_shifts`), thể hiện theo 2 ca `Ngày 07:10–19:10` / `Đêm 19:10–07:10` (giữ nguyên `SHIFTS` Ngày/Đêm cho báo cáo HTML/Excel tĩnh).
- Giao diện `productivity_frontend`:
  - 4 tab điều hướng: `Tổng quan` (`overview`, chỉ hiện card các máy đang kết nối, ẩn `FilterDeck`/`MachineDeck`, có 4 KPI tổng hợp + 2 biểu đồ Recharts hiệu suất theo máy & giờ chạy theo máy; không gọi trùng `reportQuery` riêng cho máy đang chọn và trì hoãn `/bao_cao_ca.csv` cho tới khi rời `overview`) → `Sản lượng` (`daily`, biểu đồ cột kèm đường nối xu hướng) → `Dừng máy` (`stop`) → `Sản phẩm` (`model`); `DailyHourlyView`, `DowntimeView`, `ModelView` được tách chunk qua `next/dynamic` và `reportQuery` dùng `placeholderData: keepPreviousData`.
  - Tất cả biểu đồ cột dùng `cursor={false}` và hiệu ứng hover `chartActiveBarProps()` (viền + glow dịu trùng màu cột); hiển thị quy đổi `Đôi` cho tất cả máy `Cắt` (gồm `EM_02`) qua `showsPairs()`.
  - Hỗ trợ ẩn/hiện sidebar desktop (`#sidebarHideBtn` / `#sidebarShowBtn`), chuyển ngôn ngữ `VI/EN` (`#langToggle`), và Light/Dark mode (`#themeToggle`).
  - `#apiChip` hiển thị thời điểm cập nhật gần nhất (`HH:mm dd-mm`, tooltip đầy đủ `synced_at`), auto-refresh 60s (`refetchInterval: 60_000`), và giữ hiển thị khi ẩn sidebar; `#serverHost` hiển thị địa chỉ server.
  - Ngày hiển thị theo định dạng `dd-mm-yyyy` / `dd-mm` (giữ `YYYY-MM-DD` cho API query, `<input type="date">`, và CSV export).
  - Trong `MachineDeck`, nhóm `Cắt` hiển thị `EM` và `ATOM` thành 2 hàng riêng.
  - Bảng `Sản lượng theo ngày & giờ` thu gọn các dòng ca mặc định (`expandedDays`) và căn cột ca theo `showsPairs()`.

## Lệnh verify
- Python: `& ".\.venv\Scripts\python.exe" -m pytest worklog_analysis/tests productivity_web/tests -q` (hoặc `uv run --with pytest --with httpx --with-requirements requirements.txt python -m pytest worklog_analysis/tests productivity_web/tests -q`)
- Frontend: `npm --prefix productivity_frontend run typecheck`, `npm --prefix productivity_frontend run lint`, `npm --prefix productivity_frontend test`
- Build static export: `$env:NEXT_EXPORT="1"; npm --prefix productivity_frontend run build` (sau đó đồng bộ `productivity_frontend/out/index.html` và `out/_next/` ra thư mục gốc)
- JS syntax (fallback): `node --check productivity_web\static\app.js`
- Browser QA: `node "C:\Users\LEAN20\.claude\skills\browser-automation\browser.mjs" "http://127.0.0.1:8765/" --wait ".kpi" --script "C:\Users\LEAN20\AppData\Local\Temp\opencode\qa_productivity_web.mjs"`
- Hallmark lint: `node "C:\Users\LEAN20\.agents\skills\hallmark\scripts\sloplint.mjs" productivity_web\static --genre modern-minimal --scope app --render --url "http://127.0.0.1:8765/" --kept`

## Tools đã cài
- Ponytail OpenCode plugin: `@dietrichgebert/ponytail`, cài global qua `opencode plugin @dietrichgebert/ponytail -g`. Chế độ làm việc: `full` — smallest complete change, đọc code trước khi sửa, mỗi logic có test nhỏ.
- Hallmark skill: `~/.agents/skills/hallmark`, cài qua `npx skills add nutlope/hallmark -g --agent opencode`. Scope cho dự án này: app screen, redesign UI/CSS only; giữ nguyên endpoint, ID, handler, filter, logic production-day và Dừng máy.
- Browser render cho Hallmark cần `CHROME_PATH` trỏ tới Chromium có sẵn trong hệ thống.

## Kiểm tra trước khi bàn giao
- `pytest` xanh, `node --check` OK.
- Browser QA: 0 console error, 0 failed request, desktop/mobile không overflow.
- Mục “Chi tiết theo giờ” tổng hợp đúng theo bộ lọc ngày ở trên cùng; bảng Dừng máy lọc độc lập theo `#stopDay`.
- Đổi “Phạm vi” (`3 ca` / `2 ca` / `Hành chính`) tự động cập nhật dữ liệu đúng khung giờ; khi chọn `3 ca` hiển thị theo `Ca 1 06:00–14:00`, `Ca 2 14:00–22:00`, `Ca 3 22:00–06:00`; khi chọn `2 ca` hiển thị theo `Ngày 07:10–19:10` / `Đêm 19:10–07:10`.
- Giữ `.hallmark/compare.html` khi chạy Hallmark redesign; không xóa artifact so sánh.
