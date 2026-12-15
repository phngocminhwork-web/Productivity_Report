# Productivity Report

Factory machine productivity analytics, REST API, and web dashboard for Cutting (`EM_01` to `EM_10`, `ATOM_01` to `ATOM_13`), Auto Marking (`AM_01` to `AM_03`), and Laser Punching (`LP_01` to `LP_05`) lines.

The application runs either directly against local factory data on port `8765` or in proxy mode on Vercel ([productivity-report-chi.vercel.app](https://productivity-report-chi.vercel.app/)) backed by a Cloudflare Quick Tunnel and Cloudflare KV snapshots.

## Architecture & Data Flow

```mermaid
flowchart LR
    PC["Client PCs (AWC MachineInfo.db)"] -->|"Every 1 min (ClientFileSync)"| Share["Factory Server Share (EM_DATA_ROOT)"]
    Share -->|"SQLite ?mode=ro / WorkLog .dat"| API["FastAPI Server (127.0.0.1:8765)"]
    API -->|"Cloudflare Quick Tunnel"| Worker["Cloudflare Worker (factory-api)"]
    Share -->|"Scheduled sync (every 5 min)"| KV["Cloudflare SNAPSHOT_KV"]
    Worker -->|"PUT/GET /snapshot/:key"| KV
    Vercel["Vercel App (app.py + Static Next.js)"] -->|"1. Live proxy (FACTORY_API_URL)"| Worker
    Vercel -->|"2. KV fallback"| KV
    Vercel -->|"3. Local snapshots / bundled JSON"| Local["productivity_web/data/"]
```

### Data Source Resolution

1. **Live Factory Proxy (`FACTORY_API_URL` set):** `productivity_web/app.py` proxies `/api/machines`, `/api/report`, `/api/health`, and `/bao_cao_ca.csv` to the factory upstream (`FACTORY_API_TIMEOUT=4`s, `FACTORY_OFFLINE_COOLDOWN=15`s, sending `User-Agent: Mozilla/5.0` and `Accept-Encoding: gzip`).
2. **Cloudflare KV Fallback:** If the tunnel is offline, the proxy fetches compressed snapshots from `<FACTORY_API_URL>/snapshot/<key>` via the Worker (`kv_get()` with a 60s in-memory TTL cache; HTTP `404` responses do not trigger offline cooldown).
3. **Local Files & Bundled Fallbacks:** In local mode (or when both upstream and KV are unavailable), the backend checks in order:
   - `productivity_web/data/snapshots/` (`machines.json` + `<MACHINE_ID>.json.gz`, when falling back in proxy mode).
   - SQLite `.db` files in `EM_DATA_ROOT` opened read-only (`?mode=ro`), prioritizing `<MACHINE_ID>_Component.db` (e.g. `EM_06_Component.db`, `EM_07_Component.db`) before `<MACHINE_ID>.db`:
     - Cutting tables (`cycles` schema) or raw AWC `MachineInfo.db` (`done_info` + `cuttime_info`, converted via `worklog_analysis/awc_to_db.py`).
     - Auto Marking tables (`fact_daily` and `fact_hourly`, e.g. `AutoMarking 01.db`).
   - Legacy `WorkLog/*.dat` directories for cutting machines (`20261127_EM06`, `20261127_EM07`, `EM_*`, `ATOM_*`, `LP_*`).
   - Static Auto Marking JSON files in `productivity_web/data/auto_marking_*.json`.

The backend enables `GZipMiddleware(minimum_size=1024, compresslevel=4)`, caches both local responses (keyed by `.db` `mtime_ns`) and live proxy responses (`machines`, `bao_cao_ca.csv`, `report`) in memory for 30s, sets `Cache-Control: public, max-age=0, s-maxage=30, stale-while-revalidate=30` on live API responses (`no-store` for `/api/health` and offline fallbacks), and serves `/_next/static/*` with `public, max-age=31536000, immutable` (mirrored in `vercel.json`).

### Client PC Sync & Snapshot Upload

- **Client PCs (`scripts/ClientFileSync.bat`, `scripts/client_sync/Sync_EM_01.bat` to `Sync_EM_10.bat`):** Registers a hidden Windows Scheduled Task (`Highest` run level, triggered at logon and repeating every 1 minute) that copies `C:\TroCutCAD\AWCPrograms\MachineInfo.db` to `\\192.168.43.90\Server_Data\EM_01.db`..`EM_10.db` (`EM_06` and `EM_07` sync to `EM_06_Component.db` and `EM_07_Component.db`). Uses `robocopy` with a PowerShell `FileShare.ReadWrite` atomic copy fallback when the source DB is locked.
- **Factory Server (`scripts/run_factory_server.ps1`):** Launches `uvicorn productivity_web.app:app --host 127.0.0.1 --port 8765` (with optional `-WithTunnel` for `cloudflared`). Keep `FACTORY_API_URL` unset on the factory host so `uvicorn` reads local `EM_DATA_ROOT` instead of proxying back into the Worker.
- **Cloudflare Worker (`scripts/factory_worker/worker.mjs`, `scripts/factory_worker/metadata.json`):** Binds `SNAPSHOT_KV` (`PRODUCTIVITY_SNAPSHOT_KV`, namespace `c80ba15e2c604506ae6695058f66a9b8`) for `PUT/GET /snapshot/:key` (key allowlist: `machines.json`, `bao_cao_ca.csv`, `^[A-Za-z0-9_]+\.json\.gz$`, authenticated via `X-API-Key`) and forwards all other routes to the Quick Tunnel upstream.
- **Snapshot Sync (`scripts/sync_static_snapshot.py`, `scripts/sync_static_snapshot.ps1`, `scripts/install_kv_snapshot_task.ps1`):** Exports `machines.json`, `<MACHINE_ID>.json.gz` (plus `<MACHINE_ID>_Component.json.gz` for `EM_06` and `EM_07`, keeping vamp data in `<MACHINE_ID>.json.gz`), and `bao_cao_ca.csv`. With `--upload` (`-Upload`), it hashes payloads with SHA-256 (ignoring `synced_at`, tracked in `.upload_manifest.json`) and uploads only changed keys to Worker KV. `install_kv_snapshot_task.ps1` registers the Windows Scheduled Task `FactorySnapshotKV-ProductivityReport` repeating every 5 minutes.

## Production Conventions & Business Logic

- **Production day (`07:10` to `07:10`):** Records timestamped between `00:00:00` and `07:09:59` belong to the previous calendar day.
- **Negative `WorkTime` handling:** Cut durations in `(-86400, 0)` are adjusted by `+86400` seconds while retaining the `NEGATIVE_CUT_TIME` flag.
- **Pair conversion (`PAIR_THRESHOLD = 650`):** All cutting machines (`EM_*`, `ATOM_*`, `LP_*`) compute `pairs` using a per-production-day divisor (`4` when `daily_pieces / 2 > 650`, otherwise `2`). Auto Marking machines (`AM_*`) report `pieces` only.
- **AWC `MachineInfo.db` parsing (`worklog_analysis/awc_to_db.py`):** Maps `done_cnt * layer` to `pieces` and `part_name` to `model`. Enclosing `cuttime_info` sessions allocate cut duration proportionally across matched `done_info` rows; unmatched `cuttime_info` sessions are emitted as `AWC-CUT` with `pieces = 0`, and unmatched `done_info` rows fall back to `cut_s = done_usedseconds * max(done_cnt, 1)` and `feed_mm = 0.0`.
- **Report windows (`window` parameter) & cut source:**
  - `full` (`3 shifts`): full `07:10 -> 07:10` production day; web UI displays `Ca 1 06:00-14:00`, `Ca 2 14:00-22:00`, and `Ca 3 22:00-06:00` (`shifts_3` / `daily_shifts_3`). Default for `EM_02` to `EM_05` and non-EM machines.
  - `two_shifts` (`2 shifts`): `Ngày 07:10-19:10` and `Đêm 19:10-07:10`.
  - `admin` (`Day shift`): `07:10-16:10`. Default in the web UI for `EM_01`, `EM_06` to `EM_10`, and `Overview` (over the trailing 30 days).
  - Windows filter by `RecordTime` while keeping the full-day pair divisor intact, and return `200 OK` with an empty payload when a valid window has no records.
  - For `EM_06` and `EM_07`, `source` toggles between `component` (`*_Component.db`, default when present) and `vamp` (`WorkLog` / base `.db`).
- **Downtime stops:** Stop gap analysis filters idle gaps `>= 3 minutes` (`180` seconds), reporting `start_at -> end_at` and duration. In the web UI, hourly breakdowns include a `#hourDay` date filter inside the Production view, while the Downtime table filters independently via `#stopDay` (including `All days`).
- **Shift CSV export (`/bao_cao_ca.csv`):** Exports columns `may`, `ngay`, `ca`, `thoi_gian_may_chay`, `thoi_gian_may_dung`, `san_luong_thuc_te` (`san_luong_thuc_te` uses `WorkCount`, not `pairs`). Shift ranges for CSV reporting are Shift 1 (`07:00-14:00`), Shift 2 (`14:00-22:00`), and Shift 3 (`22:00-07:00` next day, keyed to the shift start date).

## Web Dashboard (`productivity_frontend`)

Built with Next.js 16, React 19, TypeScript, Tailwind CSS, TanStack Query, Recharts, and Zod, exported statically to `productivity_frontend/out/` and mirrored to the repo root (`index.html` and `_next/`). `DailyHourlyView`, `DowntimeView`, and `ModelView` are code-split via `next/dynamic`, and `/bao_cao_ca.csv` loading is deferred until leaving `Overview`.

- **4 navigation views:**
  - `Overview`: summarizes live machines over the trailing 30 days with 4 aggregate KPIs, live machine cards, and utilization/runtime charts.
  - `Production`: daily output bars with trend lines, `layer` breakdown for EM AWC machines, collapsible shift subrows, and hourly production details filtered by `#hourDay`.
  - `Downtime`: idle gap duration buckets and stop event log filtered by `#stopDay`.
  - `Models`: output distribution and runtime by part/model.
- **Controls:** `VI/EN` language toggle, Light/Dark theme toggle, collapsible desktop sidebar, and 60-second automatic refresh (`#apiChip` displays the latest `synced_at` timestamp).

## Repository Structure

| Path | Purpose |
|---|---|
| `app.py`, `vercel.json`, `requirements.txt` | Vercel FastAPI entrypoint and Python runtime dependencies (`fastapi`, `openpyxl`) |
| `productivity_web/` | FastAPI server (`app.py`), fallback static UI (`static/`), Auto Marking JSON (`data/`), and backend tests (`tests/`) |
| `productivity_frontend/` | Next.js frontend source (`src/`), static export (`out/`), Vitest unit tests, and Playwright E2E config (`e2e/`) |
| `worklog_analysis/` | Core parser/analyzer (`analyzer.py`), AWC DB converter (`awc_to_db.py`), HTML/Excel/JSON emitters (`report.py`, `html_report.py`, `shift_report.py`), CLI (`__main__.py`), and tests |
| `scripts/` | Factory server launcher, KV snapshot sync/upload scripts, client PC sync `.bat` scripts, and Cloudflare Worker (`factory_worker/`) |
| `index.html`, `_next/` | Static frontend export synced from `productivity_frontend/out/` for root Vercel serving |
| `productivity_app/` | Legacy application directory (frozen, do not modify) |

## Local Development & CLI Usage

### Prerequisites

- Python `3.12` (see `.python-version`)
- Node.js and `npm` (for `productivity_frontend`)

### 1. Run the Backend Server

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt uvicorn
$env:EM_DATA_ROOT = "C:\path\to\Server_Data"
.\.venv\Scripts\python.exe -m uvicorn productivity_web.app:app --host 127.0.0.1 --port 8765
```

Or use the helper script on Windows:

```powershell
.\scripts\run_factory_server.ps1 -DataRoot "M:\" -Port 8765
```

Open `http://127.0.0.1:8765/`.

### 2. Develop & Build the Frontend

Run the Next.js dev server (rewrites `/api/*` and `/bao_cao_ca.csv` to `BACKEND_URL`, default `http://127.0.0.1:8765`):

```powershell
npm --prefix productivity_frontend install
npm --prefix productivity_frontend run dev
```

Build the static export (`productivity_frontend/out/`) and sync `index.html` plus `_next/` to the repository root for FastAPI/Vercel:

```powershell
$env:NEXT_EXPORT = "1"
npm --prefix productivity_frontend run build
```

### 3. Standalone CLI Tools

Analyze a WorkLog directory to HTML, Excel, JSON, and CSV reports:

```powershell
.\.venv\Scripts\python.exe -m worklog_analysis "C:\path\to\WorkLog" --machine EM_06 -o ".\reports"
```

Convert raw AWC `MachineInfo.db` to the normalized `cycles` SQLite schema:

```powershell
.\.venv\Scripts\python.exe -m worklog_analysis.awc_to_db --src "M:\EM_02\AWCPrograms\MachineInfo.db" --out "M:\EM_02.db" --machine EM_02
```

Export static snapshots locally and optionally upload changed keys to Worker KV:

```powershell
.\.venv\Scripts\python.exe scripts\sync_static_snapshot.py --data-root "C:\path\to\Server_Data"
.\.venv\Scripts\python.exe scripts\sync_static_snapshot.py --data-root "C:\path\to\Server_Data" --upload --upload-url "https://<worker-host>/snapshot" --api-key "<key>"
```

## Environment Variables & API Reference

### Environment Variables

| Variable | Component | Default / Purpose |
|---|---|---|
| `EM_DATA_ROOT` | Backend / Snapshot sync | Directory containing `.db` files, machine WorkLog folders, and `bao_cao_ca.csv` (defaults to current working directory) |
| `FACTORY_API_URL` | Backend (proxy mode) / Snapshot upload | Upstream Worker or factory tunnel base URL; leave unset on the factory server host |
| `FACTORY_API_KEY` | Backend / Worker / Snapshot upload | Shared secret checked against the `X-API-Key` request header |
| `FACTORY_API_TIMEOUT` | Backend (proxy mode) | Upstream request timeout in seconds (default `4`) |
| `FACTORY_OFFLINE_COOLDOWN` | Backend (proxy mode) | Seconds to skip live upstream calls after a failure before retrying (default `15`) |
| `FACTORY_SERVER_IP` | Backend | Factory host IP included in `/api/report` metadata (default `192.168.43.90`) |
| `BACKEND_URL` | Frontend dev server | FastAPI target for Next.js dev rewrites (default `http://127.0.0.1:8765`) |
| `NEXT_EXPORT` | Frontend build | Set to `1` to enable static export (`output: "export"`) into `productivity_frontend/out/` |

### API Endpoints

| Method & Path | Description |
|---|---|
| `GET /` | Serves `productivity_frontend/out/index.html` (falls back to `productivity_web/static/index.html`) |
| `GET /api/health` | Returns server mode (`local` or `proxy`), upstream/KV status, and `synced_at` |
| `GET /api/machines` | Lists configured machines (`EM_01`..`EM_10`, `ATOM_01`..`ATOM_13`, `AM_01`..`AM_03`, `LP_01`..`LP_05`) with live/empty status |
| `GET /api/report` | Returns KPIs, daily/hourly/shift/weekly/model/downtime data for `machine`, optional `start`/`end` (`YYYY-MM-DD`), `window` (`full`, `two_shifts`, `admin`), and `source` (`vamp`, `component` for `EM_06`/`EM_07`) |
| `GET /bao_cao_ca.csv` | Downloads shift production CSV (`may,ngay,ca,thoi_gian_may_chay,thoi_gian_may_dung,san_luong_thuc_te`) |

## Verification & Tests

Run Python backend and analyzer tests (with `.venv` or `uv`):

```powershell
.\.venv\Scripts\python.exe -m pytest worklog_analysis/tests productivity_web/tests -q
# or
uv run --with pytest --with httpx --with-requirements requirements.txt python -m pytest worklog_analysis/tests productivity_web/tests -q
```

Run frontend typecheck, lint, and unit tests:

```powershell
npm --prefix productivity_frontend run typecheck
npm --prefix productivity_frontend run lint
npm --prefix productivity_frontend test
```

Check legacy fallback JS syntax:

```powershell
node --check productivity_web/static/app.js
```
