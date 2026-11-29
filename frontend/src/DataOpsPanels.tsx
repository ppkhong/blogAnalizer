import React, { useEffect, useRef, useState } from 'react';
import {
  BarChart3,
  BookOpen,
  Calendar,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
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

export function DataOpsPanels({ activeMenu, apiPost, onNavigate }: DataOpsPanelsProps) {
  const [analyticsData, setAnalyticsData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  // 공통: 내 블로그(3개) 통합 선택 및 추가 등록 상태
  const [activeBlogId, setActiveBlogId] = useState<string>('lifenknow');
  const [newBlogInput, setNewBlogInput] = useState<string>('');
  const [blogActionMsg, setBlogActionMsg] = useState<string>('');
  const [showCookieModal, setShowCookieModal] = useState<boolean>(false);
  const [cookieTargetBlog, setCookieTargetBlog] = useState<string>('khnav0516');
  const [cookieNidAut, setCookieNidAut] = useState<string>('');
  const [cookieNidSes, setCookieNidSes] = useState<string>('');
  const [cookieRawHeader, setCookieRawHeader] = useState<string>('');
  const [cookieSaveMsg, setCookieSaveMsg] = useState<string>('');
  const [syncingChrome, setSyncingChrome] = useState<boolean>(false);

  // 1-0. 네이버 블로그 공식 통계 상태 (스냅샷 인덱스 + 15일 표 내 선택된 조회 날짜)
  const [selectedBlogStatIdx, setSelectedBlogStatIdx] = useState(0);
  const [selectedBlogViewDate, setSelectedBlogViewDate] = useState<string>('');

  // 1-1. 내 채널 성과 상태
  const [selectedSnapshotIdx, setSelectedSnapshotIdx] = useState(0);

  // 1-2. 전체 트렌드 상태
  const [selectedTrendSnapshotIdx, setSelectedTrendSnapshotIdx] = useState(0);
  const [selectedTrendCat, setSelectedTrendCat] = useState<string>('');
  const [selectedDemoGroup, setSelectedDemoGroup] = useState<string>('');

  // 1-3. 날짜별 미수집 & 재수집 전용 센터 상태
  const [selectedDates, setSelectedDates] = useState<string[]>([]);
  const [customDateInput, setCustomDateInput] = useState<string>('');
  const [collectTargetMode, setCollectTargetMode] = useState<'all' | 'blog_stats' | 'both' | 'channel_stats' | 'trends'>('all');
  const [collectChannelId, setCollectChannelId] = useState<string>('lifenknow');
  const [collectFastMode, setCollectFastMode] = useState<boolean>(false); // 기본값 false = 사람 속도(Human Pacing)
  const [collectJobState, setCollectJobState] = useState<any>(null);
  const [showAllMissingDates, setShowAllMissingDates] = useState<boolean>(false);
  const pollTimerRef = useRef<number | null>(null);

  // 1-4. 원본 파일 뷰어 상태
  const [fileCatFilter, setFileCatFilter] = useState<string>('all');
  const [selectedFileName, setSelectedFileName] = useState<string>('');
  const [fileContent, setFileContent] = useState<string>('');
  const [fileLoading, setFileLoading] = useState<boolean>(false);

  // 1-5. 발행 콘텐츠(포스트) 관리 대시보드 상태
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

      // 기본 블로그 공식 통계 스냅샷: 데이터가 더 풍부한 완료 일자(예: 어제) 또는 첫 스냅샷 선택
      const bSnaps: any[] = res?.blog_stats_snapshots || [];
      if (bSnaps.length > 0 && !selectedBlogViewDate) {
        // 만약 0번이 오늘 실시간이고 1번(어제)이 존재하면 기본 화면에서는 어제 완료본 또는 0번의 날짜를 세팅
        const initIdx = bSnaps.length > 1 && (bSnaps[0]?.data?.hourly_series || []).length === 0 ? 1 : 0;
        setSelectedBlogStatIdx(initIdx);
        setSelectedBlogViewDate(bSnaps[initIdx]?.target_date || '');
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
      const cov = res?.date_coverage;
      if (cov && selectedDates.length === 0) {
        const missingBlog: string[] = cov.missing_blog_stat_dates?.[collectChannelId] || [];
        const missingCh: string[] = cov.missing_channel_dates?.[collectChannelId] || [];
        const missingTr: string[] = cov.missing_trend_dates || [];
        const firstMissing = missingBlog[0] || missingCh[0] || missingTr[0];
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

  const handleSelectActiveBlog = (blogId: string) => {
    setActiveBlogId(blogId);
    setCollectChannelId(blogId);
    setCookieTargetBlog(blogId);
    setSelectedBlogStatIdx(0);
    setSelectedSnapshotIdx(0);
    // 해당 블로그의 최신 스냅샷 날짜로 초기화
    const bSnaps: any[] = (analyticsData?.blog_stats_snapshots || []).filter(
      (s: any) => s.blog_id === blogId
    );
    if (bSnaps.length > 0) {
      const initIdx = bSnaps.length > 1 && (bSnaps[0]?.data?.hourly_series || []).length === 0 ? 1 : 0;
      setSelectedBlogStatIdx(initIdx);
      setSelectedBlogViewDate(bSnaps[initIdx]?.target_date || '');
    } else {
      setSelectedBlogViewDate('');
    }
    const cov = analyticsData?.date_coverage;
    if (cov) {
      const missingBlog: string[] = cov.missing_blog_stat_dates?.[blogId] || [];
      const missingCh: string[] = cov.missing_channel_dates?.[blogId] || [];
      const firstM = missingBlog[0] || missingCh[0];
      if (firstM) {
        setSelectedDates([firstM]);
      }
    }
  };

  const handleRegisterNewBlog = async () => {
    const raw = newBlogInput.trim();
    if (!raw) return;
    setBlogActionMsg('');
    try {
      const res = await apiPost<any>(
        '/api/blogs/save',
        { blog_input: raw, is_primary: false },
        '블로그 등록에 실패했습니다.'
      );
      setNewBlogInput('');
      const savedId = res?.saved_blog_id || raw;
      setBlogActionMsg(`✅ @${savedId} 블로그가 내 블로그 목록에 추가되었습니다!`);
      await loadAnalytics();
      handleSelectActiveBlog(savedId);
    } catch (e: any) {
      setBlogActionMsg(`❌ ${e.message || '블로그 추가 실패'}`);
    }
  };

  const handleDeleteBlog = async (blogId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await apiPost<any>('/api/blogs/delete', { blog_id: blogId }, '블로그 삭제 실패');
      await loadAnalytics();
    } catch {}
  };

  const handleSyncChromeCookies = async () => {
    setSyncingChrome(true);
    setCookieSaveMsg('');
    try {
      const res = await apiPost<any>(
        '/api/analytics/cookies/sync-chrome',
        {},
        'Chrome 프로필 동기화 실패'
      );
      setCookieSaveMsg(res?.message || '동기화가 완료되었습니다.');
      await loadAnalytics();
    } catch (e: any) {
      setCookieSaveMsg(`❌ ${e.message || '동기화 실패'}`);
    } finally {
      setSyncingChrome(false);
    }
  };

  const handleSaveManualCookie = async () => {
    setCookieSaveMsg('');
    try {
      const res = await apiPost<any>(
        '/api/analytics/cookies/save',
        {
          blog_id: cookieTargetBlog,
          cookie_input: cookieRawHeader,
          nid_aut: cookieNidAut || undefined,
          nid_ses: cookieNidSes || undefined,
        },
        '쿠키 저장 실패'
      );
      setCookieNidAut('');
      setCookieNidSes('');
      setCookieRawHeader('');
      setCookieSaveMsg(`✅ ${res?.message || '쿠키 저장 완료'}`);
      await loadAnalytics();
    } catch (e: any) {
      setCookieSaveMsg(`❌ ${e.message || '쿠키 저장 실패'}`);
    }
  };

  const renderMyBlogsBar = () => {
    const savedBlogs: any[] = analyticsData?.saved_blogs || [];
    const availChannels: string[] = analyticsData?.date_coverage?.available_channels || ['lifenknow', 'khnav0516'];
    const cookieStatusMap: Record<string, any> = analyticsData?.cookie_status || {};

    // Merge savedBlogs with availChannels so all blogs appear
    const blogEntries = availChannels.map((cid) => {
      const found = savedBlogs.find((b) => b.blog_id === cid);
      return {
        blog_id: cid,
        blog_title: found?.blog_title || cid,
        category: found?.category || '',
        is_primary: Boolean(found?.is_primary),
        has_cookie: Boolean(cookieStatusMap[cid]?.has_cookie),
        updated_at: cookieStatusMap[cid]?.updated_at || null,
      };
    });

    return (
      <div
        className="card-box"
        style={{
          marginTop: '0.9rem',
          padding: '0.85rem 1rem',
          background: 'linear-gradient(180deg, #f8fafc 0%, #ffffff 100%)',
          border: '1px solid #cbd5e1',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.6rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <strong style={{ fontSize: '0.88rem', color: '#0f172a' }}>
              내 블로그 선택 ({blogEntries.length}개 등록됨 / 최대 3개+ 멀티 운영):
            </strong>
            {blogEntries.map((b) => {
              const isSelected = activeBlogId === b.blog_id;
              return (
                <button
                  key={b.blog_id}
                  type="button"
                  onClick={() => handleSelectActiveBlog(b.blog_id)}
                  style={{
                    cursor: 'pointer',
                    padding: '0.34rem 0.75rem',
                    borderRadius: '999px',
                    fontSize: '0.83rem',
                    fontWeight: isSelected ? 700 : 500,
                    border: isSelected ? '2px solid #1d4ed8' : '1px solid #cbd5e1',
                    background: isSelected ? '#2563eb' : '#ffffff',
                    color: isSelected ? '#ffffff' : '#1e293b',
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '0.38rem',
                  }}
                  title={`${b.blog_title} — 클릭하면 해당 블로그의 통계 및 미수집 현황으로 즉시 전환합니다.`}
                >
                  <span>
                    {b.is_primary ? '★' : '•'} @{b.blog_id}
                    {b.blog_title && b.blog_title !== b.blog_id ? ` (${b.blog_title.slice(0, 10)})` : ''}
                  </span>
                  <span
                    style={{
                      fontSize: '0.72rem',
                      padding: '0.08rem 0.4rem',
                      borderRadius: '999px',
                      background: b.has_cookie
                        ? isSelected
                          ? 'rgba(255,255,255,0.22)'
                          : '#dcfce7'
                        : isSelected
                          ? 'rgba(255,255,255,0.22)'
                          : '#fef3c7',
                      color: b.has_cookie
                        ? isSelected
                          ? '#ffffff'
                          : '#15803d'
                        : isSelected
                          ? '#fde047'
                          : '#b45309',
                    }}
                  >
                    {b.has_cookie ? '🔑 쿠키연동' : '⚠️ 쿠키미연동'}
                  </span>
                  {blogEntries.length > 1 && (
                    <span
                      onClick={(e) => handleDeleteBlog(b.blog_id, e)}
                      style={{
                        marginLeft: '0.15rem',
                        color: isSelected ? '#fecaca' : '#dc2626',
                        fontWeight: 700,
                      }}
                      title="내 블로그 목록에서 제거"
                    >
                      ×
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
            <input
              type="text"
              className="text-input"
              placeholder="3번째 블로그 ID 또는 주소 입력"
              value={newBlogInput}
              onChange={(e) => setNewBlogInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  handleRegisterNewBlog();
                }
              }}
              style={{ width: '215px', padding: '0.34rem 0.6rem', fontSize: '0.82rem' }}
            />
            <button
              type="button"
              className="primary-btn"
              onClick={handleRegisterNewBlog}
              style={{ padding: '0.35rem 0.75rem', fontSize: '0.82rem' }}
            >
              <Plus size={14} /> 내 블로그 추가
            </button>
            <button
              type="button"
              className="secondary-btn"
              onClick={() => {
                setCookieTargetBlog(activeBlogId);
                setShowCookieModal((prev) => !prev);
              }}
              style={{ padding: '0.35rem 0.7rem', fontSize: '0.81rem' }}
            >
              🔐 블로그별 쿠키 연동 {showCookieModal ? '닫기' : '열기'}
            </button>
          </div>
        </div>

        {blogActionMsg && (
          <div style={{ marginTop: '0.5rem', fontSize: '0.82rem', fontWeight: 600, color: '#1d4ed8' }}>
            {blogActionMsg}
          </div>
        )}

        {/* 블로그별 네이버 로그인 쿠키 연동 패널 (토글) */}
        {showCookieModal && (
          <div
            style={{
              marginTop: '0.85rem',
              paddingTop: '0.85rem',
              borderTop: '1px dashed #cbd5e1',
              display: 'grid',
              gap: '0.65rem',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
              <div>
                <strong style={{ fontSize: '0.88rem', color: '#0f172a' }}>
                  🔐 블로그 계정별 네이버 로그인 쿠키 연동 (3개 블로그 각각 다른 네이버 계정인 경우)
                </strong>
                <div className="text-muted" style={{ fontSize: '0.8rem', marginTop: '0.15rem' }}>
                  네이버 블로그 통계(<code>blog.stat.naver.com</code>)와 크리에이터 어드바이저는 각 블로그 소유자의 네이버 로그인 쿠키(<code>NID_AUT</code>, <code>NID_SES</code>)가 필요합니다.
                </div>
              </div>
              <button
                type="button"
                className="secondary-btn"
                onClick={handleSyncChromeCookies}
                disabled={syncingChrome}
                style={{ fontSize: '0.82rem', padding: '0.38rem 0.75rem' }}
              >
                <RefreshCw size={14} /> {syncingChrome ? 'Chrome 프로필 스캔 중...' : '방법 1. Chrome 멀티 프로필 자동 동기화'}
              </button>
            </div>

            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                gap: '0.5rem',
                alignItems: 'center',
                background: '#f1f5f9',
                padding: '0.7rem 0.85rem',
                borderRadius: '8px',
              }}
            >
              <strong style={{ fontSize: '0.82rem' }}>방법 2. 블로그별 쿠키 직접 등록:</strong>
              <select
                className="select-input"
                aria-label="쿠키를 등록할 블로그 선택"
                value={cookieTargetBlog}
                onChange={(e) => setCookieTargetBlog(e.target.value)}
                style={{ fontSize: '0.83rem', fontWeight: 700 }}
              >
                {blogEntries.map((b) => (
                  <option key={b.blog_id} value={b.blog_id}>
                    @{b.blog_id} ({b.has_cookie ? '연동됨' : '미연동'})
                  </option>
                ))}
              </select>
              <input
                type="password"
                className="text-input"
                placeholder="NID_AUT 값 입력"
                value={cookieNidAut}
                onChange={(e) => setCookieNidAut(e.target.value)}
                style={{ width: '165px', padding: '0.34rem 0.55rem', fontSize: '0.82rem' }}
              />
              <input
                type="password"
                className="text-input"
                placeholder="NID_SES 값 입력"
                value={cookieNidSes}
                onChange={(e) => setCookieNidSes(e.target.value)}
                style={{ width: '190px', padding: '0.34rem 0.55rem', fontSize: '0.82rem' }}
              />
              <span style={{ fontSize: '0.78rem', color: '#64748b' }}>또는</span>
              <input
                type="password"
                className="text-input"
                placeholder="Cookie 헤더 전체 문자열 붙여넣기 (NID_AUT=...; NID_SES=...)"
                value={cookieRawHeader}
                onChange={(e) => setCookieRawHeader(e.target.value)}
                style={{ flex: 1, minWidth: '220px', padding: '0.34rem 0.55rem', fontSize: '0.82rem' }}
              />
              <button
                type="button"
                className="primary-btn"
                onClick={handleSaveManualCookie}
                style={{ padding: '0.36rem 0.8rem', fontSize: '0.82rem' }}
              >
                @{cookieTargetBlog} 쿠키 저장
              </button>
            </div>

            {cookieSaveMsg && (
              <div style={{ fontSize: '0.82rem', fontWeight: 600, color: '#0f172a' }}>
                {cookieSaveMsg}
              </div>
            )}
          </div>
        )}
      </div>
    );
  };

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

  const handleStartRecollect = async (
    overrideDates?: string[],
    overrideTarget?: 'all' | 'blog_stats' | 'both' | 'channel_stats' | 'trends'
  ) => {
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
          target: overrideTarget || collectTargetMode,
          dates: targetDates,
          channel_id: collectChannelId,
          fast: collectFastMode,
        },
        '데이터 재수집 요청에 실패했습니다.'
      );
      if (res?.collection_state) {
        setCollectJobState(res.collection_state);
      }
      startPollingCollectStatus();
    } catch (e: any) {
      setErrorMsg(e.message || '재수집 실행 오류');
    }
  };

  const jumpToCollectionCenterWithDate = (
    dateStr: string,
    targetMode: 'all' | 'blog_stats' | 'both' | 'channel_stats' | 'trends'
  ) => {
    if (dateStr) {
      setSelectedDates([dateStr]);
      setCustomDateInput(dateStr);
    }
    setCollectTargetMode(targetMode);
    if (onNavigate) {
      onNavigate('data-collection-center');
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
    if (
      activeMenu === 'blog-official-stats' ||
      activeMenu === 'ca-channel-stats' ||
      activeMenu === 'ca-trends' ||
      activeMenu === 'data-collection-center' ||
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
    activeMenu !== 'data-collection-center' &&
    activeMenu !== 'raw-data-viewer' &&
    activeMenu !== 'posts-ops'
  ) {
    return null;
  }

  // =====================================================================
  // 1-0. 네이버 블로그 공식 통계 대시보드 (blog-official-stats)
  //      - 날짜별 자유 선택 네비게이션 바 + 15일 일별 표 클릭 시 해당 날짜로 즉시 전환
  // =====================================================================
  if (activeMenu === 'blog-official-stats') {
    const allSnapshots: any[] = analyticsData?.blog_stats_snapshots || [];
    const snapshots: any[] = allSnapshots.filter((s) => !activeBlogId || s.blog_id === activeBlogId);
    const currentSnap = snapshots[selectedBlogStatIdx]?.data || snapshots[0]?.data || null;
    const hasCookieForBlog = Boolean(analyticsData?.cookie_status?.[activeBlogId]?.has_cookie);
    const dailySeries: any[] = currentSnap?.daily_series || [];

    // 사용자가 선택한 날짜(selectedBlogViewDate)가 있으면 그 날짜를 기준으로 조회
    const activeDate = selectedBlogViewDate || currentSnap?.target_date || (dailySeries[0]?.date ?? '');

    // activeDate와 일치하는 상세 스냅샷 파일이 있는지 확인
    const matchedSnapEntry = snapshots.find((s) => s.target_date === activeDate);
    const detailSnap = matchedSnapEntry ? matchedSnapEntry.data : (currentSnap?.target_date === activeDate ? currentSnap : null);

    // activeDate의 일별 기본 지표(CV, UV, 방문횟수, 평균 체류시간) 및 그 전날 지표 추출
    const dayRowIdx = dailySeries.findIndex((d) => d.date === activeDate);
    const activeDaySummary =
      dayRowIdx >= 0
        ? dailySeries[dayRowIdx]
        : detailSnap?.today_summary || currentSnap?.today_summary || {};
    const prevDaySummary =
      dayRowIdx >= 0 && dayRowIdx + 1 < dailySeries.length
        ? dailySeries[dayRowIdx + 1]
        : detailSnap?.prev_day_summary || null;

    const period15d = (detailSnap || currentSnap)?.period_15d_summary || {};
    const devSum = detailSnap?.device_summary || {};
    const genSum = detailSnap?.gender_summary || {};
    const demos: any[] = detailSnap?.demographics || [];
    const hourlySeries: any[] = detailSnap?.hourly_series || [];
    const postRanks: any[] = detailSnap?.post_ranks || [];
    const refDomains: any[] = detailSnap?.referrer_domains || [];
    const searchQueries: any[] = detailSnap?.search_queries || [];
    const bench = (detailSnap || currentSnap)?.benchmark_upper_group || {};

    // 선택 가능한 전체 날짜 목록 (수집된 스냅샷 날짜 + 최근 15일 시계열 날짜 통합 정렬)
    const allSelectableDates = Array.from(
      new Set([
        ...snapshots.map((s) => s.target_date).filter(Boolean),
        ...dailySeries.map((d) => d.date).filter(Boolean),
      ])
    ).sort().reverse();

    const currentDatePos = allSelectableDates.indexOf(activeDate);

    const handleSelectBlogDate = (targetDate: string) => {
      setSelectedBlogViewDate(targetDate);
      const snapIdx = snapshots.findIndex((s) => s.target_date === targetDate);
      if (snapIdx >= 0) {
        setSelectedBlogStatIdx(snapIdx);
      }
    };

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
              <BarChart3 size={20} /> 네이버 블로그 공식 통계 대시보드 (날짜별 상세 조회)
            </h2>
            <p className="text-muted">
              상단 날짜 버튼이나 아래 15일 일별 표에서 원하는 날짜를 클릭하면 해당 날짜의 조회수(CV), 순방문자수(UV), 평균 체류시간, 시간대별 추이, 게시물 순위 및 유입 검색어를 날짜별로 조회합니다.
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
            <button
              type="button"
              className="secondary-btn"
              onClick={() => jumpToCollectionCenterWithDate(activeDate, 'blog_stats')}
            >
              <Calendar size={15} /> 날짜별 미수집 · 재수집 메뉴로 이동
            </button>
            <button type="button" className="secondary-btn" onClick={loadAnalytics} disabled={loading}>
              <RefreshCw size={15} /> {loading ? '불러오는 중...' : '새로고침'}
            </button>
          </div>
        </div>

        {renderMyBlogsBar()}

        {/* 날짜별 선택 & 이전/다음 날짜 네비게이션 바 */}
        {allSelectableDates.length > 0 && (
          <div
            className="card-box"
            style={{
              marginTop: '1rem',
              padding: '0.85rem 1rem',
              background: '#f8fafc',
              border: '1px solid #e2e8f0',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '0.6rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                <Calendar size={17} style={{ color: '#2563eb' }} />
                <strong style={{ fontSize: '0.92rem' }}>조회 기준일 선택:</strong>
                <button
                  type="button"
                  className="secondary-btn"
                  style={{ padding: '0.28rem 0.55rem', fontSize: '0.8rem' }}
                  disabled={currentDatePos < 0 || currentDatePos >= allSelectableDates.length - 1}
                  onClick={() => handleSelectBlogDate(allSelectableDates[currentDatePos + 1])}
                  title="이전 날짜(과거)로 이동"
                >
                  <ChevronLeft size={14} /> 이전 날짜
                </button>
                <select
                  className="select-input"
                  aria-label="블로그 공식 통계 조회 날짜 선택"
                  value={activeDate}
                  onChange={(e) => handleSelectBlogDate(e.target.value)}
                  style={{ fontWeight: 700, color: '#1e40af' }}
                >
                  {allSelectableDates.map((dStr) => {
                    const hasFullSnap = snapshots.some((s) => s.target_date === dStr);
                    return (
                      <option key={dStr} value={dStr}>
                        {dStr} {hasFullSnap ? '✅ (상세 통계 수집됨)' : '📊 (일별 CV/UV/체류시간 요약)'}
                      </option>
                    );
                  })}
                </select>
                <button
                  type="button"
                  className="secondary-btn"
                  style={{ padding: '0.28rem 0.55rem', fontSize: '0.8rem' }}
                  disabled={currentDatePos <= 0}
                  onClick={() => handleSelectBlogDate(allSelectableDates[currentDatePos - 1])}
                  title="다음 날짜(최신)로 이동"
                >
                  다음 날짜 <ChevronRight size={14} />
                </button>
              </div>

              <div style={{ fontSize: '0.8rem', color: '#475569' }}>
                <span className="pill-badge pass" style={{ marginRight: '0.4rem' }}>
                  ● 파란색 날짜: 상세 스냅샷 보유 ({snapshots.length}일)
                </span>
                <span className="pill-badge">
                  ○ 흰색 날짜: 15일 요약 보유 (클릭 시 조회 / 상세 재수집 가능)
                </span>
              </div>
            </div>

            {/* 날짜 알약(Pill) 빠른 전환 리스트 */}
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.38rem' }}>
              {allSelectableDates.map((dStr) => {
                const isSelected = dStr === activeDate;
                const hasFullSnap = snapshots.some((s) => s.target_date === dStr);
                return (
                  <button
                    key={dStr}
                    type="button"
                    onClick={() => handleSelectBlogDate(dStr)}
                    style={{
                      cursor: 'pointer',
                      padding: '0.3rem 0.65rem',
                      borderRadius: '999px',
                      fontSize: '0.81rem',
                      fontWeight: isSelected ? 700 : 500,
                      border: isSelected
                        ? '2px solid #1d4ed8'
                        : hasFullSnap
                          ? '1px solid #93c5fd'
                          : '1px solid #cbd5e1',
                      background: isSelected
                        ? '#2563eb'
                        : hasFullSnap
                          ? '#eff6ff'
                          : '#ffffff',
                      color: isSelected
                        ? '#ffffff'
                        : hasFullSnap
                          ? '#1e40af'
                          : '#475569',
                    }}
                  >
                    {dStr.slice(5)} {hasFullSnap ? '●' : ''}
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {errorMsg && (
          <div className="alert-banner danger" style={{ marginTop: '1rem' }}>
            {errorMsg}
          </div>
        )}

        {currentSnap ? (
          <>
            {/* 선택한 날짜(activeDate)의 핵심 요약 KPI 카드 4종 */}
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">선택 기준일 조회수 (CV · {activeDate})</span>
                <strong className="kpi-value">{Number(activeDaySummary.cv || 0).toLocaleString()}회</strong>
                <span className="kpi-sub">
                  {fmtDelta(Number(activeDaySummary.cv || 0), prevDaySummary ? Number(prevDaySummary.cv || 0) : null, '회')} · 15일 누적 {Number(period15d.total_cv || 0).toLocaleString()}회
                </span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">선택일 순방문자수 (UV) &amp; 방문횟수</span>
                <strong className="kpi-value">
                  UV {Number(activeDaySummary.uv || 0).toLocaleString()}명 · 방문 {Number(activeDaySummary.visit || 0).toLocaleString()}회
                </strong>
                <span className="kpi-sub">
                  {fmtDelta(Number(activeDaySummary.uv || 0), prevDaySummary ? Number(prevDaySummary.uv || 0) : null, '명')} · 15일 누적 UV {Number(period15d.total_uv || 0).toLocaleString()}명
                </span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">선택일 평균 체류시간 (사용시간)</span>
                <strong className="kpi-value">{fmtDur(activeDaySummary.avg_duration_sec)}</strong>
                <span className="kpi-sub">
                  최근 15일 일평균 체류: {fmtDur(period15d.avg_duration_sec)}
                </span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">선택일 기기별 &amp; 성별 유입 비중</span>
                {detailSnap ? (
                  <>
                    <strong className="kpi-value">
                      모바일 {devSum.mobile_pct ?? 0}% · PC {devSum.pc_pct ?? 0}%
                    </strong>
                    <span className="kpi-sub">
                      여성 {genSum.female_pct ?? 0}% ({genSum.female_cv ?? 0}회) · 남성 {genSum.male_pct ?? 0}% ({genSum.male_cv ?? 0}회)
                    </span>
                  </>
                ) : (
                  <>
                    <strong className="kpi-value" style={{ fontSize: '0.95rem', color: '#64748b' }}>
                      상세 스냅샷 미수집 일자
                    </strong>
                    <span className="kpi-sub">
                      아래 버튼으로 {activeDate} 상세 통계를 수집할 수 있습니다.
                    </span>
                  </>
                )}
              </div>
            </div>

            {/* 선택한 날짜의 상세 스냅샷(시간대별/게시물순위/검색어)이 아직 없을 때 안내 배너 */}
            {!detailSnap && (
              <div
                className="card-box"
                style={{
                  marginTop: '1rem',
                  border: '1px solid #fde047',
                  background: '#fefce8',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: '0.75rem',
                }}
              >
                <div>
                  <strong style={{ color: '#854d0e' }}>
                    📌 현재 {activeDate}의 일별 기본 지표(CV {activeDaySummary.cv ?? 0}회 · UV {activeDaySummary.uv ?? 0}명 · 평균 체류 {fmtDur(activeDaySummary.avg_duration_sec)})를 표시 중입니다.
                  </strong>
                  <div style={{ fontSize: '0.84rem', color: '#713f12', marginTop: '0.2rem' }}>
                    {activeDate}의 시간대별(0~23시) 조회수, 당일 게시물 조회 순위, 상세 유입 검색어 및 성별·연령 데이터를 보려면 해당 날짜를 재수집해 주세요.
                  </div>
                </div>
                <button
                  type="button"
                  className="primary-btn"
                  onClick={() => jumpToCollectionCenterWithDate(activeDate, 'blog_stats')}
                >
                  <Play size={14} /> {activeDate} 상세 통계 수집하러 가기
                </button>
              </div>
            )}

            {/* 최근 15일 일별 CV/UV/체류시간 추이 (행 클릭 시 해당 날짜 선택!) & 시간대별(0~23시) 조회수 분포 */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(420px, 1fr))', gap: '1.25rem', marginTop: '1.25rem' }}>
              <div className="card-box">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                  <h3 className="subsection-title" style={{ margin: 0 }}>
                    📅 일별 조회수(CV) · 순방문자(UV) · 체류시간 (행 클릭 시 날짜 전환)
                  </h3>
                  <span className="pill-badge">선택일: {activeDate}</span>
                </div>
                <div className="table-scroll-container" tabIndex={0} style={{ maxHeight: '380px', overflowY: 'auto' }}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>날짜 (클릭)</th>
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
                        const isRowActive = d.date === activeDate;
                        const hasFull = snapshots.some((s) => s.target_date === d.date);
                        return (
                          <tr
                            key={d.date}
                            onClick={() => handleSelectBlogDate(d.date)}
                            style={{
                              cursor: 'pointer',
                              background: isRowActive ? 'rgba(37, 99, 235, 0.12)' : undefined,
                            }}
                          >
                            <td>
                              <strong>{d.date}</strong>{' '}
                              {hasFull && (
                                <span className="pill-badge pass" style={{ fontSize: '0.7rem', padding: '0.1rem 0.35rem' }}>
                                  상세
                                </span>
                              )}
                            </td>
                            <td className="num-col"><strong>{Number(d.cv || 0).toLocaleString()}</strong></td>
                            <td className="num-col">{Number(d.uv || 0).toLocaleString()}</td>
                            <td className="num-col">{Number(d.visit || 0).toLocaleString()}</td>
                            <td className="num-col">{fmtDur(d.avg_duration_sec)}</td>
                            <td style={{ minWidth: '110px' }}>
                              <div style={{ background: '#e2e8f0', borderRadius: '999px', height: '10px', overflow: 'hidden' }}>
                                <div style={{ width: `${pct}%`, background: isRowActive ? '#1d4ed8' : '#3b82f6', height: '100%' }} />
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
                <h3 className="subsection-title">
                  ⏰ [{activeDate}] 시간대별(00시~23시) 조회수 분포 (당일 vs 전일)
                </h3>
                {hourlySeries.length > 0 ? (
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
                ) : (
                  <p className="text-muted">
                    {detailSnap
                      ? '해당 날짜는 당일 실시간 집계 중이거나 시간대별 데이터가 아직 생성되지 않았습니다. (어제 이전 날짜를 선택하면 00시~23시 전체 시간대 분포가 표시됩니다.)'
                      : `${activeDate} 상세 스냅샷을 수집하면 00시~23시 시간대별 조회수 분포가 표시됩니다.`}
                  </p>
                )}
              </div>
            </div>

            {/* 게시물 조회수 순위 & 유입 검색어 / 유입 도메인 */}
            {detailSnap && (
              <>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(400px, 1fr))', gap: '1.25rem', marginTop: '1.25rem' }}>
                  <div className="card-box">
                    <h3 className="subsection-title">🏆 [{activeDate}] 게시물 조회수 순위 (rankCv · {postRanks.length}건)</h3>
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
                    <h3 className="subsection-title">🔎 [{activeDate}] 상세 유입 검색어 &amp; 유입 경로</h3>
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
                    <h3 className="subsection-title">👥 [{activeDate}] 성별 · 연령대별 조회수 분포</h3>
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
                      선택한 날짜({activeDate})의 내 블로그 성과와 네이버 전체 블로그 평균 및 상위 그룹(TOP)을 비교합니다.
                    </p>
                    <div className="table-scroll-container" tabIndex={0}>
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>비교 지표</th>
                            <th className="num-col">내 블로그 ({activeDate})</th>
                            <th className="num-col">네이버 블로그 전체 평균</th>
                            <th className="num-col">상위 그룹 평균</th>
                          </tr>
                        </thead>
                        <tbody>
                          <tr>
                            <td><strong>일간 조회수 (CV)</strong></td>
                            <td className="num-col"><strong>{Number(activeDaySummary.cv || 0).toLocaleString()}회</strong></td>
                            <td className="num-col">{Math.round(Number(bench?.cv?.service_avg || 0)).toLocaleString()}회</td>
                            <td className="num-col">{Math.round(Number(bench?.cv?.top_avg || 0)).toLocaleString()}회</td>
                          </tr>
                          <tr>
                            <td><strong>일간 순방문자수 (UV)</strong></td>
                            <td className="num-col"><strong>{Number(activeDaySummary.uv || 0).toLocaleString()}명</strong></td>
                            <td className="num-col">{Math.round(Number(bench?.uv?.service_avg || 0)).toLocaleString()}명</td>
                            <td className="num-col">{Math.round(Number(bench?.uv?.top_avg || 0)).toLocaleString()}명</td>
                          </tr>
                          <tr>
                            <td><strong>일간 방문횟수 (Visit)</strong></td>
                            <td className="num-col"><strong>{Number(activeDaySummary.visit || 0).toLocaleString()}회</strong></td>
                            <td className="num-col">{Math.round(Number(bench?.visit?.service_avg || 0)).toLocaleString()}회</td>
                            <td className="num-col">{Math.round(Number(bench?.visit?.top_avg || 0)).toLocaleString()}회</td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>
              </>
            )}
          </>
        ) : (
          <div className="card-box" style={{ marginTop: '1.25rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
            <div>
              <strong style={{ fontSize: '0.95rem', color: '#0f172a' }}>
                📌 현재 선택한 블로그(<code>@{activeBlogId}</code>)의 네이버 블로그 공식 통계 스냅샷이 아직 수집되지 않았습니다.
              </strong>
              <p className="text-muted" style={{ margin: '0.35rem 0 0 0', fontSize: '0.85rem' }}>
                {hasCookieForBlog
                  ? `@${activeBlogId} 로그인 쿠키가 연동되어 있습니다. 우측 버튼을 누르면 최신 마감일(어제 D-1) 통계를 사람 속도로 즉시 수집합니다.`
                  : `@${activeBlogId} 소유 네이버 계정의 로그인 쿠키가 아직 연동되지 않았습니다. 상단 '🔐 블로그별 쿠키 연동 열기'를 눌러 쿠키를 먼저 연동해 주세요.`}
              </p>
            </div>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              {!hasCookieForBlog && (
                <button
                  type="button"
                  className="secondary-btn"
                  onClick={() => {
                    setCookieTargetBlog(activeBlogId);
                    setShowCookieModal(true);
                  }}
                >
                  🔐 @{activeBlogId} 쿠키 연동하기
                </button>
              )}
              <button
                type="button"
                className="primary-btn"
                onClick={() =>
                  jumpToCollectionCenterWithDate(
                    analyticsData?.date_coverage?.latest_target_date || '',
                    'blog_stats'
                  )
                }
              >
                <Play size={14} /> @{activeBlogId} 통계 수집하러 가기
              </button>
            </div>
          </div>
        )}
      </section>
    );
  }

  // =====================================================================
  // 1-1. 크리에이터 어드바이저 내 채널 성과 (ca-channel-stats)
  //      - 상단에 수집된 전체 날짜 알약(Pill) & 이전/다음 날짜 네비게이션 바 제공
  // =====================================================================
  if (activeMenu === 'ca-channel-stats') {
    const allSnapshots: any[] = analyticsData?.channel_stats_snapshots || [];
    const snapshots: any[] = allSnapshots.filter((s) => !activeBlogId || s.channel_id === activeBlogId);
    const currentSnap = snapshots[selectedSnapshotIdx]?.data || snapshots[0]?.data || null;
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
              <BarChart3 size={20} /> 크리에이터 어드바이저 — 내 채널 유입·조회 성과 (날짜별 조회)
            </h2>
            <p className="text-muted">
              수집된 날짜별 스냅샷을 선택해 해당 날짜의 인기글 TOP 20, 유입 검색어, 유입 도메인 및 상위 인기글 TOP 5 상세 경로를 확인합니다.
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
            <button
              type="button"
              className="secondary-btn"
              onClick={() => jumpToCollectionCenterWithDate('', 'channel_stats')}
            >
              <Calendar size={15} /> 날짜별 미수집 · 재수집 메뉴로 이동
            </button>
            <button type="button" className="secondary-btn" onClick={loadAnalytics} disabled={loading}>
              <RefreshCw size={15} /> {loading ? '불러오는 중...' : '새로고침'}
            </button>
          </div>
        </div>

        {renderMyBlogsBar()}

        {/* 수집된 날짜별 선택 바 */}
        {snapshots.length > 0 && (
          <div
            className="card-box"
            style={{
              marginTop: '1rem',
              padding: '0.85rem 1rem',
              background: '#f8fafc',
              border: '1px solid #e2e8f0',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '0.55rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                <Calendar size={17} style={{ color: '#2563eb' }} />
                <strong style={{ fontSize: '0.92rem' }}>조회 기준일 선택 ({snapshots.length}개 스냅샷):</strong>
                <button
                  type="button"
                  className="secondary-btn"
                  style={{ padding: '0.28rem 0.55rem', fontSize: '0.8rem' }}
                  disabled={selectedSnapshotIdx >= snapshots.length - 1}
                  onClick={() => setSelectedSnapshotIdx((i) => Math.min(snapshots.length - 1, i + 1))}
                >
                  <ChevronLeft size={14} /> 이전 날짜
                </button>
                <select
                  className="select-input"
                  aria-label="채널 성과 수집 스냅샷 선택"
                  value={selectedSnapshotIdx}
                  onChange={(e) => setSelectedSnapshotIdx(Number(e.target.value))}
                  style={{ fontWeight: 700, color: '#1e40af' }}
                >
                  {snapshots.map((s, idx) => (
                    <option key={s.file_name} value={idx}>
                      {s.channel_id} · {s.date} ({s.file_name})
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="secondary-btn"
                  style={{ padding: '0.28rem 0.55rem', fontSize: '0.8rem' }}
                  disabled={selectedSnapshotIdx <= 0}
                  onClick={() => setSelectedSnapshotIdx((i) => Math.max(0, i - 1))}
                >
                  다음 날짜 <ChevronRight size={14} />
                </button>
              </div>
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.38rem' }}>
              {snapshots.map((s, idx) => {
                const isSelected = idx === selectedSnapshotIdx;
                return (
                  <button
                    key={s.file_name}
                    type="button"
                    onClick={() => setSelectedSnapshotIdx(idx)}
                    style={{
                      cursor: 'pointer',
                      padding: '0.3rem 0.65rem',
                      borderRadius: '999px',
                      fontSize: '0.81rem',
                      fontWeight: isSelected ? 700 : 500,
                      border: isSelected ? '2px solid #1d4ed8' : '1px solid #cbd5e1',
                      background: isSelected ? '#2563eb' : '#ffffff',
                      color: isSelected ? '#ffffff' : '#334155',
                    }}
                  >
                    {s.date}
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {errorMsg && (
          <div className="alert-banner danger" style={{ marginTop: '1rem' }}>
            {errorMsg}
          </div>
        )}

        {currentSnap ? (
          <>
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">수집 대상 채널 &amp; 선택 기준일</span>
                <strong className="kpi-value">{currentSnap.channel_id} · {currentSnap.date}</strong>
                <span className="kpi-sub">파일: {currentSnap._file_name}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">최근 15일 누적 조회수(CV)</span>
                <strong className="kpi-value">{total15dViews.toLocaleString()}회</strong>
                <span className="kpi-sub">측정 구간: {inflowSeries.length}일</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">선택일 인기글 TOP 20</span>
                <strong className="kpi-value">{popularContents.length}건</strong>
                <span className="kpi-sub">상세 경로 분석: {topContentDetails.length}건</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">선택일 유입 검색어 &amp; 도메인</span>
                <strong className="kpi-value">{queries.length}개 검색어</strong>
                <span className="kpi-sub">유입 도메인 {referrers.length}개</span>
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '1.25rem', marginTop: '1.25rem' }}>
              <div className="card-box">
                <h3 className="subsection-title">🔥 [{currentSnap.date}] 인기 콘텐츠 TOP 20 (조회수 순)</h3>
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
                <h3 className="subsection-title">🔎 [{currentSnap.date}] 유입 검색어 &amp; 유입 도메인 비중</h3>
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
                <h3 className="subsection-title">📌 [{currentSnap.date}] 상위 인기글(TOP 5) 개별 유입 경로 &amp; 유입 검색어 상세</h3>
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
  //      - 상단에 수집된 전체 날짜 알약(Pill) & 이전/다음 날짜 네비게이션 바 제공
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
              <TrendingUp size={20} /> 크리에이터 어드바이저 — 네이버 전체 유입 트렌드 (날짜별 조회)
            </h2>
            <p className="text-muted">
              수집된 날짜별 트렌드 스냅샷을 선택해 해당 날짜의 32개 공식 주제 유입 순위, 주제별 급상승 검색어, 성별·연령별 인기 검색어 및 네이버 메인 인기글을 조회합니다.
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
            <button
              type="button"
              className="secondary-btn"
              onClick={() => jumpToCollectionCenterWithDate('', 'trends')}
            >
              <Calendar size={15} /> 날짜별 미수집 · 재수집 메뉴로 이동
            </button>
            <button type="button" className="secondary-btn" onClick={loadAnalytics} disabled={loading}>
              <RefreshCw size={15} /> {loading ? '불러오는 중...' : '새로고침'}
            </button>
          </div>
        </div>

        {/* 수집된 트렌드 날짜별 선택 바 */}
        {trendSnapshots.length > 0 && (
          <div
            className="card-box"
            style={{
              marginTop: '1rem',
              padding: '0.85rem 1rem',
              background: '#f8fafc',
              border: '1px solid #e2e8f0',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '0.55rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                <Calendar size={17} style={{ color: '#2563eb' }} />
                <strong style={{ fontSize: '0.92rem' }}>트렌드 기준일 선택 ({trendSnapshots.length}개 스냅샷):</strong>
                <button
                  type="button"
                  className="secondary-btn"
                  style={{ padding: '0.28rem 0.55rem', fontSize: '0.8rem' }}
                  disabled={selectedTrendSnapshotIdx >= trendSnapshots.length - 1}
                  onClick={() => setSelectedTrendSnapshotIdx((i) => Math.min(trendSnapshots.length - 1, i + 1))}
                >
                  <ChevronLeft size={14} /> 이전 날짜
                </button>
                <select
                  className="select-input"
                  aria-label="전체 트렌드 수집 스냅샷 선택"
                  value={selectedTrendSnapshotIdx}
                  onChange={(e) => setSelectedTrendSnapshotIdx(Number(e.target.value))}
                  style={{ fontWeight: 700, color: '#1e40af' }}
                >
                  {trendSnapshots.map((s, idx) => (
                    <option key={s.file_name} value={idx}>
                      기준일: {s.target_date} ({s.file_name})
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="secondary-btn"
                  style={{ padding: '0.28rem 0.55rem', fontSize: '0.8rem' }}
                  disabled={selectedTrendSnapshotIdx <= 0}
                  onClick={() => setSelectedTrendSnapshotIdx((i) => Math.max(0, i - 1))}
                >
                  다음 날짜 <ChevronRight size={14} />
                </button>
              </div>
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.38rem' }}>
              {trendSnapshots.map((s, idx) => {
                const isSelected = idx === selectedTrendSnapshotIdx;
                return (
                  <button
                    key={s.file_name}
                    type="button"
                    onClick={() => setSelectedTrendSnapshotIdx(idx)}
                    style={{
                      cursor: 'pointer',
                      padding: '0.3rem 0.65rem',
                      borderRadius: '999px',
                      fontSize: '0.81rem',
                      fontWeight: isSelected ? 700 : 500,
                      border: isSelected ? '2px solid #1d4ed8' : '1px solid #cbd5e1',
                      background: isSelected ? '#2563eb' : '#ffffff',
                      color: isSelected ? '#ffffff' : '#334155',
                    }}
                  >
                    {s.target_date}
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {errorMsg && (
          <div className="alert-banner danger" style={{ marginTop: '1rem' }}>
            {errorMsg}
          </div>
        )}

        {tr ? (
          <>
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">선택한 트렌드 기준일</span>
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
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.65rem' }}>
                <h3 className="subsection-title" style={{ margin: 0 }}>
                  🏆 [{tr.target_date}] 네이버 블로그 전체 32개 카테고리 유입량 순위 &amp; 조회수 지수
                </h3>
                <div style={{ fontSize: '0.8rem', color: '#475569' }}>
                  {tr.compared_prev_date ? (
                    <span className="pill-badge pass">
                      비교 기준일({tr.compared_prev_date}) 대비 순위 변동 카테고리: <strong>{tr.changed_category_count ?? 0}개</strong>
                    </span>
                  ) : (
                    <span className="pill-badge">이전 비교 스냅샷 없음</span>
                  )}
                </div>
              </div>
              <p className="text-muted" style={{ fontSize: '0.82rem', marginTop: 0, marginBottom: '0.75rem' }}>
                네이버 전체 블로그 기준 1·2위(<strong>맛집</strong> · <strong>패션·미용</strong>)는 규모가 압도적이라 연중 고정적이지만, <strong>3위~32위</strong>는 요일·이슈별로 순위와 조회수 지수(맛집=100 기준 상대 지수)가 매일 변동합니다. 카테고리를 클릭하면 아래 인기 검색어가 해당 주제로 전환됩니다.
              </p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem' }}>
                {(tr.category_ranks_detail && tr.category_ranks_detail.length > 0
                  ? tr.category_ranks_detail
                  : catRanks.map((cName: string, i: number) => ({ rank: i + 1, category: cName, rank_change: 0, cv_index: null }))
                ).map((item: any) => {
                  const cName = item.category;
                  const rChange = Number(item.rank_change || 0);
                  const cvIdx = item.cv_index;
                  const cvDiff = item.cv_index_change;
                  return (
                    <button
                      key={cName}
                      type="button"
                      className={`pill-badge ${activeCat === cName ? 'pass' : ''}`}
                      style={{
                        cursor: 'pointer',
                        border: activeCat === cName ? '1.5px solid #1d4ed8' : '1px solid var(--border-subtle)',
                        padding: '0.38rem 0.7rem',
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '0.35rem',
                      }}
                      onClick={() => setSelectedTrendCat(cName)}
                    >
                      <span><strong>{item.rank}위.</strong> {cName}</span>
                      {rChange > 0 && (
                        <span style={{ color: '#16a34a', fontWeight: 700, fontSize: '0.76rem' }}>▲{rChange}</span>
                      )}
                      {rChange < 0 && (
                        <span style={{ color: '#dc2626', fontWeight: 700, fontSize: '0.76rem' }}>▼{Math.abs(rChange)}</span>
                      )}
                      {cvIdx !== null && cvIdx !== undefined && (
                        <span style={{ color: '#64748b', fontSize: '0.74rem' }}>
                          (지수 {cvIdx}{cvDiff ? (cvDiff > 0 ? `+${cvDiff}` : `${cvDiff}`) : ''})
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '1.25rem', marginTop: '1.25rem' }}>
              <div className="card-box">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', gap: '0.5rem', flexWrap: 'wrap' }}>
                  <h3 className="subsection-title" style={{ margin: 0 }}>📊 [{tr.target_date}] 주제별 유입 검색어 TOP 20</h3>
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
                  <h3 className="subsection-title" style={{ margin: 0 }}>👥 [{tr.target_date}] 성별·연령별 인기 검색어 TOP 20</h3>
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
                <h3 className="subsection-title">🌟 [{tr.target_date}] 네이버 메인 유입 인기 블로그 콘텐츠</h3>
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
  // 1-3. 날짜별 미수집 현황 & 선택 날짜 즉시 재수집 전용 화면 (data-collection-center)
  // =====================================================================
  if (activeMenu === 'data-collection-center') {
    const cov = analyticsData?.date_coverage || {};
    const availChannels: string[] = cov.available_channels || ['lifenknow'];
    const missingBlogStats: string[] = cov.missing_blog_stat_dates?.[collectChannelId] || [];
    const missingChannel: string[] = cov.missing_channel_dates?.[collectChannelId] || [];
    const missingTrends: string[] = cov.missing_trend_dates || [];
    const collectedBlogStats: string[] = cov.collected_blog_stat_dates?.[collectChannelId] || [];
    const collectedChannel: string[] = cov.collected_channel_dates?.[collectChannelId] || [];
    const collectedTrends: string[] = cov.collected_trend_dates || [];
    const calendarRows: any[] = cov.calendar_rows || [];

    // 현재 선택된 수집 대상(collectTargetMode)에 따른 미수집 날짜 목록
    const activeMissingList =
      collectTargetMode === 'blog_stats'
        ? missingBlogStats
        : collectTargetMode === 'channel_stats'
          ? missingChannel
          : collectTargetMode === 'trends'
            ? missingTrends
            : Array.from(new Set([...missingBlogStats, ...missingChannel, ...missingTrends])).sort().reverse();

    const displayedMissing = showAllMissingDates ? activeMissingList : activeMissingList.slice(0, 20);
    const isJobRunning = Boolean(collectJobState?.running);

    return (
      <section className="panel-card">
        <div className="section-header-row" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
          <div>
            <h2 className="section-title" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Calendar size={20} /> 날짜별 미수집 현황 &amp; 선택 날짜 재수집 센터 (Human Pacing)
            </h2>
            <p className="text-muted">
              네이버 블로그 공식 통계(<code>stat/today</code>), 크리에이터 어드바이저 내 채널 성과, 네이버 전체 유입 트렌드의 날짜별 수집 여부를 한눈에 점검하고, 미수집된 날짜를 선택해 사람 속도(비균일 시간차)로 안전하게 재수집합니다.
            </p>
          </div>
          <button type="button" className="secondary-btn" onClick={loadAnalytics} disabled={loading}>
            <RefreshCw size={15} /> {loading ? '불러오는 중...' : '수집 현황 새로고침'}
          </button>
        </div>

        {renderMyBlogsBar()}

        {/* 3종 수집 데이터 현황 요약 KPI 카드 */}
        <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
          <div className="kpi-card highlight">
            <span className="kpi-label">① 네이버 블로그 공식 통계 ({collectChannelId})</span>
            <strong className="kpi-value">수집 {collectedBlogStats.length}일 / 미수집 {missingBlogStats.length}일</strong>
            <span className="kpi-sub">어제({cov.latest_target_date || '-'})부터 최근 30일 기준 (당일 통계는 익일 오전 생성)</span>
          </div>
          <div className="kpi-card">
            <span className="kpi-label">② 어드바이저 내 채널 성과 ({collectChannelId})</span>
            <strong className="kpi-value">수집 {collectedChannel.length}일 / 미수집 {missingChannel.length}일</strong>
            <span className="kpi-sub">어제({cov.latest_target_date || '-'})부터 최근 30일 기준</span>
          </div>
          <div className="kpi-card">
            <span className="kpi-label">③ 어드바이저 네이버 전체 트렌드</span>
            <strong className="kpi-value">수집 {collectedTrends.length}일 / 미수집 {missingTrends.length}일</strong>
            <span className="kpi-sub">32개 공식 주제 · 성별/연령 검색어</span>
          </div>
          <div className="kpi-card">
            <span className="kpi-label">현재 수집 방식 (봇 탐지 예방)</span>
            <strong className="kpi-value" style={{ color: !collectFastMode ? '#16a34a' : '#2563eb' }}>
              {!collectFastMode ? '사람 속도 (Human Pacing)' : '빠른 수집 (--fast)'}
            </strong>
            <span className="kpi-sub">요청 간 1.5~6.0초 비균일 가우시안 시간차</span>
          </div>
        </div>

        {errorMsg && (
          <div className="alert-banner danger" style={{ marginTop: '1rem' }}>
            {errorMsg}
          </div>
        )}

        {/* 미수집 날짜 선택 & 사람 속도 재수집 컨트롤 박스 */}
        <div
          className="card-box"
          style={{
            marginTop: '1.25rem',
            border: '1px solid rgba(37, 99, 235, 0.28)',
            background: 'linear-gradient(180deg, rgba(239, 246, 255, 0.6) 0%, rgba(255, 255, 255, 0.98) 100%)',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '0.9rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
              <h3 className="subsection-title" style={{ margin: 0 }}>
                🎯 Step 1. 재수집 대상 서비스 및 미수집 날짜 선택
              </h3>
              <select
                className="select-input"
                aria-label="재수집 대상 범위"
                value={collectTargetMode}
                onChange={(e) => setCollectTargetMode(e.target.value as any)}
                style={{ fontWeight: 700, color: '#1e40af' }}
              >
                <option value="all">전체 통합 수집 (블로그 공식 통계 + 내 채널 성과 + 전체 트렌드)</option>
                <option value="blog_stats">① 네이버 블로그 공식 통계 (stat/today)만 수집</option>
                <option value="both">②+③ 크리에이터 어드바이저 (내 채널 성과 + 전체 트렌드) 수집</option>
                <option value="channel_stats">② 크리에이터 어드바이저 내 채널 성과만 수집</option>
                <option value="trends">③ 크리에이터 어드바이저 전체 트렌드만 수집</option>
              </select>

              {availChannels.length > 0 && (
                <select
                  className="select-input"
                  aria-label="수집 대상 채널 ID"
                  value={collectChannelId}
                  onChange={(e) => setCollectChannelId(e.target.value)}
                >
                  {availChannels.map((ch) => (
                    <option key={ch} value={ch}>
                      블로그 채널: {ch}
                    </option>
                  ))}
                </select>
              )}
            </div>

            <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
              <button
                type="button"
                className="secondary-btn"
                style={{ fontSize: '0.8rem', padding: '0.32rem 0.65rem' }}
                disabled={isJobRunning || activeMissingList.length === 0}
                onClick={() => setSelectedDates(activeMissingList.slice(0, 1))}
              >
                최근 미수집 1일 선택 ({activeMissingList[0] || '-'})
              </button>
              <button
                type="button"
                className="secondary-btn"
                style={{ fontSize: '0.8rem', padding: '0.32rem 0.65rem' }}
                disabled={isJobRunning || activeMissingList.length === 0}
                onClick={() => setSelectedDates(activeMissingList.slice(0, 3))}
              >
                최근 미수집 3일 선택
              </button>
              <button
                type="button"
                className="secondary-btn"
                style={{ fontSize: '0.8rem', padding: '0.32rem 0.65rem' }}
                disabled={isJobRunning || activeMissingList.length === 0}
                onClick={() => setSelectedDates(activeMissingList.slice(0, 7))}
              >
                최근 미수집 7일 선택
              </button>
              {selectedDates.length > 0 && (
                <button
                  type="button"
                  className="secondary-btn"
                  style={{ fontSize: '0.8rem', padding: '0.32rem 0.65rem' }}
                  disabled={isJobRunning}
                  onClick={() => setSelectedDates([])}
                >
                  전체 선택 해제
                </button>
              )}
            </div>
          </div>

          {/* 미수집 날짜 뱃지 리스트 */}
          <div style={{ marginBottom: '1rem' }}>
            <div style={{ fontSize: '0.84rem', color: '#475569', marginBottom: '0.5rem' }}>
              <strong>미수집된 날짜 목록 ({activeMissingList.length}일)</strong> — 클릭하여 재수집할 날짜를 선택/해제하세요:
            </div>
            {activeMissingList.length > 0 ? (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.42rem', alignItems: 'center' }}>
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
                        padding: '0.35rem 0.72rem',
                        borderRadius: '999px',
                        fontSize: '0.83rem',
                        fontWeight: isSelected ? 700 : 500,
                        border: isSelected ? '1.5px solid #2563eb' : '1px solid #cbd5e1',
                        background: isSelected ? '#2563eb' : '#ffffff',
                        color: isSelected ? '#ffffff' : '#334155',
                      }}
                    >
                      {isSelected ? `✓ ${dStr}` : `+ ${dStr}`}
                    </button>
                  );
                })}
                {activeMissingList.length > 20 && (
                  <button
                    type="button"
                    className="secondary-btn"
                    style={{ fontSize: '0.78rem', padding: '0.28rem 0.6rem' }}
                    onClick={() => setShowAllMissingDates((prev) => !prev)}
                  >
                    {showAllMissingDates ? '접기' : `+${activeMissingList.length - 20}일 더보기`}
                  </button>
                )}
              </div>
            ) : (
              <div style={{ fontSize: '0.86rem', color: '#16a34a', fontWeight: 600 }}>
                <CheckCircle2 size={16} style={{ verticalAlign: 'middle', marginRight: '4px' }} />
                선택한 서비스의 최근 30일 데이터가 모두 수집되어 있습니다! 아래 달력에서 원하는 날짜를 지정해 강제 재수집할 수도 있습니다.
              </div>
            )}
          </div>

          {/* Step 2. 달력 직접 추가 + 사람 속도 옵션 + 실행 버튼 */}
          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: '0.75rem',
              alignItems: 'center',
              justifyContent: 'space-between',
              paddingTop: '0.85rem',
              borderTop: '1px dashed #cbd5e1',
            }}
          >
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.55rem', alignItems: 'center' }}>
              <label style={{ fontSize: '0.84rem', fontWeight: 600, color: '#334155' }}>
                달력에서 특정 날짜 추가:
              </label>
              <input
                type="date"
                className="text-input"
                aria-label="재수집할 특정 날짜 선택"
                value={customDateInput}
                max={cov.latest_target_date || undefined}
                onChange={(e) => setCustomDateInput(e.target.value)}
                style={{ width: '155px', padding: '0.38rem 0.55rem', fontSize: '0.85rem' }}
              />
              <button
                type="button"
                className="secondary-btn"
                onClick={handleAddCustomDate}
                disabled={isJobRunning || !customDateInput}
                style={{ padding: '0.38rem 0.7rem', fontSize: '0.83rem' }}
              >
                <Plus size={14} /> 목록에 추가
              </button>

              <label
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.4rem',
                  fontSize: '0.84rem',
                  color: '#15803d',
                  fontWeight: 600,
                  cursor: 'pointer',
                  background: 'rgba(22, 163, 74, 0.1)',
                  padding: '0.35rem 0.75rem',
                  borderRadius: '999px',
                  border: '1px solid rgba(22, 163, 74, 0.3)',
                }}
              >
                <input
                  type="checkbox"
                  checked={!collectFastMode}
                  onChange={(e) => setCollectFastMode(!e.target.checked)}
                />
                사람 속도 수집 (Human Pacing · 1.5~6.0초 랜덤 시간차 적용)
              </label>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
              {selectedDates.length > 0 && (
                <span style={{ fontSize: '0.85rem', color: '#1e40af', fontWeight: 700 }}>
                  선택된 날짜({selectedDates.length}일): {selectedDates.slice(0, 5).join(', ')}
                  {selectedDates.length > 5 ? ` 외 ${selectedDates.length - 5}일` : ''}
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
                  gap: '0.45rem',
                  padding: '0.52rem 1.1rem',
                  fontSize: '0.9rem',
                }}
              >
                <Play size={15} />
                {isJobRunning
                  ? `시간차 재수집 진행 중... (${(collectJobState?.dates || []).join(', ')})`
                  : `선택한 ${selectedDates.length}개 날짜 재수집 실행`}
              </button>
            </div>
          </div>

          {/* 실시간 수집 진행 로그 모니터 */}
          {collectJobState && collectJobState.status !== 'idle' && (
            <div
              style={{
                marginTop: '1rem',
                padding: '0.85rem 1rem',
                borderRadius: '10px',
                background: '#0f172a',
                color: '#e2e8f0',
                fontSize: '0.82rem',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.55rem' }}>
                <strong>
                  {collectJobState.running
                    ? '⏳ 서비스별 독립 격리 모드 + 사람 속도(Human Pacing)로 수집 진행 중...'
                    : collectJobState.status === 'completed'
                      ? '✅ 선택한 날짜 재수집이 모두 완료되었습니다!'
                      : collectJobState.status === 'partial'
                        ? '⚠️ 일부 서비스 실패 후 나머지 서비스는 정상 수집 완료되었습니다 (개별 격리 완료)'
                        : '⚠️ 재수집 중 오류가 발생했습니다.'}
                </strong>
                <span style={{ color: '#94a3b8', fontSize: '0.78rem' }}>
                  대상일: {(collectJobState.dates || []).join(', ')}
                  {collectJobState.finished_at ? ` · 완료 시각: ${collectJobState.finished_at}` : ''}
                </span>
              </div>
              {Array.isArray(collectJobState.service_results) && collectJobState.service_results.length > 0 && (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem', marginBottom: '0.55rem' }}>
                  {collectJobState.service_results.map((sr: any, idx: number) => {
                    const bg =
                      sr.status === 'completed'
                        ? '#166534'
                        : sr.status === 'running'
                          ? '#1d4ed8'
                          : sr.status === 'failed'
                            ? '#991b1b'
                            : '#334155';
                    const icon =
                      sr.status === 'completed'
                        ? '✅'
                        : sr.status === 'running'
                          ? '⏳'
                          : sr.status === 'failed'
                            ? '❌'
                            : '•';
                    return (
                      <span
                        key={idx}
                        style={{
                          background: bg,
                          color: '#ffffff',
                          padding: '0.22rem 0.6rem',
                          borderRadius: '999px',
                          fontSize: '0.76rem',
                          fontWeight: 600,
                        }}
                      >
                        {icon} {sr.service}: {sr.message}
                      </span>
                    );
                  })}
                </div>
              )}
              <div style={{ maxHeight: '180px', overflowY: 'auto', fontFamily: 'monospace', lineHeight: 1.5 }}>
                {(collectJobState.logs || []).slice(-12).map((ln: string, i: number) => (
                  <div key={i}>{ln}</div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* 최근 30일 날짜별 3종 데이터 수집 현황 종합 매트릭스 표 */}
        <div className="card-box" style={{ marginTop: '1.25rem' }}>
          <h3 className="subsection-title">📋 최근 30일 날짜별 수집 현황 매트릭스 (클릭하여 선택 또는 개별 재수집)</h3>
          <div className="table-scroll-container" tabIndex={0} style={{ maxHeight: '520px', overflowY: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>선택</th>
                  <th>기준 날짜</th>
                  <th>① 네이버 블로그 공식 통계 ({collectChannelId})</th>
                  <th>② 어드바이저 내 채널 성과 ({collectChannelId})</th>
                  <th>③ 어드바이저 전체 트렌드</th>
                  <th>개별 날짜 즉시 수집</th>
                </tr>
              </thead>
              <tbody>
                {calendarRows.map((row: any) => {
                  const dStr = row.date;
                  const isSelected = selectedDates.includes(dStr);
                  const hasBlogStat = Boolean(row.blog_stats_collected?.[collectChannelId]);
                  const hasChannelStat = row.channels_collected?.[collectChannelId];
                  const hasTrendStat = row.trends_collected;
                  return (
                    <tr
                      key={dStr}
                      onClick={() => toggleDateSelection(dStr)}
                      style={{
                        cursor: 'pointer',
                        background: isSelected ? 'rgba(37, 99, 235, 0.08)' : undefined,
                      }}
                    >
                      <td onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={() => toggleDateSelection(dStr)}
                          disabled={isJobRunning}
                        />
                      </td>
                      <td>
                        <strong>{dStr}</strong>{' '}
                        {row.is_today && <span className="pill-badge pass">오늘 실시간</span>}
                      </td>
                      <td>
                        {hasBlogStat ? (
                          <span className="pill-badge pass">✅ 수집 완료</span>
                        ) : (
                          <span className="pill-badge warn">미수집</span>
                        )}
                      </td>
                      <td>
                        {row.is_today ? (
                          <span className="text-muted">익일 집계 (D-1)</span>
                        ) : hasChannelStat ? (
                          <span className="pill-badge pass">✅ 수집 완료</span>
                        ) : (
                          <span className="pill-badge warn">미수집</span>
                        )}
                      </td>
                      <td>
                        {row.is_today ? (
                          <span className="text-muted">익일 집계 (D-1)</span>
                        ) : hasTrendStat ? (
                          <span className="pill-badge pass">✅ 수집 완료</span>
                        ) : (
                          <span className="pill-badge warn">미수집</span>
                        )}
                      </td>
                      <td onClick={(e) => e.stopPropagation()}>
                        <div style={{ display: 'flex', gap: '0.32rem', flexWrap: 'wrap' }}>
                          <button
                            type="button"
                            className="secondary-btn"
                            style={{ fontSize: '0.75rem', padding: '0.2rem 0.48rem' }}
                            disabled={isJobRunning}
                            onClick={() => {
                              setSelectedDates([dStr]);
                              setCollectTargetMode('blog_stats');
                              handleStartRecollect([dStr], 'blog_stats');
                            }}
                            title={`${dStr} 네이버 블로그 공식 통계(stat/today)만 단독 수집`}
                          >
                            ① 공식통계
                          </button>
                          <button
                            type="button"
                            className="secondary-btn"
                            style={{ fontSize: '0.75rem', padding: '0.2rem 0.48rem' }}
                            disabled={isJobRunning}
                            onClick={() => {
                              setSelectedDates([dStr]);
                              setCollectTargetMode('channel_stats');
                              handleStartRecollect([dStr], 'channel_stats');
                            }}
                            title={`${dStr} 크리에이터 어드바이저 내 채널 성과만 단독 수집`}
                          >
                            ② 채널성과
                          </button>
                          <button
                            type="button"
                            className="secondary-btn"
                            style={{ fontSize: '0.75rem', padding: '0.2rem 0.48rem' }}
                            disabled={isJobRunning}
                            onClick={() => {
                              setSelectedDates([dStr]);
                              setCollectTargetMode('trends');
                              handleStartRecollect([dStr], 'trends');
                            }}
                            title={`${dStr} 크리에이터 어드바이저 전체 트렌드만 단독 수집`}
                          >
                            ③ 전체트렌드
                          </button>
                          <button
                            type="button"
                            className="secondary-btn"
                            style={{ fontSize: '0.75rem', padding: '0.2rem 0.48rem', fontWeight: 700, color: '#1e40af' }}
                            disabled={isJobRunning}
                            onClick={() => {
                              setSelectedDates([dStr]);
                              setCollectTargetMode('all');
                              handleStartRecollect([dStr], 'all');
                            }}
                            title={`${dStr} 3종 통계 순차 수집 (중간에 하나가 실패해도 나머지는 계속 수집)`}
                          >
                            3종 모두
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    );
  }

  // =====================================================================
  // 1-4. 수집 원본 데이터 뷰어 (raw-data-viewer)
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
              <code>data/</code> 폴더에 저장된 총 {allFiles.length}개의 수집 파일(네이버 블로그 공식 통계, 내 채널 성과, 크리에이터 어드바이저 트렌드, 통합검색 SERP, 네이버 메이트)을 조회합니다.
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
  // 1-5. 발행 콘텐츠(포스트) 관리 대시보드 (posts-ops)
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
