/* ============================================================
   PACR — pwa.js
   PWA install prompt handling
   ============================================================ */

'use strict';

let _deferredPrompt = null;
const INSTALL_DISMISSED_KEY = 'pacr_install_dismissed';

// Capture the install prompt event
window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  _deferredPrompt = e;

  // Show Android install button on profile page if it exists
  const installBtn = document.getElementById('installPwaBtn');
  if (installBtn) {
    installBtn.style.display = 'inline-flex';
  }

  // Show full-screen onboarding modal on first visit (not dismissed before)
  const dismissed = localStorage.getItem(INSTALL_DISMISSED_KEY);
  const isStandalone = window.matchMedia('(display-mode: standalone)').matches;
  if (!dismissed && !isStandalone) {
    setTimeout(showInstallModal, 2000);
  }
});

// Called from profile page install button
window.installPWA = async function() {
  if (!_deferredPrompt) return;
  _deferredPrompt.prompt();
  const { outcome } = await _deferredPrompt.userChoice;
  _deferredPrompt = null;
  if (outcome === 'accepted') {
    localStorage.setItem(INSTALL_DISMISSED_KEY, 'installed');
    const installBtn = document.getElementById('installPwaBtn');
    if (installBtn) installBtn.style.display = 'none';
  }
};

// Show install modal (Android)
function showInstallModal() {
  const isStandalone = window.matchMedia('(display-mode: standalone)').matches
    || window.navigator.standalone;
  if (isStandalone) return;
  if (!_deferredPrompt) return;
  if (document.querySelector('.pwa-modal-overlay')) return;

  const overlay = document.createElement('div');
  overlay.className = 'pwa-modal-overlay';
  overlay.innerHTML = `
    <div class="pwa-modal">
      <div class="pwa-modal__logo">⚡</div>
      <h2 class="pwa-modal__title">Install PACR</h2>
      <p class="pwa-modal__desc">
        Add PACR to your home screen for a faster, offline-ready experience
        — no app store needed.
      </p>
      <div class="pwa-modal__actions">
        <button class="btn btn--primary" onclick="installFromModal()">Add to Home Screen</button>
        <p class="pwa-modal__dismiss" onclick="dismissInstallModal()">Maybe later</p>
      </div>
    </div>
  `;
  document.body.appendChild(overlay);
}

window.installFromModal = async function() {
  if (!_deferredPrompt) return;
  _deferredPrompt.prompt();
  const { outcome } = await _deferredPrompt.userChoice;
  _deferredPrompt = null;
  dismissInstallModal();
  if (outcome === 'accepted') {
    localStorage.setItem(INSTALL_DISMISSED_KEY, 'installed');
  }
};

window.dismissInstallModal = function() {
  localStorage.setItem(INSTALL_DISMISSED_KEY, 'dismissed');
  const overlay = document.querySelector('.pwa-modal-overlay');
  if (overlay) {
    overlay.style.opacity = '0';
    overlay.style.transition = 'opacity 0.3s';
    setTimeout(() => overlay.remove(), 300);
  }
};

// iOS: show instructions on profile page
(function detectIos() {
  const isIos = /iphone|ipad|ipod/i.test(navigator.userAgent);
  const isStandalone = window.matchMedia('(display-mode: standalone)').matches
    || window.navigator.standalone;

  if (isIos && !isStandalone) {
    const iosEl = document.getElementById('iosInstructions');
    const installCard = document.getElementById('installCard');

    if (iosEl) iosEl.style.display = 'block';
    if (installCard) {
      const desc = installCard.querySelector('#installInstructions');
      if (desc) {
        desc.textContent = 'Tap Share (□↑) in Safari → "Add to Home Screen" → "Add"';
      }
    }

    // First visit modal for iOS
    const dismissed = localStorage.getItem(INSTALL_DISMISSED_KEY);
    if (!dismissed && !isStandalone) {
      setTimeout(() => {
        const overlay = document.createElement('div');
        overlay.className = 'pwa-modal-overlay';
        overlay.innerHTML = `
          <div class="pwa-modal">
            <div class="pwa-modal__logo">⚡</div>
            <h2 class="pwa-modal__title">Install PACR</h2>
            <p class="pwa-modal__desc">
              Add to your home screen for a native app experience.
            </p>
            <div class="pwa-modal__actions">
              <div class="ios-steps">
                <p>1. Tap <strong>Share</strong> (□↑) at the bottom of Safari</p>
                <p>2. Tap <strong>Add to Home Screen</strong></p>
                <p>3. Tap <strong>Add</strong></p>
              </div>
              <p class="pwa-modal__dismiss" onclick="dismissInstallModal()">Got it, maybe later</p>
            </div>
          </div>
        `;
        overlay.addEventListener('click', (e) => {
          if (e.target === overlay) dismissInstallModal();
        });
        document.body.appendChild(overlay);
      }, 2000);
    }
  }
})();

// Installed event
window.addEventListener('appinstalled', () => {
  localStorage.setItem(INSTALL_DISMISSED_KEY, 'installed');
  _deferredPrompt = null;
});
