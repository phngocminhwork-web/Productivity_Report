const state = { machines: [], data: null, stopDay: '', gapScope: 'day', view: 'overview', workingShifts: [], collapsedDays: new Set(), autoRefresh: true };
const WINDOW_META = {
  full: { label: '3 ca', range: '07:10→07:10' },
  two_shifts: { label: '2 ca', range: '07:10–19:10 · 19:10–07:10' },
  admin: { label: 'Hành chính', range: '07:10–16:10' },
};
const ADMIN_DEFAULT_MACHINES = new Set(['EM_01', 'EM_06', 'EM_07', 'EM_08', 'EM_09', 'EM_10']);
const defaultWindowForMachine = machineId => (ADMIN_DEFAULT_MACHINES.has(machineId) ? 'admin' : 'full');
const VIEW_HASHES = { overview: 'reportRoot', trend: 'weekPanel', model: 'modelPanel', daily: 'dailyPanel', stop: 'stopPanel' };
const HASH_VIEWS = { reportRoot: 'overview', trendPanel: 'overview', trend: 'trend', shiftPanel: 'trend', weekPanel: 'trend', model: 'model', modelPanel: 'model', daily: 'daily', dailyPanel: 'daily', hourly: 'daily', hourPanel: 'daily', stop: 'stop', stopPanel: 'stop' };
const viewFromHash = () => HASH_VIEWS[decodeURIComponent(location.hash.slice(1))] || null;

const el = id => document.getElementById(id);
const setText = (id, value) => { const node = el(id); if (node) node.textContent = value; };
const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);

function fmt(value, digits = 0) {
  if (value === null || value === undefined) return '—';
  return Number(value).toLocaleString('vi-VN', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

function fmtPct(value) {
  return value === null || value === undefined ? '—' : `${fmt(value, 1)}%`;
}

async function fetchJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const error = await response.json();
      message = error.detail || message;
    } catch (_) {
      message = response.statusText || message;
    }
    throw new Error(message);
  }
  return response.json();
}

function query() {
  const params = new URLSearchParams();
  params.set('machine', el('machineSelect').value);
  if (el('startDate').value) params.set('start', el('startDate').value);
  if (el('endDate').value) params.set('end', el('endDate').value);
  if (el('windowSelect').value !== 'full') params.set('window', el('windowSelect').value);
  return params.toString();
}

function toast(message) {
  const node = el('toast');
  node.textContent = message;
  node.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { node.hidden = true; }, 4000);
}

function formatDate(value) {
  if (!value) return '—';
  const match = String(value).match(/^(\d{4})-(\d{2})-(\d{2})/);
  return match ? `${match[3]}-${match[2]}-${match[1]}` : String(value);
}

function formatShortDate(value) {
  if (!value) return '—';
  const match = String(value).match(/^\d{4}-(\d{2})-(\d{2})/);
  return match ? `${match[2]}-${match[1]}` : String(value);
}

function formatDateTime(value, short = false) {
  if (!value) return '—';
  const match = String(value).match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}:\d{2})(:\d{2})?/);
  if (!match) return String(value);
  if (short) return `${match[3]}-${match[2]} ${match[4]}`;
  return `${match[3]}-${match[2]}-${match[1]} ${match[4]}${match[5] || ''}`;
}

function formatSyncTime(syncedAt) {
  if (!syncedAt) return '';
  const date = new Date(syncedAt);
  if (Number.isNaN(date.getTime())) return '';
  const hh = String(date.getHours()).padStart(2, '0');
  const mm = String(date.getMinutes()).padStart(2, '0');
  const dd = String(date.getDate()).padStart(2, '0');
  const mo = String(date.getMonth() + 1).padStart(2, '0');
  return `${hh}:${mm} ${dd}-${mo}`;
}

function apiStatus(ok, payload = null) {
  const chip = el('apiChip');
  const syncText = formatSyncTime(payload?.synced_at);
  const fullStatus = !ok
    ? 'API lỗi'
    : payload?.factory_offline
      ? 'Server offline (dự phòng)'
      : 'API live';
  chip.title = payload?.synced_at ? `${fullStatus} · Cập nhật lần cuối: ${payload.synced_at}` : fullStatus;
  if (!ok) {
    chip.textContent = 'Lỗi';
    chip.classList.add('error');
    return;
  }
  if (payload?.factory_offline) {
    chip.textContent = `Offline${syncText ? ` · ${syncText}` : ''}`;
    chip.classList.add('error');
    return;
  }
  chip.textContent = syncText || 'API';
  chip.classList.remove('error');
}

function panel(title, note, body, id = '') {
  return `<article class="panel"${id ? ` id="${esc(id)}"` : ''}><div class="panel-head"><h3>${esc(title)}</h3><small>${esc(note)}</small></div><div class="panel-body">${body}</div></article>`;
}

function view(name, body) {
  return `<section class="view" data-view="${esc(name)}"${name === state.view ? '' : ' hidden'}>${body}</section>`;
}

function table(headers, rows, label = 'Bảng dữ liệu') {
  const body = rows.length ? rows.join('') : `<tr><td colspan="${headers.length}">Chưa có dữ liệu.</td></tr>`;
  return `<div class="table-wrap" role="region" aria-label="${esc(label)}, có thể cuộn" tabindex="0"><table><thead><tr>${headers.map(header => `<th scope="col">${esc(header)}</th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div>`;
}

function kpi(index, label, value, note, tone = '') {
  return `<article class="kpi ${tone}"><span class="kpi-label">${esc(label)}</span><b class="kpi-value">${value}</b><span class="kpi-note">${esc(note)}</span></article>`;
}

function chartCaption(title, detail = '') {
  return `<p class="chart-caption"><span>${esc(title)}</span>${detail ? `<small>${esc(detail)}</small>` : ''}</p>`;
}

function formatDuration(seconds) {
  const total = Math.max(0, Math.round(Number(seconds) || 0));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor(total % 3600 / 60);
  return hours ? `${hours}h ${minutes}p` : `${minutes}p`;
}

function chartMeta(rows, key, digits = 0) {
  const values = rows.map(row => Number(row[key]) || 0);
  if (!values.length) return '';
  const max = Math.max(...values);
  const avg = values.reduce((sum, value) => sum + value, 0) / values.length;
  return `Cao nhất ${fmt(max, digits)}, trung bình ${fmt(avg, 1)}`;
}

function niceMax(value) {
  if (!(value > 0)) return 1;
  const magnitude = 10 ** Math.floor(Math.log10(value));
  const normalized = value / magnitude;
  const step = [1, 1.5, 2, 3, 5, 7.5, 10].find(candidate => normalized <= candidate) || 10;
  return step * magnitude;
}

function axis(max, width, height, left, right, top, bottom) {
  const plotHeight = height - top - bottom;
  return [0, 0.25, 0.5, 0.75, 1].map(fraction => {
    const y = top + fraction * plotHeight;
    const value = max * (1 - fraction);
    return `<line class="${fraction === 1 ? 'axis' : 'grid'}" x1="${left}" y1="${y.toFixed(1)}" x2="${width - right}" y2="${y.toFixed(1)}"/><text class="axis-label" x="${left - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end">${fmt(value)}</text>`;
  }).join('');
}

function averageLine(avg, max, width, height, left, right, top, bottom) {
  if (!(max > 0)) return '';
  const y = top + (1 - Math.min(avg, max) / max) * (height - top - bottom);
  return `<line class="avg-line" x1="${left}" y1="${y.toFixed(1)}" x2="${width - right}" y2="${y.toFixed(1)}"/><text class="avg-label" x="${width - right}" y="${(y - 6).toFixed(1)}" text-anchor="end">TB ${fmt(avg)}</text>`;
}

function trendChart(daily) {
  const rows = [...daily].sort((a, b) => a.date.localeCompare(b.date));
  if (!rows.length) return '<p class="empty">Chưa có dữ liệu xu hướng.</p>';
  const width = 760, height = 280, left = 54, right = 22, top = 24, bottom = 42;
  const values = rows.map(row => Number(row.pieces) || 0);
  const rawMax = Math.max(...values, 1);
  const max = niceMax(rawMax);
  const avg = values.reduce((sum, value) => sum + value, 0) / values.length;
  const step = (width - left - right) / Math.max(rows.length - 1, 1);
  const points = rows.map((row, index) => `${(left + index * step).toFixed(1)},${(top + (1 - values[index] / max) * (height - top - bottom)).toFixed(1)}`).join(' ');
  const area = `${left},${height - bottom} ${points} ${(left + (rows.length - 1) * step).toFixed(1)},${height - bottom}`;
  const grids = axis(max, width, height, left, right, top, bottom);
  const average = averageLine(avg, max, width, height, left, right, top, bottom);
  const dots = rows.length <= 48 ? rows.map((row, index) => {
    const x = left + index * step;
    const y = top + (1 - values[index] / max) * (height - top - bottom);
    return `<g><title>${esc(formatDate(row.date))}, ${fmt(values[index])} chi tiết</title><circle class="dot" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.4"/></g>`;
  }).join('') : '';
  const labelStep = Math.max(1, Math.ceil(rows.length / 10));
  const labels = rows.map((row, index) => {
    if (index % labelStep !== 0 && index !== rows.length - 1) return '';
    return `<text class="axis-label" x="${(left + index * step).toFixed(1)}" y="${height - 8}" text-anchor="middle">${esc(formatShortDate(row.date))}</text>`;
  }).join('');
  const end = points.split(' ')[rows.length - 1].split(',').map(Number);
  const lastValue = fmt(values[values.length - 1]);
  return `<div class="chart-scroll chart-zoomable" role="region" aria-label="Biểu đồ xu hướng sản lượng, có thể cuộn ngang và phóng to" tabindex="0">${zoomControls('biểu đồ xu hướng sản lượng')}<svg class="chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Xu hướng sản lượng theo ngày, ${rows.length} ngày, cao nhất ${fmt(rawMax)}, trung bình ${fmt(avg, 1)}">${grids}${average}<polygon class="trend-area" points="${area}"/><polyline class="trend-line" points="${points}"/>${dots}<circle class="dot-end" cx="${end[0]}" cy="${end[1]}" r="5"/><text class="value-label" x="${Math.min(end[0], width - right - 8)}" y="${Math.max(end[1] - 12, top + 14)}" text-anchor="end">${lastValue}</text>${labels}</svg></div>`;
}

function zoomControls(label) {
  return `<div class="chart-zoom-controls" role="group" aria-label="${esc(label)}"><button type="button" data-zoom="out" aria-label="Thu nhỏ ${esc(label)}">−</button><button type="button" data-zoom="in" aria-label="Phóng to ${esc(label)}">+</button></div>`;
}

function labelFor(row, index, mode) {
  if (mode === 'date') return formatShortDate(row.date);
  if (mode === 'hour') return `${String(row.hour).padStart(2, '0')}h`;
  if (mode === 'shift') return row.shift;
  if (mode === 'week') return String(row.week || '').slice(-3);
  return String(index + 1);
}

function barChart(items, valueKey, options = {}, zoom = 1) {
  const limit = Math.min(items.length || 1, Math.max(1, Math.round((options.limit || 24) * zoom)));
  const rows = options.order === 'recent' ? items.slice(-limit) : items.slice(0, limit);
  if (!rows.length) return '<p class="empty">Chưa có dữ liệu biểu đồ.</p>';
  const width = Math.max(560, rows.length * 52);
  const height = 230, left = 54, right = 20, top = 24, bottom = 44;
  const values = rows.map(row => Number(row[valueKey]) || 0);
  const rawMax = Math.max(...values, 1);
  const max = niceMax(rawMax);
  const avg = values.reduce((sum, value) => sum + value, 0) / values.length;
  const slot = (width - left - right) / rows.length;
  const barWidth = Math.min(slot * 0.62, 30);
  const variant = options.variant || 'cool';
  const grids = axis(max, width, height, left, right, top, bottom);
  const average = averageLine(avg, max, width, height, left, right, top, bottom);
  const labelStep = Math.max(1, Math.ceil(rows.length / 12));
  const maxIndex = values.indexOf(rawMax);
  const bars = rows.map((row, index) => {
    const value = values[index];
    const barHeight = (value / max) * (height - top - bottom);
    const x = left + index * slot + (slot - barWidth) / 2;
    const y = height - bottom - barHeight;
    const label = options.label ? options.label(row, index) : labelFor(row, index, options.labelMode || '');
    const showLabel = rows.length <= 14 || index % labelStep === 0 || index === rows.length - 1;
    const showValue = rows.length <= 20 || index % labelStep === 0 || index === maxIndex;
    const isMax = index === maxIndex;
    const customClass = options.barClassKey ? (row[options.barClassKey] || '') : '';
    const barClass = customClass
      ? `bar bar--${variant} ${esc(customClass)}`
      : `bar bar--${variant}${isMax ? ' bar--max' : ''}`;
    const tipTitle = options.shiftKey && row[options.shiftKey] ? `${label} · ${row[options.shiftKey]}` : label;
    return `<g><title>${esc(tipTitle)}, ${fmt(value)}, ${fmt(value / rawMax * 100, 1)}% đỉnh</title><rect class="${barClass}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barWidth.toFixed(1)}" height="${barHeight.toFixed(1)}"/>${showValue ? `<text class="value-label" x="${(x + barWidth / 2).toFixed(1)}" y="${Math.max(y - 7, top + 12).toFixed(1)}" text-anchor="middle">${fmt(value)}</text>` : ''}${showLabel ? `<text class="axis-label" x="${(x + barWidth / 2).toFixed(1)}" y="${height - 8}" text-anchor="middle">${esc(label)}</text>` : ''}</g>`;
  }).join('');
  const title = options.title || 'Biểu đồ cột';
  const serializableOptions = { ...options };
  delete serializableOptions.label;
  return `<div class="chart-scroll chart-zoomable" data-chart-kind="bar" data-items='${esc(JSON.stringify(items))}' data-value-key="${esc(valueKey)}" data-options='${esc(JSON.stringify(serializableOptions))}' data-zoom="${zoom}" role="region" aria-label="${esc(title)}, có thể cuộn ngang và phóng to" tabindex="0">${zoomControls(title)}<svg class="mini-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(title)}, ${rows.length} mục, cao nhất ${fmt(rawMax)}, trung bình ${fmt(avg, 1)}">${grids}${average}${bars}</svg></div>`;
}

function shareBarChart(models) {
  const rows = models.slice(0, 8);
  const total = models.reduce((sum, row) => sum + (Number(row.pieces) || 0), 0);
  if (!total) return '<p class="empty">Chưa có dữ liệu mã hàng.</p>';
  const segments = rows.map((row, index) => {
    const width = (Number(row.pieces) || 0) / total * 100;
    return `<i class="share-segment share-${index + 1}" aria-hidden="true" style="width:${width.toFixed(2)}%" title="${esc(row.model)}, ${fmtPct(row.share_pct)}, ${fmt(row.pieces)} chi tiết"></i>`;
  }).join('');
  const shown = rows.reduce((sum, row) => sum + (Number(row.pieces) || 0), 0);
  const other = Math.max(0, total - shown) / total * 100;
  const otherSegment = other > 0 ? `<i class="share-segment share-other" aria-hidden="true" style="width:${other.toFixed(2)}%" title="Khác, ${fmtPct(other)}, ${fmt(total - shown)} chi tiết"></i>` : '';
  const legend = rows.map((row, index) => `<div class="share-row" title="${esc(row.model)}, ${fmt(row.pieces)} chi tiết"><i class="share-${index + 1}" aria-hidden="true"></i><span>${esc(row.model)}</span><b>${fmtPct(row.share_pct)}, ${fmt(row.pieces)}</b></div>`).join('');
  const otherLegend = other > 0 ? `<div class="share-row"><i class="share-other" aria-hidden="true"></i><span>Khác</span><b>${fmtPct(other)}, ${fmt(total - shown)}</b></div>` : '';
  return `<div class="chart-scroll chart-zoomable" role="region" aria-label="Cơ cấu mã hàng, có thể phóng to" tabindex="0">${zoomControls('cơ cấu mã hàng')}<div class="share-chart" role="img" aria-label="Cơ cấu ${rows.length} mã hàng, lớn nhất ${esc(rows[0].model)} ${fmtPct(rows[0].share_pct)}"><div class="share-total">${segments}${otherSegment}</div><div class="share-legend">${legend}${otherLegend}</div></div></div>`;
}

function hbarChart(items, options = {}) {
  const rows = items.slice(0, options.limit || 10);
  if (!rows.length) return '<p class="empty">Chưa có dữ liệu biểu đồ.</p>';
  const max = Math.max(...rows.map(row => Number(row.value) || 0), 1);
  const digits = options.digits || 0;
  const suffix = options.unit ? ` ${esc(options.unit)}` : '';
  const rowsHtml = rows.map(row => {
    const value = Number(row.value) || 0;
    const width = (value / max * 100).toFixed(1);
    const tip = row.title || `${row.label}, ${fmt(value, digits)}${suffix}, ${width}% đỉnh`;
    return `<div class="hbar-row" title="${esc(tip)}"><span>${esc(row.label)}</span><div class="hbar-track"><i aria-hidden="true" style="width:${width}%"></i></div><b>${fmt(value, digits)}${suffix}</b></div>`;
  }).join('');
  const title = options.title || 'Biểu đồ thanh ngang';
  return `<div class="chart-scroll chart-zoomable" role="region" aria-label="${esc(title)}, có thể phóng to" tabindex="0">${zoomControls(title)}<div class="hbar-chart" role="img" aria-label="${esc(title)}: ${rows.length} mục, cao nhất ${fmt(max, digits)}${suffix}"><div class="hbar-scale"><span>0</span><span>${fmt(max, digits)}${suffix}</span></div>${rowsHtml}</div></div>`;
}

function isMarking() {
  const machine = state.data?.machine || {};
  return machine.process === 'marking' || machine.cut_type === 'marking' || machine.id === 'AM_03';
}

function usesThreeShifts(payload = state.data) {
  return (payload?.period?.window || 'full') === 'full' && (payload?.shifts_3 || []).length > 0;
}

function usesTwoShifts(payload = state.data) {
  return (payload?.period?.window || 'full') === 'two_shifts';
}

function shiftRangeNote(payload = state.data) {
  if (usesThreeShifts(payload)) return 'Ca 1 06:00–14:00 · Ca 2 14:00–22:00 · Ca 3 22:00–06:00';
  if (usesTwoShifts(payload)) return 'Ngày 07:10–19:10 · Đêm 19:10–07:10';
  return 'Ca 1 07:00–14:00 · Ca 2 14:00–22:00 · Ca 3 22:00–07:00';
}

function selectStopDay(day) {
  if (!day || (state.stopDay === day && state.gapScope === 'day')) return;
  state.gapScope = 'day';
  state.stopDay = day;
  if (el('stopDay')) el('stopDay').value = day;
  renderGapTable();
}

function toggleDayShifts(day, button) {
  if (!day) return;
  const collapsed = state.collapsedDays.has(day);
  if (collapsed) state.collapsedDays.delete(day);
  else state.collapsedDays.add(day);
  const expanded = collapsed;
  button.setAttribute('aria-expanded', String(expanded));
  button.textContent = expanded ? '▾' : '▸';
  document.querySelectorAll(`#dailyPanel tr.daily-subrow[data-parent="${day}"]`).forEach(row => {
    row.hidden = !expanded;
  });
}

function dailyShiftMap(payload) {
  if (usesThreeShifts(payload)) return payload.daily_shifts_3 || {};
  if (usesTwoShifts(payload)) return payload.daily_shifts || {};
  return {};
}

function dailyMetricCells(row, marking) {
  return `<td class="num">${esc(row.first)}–${esc(row.last)}</td><td class="num">${fmt(row.cycles)}</td><td class="num">${fmt(row.pieces)}</td>${marking ? '' : `<td class="num">${fmt(row.pairs, 1)}</td>`}<td class="num">${fmt(row.cut_h, 2)}</td><td class="num">${fmtPct(row.cut_util_pct)}</td>${marking ? '' : `<td class="num">${fmt(row.pairs_per_cut_h, 1)}</td>`}`;
}

function dailyPanel(payload) {
  const marking = isMarking();
  const daily = payload.daily || [];
  const days = Object.keys(payload.daily_hours || {}).sort().reverse();
  const shiftMap = dailyShiftMap(payload);
  state.stopDay = days.includes(state.stopDay) ? state.stopDay : (days[0] || '');
  const rows = [...daily].sort((a, b) => b.date.localeCompare(a.date)).flatMap(row => {
    const shifts = shiftMap[row.date] || [];
    const expanded = !state.collapsedDays.has(row.date);
    const toggle = shifts.length
      ? `<button type="button" class="row-toggle" data-toggle-day="${esc(row.date)}" aria-expanded="${expanded}" aria-label="Ẩn/hiện ca ngày ${esc(row.date)}">${expanded ? '▾' : '▸'}</button>`
      : '';
    const mainRow = `<tr data-day="${esc(row.date)}" class="daily-row"><td>${toggle}${esc(formatDate(row.date))}</td><td>${esc(row.weekday)}</td>${dailyMetricCells(row, marking)}</tr>`;
    const subRows = shifts.map(shift => `<tr data-day="${esc(row.date)}" data-parent="${esc(row.date)}" class="daily-subrow"${expanded ? '' : ' hidden'}><td>↳ ${esc(shift.shift)}</td><td></td>${dailyMetricCells(shift, marking)}</tr>`);
    return [mainRow, ...subRows];
  });
  const sorted = [...daily].sort((a, b) => a.date.localeCompare(b.date));
  const recent = sorted.slice(-14);
  const chart = chartCaption('Chi tiết theo ngày', chartMeta(recent, 'pieces')) + barChart(sorted, 'pieces', { variant: 'cool', title: 'Chi tiết theo ngày', label: row => formatShortDate(row.date), labelMode: 'date', limit: 14, order: 'recent' });
  const headers = marking ? ['Ngày', 'Thứ', 'First–Last', 'Lượt phun', 'Sản phẩm', 'Giờ phun', 'Util'] : ['Ngày', 'Thứ', 'First–Last', 'Lượt cắt', 'Chi tiết', 'Pairs', 'Cắt h', 'Util', 'Pairs/h'];
  const hourlyNote = marking ? 'Theo giờ và sản phẩm' : 'Theo giờ và mã hàng';
  const hourlySection = days.length
    ? `<section id="hourPanel" class="panel-section"><div class="section-bar"><h4>Chi tiết theo giờ · ${esc(hourlyNote)}</h4></div><div id="hourTable"></div></section>`
    : `<section id="hourPanel" class="panel-section"><p class="empty">Chưa có dữ liệu theo giờ.</p></section>`;
  return panel('Dữ liệu ngày & giờ', `Toàn kỳ · ${shiftRangeNote(payload)}`, chart + table(headers, rows, 'Dữ liệu ngày') + hourlySection, 'dailyPanel');
}

function workingShiftName(hour, payload = state.data) {
  if (usesTwoShifts(payload)) return (hour >= 7 && hour < 19) ? 'Ca ngày' : 'Ca đêm';
  const startHour = usesThreeShifts(payload) ? 6 : 7;
  if (hour >= startHour && hour < 14) return 'Ca 1';
  if (hour >= 14 && hour < 22) return 'Ca 2';
  return 'Ca 3';
}

function shiftBarClass(shiftName) {
  if (shiftName === 'Ca 1' || shiftName === 'Ca ngày') return 'bar--shift-1';
  if (shiftName === 'Ca 2') return 'bar--shift-2';
  return 'bar--shift-3';
}

function hourShiftLegend() {
  const items = usesTwoShifts()
    ? [
        { cls: 'bar--shift-1', label: 'Ca ngày 07:10–19:10' },
        { cls: 'bar--shift-3', label: 'Ca đêm 19:10–07:10' },
      ]
    : usesThreeShifts()
      ? [
          { cls: 'bar--shift-1', label: 'Ca 1 06:00–14:00' },
          { cls: 'bar--shift-2', label: 'Ca 2 14:00–22:00' },
          { cls: 'bar--shift-3', label: 'Ca 3 22:00–06:00' },
        ]
      : [
          { cls: 'bar--shift-1', label: 'Ca 1 07:00–14:00' },
          { cls: 'bar--shift-2', label: 'Ca 2 14:00–22:00' },
          { cls: 'bar--shift-3', label: 'Ca 3 22:00–07:00' },
        ];
  return `<div class="chart-legend" aria-label="Chú thích màu theo ca">${items.map(item => `<span class="chart-legend-item"><i class="${item.cls}" aria-hidden="true"></i>${esc(item.label)}</span>`).join('')}</div>`;
}

function renderHourTable() {
  const target = el('hourTable');
  const marking = isMarking();
  if (!target || !state.data) return;
  const byHour = new Map();
  Object.values(state.data.daily_hours || {}).forEach(dayRows => {
    dayRows.forEach(row => {
      let acc = byHour.get(row.hour);
      if (!acc) {
        acc = { hour: row.hour, cycles: 0, pieces: 0, pairs: 0, cut_h: 0, first: row.first, last: row.last, modelMap: new Map() };
        byHour.set(row.hour, acc);
      }
      acc.cycles += row.cycles;
      acc.pieces += row.pieces;
      acc.pairs = Math.round((acc.pairs + row.pairs) * 10) / 10;
      acc.cut_h = Math.round((acc.cut_h + row.cut_h) * 100) / 100;
      if (row.first && (!acc.first || row.first < acc.first)) acc.first = row.first;
      if (row.last && (!acc.last || row.last > acc.last)) acc.last = row.last;
      (row.models || []).forEach(m => {
        const prev = acc.modelMap.get(m.model);
        if (prev) { prev.cycles += m.cycles; prev.pieces += m.pieces; }
        else acc.modelMap.set(m.model, { ...m });
      });
    });
  });
  const raw = [...byHour.values()]
    .sort((a, b) => ((a.hour - 7 + 24) % 24) - ((b.hour - 7 + 24) % 24))
    .map(({ modelMap, ...rest }) => ({
      ...rest,
      models: [...modelMap.values()].sort((a, b) => b.pieces - a.pieces).slice(0, 2),
    }));
  const rows = raw.map(row => {
    const models = row.models.length
      ? row.models.map(model => `${esc(model.model)} (${fmt(model.pieces)})`).join('<br>')
      : '—';
    return `<tr><td>${esc(workingShiftName(row.hour))}</td><td class="num">${String(row.hour).padStart(2, '0')}:00</td><td class="num">${esc(row.first)}–${esc(row.last)}</td><td class="num">${fmt(row.cycles)}</td><td class="num">${fmt(row.pieces)}</td>${marking ? '' : `<td class="num">${fmt(row.pairs, 1)}</td>`}<td class="num">${fmt(row.cut_h, 2)}</td><td>${models}</td></tr>`;
  });
  const source = raw.map(row => {
    const shiftName = workingShiftName(row.hour);
    return { ...row, shiftName, shiftClass: shiftBarClass(shiftName) };
  });
  const period = state.data.period || {};
  const rangeLabel = period.first_day && period.last_day
    ? (period.first_day === period.last_day ? formatDate(period.first_day) : `${formatDate(period.first_day)} → ${formatDate(period.last_day)}`)
    : '';
  const chart = chartCaption(rangeLabel ? `Chi tiết theo giờ, ${rangeLabel}` : 'Chi tiết theo giờ', chartMeta(source, 'pieces'))
    + (source.length ? hourShiftLegend() : '')
    + barChart(source, 'pieces', {
      variant: 'hour',
      title: 'Chi tiết theo giờ',
      label: row => `${String(row.hour).padStart(2, '0')}h`,
      labelMode: 'hour',
      barClassKey: 'shiftClass',
      shiftKey: 'shiftName',
    });
  const headers = marking ? ['Ca', 'Giờ', 'First–Last', 'Lượt phun', 'Sản phẩm', 'Giờ phun', 'Sản phẩm'] : ['Ca', 'Giờ', 'First–Last', 'Lượt cắt', 'Chi tiết', 'Pairs', 'Cắt h', 'Mã hàng'];
  target.innerHTML = chart + table(headers, rows, 'Chi tiết theo giờ');
}

function renderGapTable() {
  const target = el('gapTable');
  const marking = isMarking();
  if (!target || !state.data) return;
  const period = state.data.period || {};
  const useRange = state.gapScope === 'range';
  const gaps = useRange
    ? Object.values(state.data.gaps_by_day || {}).flat().sort((a, b) => String(b.start_at || '').localeCompare(String(a.start_at || '')))
    : ((state.data.gaps_by_day || {})[state.stopDay] || []);
  const rows = gaps.map(row => `<tr><td class="num">${esc(formatDateTime(row.start_at))}</td><td class="num">${esc(formatDateTime(row.end_at))}</td><td class="num">${formatDuration(row.seconds)}</td><td>${esc(row.prev_model)}</td><td>${esc(row.next_model)}</td><td>${row.changeover ? `<span class="tag change">${marking ? 'Đổi sản phẩm' : 'Đổi mã'}</span>` : `<span class="tag">${marking ? 'Cùng sản phẩm' : 'Cùng mã'}</span>`}</td></tr>`);
  const totalSeconds = gaps.reduce((sum, row) => sum + (Number(row.seconds) || 0), 0);
  const changeovers = gaps.filter(row => row.changeover).length;
  const detail = marking ? `${fmt(gaps.length)} lần dừng, ${formatDuration(totalSeconds)}` : `${fmt(gaps.length)} lần dừng, ${formatDuration(totalSeconds)}, ${fmt(changeovers)} đổi mã`;
  const chartSource = useRange ? [...gaps].sort((a, b) => (Number(b.seconds) || 0) - (Number(a.seconds) || 0)) : gaps;
  const chartData = chartSource.slice(0, 10).map(row => {
    const startStr = String(row.start_at || '');
    const endStr = String(row.end_at || '');
    const sameDay = startStr.slice(0, 10) === endStr.slice(0, 10);
    const startLabel = useRange ? formatDateTime(startStr, true) : startStr.slice(11, 16);
    const endLabel = (useRange && !sameDay) ? formatDateTime(endStr, true) : endStr.slice(11, 16);
    return {
      label: `${startLabel} → ${endLabel}`,
      value: row.minutes,
      title: `${formatDateTime(row.start_at)} → ${formatDateTime(row.end_at)}, ${formatDuration(row.seconds)}`,
    };
  });
  const scopeLabel = useRange && period.first_day !== period.last_day
    ? `${formatDate(period.first_day)} → ${formatDate(period.last_day)}`
    : formatDate(useRange ? (period.first_day || state.stopDay) : state.stopDay);
  const chart = gaps.length
    ? chartCaption(`Dừng máy, ${scopeLabel}`, detail) + hbarChart(chartData, { title: 'Thời gian dừng', unit: 'phút' })
    : `<p class="empty">${useRange ? 'Không có lần dừng ≥ 3 phút trong khoảng ngày đã lọc.' : 'Không có lần dừng ≥ 3 phút trong ngày này.'}</p>`;
  target.innerHTML = chart + (gaps.length ? table(['Bắt đầu', 'Kết thúc', 'Thời lượng', 'Trước', 'Sau', 'Loại'], rows, 'Dừng máy theo ngày') : '');
}

function renderDayViews() {
  renderHourTable();
  renderGapTable();
}

function setView(name) {
  const views = [...document.querySelectorAll('.view')];
  if (!views.some(node => node.dataset.view === name)) return;
  state.view = name;
  views.forEach(node => { node.hidden = node.dataset.view !== name; });
  document.querySelectorAll('.nav-link').forEach(node => node.classList.toggle('active', node.dataset.view === name));
  const hash = `#${VIEW_HASHES[name] || name}`;
  if (location.hash !== hash) history.replaceState(null, '', hash);
  window.scrollTo(0, 0);
}

function setupNav() {
  const nav = el('topnav');
  if (!nav || nav.dataset.bound) return setView(state.view);
  nav.dataset.bound = '1';
  nav.addEventListener('click', event => {
    const button = event.target.closest('[data-view]');
    if (button) setView(button.dataset.view);
  });
  setView(state.view);
}

function modelsPanel(models) {
  const marking = isMarking();
  const rows = models.map(row => `<tr><td><span class="model-track"><i aria-hidden="true" style="width:${Math.min(row.share_pct, 100).toFixed(1)}%"></i></span>${esc(row.model)}</td><td class="num">${fmt(row.cycles)}</td><td class="num">${fmt(row.pieces)}</td>${marking ? '' : `<td class="num">${fmt(row.pairs, 1)}</td>`}<td class="num">${fmtPct(row.share_pct)}</td><td class="num">${fmt(row.cut_h, 1)}</td></tr>`);
  const modelLabel = marking ? 'Sản phẩm' : 'Mã hàng';
  const headers = marking ? [modelLabel, 'Lượt phun', 'Sản phẩm', 'Tỷ trọng', 'Giờ phun'] : [modelLabel, 'Lượt cắt', 'Chi tiết', 'Pairs', 'Tỷ trọng', 'Cắt h'];
  return panel(marking ? 'Cơ cấu sản phẩm' : 'Cơ cấu mã hàng', marking ? 'Theo sản phẩm' : 'Theo mã hàng', chartCaption(marking ? 'Cơ cấu sản phẩm' : 'Cơ cấu mã hàng', `${fmt(models.length)} ${marking ? 'sản phẩm' : 'mã'}, hiển thị ${Math.min(models.length, 8)} đầu`) + shareBarChart(models) + table(headers, rows, marking ? 'Cơ cấu sản phẩm' : 'Cơ cấu mã hàng'), 'modelPanel');
}

function stopPanel(payload) {
  const days = Object.keys(payload?.daily_hours || {}).sort().reverse();
  const selected = state.gapScope === 'range' ? '' : state.stopDay;
  const picker = days.length
    ? `<div class="section-bar"><h4>Lọc theo ngày</h4><label><select id="stopDay" class="day-select" aria-label="Chọn ngày dừng máy"><option value=""${selected === '' ? ' selected' : ''}>Tất cả ngày (${days.length})</option>${days.map(day => `<option value="${esc(day)}"${day === selected ? ' selected' : ''}>${esc(day)}</option>`).join('')}</select></label></div>`
    : '';
  return panel('Dừng máy', 'Theo ngày, từ 3 phút', `${picker}<div id="gapTable"></div>`, 'stopPanel');
}

function parseCsv(text) {
  const lines = text.replace(/^\uFEFF/, '').trim().split(/\r?\n/);
  if (lines.length < 2) return [];
  const headers = lines[0].split(',');
  return lines.slice(1).map(line => {
    const values = line.split(',');
    return Object.fromEntries(headers.map((header, index) => [header, values[index] || '']));
  });
}

function workingShiftPanel(payload) {
  const machine = payload.machine || {};
  const period = payload.period || {};
  const start = period.start || period.first_day || '';
  const end = period.end || period.last_day || '';
  const rows = state.workingShifts.filter(row =>
    row.may === (machine.id || el('machineSelect').value)
    && (!start || row.ngay >= start)
    && (!end || row.ngay <= end)
  ).map(row => `<tr><td>${esc(formatDate(row.ngay))}</td><td>${esc(row.ca)}</td><td class="num">${fmt(row.thoi_gian_may_chay, 3)}h</td><td class="num">${fmt(row.thoi_gian_may_dung, 3)}h</td><td class="num">${fmt(row.san_luong_thuc_te)}</td></tr>`);
  const body = table(['Ngày', 'Ca', 'Thời gian máy chạy', 'Thời gian máy dừng', 'Sản lượng thực tế'], rows, 'Phân tích theo ca làm việc');
  return panel('Phân tích theo ca làm việc', 'Ca 1 07:00–14:00 · Ca 2 14:00–22:00 · Ca 3 22:00–07:00', body, 'workingShiftPanel');
}

function shiftPanel(shifts, options = {}) {
  const marking = isMarking();
  const title = options.title || 'Ca sản xuất';
  const note = options.note || 'Ngày và đêm';
  const id = options.id || 'shiftPanel';
  const rows = shifts.map(row => `<tr><td>${esc(row.shift)}</td><td class="num">${fmt(row.active_days)}</td><td class="num">${fmt(row.cycles)}</td><td class="num">${fmt(row.pieces)}</td>${marking ? '' : `<td class="num">${fmt(row.pairs, 1)}</td>`}<td class="num">${fmt(row.cut_h, 1)}</td></tr>`);
  const chart = chartCaption('Chi tiết theo ca', chartMeta(shifts, 'pieces')) + barChart(shifts, 'pieces', { variant: 'shift', title: 'Chi tiết theo ca', label: row => row.shift, labelMode: 'shift' });
  const headers = marking ? ['Ca', 'Ngày', 'Lượt phun', 'Sản phẩm', 'Giờ phun'] : ['Ca', 'Ngày', 'Lượt cắt', 'Chi tiết', 'Pairs', 'Cắt h'];
  return panel(title, note, chart + table(headers, rows, title), id);
}

function weekPanel(weekly) {
  const marking = isMarking();
  const rows = weekly.map(row => `<tr><td>${esc(row.week)}</td><td class="num">${fmt(row.active_days)}</td><td class="num">${fmt(row.pieces)}</td>${marking ? '' : `<td class="num">${fmt(row.pairs, 1)}</td>`}<td class="num">${fmt(row.cut_h, 1)}</td>${marking ? '' : `<td class="num">${fmt(row.pairs_per_cut_h, 1)}</td>`}</tr>`);
  const chart = chartCaption('Chi tiết theo tuần', chartMeta(weekly, 'pieces')) + barChart(weekly, 'pieces', { variant: 'week', title: 'Chi tiết theo tuần', label: row => row.week.slice(-3), labelMode: 'week' });
  const headers = marking ? ['Tuần', 'Ngày', 'Sản phẩm', 'Giờ phun'] : ['Tuần', 'Ngày', 'Chi tiết', 'Pairs', 'Cắt h', 'Pairs/h'];
  return panel('Xu hướng tuần', 'Theo tuần ISO', chart + table(headers, rows, 'Xu hướng tuần'), 'weekPanel');
}

function renderReport(payload) {
  state.data = payload;
  const machine = payload.machine || {};
  const period = payload.period || {};
  const kpis = payload.kpis || {};
  const marking = machine.process === 'marking' || machine.cut_type === 'marking' || machine.id === 'AM_03';
  const windowKey = period.window || 'full';
  const windowInfo = WINDOW_META[windowKey] || WINDOW_META.full;
  el('reportHeading').textContent = `${machine.name || machine.id || ''} / ${marking ? 'Báo cáo phun mực' : 'Báo cáo năng suất cắt'}`;
  el('reportMeta').textContent = `${machine.source || ''}, ${formatDate(period.first_day)} → ${formatDate(period.last_day)}${windowKey !== 'full' ? ` · ${windowInfo.label} (${windowInfo.range})` : ''}`;
  el('periodBadge').textContent = windowKey !== 'full' ? `${fmt(period.active_days)} ngày · ${windowInfo.label}` : `${fmt(period.active_days)} ngày sản xuất`;
  const kpiGrid = `<div class="kpi-grid">${[
    kpi('01', marking ? 'Sản phẩm' : 'Chi tiết', fmt(kpis.pieces), `${fmt(kpis.cycles)} ${marking ? 'lượt phun' : 'lượt cắt'}`, 'gold'),
    marking ? '' : kpi('02', 'Đôi', fmt(kpis.pairs, 1), 'Ngưỡng đôi > 650'),
    kpi('03', marking ? 'Giờ phun thực' : 'Giờ cắt thuần', `${fmt(kpis.cut_hours, 1)}h`, `Cửa sổ ${fmt(kpis.window_hours, 1)}h`),
    kpi('04', marking ? 'Hiệu suất phun' : 'Hiệu suất cắt', fmtPct(kpis.cut_util_pct), `Chờ ${fmt(kpis.idle_hours, 1)}h`, 'green'),
    kpi('05', marking ? 'Sản phẩm/giờ phun' : 'Đôi mỗi giờ cắt', fmt(marking ? kpis.pieces_per_cut_hour : kpis.pairs_per_cut_hour, 1), marking ? `${fmt(kpis.pieces_per_active_day, 1)} sản phẩm/ngày` : `12h = ${fmt(kpis.pairs_per_12h)}`),
    kpi('06', 'Ngày sản xuất', fmt(period.active_days), `${windowInfo.range}, ${fmt(period.calendar_days)} lịch`),
  ].join('')}</div>`;
  const threeShifts = usesThreeShifts(payload);
  const twoShifts = usesTwoShifts(payload);
  const shiftRows = threeShifts ? payload.shifts_3 : (payload.shifts || []);
  const shiftNote = threeShifts
    ? 'Ca 1 06:00–14:00 · Ca 2 14:00–22:00 · Ca 3 22:00–06:00'
    : 'Ngày 07:10–19:10 · Đêm 19:10–07:10';
  const overviewShiftTitle = threeShifts ? 'Sản lượng theo 3 ca' : 'Sản lượng theo 2 ca';
  const overviewShift = (threeShifts || twoShifts)
    ? `<div class="board-row">${shiftPanel(shiftRows, { title: overviewShiftTitle, note: shiftNote, id: 'overviewShiftPanel' })}</div>`
    : '';
  el('reportRoot').innerHTML = [
    view('overview', kpiGrid + panel('Xu hướng sản lượng', 'Theo ngày', trendChart(payload.daily || []), 'trendPanel') + overviewShift),
    view('trend', `<div class="board-row even">${shiftPanel(shiftRows, { note: shiftNote })}${weekPanel(payload.weekly || [])}</div>`),
    view('model', modelsPanel(payload.models || [])),
    view('daily', `<div class="board-row">${dailyPanel(payload)}${workingShiftPanel(payload)}</div>`),
    view('stop', stopPanel(payload)),
  ].join('');
  el('ringFill')?.style.setProperty('--ring', `${Math.min(Math.max(Number(kpis.cut_util_pct) || 0, 0), 100)}%`);
  setText('ringValue', fmtPct(kpis.cut_util_pct));
  setText('ringNote', `${marking ? 'Phun' : 'Cắt'} ${fmt(kpis.cut_hours, 1)}h, cửa sổ ${fmt(kpis.window_hours, 1)}h`);
  setText('trayPeriod', `${formatDate(period.first_day)} → ${formatDate(period.last_day)}${windowKey !== 'full' ? ` · ${windowInfo.range}` : ''}`);
  setText('sidePieces', fmt(kpis.pieces));
  setText('sidePairs', fmt(kpis.pairs, 1));
  document.getElementById('sidePairs')?.closest('.tray-stat')?.toggleAttribute('hidden', marking);
  setText('sideStops', fmt(Object.values(payload.gaps_by_day || {}).reduce((sum, gaps) => sum + gaps.length, 0)));
  setText('sideIdle', `${fmt(kpis.idle_hours, 1)}h`);
  const topModel = (payload.models || [])[0] || {};
  setText('sideModel', topModel.model || '—');
  setText('sideModelPct', `${fmtPct(topModel.share_pct)}, ${fmt(topModel.pieces)} ${marking ? 'sản phẩm' : 'chi tiết'}`);
  renderDayViews();
  setupNav();
  el('stopDay')?.addEventListener('change', event => {
    if (!event.target.value) {
      state.gapScope = 'range';
      renderGapTable();
      return;
    }
    selectStopDay(event.target.value);
  });
  el('dailyPanel')?.addEventListener('click', event => {
    const toggle = event.target.closest('[data-toggle-day]');
    if (toggle) {
      event.stopPropagation();
      toggleDayShifts(toggle.dataset.toggleDay, toggle);
    }
  });
}

async function loadMachines() {
  const payload = await fetchJson('/api/machines');
  state.machines = payload.items || [];
  const groups = new Map();
  state.machines.forEach(machine => {
    const group = machine.group || 'Máy';
    if (!groups.has(group)) groups.set(group, []);
    groups.get(group).push(machine);
  });
  el('machineSelect').innerHTML = [...groups].map(([group, machines]) => `<optgroup label="${esc(group)}">${machines.map(machine => `<option value="${esc(machine.id)}">${esc(machine.name)}</option>`).join('')}</optgroup>`).join('');
  el('machineDeck').innerHTML = [...groups].map(([group, machines]) => `<div class="machine-group"><span class="machine-group-label">${esc(group)}</span><div class="machine-group-items">${machines.map(machine => `<button class="machine-unit${machine.status === 'empty' ? ' muted' : ''}" type="button" data-machine="${esc(machine.id)}" aria-pressed="false" title="${machine.status === 'empty' ? 'Chưa có WorkLog' : 'Worklog trực tiếp'}"><b>${esc(machine.name)}</b><small>${esc(machine.source)}</small><em>${machine.status === 'empty' ? 'Chưa có dữ liệu' : 'Worklog trực tiếp'}</em></button>`).join('')}</div></div>`).join('');
  el('machineSelect').value = 'EM_06';
  el('windowSelect').value = defaultWindowForMachine('EM_06');
  markActiveMachine();
}

function markActiveMachine() {
  const current = el('machineSelect').value;
  document.querySelectorAll('.machine-unit').forEach(node => {
    const active = node.dataset.machine === current;
    node.classList.toggle('active', active);
    node.setAttribute('aria-pressed', String(active));
  });
}

function resetTray(status = '—') {
  el('ringFill')?.style.setProperty('--ring', '0%');
  ['ringValue', 'ringNote', 'trayPeriod', 'sidePieces', 'sidePairs', 'sideStops', 'sideIdle', 'sideModel', 'sideModelPct'].forEach(id => setText(id, status));
}

async function loadReport(options = {}) {
  const silent = Boolean(options?.silent);
  if (!silent) {
    state.gapScope = 'range';
    markActiveMachine();
    resetTray('Đang tải…');
    el('reportRoot').innerHTML = '<div class="state-box">Đang tải dữ liệu báo cáo…</div>';
  }
  try {
    const payload = await fetchJson(`/api/report?${query()}`);
    try {
      const response = await fetch('/bao_cao_ca.csv');
      state.workingShifts = response.ok ? parseCsv(await response.text()) : [];
    } catch (_) {
      state.workingShifts = [];
    }
    renderReport(payload);
    apiStatus(true, payload);
  } catch (error) {
    if (silent) {
      apiStatus(false);
      return;
    }
    state.data = null;
    resetTray('Lỗi');
    apiStatus(false);
    el('reportRoot').innerHTML = `<div class="state-box error">Không tải được báo cáo: ${esc(error.message)}</div>`;
    toast(`Lỗi tải báo cáo: ${error.message}`);
  }
}

const AUTO_REFRESH_KEY = 'em-productivity-auto-refresh';

function applyAutoRefresh(enabled) {
  state.autoRefresh = Boolean(enabled);
  const button = el('autoRefreshToggle');
  if (button) {
    button.textContent = state.autoRefresh ? 'Tự động 60s' : 'Tắt tự động';
    button.setAttribute('aria-pressed', String(state.autoRefresh));
  }
  try { localStorage.setItem(AUTO_REFRESH_KEY, state.autoRefresh ? 'on' : 'off'); } catch (_) {}
}

function initAutoRefresh() {
  let saved = true;
  try { saved = localStorage.getItem(AUTO_REFRESH_KEY) !== 'off'; } catch (_) {}
  applyAutoRefresh(saved);
}

function clock() {
  el('clock').textContent = new Date().toLocaleTimeString('vi-VN', { hour12: false });
}

const THEME_KEY = 'em-productivity-theme';

function applyTheme(theme) {
  const next = theme === 'dark' ? 'dark' : 'light';
  document.documentElement.dataset.theme = next;
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', next === 'dark' ? '#09090b' : '#18181b');
  const button = el('themeToggle');
  if (button) {
    button.textContent = next === 'dark' ? 'Sáng' : 'Tối';
    button.setAttribute('aria-pressed', String(next === 'dark'));
    button.setAttribute('aria-label', next === 'dark' ? 'Chuyển giao diện sáng' : 'Chuyển giao diện tối');
  }
  try { localStorage.setItem(THEME_KEY, next); } catch (_) {}
}

function initTheme() {
  let saved = 'light';
  try { saved = localStorage.getItem(THEME_KEY) || 'light'; } catch (_) {}
  applyTheme(saved);
}

async function boot() {
  state.view = viewFromHash() || state.view;
  initTheme();
  initAutoRefresh();
  el('themeToggle')?.addEventListener('click', () => applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'));
  el('autoRefreshToggle')?.addEventListener('click', () => applyAutoRefresh(!state.autoRefresh));
  clock();
  setInterval(clock, 1000);
  setInterval(() => { if (state.autoRefresh && !document.hidden) loadReport({ silent: true }); }, 60000);
  el('machineSelect').addEventListener('change', () => {
    el('windowSelect').value = defaultWindowForMachine(el('machineSelect').value);
    loadReport();
  });
  el('windowSelect').addEventListener('change', loadReport);
  el('startDate').addEventListener('change', loadReport);
  el('endDate').addEventListener('change', loadReport);
  el('applyBtn').addEventListener('click', loadReport);
  el('printBtn').addEventListener('click', () => window.print());
  el('machineDeck').addEventListener('click', event => {
    const unit = event.target.closest('[data-machine]');
    if (!unit) return;
    el('machineSelect').value = unit.dataset.machine;
    el('windowSelect').value = defaultWindowForMachine(unit.dataset.machine);
    loadReport();
  });
  try {
    await loadMachines();
    await loadReport();
  } catch (error) {
    apiStatus(false);
    el('reportRoot').innerHTML = `<div class="state-box error">Không khởi tạo được console: ${esc(error.message)}</div>`;
    toast(error.message);
  }
}

boot();

document.addEventListener('click', event => {
  const button = event.target.closest('[data-zoom]');
  if (!button) return;
  const container = button.closest('.chart-zoomable');
  if (!container) return;
  const current = Number(container.dataset.zoom || 1);
  const next = Math.min(4, Math.max(0.5, current + (button.dataset.zoom === 'in' ? 0.25 : -0.25)));
  if (container.dataset.chartKind === 'bar') {
    const items = JSON.parse(container.dataset.items || '[]');
    const options = JSON.parse(container.dataset.options || '{}');
    container.outerHTML = barChart(items, container.dataset.valueKey, options, next);
    return;
  }
  const target = container.querySelector('svg, .share-chart, .hbar-chart');
  if (!target) return;
  container.dataset.zoom = String(next);
  target.dataset.zoom = String(next);
  target.style.transform = `scale(${next})`;
});
