import React, { useEffect, useRef, useState } from 'react';
import {
  BarChart3,
  BookOpen,
  Calendar,
  CheckCircle2,
  ExternalLink,
  FileCode,
  FileText,
  Play,
  Plus,
  RefreshCw,
  TrendingUp,
} from 'lucide-react';

interface DataOpsPanelsProps {
  activeMenu: string;
  apiPost: <T>(endpoint: string, payload: unknown, fallbackError: string) => Promise<T>;
  onNavigate?: (menuId: string) => void;
}

export function DataOpsPanels({ activeMenu, apiPost }: DataOpsPanelsProps) {
  const [analyticsData, setAnalyticsData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  // 1-0. 네이버 블로그 공식 통계 상태
  const [selectedBlogStatIdx, setSelectedBlogStatIdx] = useState(0);

  // 1-1. 내 채널 성과 상태
  const [selectedSnapshotIdx, setSelectedSnapshotIdx] = useState(0);

  // 1-2. 전체 트렌드 상태
  const [selectedTrendSnapshotIdx, setSelectedTrendSnapshotIdx] = useState(0);
  const [selectedTrendCat, setSelectedTrendCat] = useState<string>('');
  const [selectedDemoGroup, setSelectedDemoGroup] = useState<string>('');

  // 날짜별 미수집 선택 & 재수집 상태
  const [selectedDates, setSelectedDates] = useState<string[]>([]);
  const [customDateInput, setCustomDateInput] = useState<string>('');
  const [collectTargetMode, setCollectTargetMode] = useState<'all' | 'blog_stats' | 'both' | 'channel_stats' | 'trends'>('blog_stats');
  const [collectChannelId, setCollectChannelId] = useState<string>('lifenknow');
  const [collectFastMode, setCollectFastMode] = useState<boolean>(true);
  const [collectJobState, setCollectJobState] = useState<any>(null);
  const [showAllMissingDates, setShowAllMissingDates] = useState<boolean>(false);
  const pollTimerRef = useRef<number | null>(null);

  // 1-3. 원본 파일 뷰어 상태
  const [fileCatFilter, setFileCatFilter] = useState<string>('all');
  const [selectedFileName, setSelectedFileName] = useState<string>('');
  const [fileContent, setFileContent] = useState<string>('');
  const [fileLoading, setFileLoading] = useState<boolean>(false);

  // 1-4. 발행 콘텐츠(포스트) 관리 대시보드 상태
  const [posts, setPosts] = useState<any[]>([]);
  const [postsLoading, setPostsLoading] = useState<boolean>(false);
  const [postBlogFilter, setPostBlogFilter] = useState<string>('all');
  const [postStatusFilter, setPostStatusFilter] = useState<string>('all');
  const [postSearchQuery, setPostSearchQuery] = useState<string>('');
  const [selectedPost, setSelectedPost] = useState<any>(null);

  const loadAnalytics = async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const res = await apiPost<any>('/api/analytics', {}, '수집 데이터 조회에 실패했습니다.');
      setAnalyticsData(res);
      if (res?.collection_state) {
        setCollectJobState(res.collection_state);
      }
      const firstTrend = res?.trends_snapshots?.[0]?.data || res?.latest_trends;
      const tCats = Object.keys(firstTrend?.category_queries || {});
      if (tCats.length > 0 && !selectedTrendCat) {
        setSelectedTrendCat(tCats[0]);
      }
      const dGroups = Object.keys(firstTrend?.demographic_queries || {});
      if (dGroups.length > 0 && !selectedDemoGroup) {
        setSelectedDemoGroup(dGroups[0]);
      }
      const files = res?.files || [];
      if (files.length > 0 && !selectedFileName) {
        loadFileContent(files[0].name);
      }
      // 기본으로 가장 최근 미수집 날짜 1개를 자동 선택해 둠 (아직 선택된 날짜가 없을 때)
      const cov = res?.date_coverage;
      if (cov && selectedDates.length === 0) {
        const missingCh: string[] = cov.missing_channel_dates?.[collectChannelId] || [];
        const missingTr: string[] = cov.missing_trend_dates || [];
        const firstMissing = missingCh[0] || missingTr[0];
        if (firstMissing) {
          setSelectedDates([firstMissing]);
          setCustomDateInput(firstMissing);
        } else if (cov.latest_target_date) {
          setCustomDateInput(cov.latest_target_date);
        }
      }
    } catch (e: any) {
      setErrorMsg(e.message || '수집 데이터 로드 오류');
    } finally {
      setLoading(false);
    }
  };

  const stopPolling = () => {
    if (pollTimerRef.current !== null) {
      window.clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  };

  const startPollingCollectStatus = () => {
    stopPolling();
    pollTimerRef.current = window.setInterval(async () => {
      try {
        const st = await apiPost<any>('/api/analytics/collect/status', {}, '수집 상태 확인 실패');
        setCollectJobState(st);
        if (!st?.running) {
          stopPolling();
          await loadAnalytics();
        }
      } catch {
        stopPolling();
      }
    }, 1500);
  };

  useEffect(() => {
    return () => stopPolling();
  }, []);

  const toggleDateSelection = (dateStr: string) => {
    setSelectedDates((prev) =>
      prev.includes(dateStr) ? prev.filter((d) => d !== dateStr) : [...prev, dateStr].sort().reverse()
    );
  };

  const handleAddCustomDate = () => {
    const d = customDateInput.trim();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) return;
    setSelectedDates((prev) => (prev.includes(d) ? prev : [...prev, d].sort().reverse()));
  };

  const handleStartRecollect = async (overrideDates?: string[]) => {
    const targetDates = overrideDates && overrideDates.length > 0 ? overrideDates : selectedDates;
    if (targetDates.length === 0) {
      setErrorMsg('재수집할 날짜를 1개 이상 선택하거나 입력해 주세요.');
      return;
    }
    setErrorMsg('');
    try {
      const res = await apiPost<any>(
        '/api/analytics/collect',
        {
          target: collectTargetMode,
          dates: targetDates,
          channel_id: collectChannelId,
          fast: collectFastMode,
        },
        '크리에이터 어드바이저 재수집 요청에 실패했습니다.'
      );
      if (res?.collection_state) {
        setCollectJobState(res.collection_state);
      }
      startPollingCollectStatus();
    } catch (e: any) {
      setErrorMsg(e.message || '재수집 실행 오류');
    }
  };

  const loadFileContent = async (fname: string) => {
    if (!fname) return;
    setSelectedFileName(fname);
    setFileLoading(true);
    try {
      const res = await apiPost<any>('/api/analytics/file', { name: fname }, '파일 로드 실패');
      setFileContent(res?.content || '');
    } catch (e: any) {
      setFileContent(`파일 로드 실패: ${e.message}`);
    } finally {
      setFileLoading(false);
    }
  };

  const loadPosts = async (refresh = false) => {
    setPostsLoading(true);
    setErrorMsg('');
    try {
      const endpoint = refresh ? '/api/posts/refresh' : '/api/posts';
      const res = await apiPost<any>(endpoint, {}, '포스트 목록을 불러오지 못했습니다.');
      const list = Array.isArray(res?.posts) ? res.posts : [];
      setPosts(list);
      if (list.length > 0 && !selectedPost) {
        setSelectedPost(list[0]);
      }
    } catch (e: any) {
      setErrorMsg(e.message || '포스트 목록 로드 오류');
    } finally {
      setPostsLoading(false);
    }
  };

  useEffect(() => {
    if (activeMenu === 'blog-official-stats') {
      setCollectTargetMode('blog_stats');
    } else if (activeMenu === 'ca-channel-stats') {
      setCollectTargetMode('channel_stats');
    } else if (activeMenu === 'ca-trends') {
      setCollectTargetMode('trends');
    }
    if (
      activeMenu === 'blog-official-stats' ||
      activeMenu === 'ca-channel-stats' ||
      activeMenu === 'ca-trends' ||
      activeMenu === 'raw-data-viewer'
    ) {
      if (!analyticsData) {
        loadAnalytics();
      }
    } else if (activeMenu === 'posts-ops') {
      if (posts.length === 0) {
        loadPosts(false);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeMenu]);

  if (
    activeMenu !== 'blog-official-stats' &&
    activeMenu !== 'ca-channel-stats' &&
    activeMenu !== 'ca-trends' &&
    activeMenu !== 'raw-data-viewer' &&
    activeMenu !== 'posts-ops'
  ) {
    return null;
  }

  // 공통: 크리에이터 어드바이저 날짜별 수집 현황 & 미수집 날짜 선택 재수집 패널
  const renderDateRecollectPanel = (modeContext: 'blog_stats' | 'channel_stats' | 'trends') => {
    const cov = analyticsData?.date_coverage;
    if (!cov) return null;

    const availChannels: string[] = cov.available_channels || ['lifenknow'];
    const missingForBlogStats: string[] = cov.missing_blog_stat_dates?.[collectChannelId] || [];
    const missingForChannel: string[] = cov.missing_channel_dates?.[collectChannelId] || [];
    const missingForTrends: string[] = cov.missing_trend_dates || [];
    const collectedForBlogStats: string[] = cov.collected_blog_stat_dates?.[collectChannelId] || [];
    const collectedForChannel: string[] = cov.collected_channel_dates?.[collectChannelId] || [];
    const collectedForTrends: string[] = cov.collected_trend_dates || [];

    const activeMissingList =
      modeContext === 'blog_stats'
        ? missingForBlogStats
        : modeContext === 'channel_stats'
          ? missingForChannel
          : missingForTrends;
    const activeCollectedList =
      modeContext === 'blog_stats'
        ? collectedForBlogStats
        : modeContext === 'channel_stats'
          ? collectedForChannel
          : collectedForTrends;

    const displayedMissing = showAllMissingDates
      ? activeMissingList
      : activeMissingList.slice(0, 14);

    const isJobRunning = Boolean(collectJobState?.running);

    return (
      <div
        className="card-box"
        style={{
          marginTop: '1.1rem',
          border: '1px solid rgba(37, 99, 235, 0.25)',
          background: 'linear-gradient(180deg, rgba(239, 246, 255, 0.55) 0%, rgba(255, 255, 255, 0.95) 100%)',
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '0.75rem',
            marginBottom: '0.75rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <Calendar size={18} style={{ color: '#2563eb' }} />
            <h3 className="subsection-title" style={{ margin: 0 }}>
              날짜별 미수집 현황 &amp; 선택 날짜 즉시 재수집
            </h3>
            <span className="pill-badge pass">
              수집 완료 {activeCollectedList.length}일
            </span>
            <span className="pill-badge warn">
              최근 30일 중 미수집 {activeMissingList.length}일
            </span>
          </div>

          <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
            <button
              type="button"
              className="secondary-btn"
              style={{ fontSize: '0.8rem', padding: '0.3rem 0.6rem' }}
              disabled={isJobRunning || activeMissingList.length === 0}
              onClick={() => setSelectedDates(activeMissingList.slice(0, 1))}
            >
              최근 미수집 1일 선택 ({activeMissingList[0] || '-'})
            </button>
            <button
              type="button"
              className="secondary-btn"
              style={{ fontSize: '0.8rem', padding: '0.3rem 0.6rem' }}
              disabled={isJobRunning || activeMissingList.length === 0}
              onClick={() => setSelectedDates(activeMissingList.slice(0, 3))}
            >
              최근 미수집 3일 선택
            </button>
            <button
              type="button"
              className="secondary-btn"
              style={{ fontSize: '0.8rem', padding: '0.3rem 0.6rem' }}
              disabled={isJobRunning || activeMissingList.length === 0}
              onClick={() => setSelectedDates(activeMissingList.slice(0, 7))}
            >
              최근 미수집 7일 선택
            </button>
            {selectedDates.length > 0 && (
              <button
                type="button"
                className="secondary-btn"
                style={{ fontSize: '0.8rem', padding: '0.3rem 0.6rem' }}
                disabled={isJobRunning}
                onClick={() => setSelectedDates([])}
              >
                선택 해제
              </button>
            )}
          </div>
        </div>

        {/* 미수집 날짜 뱃지 선택 영역 */}
        <div style={{ marginBottom: '0.85rem' }}>
          <div style={{ fontSize: '0.83rem', color: '#475569', marginBottom: '0.45rem' }}>
            <strong>클릭하여 재수집할 미수집 날짜를 선택하세요</strong> (여러 날짜 다중 선택 가능):
          </div>
          {activeMissingList.length > 0 ? (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', alignItems: 'center' }}>
              {displayedMissing.map((dStr) => {
                const isSelected = selectedDates.includes(dStr);
                return (
                  <button
                    key={dStr}
                    type="button"
                    disabled={isJobRunning}
                    onClick={() => toggleDateSelection(dStr)}
                    style={{
                      cursor: isJobRunning ? 'not-allowed' : 'pointer',
                      padding: '0.32rem 0.65rem',
                      borderRadius: '999px',
                      fontSize: '0.82rem',
                      fontWeight: isSelected ? 700 : 500,
                      border: isSelected ? '1.5px solid #2563eb' : '1px solid #cbd5e1',
                      background: isSelected ? '#2563eb' : '#ffffff',
                      color: isSelected ? '#ffffff' : '#334155',
                      transition: 'all 0.15s ease',
                    }}
                  >
                    {isSelected ? `✓ ${dStr}` : `+ ${dStr}`}
                  </button>
                );
              })}
              {activeMissingList.length > 14 && (
                <button
                  type="button"
                  className="secondary-btn"
                  style={{ fontSize: '0.78rem', padding: '0.25rem 0.55rem' }}
                  onClick={() => setShowAllMissingDates((prev) => !prev)}
                >
                  {showAllMissingDates ? '접기' : `+${activeMissingList.length - 14}일 더보기`}
                </button>
              )}
            </div>
          ) : (
            <div style={{ fontSize: '0.85rem', color: '#16a34a', fontWeight: 600 }}>
              <CheckCircle2 size={15} style={{ verticalAlign: 'middle', marginRight: '4px' }} />
              최근 30일 모든 날짜가 빠짐없이 수집되어 있습니다! 아래 달력에서 특정 날짜를 지정해 강제 재수집할 수도 있습니다.
            </div>
          )}
        </div>

        {/* 직접 날짜 선택(달력) + 수집 옵션 + 재수집 실행 바 */}
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: '0.6rem',
            alignItems: 'center',
            justifyContent: 'space-between',
            paddingTop: '0.75rem',
            borderTop: '1px dashed #cbd5e1',
          }}
        >
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center' }}>
            <label style={{ fontSize: '0.82rem', fontWeight: 600, color: '#334155' }}>
              특정 날짜 직접 추가:
            </label>
            <input
              type="date"
              className="text-input"
              aria-label="재수집할 특정 날짜 선택"
              value={customDateInput}
              max={cov.latest_target_date || undefined}
              onChange={(e) => setCustomDateInput(e.target.value)}
              style={{ width: '150px', padding: '0.35rem 0.5rem', fontSize: '0.84rem' }}
            />
            <button
              type="button"
              className="secondary-btn"
              onClick={handleAddCustomDate}
              disabled={isJobRunning || !customDateInput}
              style={{ padding: '0.35rem 0.65rem', fontSize: '0.82rem' }}
            >
              <Plus size={14} /> 날짜 추가
            </button>

            <select
              className="select-input"
              aria-label="재수집 대상 범위"
              value={collectTargetMode}
              onChange={(e) => setCollectTargetMode(e.target.value as any)}
              style={{ fontSize: '0.84rem', padding: '0.35rem 0.55rem' }}
            >
              <option value="blog_stats">네이버 블로그 공식 통계 (stat/today) 수집</option>
              <option value="all">블로그 공식 통계 + 어드바이저 전체 통합 수집</option>
              <option value="both">어드바이저 (내 채널 성과 + 전체 트렌드) 수집</option>
              <option value="channel_stats">어드바이저 내 채널 성과만 수집</option>
              <option value="trends">어드바이저 전체 트렌드만 수집</option>
            </select>

            {availChannels.length > 0 && (
              <select
                className="select-input"
                aria-label="수집 대상 채널 ID"
                value={collectChannelId}
                onChange={(e) => setCollectChannelId(e.target.value)}
                style={{ fontSize: '0.84rem', padding: '0.35rem 0.55rem' }}
              >
                {availChannels.map((ch) => (
                  <option key={ch} value={ch}>
                    채널: {ch}
                  </option>
                ))}
              </select>
            )}

            <label
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.3rem',
                fontSize: '0.82rem',
                color: '#334155',
                cursor: 'pointer',
              }}
              title="체크 시 대기 시간을 최소화하여 빠르게 수집하고, 해제 시 사람 속도의 랜덤 대기(Human Pacing)로 수집합니다."
            >
              <input
                type="checkbox"
                checked={collectFastMode}
                onChange={(e) => setCollectFastMode(e.target.checked)}
              />
              빠른 수집 (--fast)
            </label>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            {selectedDates.length > 0 && (
              <span style={{ fontSize: '0.82rem', color: '#1e40af', fontWeight: 600 }}>
                선택됨({selectedDates.length}일): {selectedDates.slice(0, 4).join(', ')}
                {selectedDates.length > 4 ? ` 외 ${selectedDates.length - 4}일` : ''}
              </span>
            )}
            <button
              type="button"
              className="primary-btn"
              disabled={isJobRunning || selectedDates.length === 0}
              onClick={() => handleStartRecollect()}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.4rem',
                padding: '0.45rem 0.95rem',
                fontSize: '0.86rem',
              }}
            >
              <Play size={14} />
              {isJobRunning
                ? `재수집 진행 중... (${(collectJobState?.dates || []).join(', ')})`
                : `선택한 ${selectedDates.length}개 날짜 재수집 실행`}
            </button>
          </div>
        </div>

        {/* 수집 진행 상태 및 결과 로그 표시 */}
        {collectJobState && collectJobState.status !== 'idle' && (
          <div
            style={{
              marginTop: '0.8rem',
              padding: '0.7rem 0.85rem',
              borderRadius: '8px',
              background: '#0f172a',
              color: '#e2e8f0',
              fontSize: '0.8rem',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
              <strong>
                {collectJobState.running
                  ? '⏳ 크리에이터 어드바이저 재수집 진행 중...'
                  : collectJobState.status === 'completed'
                    ? '✅ 선택한 날짜 재수집 완료!'
                    : '⚠️ 재수집 중 일부 오류 발생'}
              </strong>
              <span style={{ color: '#94a3b8', fontSize: '0.76rem' }}>
                대상일: {(collectJobState.dates || []).join(', ')}
                {collectJobState.finished_at ? ` · 완료: ${collectJobState.finished_at}` : ''}
              </span>
            </div>
            <div style={{ maxHeight: '110px', overflowY: 'auto', fontFamily: 'monospace', lineHeight: 1.45 }}>
              {(collectJobState.logs || []).slice(-6).map((ln: string, i: number) => (
                <div key={i}>{ln}</div>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  };

  // =====================================================================
  // 1-0. 네이버 블로그 공식 통계 대시보드 (blog-official-stats)
  //      (https://admin.blog.naver.com/<blog_id>/stat/today)
  // =====================================================================
  if (activeMenu === 'blog-official-stats') {
    const snapshots: any[] = analyticsData?.blog_stats_snapshots || [];
    const currentSnap = snapshots[selectedBlogStatIdx]?.data || analyticsData?.latest_blog_stats;
    const todaySum = currentSnap?.today_summary || {};
    const prevSum = currentSnap?.prev_day_summary || null;
    const period15d = currentSnap?.period_15d_summary || {};
    const devSum = currentSnap?.device_summary || {};
    const genSum = currentSnap?.gender_summary || {};
    const demos: any[] = currentSnap?.demographics || [];
    const dailySeries: any[] = currentSnap?.daily_series || [];
    const hourlySeries: any[] = currentSnap?.hourly_series || [];
    const postRanks: any[] = currentSnap?.post_ranks || [];
    const refDomains: any[] = currentSnap?.referrer_domains || [];
    const searchQueries: any[] = currentSnap?.search_queries || [];
    const bench = currentSnap?.benchmark_upper_group || {};
    const todayDateStr = analyticsData?.date_coverage?.today_date || '';

    const fmtDur = (secVal: any) => {
      const s = Math.round(Number(secVal || 0));
      if (s <= 0) return '0초';
      const m = Math.floor(s / 60);
      const rem = s % 60;
      return m > 0 ? `${m}분 ${rem}초 (${s}초)` : `${rem}초`;
    };

    const fmtDelta = (curr: number, prev: number | undefined | null, unit = '') => {
      if (prev === undefined || prev === null) return '전일 비교 없음';
      const diff = curr - prev;
      if (diff > 0) return `전일 대비 ▲${diff.toLocaleString()}${unit} (전일 ${prev.toLocaleString()}${unit})`;
      if (diff < 0) return `전일 대비 ▼${Math.abs(diff).toLocaleString()}${unit} (전일 ${prev.toLocaleString()}${unit})`;
      return `전일과 동일 (${prev.toLocaleString()}${unit})`;
    };

    const maxDailyCv = Math.max(...dailySeries.map((d) => Number(d.cv || 0)), 1);
    const maxHourlyCv = Math.max(...hourlySeries.map((h) => Math.max(Number(h.cv || 0), Number(h.cv_yesterday || 0))), 1);

    return (
      <section className="panel-card">
        <div className="section-header-row" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
          <div>
            <h2 className="section-title" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <BarChart3 size={20} /> 네이버 블로그 공식 통계 대시보드 (admin.blog.naver.com/stat/today)
            </h2>
            <p className="text-muted">
              네이버 블로그 관리 · 통계(<code>blog.stat.naver.com</code>)의 실시간/일간 조회수(CV), 순방문자수(UV), 방문횟수, 평균 체류시간, 시간대별(0~23시) 추이, 성별·연령·기기 분포 및 게시물 순위를 통합 시각화합니다.
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
            {snapshots.length > 0 && (
              <select
                className="select-input"
                aria-label="블로그 공식 통계 스냅샷 선택"
                value={selectedBlogStatIdx}
                onChange={(e) => setSelectedBlogStatIdx(Number(e.target.value))}
              >
                {snapshots.map((s, idx) => (
                  <option key={s.file_name} value={idx}>
                    {s.blog_id} · {s.target_date} ({s.file_name})
                  </option>
                ))}
              </select>
            )}
            {todayDateStr && (
              <button
                type="button"
                className="primary-btn"
                disabled={Boolean(collectJobState?.running)}
                onClick={() => {
                  setCollectTargetMode('blog_stats');
                  setSelectedDates([todayDateStr]);
                  handleStartRecollect([todayDateStr]);
                }}
                style={{ padding: '0.42rem 0.85rem', fontSize: '0.84rem' }}
              >
                <Play size={14} /> 오늘 실시간({todayDateStr}) 통계 즉시 수집
              </button>
            )}
            <button type="button" className="secondary-btn" onClick={loadAnalytics} disabled={loading}>
              <RefreshCw size={15} /> {loading ? '불러오는 중...' : '새로고침'}
            </button>
          </div>
        </div>

        {renderDateRecollectPanel('blog_stats')}

        {errorMsg && (
          <div className="alert-banner danger" style={{ marginTop: '1rem' }}>
            {errorMsg}
          </div>
        )}

        {currentSnap ? (
          <>
            {/* 핵심 요약 KPI 카드 4종 */}
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">기준일 조회수 (CV · {currentSnap.target_date})</span>
                <strong className="kpi-value">{Number(todaySum.cv || 0).toLocaleString()}회</strong>
                <span className="kpi-sub">
                  {fmtDelta(Number(todaySum.cv || 0), prevSum ? Number(prevSum.cv || 0) : null, '회')} · 15일 누적 {Number(period15d.total_cv || 0).toLocaleString()}회
                </span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">순방문자수 (UV) &amp; 방문횟수</span>
                <strong className="kpi-value">
                  UV {Number(todaySum.uv || 0).toLocaleString()}명 · 방문 {Number(todaySum.visit || 0).toLocaleString()}회
                </strong>
                <span className="kpi-sub">
                  15일 누적 UV {Number(period15d.total_uv || 0).toLocaleString()}명 · 방문 {Number(period15d.total_visit || 0).toLocaleString()}회
                </span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">평균 체류시간 (사용시간)</span>
                <strong className="kpi-value">{fmtDur(todaySum.avg_duration_sec)}</strong>
                <span className="kpi-sub">
                  최근 15일 일평균 체류: {fmtDur(period15d.avg_duration_sec)}
                </span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">기기별 &amp; 성별 유입 비중</span>
                <strong className="kpi-value">
                  모바일 {devSum.mobile_pct ?? 0}% · PC {devSum.pc_pct ?? 0}%
                </strong>
                <span className="kpi-sub">
                  여성 {genSum.female_pct ?? 0}% ({genSum.female_cv ?? 0}회) · 남성 {genSum.male_pct ?? 0}% ({genSum.male_cv ?? 0}회)
                </span>
              </div>
            </div>

            {/* 최근 15일 일별 CV/UV/체류시간 추이 & 시간대별(0~23시) 조회수 분포 */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(420px, 1fr))', gap: '1.25rem', marginTop: '1.25rem' }}>
              <div className="card-box">
                <h3 className="subsection-title">📅 최근 15일 일별 조회수(CV) · 순방문자(UV) · 평균 체류시간</h3>
                <div className="table-scroll-container" tabIndex={0} style={{ maxHeight: '380px', overflowY: 'auto' }}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>날짜</th>
                        <th className="num-col">조회수 (CV)</th>
                        <th className="num-col">순방문자 (UV)</th>
                        <th className="num-col">방문횟수</th>
                        <th className="num-col">평균 체류시간</th>
                        <th>일별 추이 바</th>
                      </tr>
                    </thead>
                    <tbody>
                      {dailySeries.map((d: any) => {
                        const pct = Math.round((Number(d.cv || 0) / maxDailyCv) * 100);
                        return (
                          <tr key={d.date}>
                            <td><strong>{d.date}</strong></td>
                            <td className="num-col"><strong>{Number(d.cv || 0).toLocaleString()}</strong></td>
                            <td className="num-col">{Number(d.uv || 0).toLocaleString()}</td>
                            <td className="num-col">{Number(d.visit || 0).toLocaleString()}</td>
                            <td className="num-col">{fmtDur(d.avg_duration_sec)}</td>
                            <td style={{ minWidth: '110px' }}>
                              <div style={{ background: '#e2e8f0', borderRadius: '999px', height: '10px', overflow: 'hidden' }}>
                                <div style={{ width: `${pct}%`, background: '#2563eb', height: '100%' }} />
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="card-box">
                <h3 className="subsection-title">⏰ 시간대별(00시~23시) 조회수 분포 (당일 vs 전일)</h3>
                <div className="table-scroll-container" tabIndex={0} style={{ maxHeight: '380px', overflowY: 'auto' }}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>시간대</th>
                        <th className="num-col">당일 조회수</th>
                        <th className="num-col">전일 조회수</th>
                        <th>시간대 비중 그래프</th>
                      </tr>
                    </thead>
                    <tbody>
                      {hourlySeries.map((h: any) => {
                        const wCurr = Math.round((Number(h.cv || 0) / maxHourlyCv) * 100);
                        const wYest = Math.round((Number(h.cv_yesterday || 0) / maxHourlyCv) * 100);
                        return (
                          <tr key={h.hour}>
                            <td><strong>{h.hour}</strong></td>
                            <td className="num-col"><strong>{h.cv}회</strong></td>
                            <td className="num-col">{h.cv_yesterday}회</td>
                            <td style={{ minWidth: '140px' }}>
                              <div style={{ display: 'flex', flexDirection: 'column', gap: '3px' }}>
                                <div style={{ background: '#e2e8f0', borderRadius: '999px', height: '7px', overflow: 'hidden' }} title={`당일 ${h.cv}회`}>
                                  <div style={{ width: `${wCurr}%`, background: '#2563eb', height: '100%' }} />
                                </div>
                                <div style={{ background: '#f1f5f9', borderRadius: '999px', height: '5px', overflow: 'hidden' }} title={`전일 ${h.cv_yesterday}회`}>
                                  <div style={{ width: `${wYest}%`, background: '#94a3b8', height: '100%' }} />
                                </div>
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>

            {/* 게시물 조회수 순위 & 유입 검색어 / 유입 도메인 */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(400px, 1fr))', gap: '1.25rem', marginTop: '1.25rem' }}>
              <div className="card-box">
                <h3 className="subsection-title">🏆 당일 게시물 조회수 순위 (rankCv · {postRanks.length}건)</h3>
                <div className="table-scroll-container" tabIndex={0}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th className="num-col">순위</th>
                        <th>게시물 제목</th>
                        <th className="num-col">조회수</th>
                        <th className="num-col">작성일</th>
                      </tr>
                    </thead>
                    <tbody>
                      {postRanks.length > 0 ? (
                        postRanks.map((p: any, i: number) => (
                          <tr key={i}>
                            <td className="num-col"><strong>{p.rank}위</strong></td>
                            <td>
                              {p.uri ? (
                                <a href={p.uri} target="_blank" rel="noreferrer" className="table-link">
                                  {p.title} <ExternalLink size={12} />
                                </a>
                              ) : (
                                <span>{p.title}</span>
                              )}
                            </td>
                            <td className="num-col"><strong>{p.cv}회</strong></td>
                            <td className="num-col">{p.created_at || '-'}</td>
                          </tr>
                        ))
                      ) : (
                        <tr>
                          <td colSpan={4} className="text-muted">해당 일자에 집계된 게시물 조회 순위가 없습니다.</td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="card-box">
                <h3 className="subsection-title">🔎 상세 유입 검색어 &amp; 유입 경로 (blog.stat.naver.com)</h3>
                <div style={{ marginBottom: '1rem' }}>
                  <h4 style={{ fontSize: '0.9rem', marginBottom: '0.5rem' }}>유입 검색어 ({searchQueries.length}개)</h4>
                  {searchQueries.length > 0 ? (
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
                      {searchQueries.map((sq: any, idx: number) => (
                        <span key={idx} className="pill-badge pass" style={{ fontSize: '0.84rem' }}>
                          {sq.query} ({sq.cv}회 · {sq.ratio_pct}%)
                        </span>
                      ))}
                    </div>
                  ) : (
                    <p className="text-muted">집계된 상세 유입 검색어가 없습니다.</p>
                  )}
                </div>

                <div>
                  <h4 style={{ fontSize: '0.9rem', marginBottom: '0.5rem' }}>유입 도메인(경로) 상세</h4>
                  <div className="table-scroll-container" tabIndex={0}>
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>유입 경로 (Referrer)</th>
                          <th className="num-col">조회수</th>
                          <th className="num-col">비중 (%)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {refDomains.map((rd: any, idx: number) => (
                          <tr key={idx}>
                            <td><strong>{rd.domain}</strong></td>
                            <td className="num-col">{rd.cv}회</td>
                            <td className="num-col">{rd.ratio_pct}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>

            {/* 성별·연령별 분포 & 네이버 블로그 전체 평균 비교 */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(380px, 1fr))', gap: '1.25rem', marginTop: '1.25rem' }}>
              <div className="card-box">
                <h3 className="subsection-title">👥 성별 · 연령대별 조회수 분포</h3>
                <div className="table-scroll-container" tabIndex={0}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>연령대</th>
                        <th className="num-col">여성 조회 (비중)</th>
                        <th className="num-col">남성 조회 (비중)</th>
                        <th className="num-col">합계 (비중)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {demos.map((dm: any) => (
                        <tr key={dm.age_code}>
                          <td><strong>{dm.age_group}</strong></td>
                          <td className="num-col">{dm.female_cv}회 ({dm.female_pct}%)</td>
                          <td className="num-col">{dm.male_cv}회 ({dm.male_pct}%)</td>
                          <td className="num-col"><strong>{dm.total_cv}회 ({dm.total_pct}%)</strong></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="card-box">
                <h3 className="subsection-title">📊 네이버 블로그 전체 평균 vs 상위 그룹 벤치마크</h3>
                <p className="text-muted" style={{ fontSize: '0.84rem', marginBottom: '0.75rem' }}>
                  네이버 블로그 통계에서 제공하는 전체 블로그 평균 및 상위 그룹(TOP) 비교 지표입니다.
                </p>
                <div className="table-scroll-container" tabIndex={0}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>비교 지표</th>
                        <th className="num-col">내 블로그 ({currentSnap.target_date})</th>
                        <th className="num-col">네이버 블로그 전체 평균</th>
                        <th className="num-col">상위 그룹 평균</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr>
                        <td><strong>일간 조회수 (CV)</strong></td>
                        <td className="num-col"><strong>{Number(todaySum.cv || 0).toLocaleString()}회</strong></td>
                        <td className="num-col">{Math.round(Number(bench?.cv?.service_avg || 0)).toLocaleString()}회</td>
                        <td className="num-col">{Math.round(Number(bench?.cv?.top_avg || 0)).toLocaleString()}회</td>
                      </tr>
                      <tr>
                        <td><strong>일간 순방문자수 (UV)</strong></td>
                        <td className="num-col"><strong>{Number(todaySum.uv || 0).toLocaleString()}명</strong></td>
                        <td className="num-col">{Math.round(Number(bench?.uv?.service_avg || 0)).toLocaleString()}명</td>
                        <td className="num-col">{Math.round(Number(bench?.uv?.top_avg || 0)).toLocaleString()}명</td>
                      </tr>
                      <tr>
                        <td><strong>일간 방문횟수 (Visit)</strong></td>
                        <td className="num-col"><strong>{Number(todaySum.visit || 0).toLocaleString()}회</strong></td>
                        <td className="num-col">{Math.round(Number(bench?.visit?.service_avg || 0)).toLocaleString()}회</td>
                        <td className="num-col">{Math.round(Number(bench?.visit?.top_avg || 0)).toLocaleString()}회</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </>
        ) : (
          <div className="card-box" style={{ marginTop: '1.25rem' }}>
            <p className="text-muted" style={{ marginBottom: '0.75rem' }}>
              아직 수집된 네이버 블로그 공식 통계(<code>naver_blog_stats_*.json</code>) 파일이 없습니다. 위의 <strong>오늘 실시간 통계 즉시 수집</strong> 또는 <strong>선택한 날짜 재수집 실행</strong> 버튼을 클릭하면 즉시 데이터를 가져와 대시보드를 생성합니다.
            </p>
          </div>
        )}
      </section>
    );
  }

  // =====================================================================
  // 1-1. 크리에이터 어드바이저 내 채널 성과 (ca-channel-stats)
  // =====================================================================
  if (activeMenu === 'ca-channel-stats') {
    const snapshots: any[] = analyticsData?.channel_stats_snapshots || [];
    const currentSnap = snapshots[selectedSnapshotIdx]?.data || analyticsData?.latest_channel_stats;
    const inflowSeries: any[] =
      currentSnap?.view_count_series || currentSnap?.inflow_rate?.[0]?.data || [];
    const referrers: any[] = currentSnap?.referrer_domains || [];
    const queries: any[] =
      currentSnap?.inflow_search_queries ||
      currentSnap?.referrer_queries?.[0]?.topN ||
      [];
    const popularContents: any[] =
      currentSnap?.cv_ranks || currentSnap?.popular_contents || [];
    const topContentDetails: any[] =
      currentSnap?.article_details || currentSnap?.top_contents_detail || [];

    const fmtPct = (ratioVal: any) => {
      const n = Number(ratioVal);
      if (Number.isNaN(n)) return '-';
      const pct = n <= 1 && n > 0 ? n * 100 : n;
      return `${pct.toFixed(1)}%`;
    };
    const fmtCreated = (val: any) => {
      if (!val) return '-';
      if (typeof val === 'number') {
        return new Date(val).toISOString().slice(0, 10);
      }
      return String(val);
    };

    const total15dViews = inflowSeries.reduce((acc, cur) => acc + (Number(cur.metricValue) || 0), 0);

    return (
      <section className="panel-card">
        <div className="section-header-row" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
          <div>
            <h2 className="section-title" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <BarChart3 size={20} /> 크리에이터 어드바이저 — 내 채널 유입·조회 성과
            </h2>
            <p className="text-muted">
              네이버 크리에이터 어드바이저에서 수집된 내 블로그의 일별 조회수(CV), 유입 도메인, 유입 검색어, 인기글 TOP 20 및 상위글 상세 유입 경로를 통합 제공합니다.
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            {snapshots.length > 0 && (
              <select
                className="select-input"
                aria-label="채널 성과 수집 스냅샷 선택"
                value={selectedSnapshotIdx}
                onChange={(e) => setSelectedSnapshotIdx(Number(e.target.value))}
              >
                {snapshots.map((s, idx) => (
                  <option key={s.file_name} value={idx}>
                    {s.channel_id} · {s.date} ({s.file_name})
                  </option>
                ))}
              </select>
            )}
            <button type="button" className="secondary-btn" onClick={loadAnalytics} disabled={loading}>
              <RefreshCw size={15} /> {loading ? '불러오는 중...' : '새로고침'}
            </button>
          </div>
        </div>

        {renderDateRecollectPanel('channel_stats')}

        {errorMsg && (
          <div className="alert-banner danger" style={{ marginTop: '1rem' }}>
            {errorMsg}
          </div>
        )}

        {currentSnap ? (
          <>
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">수집 대상 채널 ID</span>
                <strong className="kpi-value">{currentSnap.channel_id}</strong>
                <span className="kpi-sub">기준일: {currentSnap.date}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">최근 15일 누적 조회수(CV)</span>
                <strong className="kpi-value">{total15dViews.toLocaleString()}회</strong>
                <span className="kpi-sub">측정 구간: {inflowSeries.length}일</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">인기글 TOP 20 수집</span>
                <strong className="kpi-value">{popularContents.length}건</strong>
                <span className="kpi-sub">상세 경로 분석: {topContentDetails.length}건</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">유입 검색어 &amp; 도메인</span>
                <strong className="kpi-value">{queries.length}개 검색어</strong>
                <span className="kpi-sub">유입 도메인 {referrers.length}개</span>
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '1.25rem', marginTop: '1.25rem' }}>
              <div className="card-box">
                <h3 className="subsection-title">🔥 인기 콘텐츠 TOP 20 (조회수 순)</h3>
                <div className="table-scroll-container" tabIndex={0}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th className="num-col">순위</th>
                        <th>포스팅 제목</th>
                        <th className="num-col">조회수</th>
                        <th className="num-col">발행일</th>
                      </tr>
                    </thead>
                    <tbody>
                      {popularContents.map((item: any, idx: number) => (
                        <tr key={idx}>
                          <td className="num-col"><strong>{item.rank}위</strong></td>
                          <td>
                            {item.contentId ? (
                              <a href={item.contentId} target="_blank" rel="noreferrer" className="table-link">
                                {item.title} <ExternalLink size={12} />
                              </a>
                            ) : (
                              <span>{item.title}</span>
                            )}
                          </td>
                          <td className="num-col"><strong>{Number(item.metricValue || 0).toLocaleString()}</strong></td>
                          <td className="num-col">{fmtCreated(item.createdAt)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="card-box">
                <h3 className="subsection-title">🔎 유입 검색어 &amp; 유입 도메인 비중</h3>
                <div style={{ marginBottom: '1rem' }}>
                  <h4 style={{ fontSize: '0.9rem', marginBottom: '0.5rem' }}>상위 유입 검색어</h4>
                  {queries.length > 0 ? (
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem' }}>
                      {queries.map((q: any, i: number) => (
                        <span key={i} className="pill-badge pass" style={{ fontSize: '0.85rem' }}>
                          {q.searchQuery} ({fmtPct(q.ratio)})
                        </span>
                      ))}
                    </div>
                  ) : (
                    <p className="text-muted">해당 일자 유입 검색어 데이터가 없습니다.</p>
                  )}
                </div>

                <div>
                  <h4 style={{ fontSize: '0.9rem', marginBottom: '0.5rem' }}>유입 도메인(경로) 분포</h4>
                  <div className="table-scroll-container" tabIndex={0}>
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>유입 경로 (Referrer)</th>
                          <th className="num-col">비중 (%)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {referrers.map((r: any, idx: number) => (
                          <tr key={idx}>
                            <td><strong>{r.referrerDomain}</strong></td>
                            <td className="num-col">{fmtPct(r.ratio)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>

            {topContentDetails.length > 0 && (
              <div className="card-box" style={{ marginTop: '1.25rem' }}>
                <h3 className="subsection-title">📌 상위 인기글(TOP 5) 개별 유입 경로 &amp; 유입 검색어 상세</h3>
                <div className="table-scroll-container" tabIndex={0}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th className="num-col">순위</th>
                        <th>포스팅 제목</th>
                        <th className="num-col">조회수</th>
                        <th>주요 유입 경로</th>
                        <th>글별 유입 검색어</th>
                      </tr>
                    </thead>
                    <tbody>
                      {topContentDetails.map((d: any, idx: number) => (
                        <tr key={idx}>
                          <td className="num-col"><strong>{d.rank}위</strong></td>
                          <td>
                            <a href={d.content_id} target="_blank" rel="noreferrer" className="table-link">
                              {d.title} <ExternalLink size={12} />
                            </a>
                          </td>
                          <td className="num-col"><strong>{Number(d.cv ?? d.views ?? 0).toLocaleString()}</strong></td>
                          <td>
                            {(d.domains || d.referrers || []).map((rf: any, rIdx: number) => (
                              <span key={rIdx} className="pill-badge" style={{ marginRight: '0.35rem', marginBottom: '0.2rem', display: 'inline-block' }}>
                                {rf.referrerDomain || rf.referrerType}: {rf.metricValue}회 ({fmtPct(rf.ratio)})
                              </span>
                            ))}
                          </td>
                          <td>
                            {(d.queries || []).length > 0
                              ? (d.queries || []).map((q: any, qIdx: number) => (
                                  <span key={qIdx} className="pill-badge pass" style={{ marginRight: '0.35rem' }}>
                                    {q.searchQuery} ({q.metricValue}회 · {fmtPct(q.ratio)})
                                  </span>
                                ))
                              : <span className="text-muted">-</span>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </>
        ) : (
          <p className="text-muted" style={{ marginTop: '1.25rem' }}>
            {loading ? '채널 성과 데이터를 불러오는 중입니다...' : '수집된 크리에이터 어드바이저 채널 성과 데이터가 없습니다.'}
          </p>
        )}
      </section>
    );
  }

  // =====================================================================
  // 1-2. 크리에이터 어드바이저 전체 트렌드 (ca-trends)
  // =====================================================================
  if (activeMenu === 'ca-trends') {
    const trendSnapshots: any[] = analyticsData?.trends_snapshots || [];
    const tr = trendSnapshots[selectedTrendSnapshotIdx]?.data || analyticsData?.latest_trends;
    const catRanks: string[] = tr?.category_inflow_ranks || [];
    const catQueriesMap: Record<string, any[]> = tr?.category_queries || {};
    const catKeys = Object.keys(catQueriesMap);
    const activeCat = selectedTrendCat && catQueriesMap[selectedTrendCat] ? selectedTrendCat : (catKeys[0] || '');
    const activeCatQueries: any[] = catQueriesMap[activeCat] || [];

    const demoMap: Record<string, any[]> = tr?.demographic_queries || {};
    const demoKeys = Object.keys(demoMap);
    const activeDemo = selectedDemoGroup && demoMap[selectedDemoGroup] ? selectedDemoGroup : (demoKeys[0] || '');
    const activeDemoQueries: any[] = demoMap[activeDemo] || [];

    const mainContents: any[] = tr?.main_inflow_contents || [];

    return (
      <section className="panel-card">
        <div className="section-header-row" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
          <div>
            <h2 className="section-title" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <TrendingUp size={20} /> 크리에이터 어드바이저 — 네이버 전체 유입 트렌드 (32개 주제 · 성별/연령)
            </h2>
            <p className="text-muted">
              네이버 크리에이터 어드바이저 트렌드에서 수집된 32개 공식 주제별 유입 검색어 순위, 성별·연령별 인기 검색어, 네이버 메인 유입 인기글을 한눈에 확인합니다.
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            {trendSnapshots.length > 0 && (
              <select
                className="select-input"
                aria-label="전체 트렌드 수집 스냅샷 선택"
                value={selectedTrendSnapshotIdx}
                onChange={(e) => setSelectedTrendSnapshotIdx(Number(e.target.value))}
              >
                {trendSnapshots.map((s, idx) => (
                  <option key={s.file_name} value={idx}>
                    기준일: {s.target_date} ({s.file_name})
                  </option>
                ))}
              </select>
            )}
            <button type="button" className="secondary-btn" onClick={loadAnalytics} disabled={loading}>
              <RefreshCw size={15} /> {loading ? '불러오는 중...' : '새로고침'}
            </button>
          </div>
        </div>

        {renderDateRecollectPanel('trends')}

        {errorMsg && (
          <div className="alert-banner danger" style={{ marginTop: '1rem' }}>
            {errorMsg}
          </div>
        )}

        {tr ? (
          <>
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">트렌드 수집 기준일</span>
                <strong className="kpi-value">{tr.target_date}</strong>
                <span className="kpi-sub">파일: {tr.file_name}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">유입 1~3위 카테고리</span>
                <strong className="kpi-value">{catRanks.slice(0, 3).join(' · ') || '-'}</strong>
                <span className="kpi-sub">총 {catRanks.length}개 주제 순위 수집</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">주제별 검색어 수집</span>
                <strong className="kpi-value">{catKeys.length}개 주제</strong>
                <span className="kpi-sub">주제당 TOP 20 급상승 검색어</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">성별·연령 세그먼트</span>
                <strong className="kpi-value">{demoKeys.length}개 그룹</strong>
                <span className="kpi-sub">네이버 메인 인기글 {mainContents.length}건</span>
              </div>
            </div>

            <div className="card-box" style={{ marginTop: '1.25rem' }}>
              <h3 className="subsection-title">🏆 네이버 블로그 전체 32개 카테고리 유입량 순위</h3>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem' }}>
                {catRanks.map((cName: string, i: number) => (
                  <button
                    key={cName}
                    type="button"
                    className={`pill-badge ${activeCat === cName ? 'pass' : ''}`}
                    style={{ cursor: 'pointer', border: '1px solid var(--border-subtle)', padding: '0.35rem 0.65rem' }}
                    onClick={() => setSelectedTrendCat(cName)}
                  >
                    <strong>{i + 1}위.</strong> {cName}
                  </button>
                ))}
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '1.25rem', marginTop: '1.25rem' }}>
              <div className="card-box">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', gap: '0.5rem', flexWrap: 'wrap' }}>
                  <h3 className="subsection-title" style={{ margin: 0 }}>📊 주제별 유입 검색어 TOP 20</h3>
                  <select
                    className="select-input"
                    aria-label="트렌드 주제 선택"
                    value={activeCat}
                    onChange={(e) => setSelectedTrendCat(e.target.value)}
                  >
                    {catKeys.map((ck) => (
                      <option key={ck} value={ck}>{ck}</option>
                    ))}
                  </select>
                </div>
                <div className="table-scroll-container" tabIndex={0}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th className="num-col">순위</th>
                        <th>유입 검색어 ({activeCat})</th>
                        <th className="num-col">순위 변동</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activeCatQueries.map((q: any, idx: number) => (
                        <tr key={idx}>
                          <td className="num-col"><strong>{q.rank}위</strong></td>
                          <td><strong>{q.query}</strong></td>
                          <td className="num-col">
                            {q.rankChange === null || q.rankChange === undefined
                              ? <span className="pill-badge pass">NEW</span>
                              : q.rankChange > 0
                                ? <span style={{ color: '#16a34a', fontWeight: 600 }}>▲{q.rankChange}</span>
                                : q.rankChange < 0
                                  ? <span style={{ color: '#dc2626', fontWeight: 600 }}>▼{Math.abs(q.rankChange)}</span>
                                  : <span className="text-muted">-</span>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="card-box">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', gap: '0.5rem', flexWrap: 'wrap' }}>
                  <h3 className="subsection-title" style={{ margin: 0 }}>👥 성별·연령별 인기 검색어 TOP 20</h3>
                  <select
                    className="select-input"
                    aria-label="성별 연령 그룹 선택"
                    value={activeDemo}
                    onChange={(e) => setSelectedDemoGroup(e.target.value)}
                  >
                    {demoKeys.map((dk) => (
                      <option key={dk} value={dk}>{dk}</option>
                    ))}
                  </select>
                </div>
                <div className="table-scroll-container" tabIndex={0}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th className="num-col">순위</th>
                        <th>인기 검색어 ({activeDemo})</th>
                        <th className="num-col">순위 변동</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activeDemoQueries.map((q: any, idx: number) => (
                        <tr key={idx}>
                          <td className="num-col"><strong>{q.rank}위</strong></td>
                          <td><strong>{q.query}</strong></td>
                          <td className="num-col">
                            {q.rankChange === null || q.rankChange === undefined
                              ? <span className="pill-badge pass">NEW</span>
                              : q.rankChange > 0
                                ? <span style={{ color: '#16a34a', fontWeight: 600 }}>▲{q.rankChange}</span>
                                : q.rankChange < 0
                                  ? <span style={{ color: '#dc2626', fontWeight: 600 }}>▼{Math.abs(q.rankChange)}</span>
                                  : <span className="text-muted">-</span>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>

            {mainContents.length > 0 && (
              <div className="card-box" style={{ marginTop: '1.25rem' }}>
                <h3 className="subsection-title">🌟 네이버 메인 유입 인기 블로그 콘텐츠</h3>
                <div className="table-scroll-container" tabIndex={0}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th className="num-col">순위</th>
                        <th>콘텐츠 제목</th>
                        <th>블로그명</th>
                      </tr>
                    </thead>
                    <tbody>
                      {mainContents.map((mc: any, idx: number) => (
                        <tr key={idx}>
                          <td className="num-col"><strong>{mc.rank}위</strong></td>
                          <td>
                            {mc.url ? (
                              <a href={mc.url} target="_blank" rel="noreferrer" className="table-link">
                                {mc.title} <ExternalLink size={12} />
                              </a>
                            ) : (
                              <span>{mc.title}</span>
                            )}
                          </td>
                          <td>{mc.channelName || '-'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </>
        ) : (
          <p className="text-muted" style={{ marginTop: '1.25rem' }}>
            {loading ? '트렌드 데이터를 불러오는 중입니다...' : '수집된 크리에이터 어드바이저 트렌드 데이터가 없습니다.'}
          </p>
        )}
      </section>
    );
  }

  // =====================================================================
  // 1-3. 수집 원본 데이터 뷰어 (raw-data-viewer)
  // =====================================================================
  if (activeMenu === 'raw-data-viewer') {
    const allFiles: any[] = analyticsData?.files || [];
    const filteredFiles = allFiles.filter((f) => fileCatFilter === 'all' || f.category === fileCatFilter);

    return (
      <section className="panel-card">
        <div className="section-header-row" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
          <div>
            <h2 className="section-title" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <FileCode size={20} /> 수집 데이터 원본 뷰어 (data/*.json · *.md 통합 탐색기)
            </h2>
            <p className="text-muted">
              <code>data/</code> 폴더에 저장된 총 {allFiles.length}개의 수집 파일(내 채널 성과, 크리에이터 어드바이저 트렌드, 통합검색 SERP, 네이버 메이트, 데이터 스키마 가이드)을 조회합니다.
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <select
              className="select-input"
              aria-label="수집 데이터 카테고리 필터"
              value={fileCatFilter}
              onChange={(e) => {
                const nextCat = e.target.value;
                setFileCatFilter(nextCat);
                const nextList = allFiles.filter((f) => nextCat === 'all' || f.category === nextCat);
                if (nextList.length > 0) {
                  loadFileContent(nextList[0].name);
                }
              }}
            >
              <option value="all">전체 수집 파일 ({allFiles.length})</option>
              <option value="blog_stats">네이버 블로그 공식 통계 (naver_blog_stats_*)</option>
              <option value="channel_stats">내 채널 성과 (creator_advisor_channel_stats_*)</option>
              <option value="trends">네이버 전체 트렌드 (creator_advisor_trends_*)</option>
              <option value="serp">통합검색 SERP 분석 (serp_analysis_*)</option>
              <option value="mate">네이버 메이트 &amp; 키챌 (naver_mate_*)</option>
              <option value="guide">데이터 가이드 (DATA_GUIDE_AND_SCHEMA.md)</option>
            </select>

            <select
              className="select-input"
              aria-label="수집 데이터 파일 선택"
              value={selectedFileName}
              onChange={(e) => loadFileContent(e.target.value)}
            >
              {filteredFiles.map((f) => (
                <option key={f.name} value={f.name}>
                  {f.name} ({(f.size / 1024).toFixed(1)} KB)
                </option>
              ))}
            </select>

            <button type="button" className="secondary-btn" onClick={loadAnalytics} disabled={loading}>
              <RefreshCw size={15} /> 새로고침
            </button>
          </div>
        </div>

        <div className="card-box" style={{ marginTop: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <h3 className="subsection-title" style={{ margin: 0 }}>
              📄 원본 파일 미리보기: <code>data/{selectedFileName || '-'}</code>
            </h3>
            <span className="pill-badge">{filteredFiles.length}개 파일</span>
          </div>
          <pre
            style={{
              maxHeight: '560px',
              overflow: 'auto',
              background: '#0f172a',
              color: '#e2e8f0',
              padding: '1rem',
              borderRadius: '10px',
              fontSize: '0.82rem',
              lineHeight: 1.55,
              whiteSpace: 'pre-wrap',
              wordBreak: 'break-word',
            }}
          >
            {fileLoading ? '파일 내용을 불러오는 중...' : (fileContent || '파일을 선택하면 원본 JSON/Markdown 데이터가 표시됩니다.')}
          </pre>
        </div>
      </section>
    );
  }

  // =====================================================================
  // 1-4. 발행 콘텐츠(포스트) 관리 대시보드 (posts-ops)
  // =====================================================================
  const totalPosts = posts.length;
  const publishedCnt = posts.filter((p) => p.status === 'published').length;
  const reservedCnt = posts.filter((p) => p.status === 'reserved').length;
  const draftCnt = posts.filter((p) => p.status === 'draft').length;
  const blogIds = Array.from(new Set(posts.map((p) => p.blogId).filter(Boolean)));

  const filteredPosts = posts.filter((p) => {
    const matchBlog = postBlogFilter === 'all' || p.blogId === postBlogFilter;
    const matchStatus = postStatusFilter === 'all' || p.status === postStatusFilter;
    const q = postSearchQuery.trim().toLowerCase();
    const matchQuery =
      !q ||
      (p.title || '').toLowerCase().includes(q) ||
      (p.keyword || '').toLowerCase().includes(q) ||
      (p.postNo || '').toLowerCase().includes(q);
    return matchBlog && matchStatus && matchQuery;
  });

  return (
    <section className="panel-card">
      <div className="section-header-row" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
        <div>
          <h2 className="section-title" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <BookOpen size={20} /> 발행 콘텐츠 &amp; 원고 관리 대시보드 (posts/ 레지스트리 통합)
          </h2>
          <p className="text-muted">
            기존 8001번 대시보드의 블로그별 발행 포스트·예약·초안 현황과 원고 상세 프리뷰를 단일 웹에서 통합 관리합니다.
          </p>
        </div>
        <button type="button" className="secondary-btn" onClick={() => loadPosts(true)} disabled={postsLoading}>
          <RefreshCw size={15} /> {postsLoading ? '동기화 중...' : 'posts/ 폴더 다시 스캔'}
        </button>
      </div>

      <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
        <div className="kpi-card highlight">
          <span className="kpi-label">총 관리 포스트</span>
          <strong className="kpi-value">{totalPosts}건</strong>
          <span className="kpi-sub">블로그: {blogIds.join(' · ') || '-'}</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">발행 완료 (Published)</span>
          <strong className="kpi-value">{publishedCnt}건</strong>
          <span className="kpi-sub">실제 URL 등록 완료</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">예약 발행 (Reserved)</span>
          <strong className="kpi-value">{reservedCnt}건</strong>
          <span className="kpi-sub">발행 대기 큐</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">작성 중 (Draft)</span>
          <strong className="kpi-value">{draftCnt}건</strong>
          <span className="kpi-sub">원고/이미지 작업 중</span>
        </div>
      </div>

      <div className="card-box" style={{ marginTop: '1.25rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '1rem' }}>
          <h3 className="subsection-title" style={{ margin: 0 }}>📋 전체 포스트 목록 ({filteredPosts.length}건)</h3>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <select
              className="select-input"
              aria-label="블로그 필터"
              value={postBlogFilter}
              onChange={(e) => setPostBlogFilter(e.target.value)}
            >
              <option value="all">전체 블로그 ({totalPosts})</option>
              {blogIds.map((bid) => (
                <option key={bid} value={bid}>
                  {bid} ({posts.filter((p) => p.blogId === bid).length}건)
                </option>
              ))}
            </select>

            <select
              className="select-input"
              aria-label="발행 상태 필터"
              value={postStatusFilter}
              onChange={(e) => setPostStatusFilter(e.target.value)}
            >
              <option value="all">전체 상태</option>
              <option value="published">발행 완료 (published)</option>
              <option value="reserved">예약 발행 (reserved)</option>
              <option value="draft">작성 중 (draft)</option>
            </select>

            <input
              type="search"
              className="text-input"
              placeholder="제목 · 키워드 · 포스트 번호 검색"
              value={postSearchQuery}
              onChange={(e) => setPostSearchQuery(e.target.value)}
              style={{ minWidth: '220px' }}
            />
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: selectedPost ? '1.35fr 1fr' : '1fr', gap: '1.25rem', alignItems: 'start' }}>
          <div className="table-scroll-container" tabIndex={0} style={{ maxHeight: '560px', overflowY: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>블로그 / 번호</th>
                  <th>제목 &amp; 타겟 키워드</th>
                  <th>상태</th>
                  <th className="num-col">발행일</th>
                  <th>원문 링크</th>
                </tr>
              </thead>
              <tbody>
                {filteredPosts.map((post) => {
                  const isSelected = selectedPost?.id === post.id;
                  return (
                    <tr
                      key={post.id}
                      onClick={() => setSelectedPost(post)}
                      style={{
                        cursor: 'pointer',
                        background: isSelected ? 'rgba(37, 99, 235, 0.08)' : undefined,
                      }}
                    >
                      <td>
                        <strong>{post.blogName}</strong>
                        <div className="text-muted">{post.postNo}</div>
                      </td>
                      <td>
                        <strong>{post.title}</strong>
                        <div className="text-muted">키워드: {post.keyword || '-'}</div>
                      </td>
                      <td>
                        <span
                          className={`pill-badge ${
                            post.status === 'published'
                              ? 'pass'
                              : post.status === 'reserved'
                                ? 'warn'
                                : ''
                          }`}
                        >
                          {post.status}
                        </span>
                      </td>
                      <td className="num-col">{post.publishedDate || '-'}</td>
                      <td onClick={(e) => e.stopPropagation()}>
                        {post.url ? (
                          <a href={post.url} target="_blank" rel="noreferrer" className="table-link">
                            열기 <ExternalLink size={12} />
                          </a>
                        ) : (
                          <span className="text-muted">미발행</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {selectedPost && (
            <div className="card-box" style={{ position: 'sticky', top: '1rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.5rem', marginBottom: '0.75rem' }}>
                <div>
                  <span className="pill-badge pass" style={{ marginBottom: '0.35rem', display: 'inline-block' }}>
                    {selectedPost.blogName} · {selectedPost.postNo}
                  </span>
                  <h4 style={{ margin: '0.25rem 0', fontSize: '1.05rem' }}>{selectedPost.title}</h4>
                </div>
                {selectedPost.url && (
                  <a href={selectedPost.url} target="_blank" rel="noreferrer" className="secondary-btn" style={{ textDecoration: 'none', whiteSpace: 'nowrap' }}>
                    블로그 글 열기 <ExternalLink size={13} />
                  </a>
                )}
              </div>

              <div style={{ fontSize: '0.88rem', display: 'grid', gap: '0.4rem', marginBottom: '0.9rem', padding: '0.75rem', background: 'var(--bg-subtle, #f8fafc)', borderRadius: '8px' }}>
                <div><strong>타겟 키워드:</strong> {selectedPost.keyword || '-'}</div>
                <div><strong>상태:</strong> {selectedPost.status}</div>
                <div><strong>발행/업데이트일:</strong> {selectedPost.publishedDate || selectedPost.updatedAt || '-'}</div>
                <div><strong>포함 파일 수:</strong> {(selectedPost.files || []).length}개</div>
              </div>

              <div style={{ marginBottom: '0.9rem' }}>
                <h5 style={{ margin: '0 0 0.4rem 0', fontSize: '0.9rem' }}>원고 요약 (Manuscript Summary)</h5>
                <p style={{ fontSize: '0.86rem', lineHeight: 1.6, margin: 0, whiteSpace: 'pre-wrap' }}>
                  {selectedPost.summary || '요약 정보가 없습니다.'}
                </p>
              </div>

              {(selectedPost.files || []).length > 0 && (
                <div>
                  <h5 style={{ margin: '0 0 0.4rem 0', fontSize: '0.9rem' }}>포스트 폴더 산출물 파일</h5>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
                    {(selectedPost.files || []).map((f: string, idx: number) => (
                      <span key={idx} className="pill-badge" style={{ fontSize: '0.78rem' }}>
                        <FileText size={11} style={{ marginRight: '3px', verticalAlign: 'middle' }} />
                        {f}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
