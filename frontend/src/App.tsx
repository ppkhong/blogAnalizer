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
        <div className="header-inner">
          <div className="brand-group">
            <span className="brand-badge">DATA COLLECTOR</span>
            <div>
              <h1 className="brand-title">blogAnalizer — 네이버 블로그 통계 &amp; 트렌드 데이터 수집 포털</h1>
              <p className="brand-subtitle">
                네이버 블로그 공식 통계(stat/today) · 크리에이터 어드바이저 채널 성과 &amp; 32개 주제 트렌드 · 사람 속도(Human Pacing) 재수집 센터
              </p>
            </div>
          </div>
        </div>
      </header>

      <div className="workspace-layout">
        <aside className="workspace-sidebar" aria-label="데이터 수집 포털 메뉴">
          <div className="sidebar-group">
            <div className="sidebar-cat-title">수집 데이터 &amp; 콘텐츠 포털</div>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'blog-official-stats' ? 'active' : ''}`}
              onClick={() => setActiveTab('blog-official-stats')}
            >
              <span>네이버 블로그 공식 통계</span>
              <span className="sidebar-menu-tag">stat/today</span>
            </button>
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
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'posts-ops' ? 'active' : ''}`}
              onClick={() => setActiveTab('posts-ops')}
            >
              <span>발행 콘텐츠·원고 관리</span>
              <span className="sidebar-menu-tag">포스트102</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'raw-data-viewer' ? 'active' : ''}`}
              onClick={() => setActiveTab('raw-data-viewer')}
            >
              <span>수집 원본 파일 뷰어</span>
              <span className="sidebar-menu-tag">JSON·MD</span>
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
