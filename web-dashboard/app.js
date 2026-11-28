const baseUrl = './';

function getSafeReturnPath() {
  const requestedPath = new URLSearchParams(window.location.search).get('next');
  if (requestedPath?.startsWith('/') && !requestedPath.startsWith('//')) {
    return requestedPath;
  }
  return './index.html';
}

function initializeLoginPage() {
  const form = document.getElementById('loginForm');
  const feedback = document.getElementById('loginFeedback');
  form?.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;

    const submitButton = form.querySelector('button[type="submit"]');
    submitButton.disabled = true;
    feedback.hidden = true;
    try {
      const response = await fetch('./auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({
          email: form.elements.email.value,
          password: form.elements.password.value,
        }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || '로그인에 실패했습니다.');
      window.location.replace(getSafeReturnPath());
    } catch (error) {
      feedback.textContent = error.message || '로그인 서버에 연결할 수 없습니다.';
      feedback.hidden = false;
    } finally {
      submitButton.disabled = false;
    }
  });
}

function addLogoutButton() {
  const nav = document.querySelector('.main-nav');
  if (nav && !document.getElementById('logoutButton')) {
    const logoutButton = document.createElement('button');
    logoutButton.id = 'logoutButton';
    logoutButton.className = 'logout-button';
    logoutButton.type = 'button';
    logoutButton.textContent = '로그아웃';
    logoutButton.addEventListener('click', async () => {
      try {
        await fetch('./auth/logout', {
          method: 'POST',
          headers: { Accept: 'application/json' },
        });
      } finally {
        window.location.replace('./login.html');
      }
    });
    nav.append(logoutButton);
  }
}

function formatDate(value) {
  if (!value) return '—';
  return new Date(value).toLocaleDateString('ko-KR', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (character) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  })[character]);
}

function safePostUrl(value) {
  try {
    const url = new URL(value);
    return url.protocol === 'https:' ? url.href : '';
  } catch {
    return '';
  }
}

function statusClass(status) {
  const knownStatuses = ['published', 'reserved', 'draft'];
  return `status-${knownStatuses.includes(status) ? status : 'draft'}`;
}

function renderSummary(posts) {
  const summaryGrid = document.getElementById('summaryGrid');
  if (!summaryGrid) return;

  const total = posts.length;
  const published = posts.filter((p) => p.status === 'published').length;
  const reserved = posts.filter((p) => p.status === 'reserved').length;
  const draft = posts.filter((p) => p.status === 'draft').length;

  const cards = [
    { label: '총 포스트', value: total, trend: '+3 this week' },
    { label: '발행 완료', value: published, trend: 'steady' },
    { label: '예약 발행', value: reserved, trend: 'queue' },
    { label: '작성 중', value: draft, trend: 'in progress' },
  ];

  summaryGrid.innerHTML = cards
    .map(
      (card) => `
        <article class="kpi-card">
          <div class="kpi-top">
            <span>${card.label}</span>
            <span>◌</span>
          </div>
          <strong>${card.value}</strong>
          <div class="trend">${card.trend}</div>
        </article>
      `
    )
    .join('');
}

function renderRecentActivity(posts) {
  const list = document.getElementById('recentActivity');
  if (!list) return;

  const recent = [...posts]
    .sort((a, b) => new Date(b.publishedDate || b.updatedAt) - new Date(a.publishedDate || a.updatedAt))
    .slice(0, 5);

  list.innerHTML = recent
    .map(
      (post) => `
        <li class="activity-item">
          <div>
            <strong>${escapeHtml(post.title)}</strong>
              <div class="meta">${escapeHtml(post.blogName)} · ${formatDate(post.publishedDate || post.updatedAt)}</div>
          </div>
            <span class="status-badge ${statusClass(post.status)}">${escapeHtml(post.status)}</span>
        </li>
      `
    )
    .join('');
}

function renderBlogSummary(posts) {
  const target = document.getElementById('blogSummary');
  if (!target) return;

  const groups = posts.reduce((acc, post) => {
    acc[post.blogId] = acc[post.blogId] || { blogName: post.blogName, count: 0 };
    acc[post.blogId].count += 1;
    return acc;
  }, {});

  const total = posts.length || 1;

  target.innerHTML = Object.values(groups)
    .map(
      (group) => `
        <div class="blog-row">
          <div>
            <strong>${escapeHtml(group.blogName)}</strong>
            <div class="meta">${group.count} posts</div>
          </div>
          <div class="bar"><span style="width: ${(group.count / total) * 100}%"></span></div>
        </div>
      `
    )
    .join('');
}

function renderPostList(posts) {
  const listEl = document.getElementById('postList');
  const blogFilter = document.getElementById('blogFilter');
  const statusFilter = document.getElementById('statusFilter');
  const searchInput = document.getElementById('searchInput');

  if (!listEl) return;

  const uniqueBlogs = [...new Set(posts.map((post) => post.blogId))];
  if (blogFilter) {
    blogFilter.innerHTML = ['<option value="all">All blogs</option>']
      .concat(
        uniqueBlogs.map(
          (blogId) => `<option value="${escapeHtml(blogId)}">${escapeHtml(blogId)}</option>`
        )
      )
      .join('');
  }

  const render = () => {
    const selectedBlog = blogFilter ? blogFilter.value : 'all';
    const selectedStatus = statusFilter ? statusFilter.value : 'all';
    const search = searchInput ? searchInput.value.toLowerCase() : '';

    const filtered = posts.filter((post) => {
      const matchesBlog = selectedBlog === 'all' || post.blogId === selectedBlog;
      const matchesStatus = selectedStatus === 'all' || post.status === selectedStatus;
      const haystack = `${post.title} ${post.keyword} ${post.blogName}`.toLowerCase();
      const matchesSearch = !search || haystack.includes(search);
      return matchesBlog && matchesStatus && matchesSearch;
    });

    listEl.innerHTML = filtered
      .map(
        (post) => `
          <article class="post-card">
            <div class="title-row">
              <div class="title">${escapeHtml(post.title)}</div>
              <span class="status-badge ${statusClass(post.status)}">${escapeHtml(post.status)}</span>
            </div>

            <div class="meta-line">
              <span>${escapeHtml(post.blogName)}</span>
              <span>${escapeHtml(post.postNo)}</span>
            </div>

            <div class="keyword">${escapeHtml(post.keyword)}</div>
            <p>${escapeHtml(post.summary)}</p>
            <div class="meta-line">
              <span>${formatDate(post.publishedDate || post.updatedAt)}</span>
              <span>${safePostUrl(post.url) ? 'URL 준비' : '준비중'}</span>
            </div>

            <div class="card-bottom">
              <a class="secondary-button" href="./detail.html?post=${encodeURIComponent(post.id)}">View</a>
              ${safePostUrl(post.url) ? `<a class="link-button" href="${escapeHtml(safePostUrl(post.url))}" target="_blank" rel="noreferrer">Open</a>` : '<span class="link-button" style="opacity:0.7;background:#e7edf8;border-color:#e7edf8;color:#42506d;cursor:default;">Pending</span>'}
            </div>
          </article>
        `
      )
      .join('');
  };

  if (blogFilter) blogFilter.addEventListener('change', render);
  if (statusFilter) statusFilter.addEventListener('change', render);
  if (searchInput) searchInput.addEventListener('input', render);
  render();
}

async function loadAnalytics() {
  const overviewEl = document.getElementById('analyticsOverview');
  const catFilterEl = document.getElementById('analyticsCategoryFilter');
  const fileSelectEl = document.getElementById('analyticsFileSelect');
  const fileContentEl = document.getElementById('analyticsFileContent');
  const fileTitleEl = document.getElementById('selectedFileTitle');
  const dateLabelEl = document.getElementById('analyticsDateLabel');
  if (!overviewEl || !fileSelectEl) return;

  try {
    const res = await fetch('./api/analytics', { headers: { Accept: 'application/json' } });
    if (!res.ok) return;
    const data = await res.json();
    const cs = data.latest_channel_stats;
    const tr = data.latest_trends;
    if (dateLabelEl && cs) {
      dateLabelEl.textContent = `최신 기준일: ${cs.date} (${cs.channel_id}) · 총 ${data.files.length}개 파일`;
    }

    let leftHtml = '<div><h3>📈 내 채널 최신 성과 요약</h3>';
    if (cs) {
      const topRanks = (cs.cv_ranks || []).slice(0, 5);
      const topQueries = ((cs.referrer_queries && cs.referrer_queries[0] && cs.referrer_queries[0].topN) || []).slice(0, 8);
      leftHtml += `<p class="meta">채널: <strong>${escapeHtml(cs.channel_id)}</strong> · 기준일: <strong>${escapeHtml(cs.date)}</strong></p>`;
      leftHtml += '<ul class="activity-list">';
      topRanks.forEach((item) => {
        leftHtml += `<li class="activity-item"><div><strong>[${escapeHtml(item.rank)}위] ${escapeHtml(item.title)}</strong><div class="meta">${escapeHtml(item.contentId || '')}</div></div><span class="status-badge status-published">조회 ${escapeHtml(item.metricValue)}</span></li>`;
      });
      leftHtml += '</ul>';
      if (topQueries.length) {
        leftHtml += `<p style="margin-top:10px;font-size:13px;"><strong>유입 검색어:</strong> ${topQueries.map((q) => `<code>${escapeHtml(q.searchQuery)}</code>`).join(' · ')}</p>`;
      }
    } else {
      leftHtml += '<p class="meta">수집된 채널 성과 데이터가 없습니다.</p>';
    }
    leftHtml += '</div>';

    let rightHtml = '<div><h3>🔥 네이버 전체 트렌드 요약</h3>';
    if (tr) {
      rightHtml += `<p class="meta">기준일: <strong>${escapeHtml(tr.target_date)}</strong> · 유입 상위 주제: ${(tr.category_inflow_ranks || []).slice(0, 6).map(escapeHtml).join(' > ')}</p>`;
      rightHtml += '<ul class="activity-list">';
      Object.entries(tr.sample_category_queries || {}).forEach(([cat, qList]) => {
        const kws = (qList || []).slice(0, 6).map((x) => `${x.rank}. ${x.query}`).join(' | ');
        rightHtml += `<li class="activity-item"><div><strong>${escapeHtml(cat)}</strong><div class="meta">${escapeHtml(kws)}</div></div></li>`;
      });
      rightHtml += '</ul>';
    } else {
      rightHtml += '<p class="meta">수집된 트렌드 데이터가 없습니다.</p>';
    }
    rightHtml += '</div>';
    overviewEl.innerHTML = leftHtml + rightHtml;

    const allFiles = data.files || [];
    const loadFilePreview = async (fname) => {
      if (!fname) return;
      if (fileTitleEl) fileTitleEl.textContent = `📄 원본 파일 미리보기: data/${fname}`;
      if (fileContentEl) fileContentEl.textContent = '불러오는 중...';
      try {
        const fRes = await fetch(`./api/analytics/file?name=${encodeURIComponent(fname)}`, {
          headers: { Accept: 'application/json' },
        });
        if (!fRes.ok) throw new Error(`HTTP ${fRes.status}`);
        const fData = await fRes.json();
        if (fileContentEl) fileContentEl.textContent = fData.content || '';
      } catch (e) {
        if (fileContentEl) fileContentEl.textContent = `파일 로드 실패: ${e.message}`;
      }
    };

    const updateFileDropdown = () => {
      const cat = catFilterEl ? catFilterEl.value : 'all';
      const filtered = allFiles.filter((f) => cat === 'all' || f.category === cat);
      fileSelectEl.innerHTML = filtered
        .map((f) => `<option value="${escapeHtml(f.name)}">${escapeHtml(f.name)} (${(f.size / 1024).toFixed(1)} KB)</option>`)
        .join('');
      if (filtered.length > 0) {
        loadFilePreview(filtered[0].name);
      }
    };

    if (catFilterEl) catFilterEl.addEventListener('change', updateFileDropdown);
    fileSelectEl.addEventListener('change', () => loadFilePreview(fileSelectEl.value));
    updateFileDropdown();
  } catch (e) {
    console.error('Failed to load analytics:', e);
  }
}

async function loadPosts() {
  try {
    const response = await fetch(`${baseUrl}data/posts.json`, {
      headers: { Accept: 'application/json' },
    });
    if (response.status === 401) {
      window.location.replace('./login.html');
      return;
    }
    if (!response.ok) throw new Error(`포스트 데이터를 불러오지 못했습니다 (HTTP ${response.status}).`);
    const payload = await response.json();
    if (!Array.isArray(payload.posts)) throw new Error('포스트 데이터 형식이 올바르지 않습니다.');
    renderSummary(payload.posts);
    renderRecentActivity(payload.posts);
    renderBlogSummary(payload.posts);
    renderPostList(payload.posts);
  } catch (error) {
    const errorEl = document.getElementById('dashboardError');
    if (errorEl) {
      errorEl.hidden = false;
      errorEl.textContent = `대시보드 데이터를 표시할 수 없습니다: ${error.message}`;
    }
    console.error('Dashboard data loading failed:', error);
  }
}

function renderDetailPage(postId) {
  const shell = document.getElementById('detailShell');
  if (!shell) return;

  fetch(`${baseUrl}data/posts.json`, { headers: { Accept: 'application/json' } })
    .then((response) => {
      if (response.status === 401) {
        window.location.replace('./login.html');
        throw new Error('로그인 세션이 만료되었습니다.');
      }
      if (!response.ok) throw new Error(`포스트 데이터를 불러오지 못했습니다 (HTTP ${response.status}).`);
      return response.json();
    })
    .then((payload) => {
      if (!Array.isArray(payload.posts)) throw new Error('포스트 데이터 형식이 올바르지 않습니다.');
      const post = payload.posts.find((item) => item.id === postId);
      if (!post) throw new Error(`포스트를 찾을 수 없습니다: ${postId}`);
      const postUrl = safePostUrl(post.url);

      shell.innerHTML = `
        <div class="detail-header">
          <div>
            <div class="eyebrow">${escapeHtml(post.blogName)} / ${escapeHtml(post.postNo)}</div>
            <h2>${escapeHtml(post.title)}</h2>
          </div>
          <div class="title-row">
            <span class="status-badge ${statusClass(post.status)}">${escapeHtml(post.status)}</span>
            ${postUrl ? `<a class="link-button" href="${escapeHtml(postUrl)}" target="_blank" rel="noreferrer">Open URL</a>` : '<span class="secondary-button">Awaiting publish</span>'}
          </div>
        </div>

        <div class="detail-main">
          <aside class="meta-panel">
            <div class="meta-list">
              <div class="meta-row"><span class="label">Blog</span><span class="value">${escapeHtml(post.blogName)}</span></div>
              <div class="meta-row"><span class="label">Title</span><span class="value">${escapeHtml(post.title)}</span></div>
              <div class="meta-row"><span class="label">Keyword</span><span class="value">${escapeHtml(post.keyword)}</span></div>
              <div class="meta-row"><span class="label">Status</span><span class="value">${escapeHtml(post.status)}</span></div>
              <div class="meta-row"><span class="label">Published</span><span class="value">${formatDate(post.publishedDate || post.updatedAt)}</span></div>
              <div class="meta-row"><span class="label">Files</span><span class="value">${(post.files || []).length}</span></div>
            </div>
          </aside>

          <section class="preview-panel">
            <div class="preview-box">
              <h3>Manuscript Preview</h3>
              <div class="article">
                <h4>${escapeHtml(post.title)}</h4>
                <p>${escapeHtml(post.summary)}</p>
                <p>이 문서는 ${escapeHtml(post.blogName)} 블로그의 포스트 ${escapeHtml(post.postNo)}로 식별됩니다. 본문은 AI 생성 원고와 최종 HTML을 기준으로 정리되며, 이미지와 검수 기록도 함께 관리됩니다.</p>
                <p>검색 의도와 제목 구조를 고려해 키워드 '<strong>${escapeHtml(post.keyword)}</strong>'를 중심으로 구성되며, 최종 본문은 사용자 검수 기준에 맞춰 수정이 반영된 상태로 관리됩니다.</p>
                <h4>주요 포인트</h4>
                <p>• 검색 의도와 주제 집중력 유지</p>
                <p>• 구조화된 소제목과 명확한 정보 전달</p>
                <p>• 이미지/인포그래픽과 본문별 연결</p>
              </div>
            </div>
          </section>

          <aside class="files-panel">
            <h3>Files</h3>
            <div class="thumb-grid">
              ${(post.files || []).slice(0, 6).map((file) => `<div class="thumb">${escapeHtml(file)}</div>`).join('')}
            </div>
            <ul class="file-list" style="margin-top: 18px;">
              ${(post.files || []).map((file) => `<li class="file-item">${escapeHtml(file)}</li>`).join('')}
            </ul>
          </aside>
        </div>
      `;
    })
    .catch((error) => {
      shell.textContent = `상세 데이터를 표시할 수 없습니다: ${error.message}`;
      console.error('Post detail loading failed:', error);
    });
}

document.addEventListener('DOMContentLoaded', () => {
  if (window.location.pathname.endsWith('/login.html') || window.location.pathname === '/login.html') {
    initializeLoginPage();
    return;
  }
  const isDetailPage = window.location.pathname.endsWith('detail.html');
  fetch('./auth/session', { headers: { Accept: 'application/json' } })
    .then((response) => {
      if (response.status === 404) {
        return false;
      }
      if (!response.ok) {
        window.location.replace(`./login.html?next=${encodeURIComponent(window.location.pathname + window.location.search + window.location.hash)}`);
        return false;
      }
      return true;
    })
    .then((authenticated) => {
      if (!authenticated) return;
      if (authenticated) addLogoutButton();
      if (isDetailPage) {
        const params = new URLSearchParams(window.location.search);
        const postId = params.get('post') || 'khnav0516-post31';
        renderDetailPage(postId);
      } else {
        loadPosts();
        loadAnalytics();
      }
    })
    .catch((error) => {
      const errorEl = document.getElementById('dashboardError');
      if (errorEl) {
        errorEl.hidden = false;
        errorEl.textContent = `로그인 서버에 연결할 수 없습니다: ${error.message}`;
      }
      console.error('Authentication check failed:', error);
    });
});
