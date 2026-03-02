/* ============================================================
   PACR — main.js
   Common utilities used across all pages
   ============================================================ */

'use strict';

// ── Toast notifications ─────────────────────────────────────
let _toastTimer;
function showToast(message, type = 'info') {
  if (_toastTimer) clearTimeout(_toastTimer);
  const existing = document.querySelector('.toast');
  if (existing) existing.remove();

  const toast = document.createElement('div');
  toast.className = `toast toast--${type}`;
  toast.textContent = message;
  document.body.appendChild(toast);

  _toastTimer = setTimeout(() => toast.remove(), 3500);
}

// ── CSRF helper ─────────────────────────────────────────────
function getCsrfToken() {
  return document.querySelector('meta[name="csrf-token"]')?.content || '';
}

// ── Auto-dismiss flash messages ─────────────────────────────
(function autoDismissFlash() {
  const container = document.getElementById('flashContainer');
  if (!container) return;
  setTimeout(() => {
    container.style.transition = 'opacity 0.5s';
    container.style.opacity = '0';
    setTimeout(() => container.remove(), 500);
  }, 4000);
})();

// ── Fetch helpers ────────────────────────────────────────────
async function apiPost(url, body = {}) {
  const res = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': getCsrfToken(),
    },
    body: JSON.stringify(body),
  });
  return res.json();
}

// ── Format utilities (mirror Python filters for JS use) ──────
function formatPace(secsPerKm) {
  if (!secsPerKm) return '--:--';
  const m = Math.floor(secsPerKm / 60);
  const s = Math.round(secsPerKm % 60);
  return `${m}:${s.toString().padStart(2, '0')}`;
}

function formatDuration(seconds) {
  if (!seconds) return '--';
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  if (h) return `${h}:${m.toString().padStart(2,'0')}:${s.toString().padStart(2,'0')}`;
  return `${m}:${s.toString().padStart(2,'0')}`;
}

// ── Escape HTML ──────────────────────────────────────────────
function escHtml(str) {
  const div = document.createElement('div');
  div.appendChild(document.createTextNode(str));
  return div.innerHTML;
}

// ── Active nav highlighting ──────────────────────────────────
(function highlightActiveNav() {
  const path = window.location.pathname;
  document.querySelectorAll('.bottom-nav__item').forEach(a => {
    a.classList.remove('bottom-nav__item--active');
  });
  let best = null, bestLen = 0;
  document.querySelectorAll('.bottom-nav__item').forEach(a => {
    const href = a.getAttribute('href');
    if (href && path.startsWith(href) && href.length > bestLen) {
      best = a;
      bestLen = href.length;
    }
  });
  if (best) best.classList.add('bottom-nav__item--active');
})();

// ── Prevent double form submission ───────────────────────────
document.querySelectorAll('form').forEach(form => {
  form.addEventListener('submit', function() {
    const btn = this.querySelector('[type="submit"]');
    if (btn) {
      setTimeout(() => {
        btn.disabled = true;
        btn.style.opacity = '0.6';
      }, 0);
    }
  });
});

// ── Pull-to-refresh guard (prevent accidental navigation) ────
let touchStartY = 0;
document.addEventListener('touchstart', e => { touchStartY = e.touches[0].clientY; }, { passive: true });
document.addEventListener('touchmove', e => {
  const scrollTop = document.documentElement.scrollTop;
  if (scrollTop === 0 && e.touches[0].clientY > touchStartY + 10) {
    // At the top, pulling down — allow native behavior
  }
}, { passive: true });

// ── Register service worker ──────────────────────────────────
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js')
      .catch(() => { /* silently fail */ });
  });
}
