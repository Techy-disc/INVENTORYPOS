/* ── Modal helpers ─────────────────────────────────────────────────────────── */
function openModal(id) {
  document.getElementById(id).classList.remove('hidden');
}
function closeModal(id) {
  document.getElementById(id).classList.add('hidden');
}

/* ── Sidebar (mobile) ────────────────────────────────────────────────────── */
function toggleSidebar() {
  const sb  = document.getElementById('sidebar');
  const bd  = document.getElementById('sidebarBackdrop');
  const open = sb.classList.toggle('open');
  bd.style.display = open ? 'block' : 'none';
}

/* ── Toast ───────────────────────────────────────────────────────────────── */
function showToast(msg, isError = false) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.className = 'toast' + (isError ? ' error' : '');
  clearTimeout(t._timer);
  t._timer = setTimeout(() => t.classList.add('hidden'), 2800);
}

/* ── Sales Bar Chart (vanilla canvas) ───────────────────────────────────── */
function renderSalesChart(data) {
  const canvas = document.getElementById('salesChart');
  if (!canvas) return;

  // Match container size
  const wrap = canvas.parentElement;
  canvas.width  = wrap.clientWidth  || 500;
  canvas.height = wrap.clientHeight || 280;

  const ctx = canvas.getContext('2d');
  const W = canvas.width, H = canvas.height;
  const pad = { top: 20, right: 20, bottom: 44, left: 56 };
  const cW = W - pad.left - pad.right;
  const cH = H - pad.top  - pad.bottom;

  ctx.clearRect(0, 0, W, H);

  if (!data || !data.length) {
    ctx.fillStyle = '#94a3b8';
    ctx.font = '13px Inter, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('No sales data yet', W / 2, H / 2);
    return;
  }

  const amounts = data.map(d => d.amount);
  const maxVal  = Math.max(...amounts, 1);
  const steps   = 4;

  // Grid lines + Y labels
  ctx.strokeStyle = '#f1f5f9';
  ctx.lineWidth   = 1;
  ctx.fillStyle   = '#94a3b8';
  ctx.font        = '10px Inter, sans-serif';
  ctx.textAlign   = 'right';

  for (let i = 0; i <= steps; i++) {
    const y = pad.top + cH - (i / steps) * cH;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(pad.left + cW, y);
    ctx.stroke();
    ctx.fillText('$' + Math.round((maxVal * i) / steps), pad.left - 8, y + 4);
  }

  // Bars
  const barW   = Math.min(40, (cW / data.length) * 0.55);
  const slot   = cW / data.length;

  data.forEach((d, i) => {
    const barH = Math.max(2, (d.amount / maxVal) * cH);
    const x    = pad.left + i * slot + slot / 2 - barW / 2;
    const y    = pad.top + cH - barH;

    // Bar fill — blue-600
    ctx.fillStyle = '#2563eb';
    ctx.beginPath();
    if (ctx.roundRect) {
      ctx.roundRect(x, y, barW, barH, [3, 3, 0, 0]);
    } else {
      ctx.rect(x, y, barW, barH);
    }
    ctx.fill();

    // X label
    const label = d.date ? d.date.slice(5) : '';
    ctx.fillStyle   = '#94a3b8';
    ctx.font        = '10px Inter, sans-serif';
    ctx.textAlign   = 'center';
    ctx.fillText(label, x + barW / 2, pad.top + cH + 18);
  });
}

/* Re-render chart on resize */
window.addEventListener('resize', () => {
  const chartData = window.__chartData;
  if (chartData) renderSalesChart(chartData);
});
