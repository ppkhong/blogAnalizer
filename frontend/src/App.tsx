import React, { useState } from 'react';
import { DataOpsPanels } from './DataOpsPanels';

const API_BASE = 'http://127.0.0.1:8010';

async function apiPost<T>(endpoint: string, payload: unknown, fallbackError: string): Promise<T> {
  const resp = await fetch(`${API_BASE}${endpoint}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  let data: any = null;
  try {
    data = await resp.json();
  } catch {
    throw new Error(fallbackError);
  }
  if (!resp.ok) {
    throw new Error(data?.detail || fallbackError);
  }
  return data as T;
}

export default function App() {
  const [activeTab, setActiveTab] = useState<string>('blog-official-stats');

  return (
    <div className="app-shell">
      <header className="top-header">
        <div className="brand-group">
          <span className="brand-badge" aria-hidden="true">BA</span>
          <div>
            <h1 className="brand-title">blogAnalizer</h1>
            <p className="brand-subtitle">네이버 블로그 통계 · 트렌드 데이터 수집</p>
          </div>
        </div>
      </header>

      <div className="workspace-layout">
        <aside className="workspace-sidebar" aria-label="데이터 수집 포털 메뉴">
          <div className="sidebar-group">
            <div className="sidebar-cat-title">블로그 공식 통계</div>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'blog-official-stats' ? 'active' : ''}`}
              onClick={() => setActiveTab('blog-official-stats')}
            >
              <span>통계 대시보드</span>
              <span className="sidebar-menu-tag">그래프</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'blog-daily-detail' ? 'active' : ''}`}
              onClick={() => setActiveTab('blog-daily-detail')}
            >
              <span>날짜별 상세</span>
              <span className="sidebar-menu-tag">일별</span>
            </button>
          </div>
          <div className="sidebar-group">
            <div className="sidebar-cat-title">채널 · 트렌드 · 수집</div>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'ca-channel-stats' ? 'active' : ''}`}
              onClick={() => setActiveTab('ca-channel-stats')}
            >
              <span>내 채널 유입·조회 성과</span>
              <span className="sidebar-menu-tag">어드바이저</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'ca-trends' ? 'active' : ''}`}
              onClick={() => setActiveTab('ca-trends')}
            >
              <span>네이버 전체 유입 트렌드</span>
              <span className="sidebar-menu-tag">32개주제</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'data-collection-center' ? 'active' : ''}`}
              onClick={() => setActiveTab('data-collection-center')}
            >
              <span>날짜별 미수집 · 재수집</span>
              <span className="sidebar-menu-tag">사람속도</span>
            </button>

          </div>
        </aside>

        <div className="workspace-content">
          <DataOpsPanels activeMenu={activeTab} apiPost={apiPost} onNavigate={setActiveTab} />
        </div>
      </div>
    </div>
  );
}
