// BLAI Studio - Naver SmartEditor ONE Live Floating Counter & Content Bridge

(() => {
  let badgeEl = null;
  let rafScheduled = false;

  function computeEditorStats() {
    const container =
      document.querySelector('.se-main-container') ||
      document.querySelector('.se-components-wrap');
    if (!container) return null;

    const pNodes = container.querySelectorAll('.se-text-paragraph');
    let fullText = '';
    if (pNodes.length > 0) {
      const parts = [];
      pNodes.forEach((p) => {
        const t = (p.innerText || '').trim();
        if (t) parts.push(t);
      });
      fullText = parts.join('\n');
    } else {
      fullText = (container.innerText || '').trim();
    }

    const withSpaces = fullText.length;
    const withoutSpaces = fullText.replace(/\s+/g, '').length;
    const imageCount = container.querySelectorAll(
      'img.se-image-resource, .se-module-image img',
    ).length;

    return { withSpaces, withoutSpaces, imageCount };
  }

  function ensureFloatingWidget() {
    if (badgeEl) return badgeEl;
    const isEditorFrame =
      document.querySelector('.se-main-container') ||
      document.querySelector('.se-components-wrap') ||
      location.href.includes('PostWriteForm') ||
      location.href.includes('Redirect=Write');

    if (!isEditorFrame) return null;

    badgeEl = document.createElement('div');
    badgeEl.id = 'blai-live-editor-pill';
    badgeEl.style.cssText = [
      'position: fixed',
      'bottom: 18px',
      'right: 18px',
      'z-index: 2147483646',
      'display: flex',
      'align-items: center',
      'gap: 10px',
      'padding: 8px 14px',
      'border-radius: 999px',
      'background: #0f172a',
      'color: #ffffff',
      'font-family: -apple-system, BlinkMacSystemFont, "Pretendard", sans-serif',
      'font-size: 12.5px',
      'font-weight: 600',
      'box-shadow: 0 4px 14px rgba(15, 23, 42, 0.25)',
      'border: 1px solid #03c75a',
    ].join(';');

    document.body.appendChild(badgeEl);
    return badgeEl;
  }

  function scheduleUpdate() {
    if (rafScheduled) return;
    rafScheduled = true;
    requestAnimationFrame(() => {
      rafScheduled = false;
      const stats = computeEditorStats();
      if (!stats) return;
      const widget = ensureFloatingWidget();
      if (!widget) return;

      const gradeColor =
        stats.withoutSpaces >= 1200 && stats.withoutSpaces <= 2800
          ? '#4ade80'
          : stats.withoutSpaces >= 600
          ? '#facc15'
          : '#f87171';

      widget.innerHTML = `
        <span style="color:#03c75a;font-weight:800;">BLAI</span>
        <span>공백제외 <strong style="color:${gradeColor}">${stats.withoutSpaces.toLocaleString()}자</strong></span>
        <span style="color:#94a3b8;">|</span>
        <span>공백포함 ${stats.withSpaces.toLocaleString()}자</span>
        <span style="color:#94a3b8;">|</span>
        <span>사진 ${stats.imageCount}장</span>
      `;
    });
  }

  const observer = new MutationObserver(() => {
    scheduleUpdate();
  });

  if (document.body) {
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      characterData: true,
    });
    scheduleUpdate();
  }
})();
