// BLAI Studio Side Panel Controller (Manifest V3 compliant - async/await only)

const DEFAULT_API_BASE = 'http://127.0.0.1:8000';

const tabInspectBtn = document.getElementById('tab-inspect-btn');
const tabAiBtn = document.getElementById('tab-ai-btn');
const panelInspect = document.getElementById('panel-inspect');
const panelAi = document.getElementById('panel-ai');

const btnSyncEditor = document.getElementById('btn-sync-editor');
const formInspect = document.getElementById('form-inspect');
const inpTitle = document.getElementById('inp-title');
const inpBody = document.getElementById('inp-body');
const inspectStatus = document.getElementById('inspect-status');
const inspectResultBox = document.getElementById('inspect-result-box');

const resSeoScore = document.getElementById('res-seo-score');
const resForbiddenBadge = document.getElementById('res-forbidden-badge');
const resCharNoSpace = document.getElementById('res-char-no-space');
const resCharSpace = document.getElementById('res-char-space');
const resImgCount = document.getElementById('res-img-count');
const resForbiddenList = document.getElementById('res-forbidden-list');
const resKwTbody = document.getElementById('res-kw-tbody');

const formAiWriter = document.getElementById('form-ai-writer');
const aiStatus = document.getElementById('ai-status');
const aiResultBox = document.getElementById('ai-result-box');
const aiOutTitle = document.getElementById('ai-out-title');
const aiOutBody = document.getElementById('ai-out-body');
const btnInsertEditor = document.getElementById('btn-insert-editor');

let currentImageCount = 0;
let lastGeneratedHashtags = [];

tabInspectBtn.addEventListener('click', () => {
  tabInspectBtn.classList.add('active');
  tabInspectBtn.setAttribute('aria-selected', 'true');
  tabAiBtn.classList.remove('active');
  tabAiBtn.setAttribute('aria-selected', 'false');
  panelInspect.classList.remove('hidden');
  panelAi.classList.add('hidden');
});

tabAiBtn.addEventListener('click', () => {
  tabAiBtn.classList.add('active');
  tabAiBtn.setAttribute('aria-selected', 'true');
  tabInspectBtn.classList.remove('active');
  tabInspectBtn.setAttribute('aria-selected', 'false');
  panelAi.classList.remove('hidden');
  panelInspect.classList.add('hidden');
});

function localFallbackAnalyze(title, body, imageCount) {
  const cleanBody = (body || '').trim();
  const charWithSpaces = cleanBody.length;
  const charWithoutSpaces = cleanBody.replace(/\s+/g, '').length;

  const riskWords = [
    { word: '완치', suggestion: '호전, 관리에 도움', severity: 'high' },
    { word: '특효', suggestion: '도움이 되는', severity: 'high' },
    { word: '디톡스', suggestion: '클렌즈, 식단 관리', severity: 'high' },
    { word: '지방분해', suggestion: '바디 라인 관리', severity: 'high' },
    { word: '원금보장', suggestion: '안정성 추구', severity: 'high' },
    { word: '최저가', suggestion: '합리적인 가격', severity: 'medium' },
    { word: '100%만족', suggestion: '높은 만족도', severity: 'medium' },
  ];

  const findings = [];
  for (const item of riskWords) {
    const regex = new RegExp(item.word.split('').join('\\s*'), 'gi');
    const matches = cleanBody.match(regex);
    if (matches && matches.length > 0) {
      findings.push({
        word: item.word,
        count: matches.length,
        suggestion: item.suggestion,
        severity: item.severity,
      });
    }
  }

  const rawTokens = cleanBody.match(/[가-힣A-Za-z0-9]{2,}/g) || [];
  const counter = {};
  for (const tok of rawTokens) {
    const stem = tok.replace(/(에서는|으로|에서|에게|부터|까지|은|는|이|가|을|를|의|에|로|도|만)$/, '');
    if (stem.length >= 2) {
      counter[stem] = (counter[stem] || 0) + 1;
    }
  }

  const topKeywords = Object.entries(counter)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 12)
    .map(([keyword, count], idx) => ({
      rank: idx + 1,
      keyword,
      count,
      in_title: (title || '').includes(keyword),
      status: count > 15 ? 'warning' : count >= 3 ? 'optimal' : 'normal',
    }));

  const score = Math.min(
    100,
    55 + (charWithoutSpaces >= 1200 ? 20 : 10) + (imageCount >= 5 ? 15 : 5) - findings.length * 10,
  );

  return {
    seo_evaluation: { total_score: Math.max(20, score) },
    morphemes: {
      char_with_spaces: charWithSpaces,
      char_without_spaces: charWithoutSpaces,
      top_keywords: topKeywords,
    },
    forbidden: {
      total_occurrences: findings.reduce((acc, f) => acc + f.count, 0),
      findings,
    },
    structure: { image_count: imageCount },
  };
}

function renderInspectionResult(data) {
  inspectResultBox.classList.remove('hidden');
  resSeoScore.textContent = `SEO 점수: ${data.seo_evaluation.total_score} / 100점`;

  const occ = data.forbidden.total_occurrences || 0;
  resForbiddenBadge.textContent = `금칙어: ${occ}건`;
  resForbiddenBadge.className = occ === 0 ? 'badge-pass' : 'badge-fail';

  resCharNoSpace.textContent = `${data.morphemes.char_without_spaces.toLocaleString()}자`;
  resCharSpace.textContent = `${data.morphemes.char_with_spaces.toLocaleString()}자`;
  resImgCount.textContent = `${(data.structure && data.structure.image_count) || currentImageCount}장`;

  if (!data.forbidden.findings || data.forbidden.findings.length === 0) {
    resForbiddenList.innerHTML =
      '<div style="color:#166534;font-weight:700;">✅ 검출된 위험 단어가 없습니다.</div>';
  } else {
    resForbiddenList.innerHTML = data.forbidden.findings
      .map(
        (f) =>
          `<div style="margin-bottom:4px;color:#991b1b;">• <strong>${f.word}</strong> (${f.count}회) → 권장: <span style="color:#065f46;font-weight:700;">${f.suggestion}</span></div>`,
      )
      .join('');
  }

  resKwTbody.innerHTML = (data.morphemes.top_keywords || [])
    .slice(0, 12)
    .map(
      (kw) => `
      <tr>
        <td><strong>#${kw.rank} ${kw.keyword}</strong></td>
        <td>${kw.count}회</td>
        <td>${kw.in_title ? '포함' : '-'}</td>
        <td>${kw.status === 'warning' ? '과다반복' : kw.status === 'optimal' ? '적정' : '일반'}</td>
      </tr>
    `,
    )
    .join('');
}

async function analyzeDraftText(title, body, imageCount) {
  if (!body || !body.trim()) {
    inspectStatus.textContent = '본문 텍스트가 비어 있습니다.';
    return;
  }
  inspectStatus.textContent = '형태소 및 금칙어 정밀 분석 중...';
  try {
    const resp = await fetch(`${DEFAULT_API_BASE}/api/post/analyze-text`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: title || '',
        body: body,
        image_count: imageCount || 0,
      }),
    });
    if (!resp.ok) throw new Error('API Error');
    const data = await resp.json();
    renderInspectionResult(data);
    inspectStatus.textContent = '✅ BLAI 백엔드(Kiwi 형태소 엔진) 정밀 검수 완료!';
  } catch {
    const fallbackData = localFallbackAnalyze(title, body, imageCount);
    renderInspectionResult(fallbackData);
    inspectStatus.textContent = '✅ 내장 오프라인 분석기로 검수 완료!';
  }
}

btnSyncEditor.addEventListener('click', async () => {
  inspectStatus.textContent = '현재 탭의 스마트에디터에서 원고를 추출하는 중...';
  try {
    const response = await chrome.runtime.sendMessage({ type: 'EXTRACT_FROM_ACTIVE_TAB' });
    if (!response || !response.ok) {
      inspectStatus.textContent =
        (response && response.error) || '에디터 본문을 찾지 못했습니다. 아래에 직접 붙여넣어 보세요.';
      return;
    }
    const { title, body, imageCount } = response.data;
    inpTitle.value = title || '';
    inpBody.value = body || '';
    currentImageCount = imageCount || 0;
    await analyzeDraftText(title, body, currentImageCount);
  } catch (err) {
    inspectStatus.textContent = `추출 오류: ${err && err.message ? err.message : String(err)}`;
  }
});

formInspect.addEventListener('submit', async (e) => {
  e.preventDefault();
  await analyzeDraftText(inpTitle.value, inpBody.value, currentImageCount);
});

formAiWriter.addEventListener('submit', async (e) => {
  e.preventDefault();
  const targetKw = document.getElementById('ai-kw').value.trim();
  const subKwRaw = document.getElementById('ai-sub-kw').value.trim();
  const points = document.getElementById('ai-points').value.trim();
  const toneRadio = document.querySelector('input[name="tone_preset"]:checked');
  const tonePreset = toneRadio ? toneRadio.value : 'friendly_neighbor';

  if (!targetKw) {
    aiStatus.textContent = '메인 타겟 키워드를 입력해 주세요.';
    return;
  }

  aiStatus.textContent = '내 말투 기반 AI 초안 작성 및 금칙어 검수 중...';
  try {
    const resp = await fetch(`${DEFAULT_API_BASE}/api/ai/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        target_keyword: targetKw,
        sub_keywords: subKwRaw
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        topic_summary: `${targetKw} 솔직 후기 및 핵심 정리`,
        key_points: points,
        tone_preset: tonePreset,
        images: [],
        sponsorship_type: '내돈내산',
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || '생성 실패');

    aiResultBox.classList.remove('hidden');
    aiOutTitle.value = data.draft.title;
    aiOutBody.value = data.draft.body;
    lastGeneratedHashtags = data.draft.hashtags || [];
    aiStatus.textContent = `✅ 초안 생성 완료! (공백제외 ${data.verification.morphemes.char_without_spaces}자 · SEO ${data.verification.seo_evaluation.total_score}점)`;
  } catch (err) {
    aiStatus.textContent = `생성 실패 (로컬 백엔드 http://127.0.0.1:8000 실행 여부를 확인하세요): ${
      err && err.message ? err.message : String(err)
    }`;
  }
});

btnInsertEditor.addEventListener('click', async () => {
  const title = aiOutTitle.value;
  const body = aiOutBody.value;
  const response = await chrome.runtime.sendMessage({
    type: 'INSERT_DRAFT_TO_ACTIVE_TAB',
    payload: {
      title,
      body,
      hashtags: lastGeneratedHashtags,
    },
  });
  if (response && response.ok) {
    aiStatus.textContent =
      '✅ 클립보드 복사 및 스마트에디터 탭 안내 완료! 에디터에서 Cmd+V(Ctrl+V)로 붙여넣으세요.';
  } else {
    await navigator.clipboard.writeText(`${title}\n\n${body}`);
    aiStatus.textContent = '✅ 클립보드에 복사되었습니다! 에디터에 붙여넣으세요.';
  }
});
