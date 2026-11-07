// BLAI Studio Chrome Extension - Manifest V3 Service Worker

chrome.runtime.onInstalled.addListener(async () => {
  await chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });
  const { apiBaseUrl } = await chrome.storage.local.get('apiBaseUrl');
  if (!apiBaseUrl) {
    await chrome.storage.local.set({ apiBaseUrl: 'http://127.0.0.1:8000' });
  }
});

chrome.action.onClicked.addListener(async (tab) => {
  if (tab && tab.windowId) {
    await chrome.sidePanel.open({ windowId: tab.windowId });
  }
});

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  (async () => {
    try {
      if (message.type === 'EXTRACT_FROM_ACTIVE_TAB') {
        const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
        if (!tab || !tab.id) {
          sendResponse({ ok: false, error: '활성화된 브라우저 탭을 찾을 수 없습니다.' });
          return;
        }

        // 모든 프레임(특히 네이버 블로그 #mainFrame iframe)에서 스마트에디터 본문 추출
        const frameResults = await chrome.scripting.executeScript({
          target: { tabId: tab.id, allFrames: true },
          func: () => {
            const titleEl =
              document.querySelector('.se-title-text') ||
              document.querySelector('.se-documentTitle .se-text-paragraph') ||
              document.querySelector('input[placeholder*="제목"]');
            const container =
              document.querySelector('.se-main-container') ||
              document.querySelector('.se-components-wrap') ||
              document.querySelector('#postViewArea');

            if (!container && !titleEl) {
              return null;
            }

            const title = titleEl
              ? (titleEl.value !== undefined ? titleEl.value : titleEl.innerText || '').trim()
              : '';

            let paragraphs = [];
            if (container) {
              const pNodes = container.querySelectorAll('.se-text-paragraph');
              if (pNodes.length > 0) {
                pNodes.forEach((p) => {
                  const txt = (p.innerText || '').trim();
                  if (txt) paragraphs.push(txt);
                });
              } else {
                const raw = (container.innerText || '').trim();
                if (raw) paragraphs = [raw];
              }
            }

            const images = container
              ? container.querySelectorAll('img.se-image-resource, .se-module-image img').length
              : 0;

            return {
              title,
              body: paragraphs.join('\n\n'),
              imageCount: images,
              frameUrl: location.href,
            };
          },
        });

        let bestPayload = null;
        for (const item of frameResults || []) {
          if (item && item.result) {
            if (!bestPayload || (item.result.body || '').length > (bestPayload.body || '').length) {
              bestPayload = item.result;
            }
          }
        }

        if (!bestPayload) {
          sendResponse({
            ok: false,
            error: '현재 탭에서 네이버 블로그 스마트에디터 또는 본문 영역을 찾지 못했습니다.',
          });
          return;
        }

        sendResponse({ ok: true, data: bestPayload });
        return;
      }

      if (message.type === 'INSERT_DRAFT_TO_ACTIVE_TAB') {
        const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
        if (!tab || !tab.id) {
          sendResponse({ ok: false, error: '활성화된 탭을 찾을 수 없습니다.' });
          return;
        }

        const { title, body, hashtags } = message.payload || {};
        await chrome.scripting.executeScript({
          target: { tabId: tab.id, allFrames: true },
          args: [title || '', body || '', hashtags || []],
          func: async (draftTitle, draftBody, draftTags) => {
            const container =
              document.querySelector('.se-main-container') ||
              document.querySelector('.se-components-wrap');
            if (!container && !document.querySelector('.se-title-text')) {
              return false;
            }

            // 토스트 알림 표시
            let toast = document.getElementById('blai-ext-toast');
            if (!toast) {
              toast = document.createElement('div');
              toast.id = 'blai-ext-toast';
              toast.style.cssText =
                'position:fixed;top:20px;right:20px;z-index:2147483647;background:#03c75a;color:#fff;padding:12px 18px;border-radius:10px;font-weight:700;font-size:14px;box-shadow:0 4px 14px rgba(0,0,0,0.18);';
              document.body.appendChild(toast);
            }
            const tagLine = Array.isArray(draftTags) && draftTags.length
              ? '\n\n' + draftTags.map((t) => `#${t}`).join(' ')
              : '';
            const fullClip = `${draftTitle}\n\n${draftBody}${tagLine}`;
            try {
              if (navigator.clipboard) {
                await navigator.clipboard.writeText(fullClip);
              }
            } catch {
              // ignore clipboard permission error in subframe
            }

            toast.textContent =
              '✅ BLAI 초안이 클립보드에 복사되었습니다! 에디터 본문에서 Ctrl+V (Cmd+V)로 바로 붙여넣으세요.';
            toast.style.display = 'block';
            setTimeout(() => {
              if (toast) toast.style.display = 'none';
            }, 5000);
            return true;
          },
        });

        sendResponse({ ok: true });
        return;
      }

      sendResponse({ ok: false, error: '알 수 없는 메시지 유형입니다.' });
    } catch (err) {
      sendResponse({ ok: false, error: err && err.message ? err.message : String(err) });
    }
  })();
  return true;
});
