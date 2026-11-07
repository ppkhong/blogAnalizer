import React, { useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ExternalLink,
  FileSearch,
  FileText,
  Search,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  XCircle,
} from 'lucide-react';

interface VisitorDay {
  date: string;
  count: number;
}

interface RecentPostItem {
  log_no: string | null;
  title: string;
  link: string;
  category: string;
  published_at: string;
  summary: string;
  is_indexed: boolean | null;
  rank_in_blog_tab: number | null;
  exposure_status: string;
}

interface BlogDiagnosisResponse {
  blog_id: string;
  blog_url: string;
  blog_title: string;
  nickname: string;
  description: string;
  category_topic: string;
  is_demo: boolean;
  fallback_reason?: string;
  metrics: {
    avg_daily_visitors: number;
    max_daily_visitors: number;
    min_daily_visitors: number;
    today_visitors: number;
    total_visitors: number | null;
    subscriber_count: number | null;
    total_posts: number;
    recent_7d_posts: number;
    recent_30d_posts: number;
    avg_posting_interval_days: number;
    index_check_rate_pct?: number;
  };
  visitor_trend: VisitorDay[];
  diagnosis: {
    estimated_tier: string;
    health_score: number;
    activity_grade: string;
    index_health: string;
    recommendations: string[];
  };
  recent_posts: RecentPostItem[];
}

interface KeywordItem {
  rank: number;
  keyword: string;
  count: number;
  density_pct: number;
  per_1000_chars: number;
  in_title: boolean;
  in_first_paragraph: boolean;
  status: 'optimal' | 'normal' | 'warning';
}

interface ForbiddenFinding {
  word: string;
  category: string;
  category_label: string;
  severity: 'high' | 'medium';
  count: number;
  suggestion: string;
  snippets: string[];
}

interface ExposureResult {
  checked: boolean;
  query: string;
  is_indexed: boolean;
  exact_post_matched?: boolean;
  rank_in_blog_tab: number | null;
  matched_url?: string | null;
  status_label: string;
  top_competitors?: Array<{
    rank: number;
    blog_id: string;
    log_no: string;
    url: string;
    title_snippet: string;
  }>;
}

interface PostAnalysisResponse {
  mode: 'url' | 'text';
  post_info: {
    blog_id: string;
    log_no: string | null;
    post_url: string | null;
    title: string;
    category: string;
    published_at: string;
  };
  structure: {
    image_count: number;
    sticker_count: number;
    video_count: number;
    map_count: number;
    quote_count: number;
    subheading_count: number;
    link_count: number;
    links: string[];
  };
  morphemes: {
    engine: string;
    char_with_spaces: number;
    char_without_spaces: number;
    word_count: number;
    paragraph_count: number;
    reading_time_sec: number;
    length_grade: string;
    total_unique_nouns: number;
    top_keywords: KeywordItem[];
    top_verbs: Array<{ word: string; count: number }>;
    pos_distribution: Record<string, number>;
    title_matched_top5: string[];
    stuffing_warnings: string[];
  };
  forbidden: {
    total_flagged_types: number;
    total_occurrences: number;
    risk_level: 'safe' | 'warning' | 'danger';
    risk_score: number;
    findings: ForbiddenFinding[];
    sponsorship_detected: string[];
  };
  title_exposure: ExposureResult | null;
  keyword_exposure: ExposureResult | null;
  seo_evaluation: {
    total_score: number;
    checklist: Array<{
      label: string;
      status: 'pass' | 'warn' | 'fail';
      detail: string;
    }>;
  };
  body_preview: string;
}

const SAMPLE_DRAFT_TITLE =
  '성수동 브런치 카페 내돈내산 방문기! 주말 웨이팅 팁과 대표 메뉴 총정리';

const SAMPLE_DRAFT_BODY = `이번 주말에는 성수동 브런치 카페로 유명한 곳에 직접 다녀왔습니다. 성수역 3번 출구에서 도보로 5분 정도 걸리는 위치라 접근성이 무척 좋았고, 매장 앞 공간도 여유로워서 사진 찍기에도 좋았습니다.

많은 분들이 성수동 브런치 맛집을 찾으실 때 주말 웨이팅 시간을 가장 궁금해하시는데요. 저희는 오전 10시 30분쯤 도착해서 대기 없이 바로 창가 자리에 안내받을 수 있었습니다. 11시 30분이 넘어가니 웨이팅이 길어지므로 오픈 시간대에 맞춰 방문하시는 것을 추천합니다.

대표 메뉴인 프렌치토스트와 잠봉뵈르 플레이트를 주문했습니다. 바게트 식감이 겉은 바삭하고 속은 촉촉해서 브런치 메뉴로 손색이 없었고, 함께 주문한 아메리카노와도 궁합이 잘 맞았습니다.

참고로 요즘 다이어트 디톡스 주스나 지방분해에 특효라는 음료들도 많지만, 이곳의 착즙 주스는 신선한 과일 본연의 맛에 집중한 점이 인상적이었습니다. 최저가 수준은 아니지만 성수동 카페 물가를 고려하면 100%만족할 만한 브런치 구성이었습니다.

성수동 브런치 약속이나 주말 데이트 코스를 고민 중이시라면 한 번쯤 방문해 보시길 바랍니다. 이상 직접 결제하고 다녀온 내돈내산 후기였습니다!`;

export default function App() {
  const [activeTab, setActiveTab] = useState<'blog' | 'post' | 'exposure'>('blog');

  // 1. 블로그 기본 지표 진단 상태
  const [blogInput, setBlogInput] = useState('');
  const [blogFieldError, setBlogFieldError] = useState('');
  const [blogLoading, setBlogLoading] = useState(false);
  const [blogResult, setBlogResult] = useState<BlogDiagnosisResponse | null>(null);

  // 2. 개별 포스팅 정밀 분석 상태
  const [postMode, setPostMode] = useState<'url' | 'text'>('text');
  const [postUrl, setPostUrl] = useState('');
  const [postTargetKw, setPostTargetKw] = useState('');
  const [draftTitle, setDraftTitle] = useState(SAMPLE_DRAFT_TITLE);
  const [draftBody, setDraftBody] = useState(SAMPLE_DRAFT_BODY);
  const [draftImageCount, setDraftImageCount] = useState(8);
  const [postFieldError, setPostFieldError] = useState('');
  const [postLoading, setPostLoading] = useState(false);
  const [postResult, setPostResult] = useState<PostAnalysisResponse | null>(null);

  // 3. 포스팅 노출(색인/누락) 점검 상태
  const [expQuery, setExpQuery] = useState('');
  const [expBlogInput, setExpBlogInput] = useState('');
  const [expError, setExpError] = useState('');
  const [expLoading, setExpLoading] = useState(false);
  const [expResult, setExpResult] = useState<ExposureResult | null>(null);

  const runBlogDiagnosis = async (targetIdOrUrl: string) => {
    const trimmed = targetIdOrUrl.trim();
    if (!trimmed) {
      setBlogFieldError('네이버 블로그 아이디 또는 블로그 주소를 입력해 주세요.');
      return;
    }
    setBlogFieldError('');
    setBlogLoading(true);
    try {
      const resp = await fetch('/api/blog/diagnose', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ blog_input: trimmed }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        throw new Error(data.detail || '블로그 진단 요청에 실패했습니다.');
      }
      setBlogResult(data);
    } catch (err: any) {
      setBlogFieldError(err.message || '오류가 발생했습니다.');
    } finally {
      setBlogLoading(false);
    }
  };

  const handleBlogSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await runBlogDiagnosis(blogInput);
  };

  const runPostAnalysisFromUrl = async (urlToAnalyze: string, keywordOpt?: string) => {
    const trimmed = urlToAnalyze.trim();
    if (!trimmed) {
      setPostFieldError('분석할 네이버 블로그 포스팅 URL을 입력해 주세요.');
      return;
    }
    setPostFieldError('');
    setPostLoading(true);
    try {
      const resp = await fetch('/api/post/analyze-url', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          post_url: trimmed,
          target_keyword: keywordOpt?.trim() || null,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        throw new Error(data.detail || '포스팅 URL 분석에 실패했습니다.');
      }
      setPostResult(data);
    } catch (err: any) {
      setPostFieldError(err.message || '포스팅 분석 중 오류가 발생했습니다.');
    } finally {
      setPostLoading(false);
    }
  };

  const runPostAnalysisFromText = async () => {
    if (!draftBody.trim()) {
      setPostFieldError('분석할 본문 텍스트를 입력해 주세요.');
      return;
    }
    setPostFieldError('');
    setPostLoading(true);
    try {
      const resp = await fetch('/api/post/analyze-text', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: draftTitle,
          body: draftBody,
          image_count: Number(draftImageCount) || 0,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        throw new Error(data.detail || '원고 분석에 실패했습니다.');
      }
      setPostResult(data);
    } catch (err: any) {
      setPostFieldError(err.message || '원고 분석 중 오류가 발생했습니다.');
    } finally {
      setPostLoading(false);
    }
  };

  const handlePostSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (postMode === 'url') {
      await runPostAnalysisFromUrl(postUrl, postTargetKw);
    } else {
      await runPostAnalysisFromText();
    }
  };

  const handleExposureSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!expQuery.trim()) {
      setExpError('검색할 포스팅 제목이나 타겟 키워드를 입력해 주세요.');
      return;
    }
    setExpError('');
    setExpLoading(true);
    try {
      const resp = await fetch('/api/post/check-exposure', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: expQuery.trim(),
          blog_input: expBlogInput.trim() || null,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        throw new Error(data.detail || '노출 여부 조회에 실패했습니다.');
      }
      setExpResult(data);
    } catch (err: any) {
      setExpError(err.message || '노출 여부 조회 중 오류가 발생했습니다.');
    } finally {
      setExpLoading(false);
    }
  };

  const maxVisitor = blogResult?.visitor_trend?.length
    ? Math.max(...blogResult.visitor_trend.map((v) => v.count), 1)
    : 1;

  return (
    <div className="app-shell">
      {/* 상단 헤더 및 단계별 로드맵 */}
      <header className="top-header">
        <div className="brand-group">
          <span className="brand-badge" aria-hidden="true">
            B
          </span>
          <div>
            <h1 className="brand-title">BLAI Studio</h1>
            <p className="brand-subtitle">
              네이버 블로그 지수 진단 · 형태소/금칙어 정밀 분석 · 검색 노출(색인) 점검
            </p>
          </div>
        </div>

        <nav className="roadmap-bar" aria-label="구현 단계 로드맵">
          <span className="step-pill active" aria-current="step">
            <CheckCircle2 size={15} /> 1단계: 블로그·포스팅 진단/분석
          </span>
          <span className="step-pill">2단계: 키워드·순위 대량 추적</span>
          <span className="step-pill">3단계: AI 내 말투 글쓰기</span>
          <span className="step-pill">4단계: 크롬 확장 연동</span>
        </nav>
      </header>

      {/* 1단계 내 세부 기능 탭 */}
      <div className="nav-tabs" role="tablist" aria-label="1단계 세부 기능 선택">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'blog'}
          className={`nav-tab-btn ${activeTab === 'blog' ? 'selected' : ''}`}
          onClick={() => setActiveTab('blog')}
        >
          <BarChart3 size={18} />
          1-1. 블로그 기본 지표·지수 진단
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'post'}
          className={`nav-tab-btn ${activeTab === 'post' ? 'selected' : ''}`}
          onClick={() => setActiveTab('post')}
        >
          <FileText size={18} />
          1-2. 포스팅 형태소·금칙어 정밀 분석
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'exposure'}
          className={`nav-tab-btn ${activeTab === 'exposure' ? 'selected' : ''}`}
          onClick={() => setActiveTab('exposure')}
        >
          <FileSearch size={18} />
          1-3. 포스팅 노출(색인/누락) 점검
        </button>
      </div>

      {/* =========================================================
          TAB 1: 블로그 기본 지표 및 지수 진단
      ========================================================= */}
      {activeTab === 'blog' && (
        <main>
          <section className="panel-card">
            <form onSubmit={handleBlogSubmit} action="/api/blog/diagnose" method="POST" noValidate>
              <fieldset>
                <legend>블로그 기본 지표 및 활동성 진단</legend>
                <div className="form-row">
                  <div className="form-field-grow">
                    <label htmlFor="blog-id-input" className="field-label">
                      네이버 블로그 ID 또는 블로그 주소 (필수)
                    </label>
                    <input
                      id="blog-id-input"
                      name="blog_input"
                      type="text"
                      required
                      value={blogInput}
                      onChange={(e) => {
                        setBlogInput(e.target.value);
                        if (blogFieldError) setBlogFieldError('');
                      }}
                      onBlur={() => {
                        if (!blogInput.trim()) {
                          setBlogFieldError('진단할 블로그 ID 또는 URL을 입력해 주세요.');
                        }
                      }}
                      placeholder="예:naver_diary 또는 https://blog.naver.com/아이디"
                      autoCorrect="off"
                      autoCapitalize="off"
                      spellCheck={false}
                      enterKeyHint="search"
                      aria-describedby="blog-id-hint"
                    />
                    <span id="blog-id-hint" className="field-hint">
                      실제 운영 중인 네이버 블로그 ID를 입력하거나 우측 샘플 버튼으로 즉시 테스트해 보세요.
                    </span>
                    {blogFieldError && (
                      <span className="field-error" role="alert" aria-live="polite">
                        {blogFieldError}
                      </span>
                    )}
                  </div>

                  <div style={{ display: 'flex', gap: '0.625rem', flexWrap: 'wrap' }}>
                    <button type="submit" className="btn-primary" disabled={blogLoading}>
                      <Search size={18} />
                      {blogLoading ? '블로그 진단 중...' : '블로그 진단 시작'}
                    </button>
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => {
                        setBlogInput('demo');
                        runBlogDiagnosis('demo');
                      }}
                    >
                      <Sparkles size={16} />
                      데모 블로그로 보기
                    </button>
                  </div>
                </div>
              </fieldset>
            </form>
          </section>

          {blogResult && (
            <>
              {/* 블로그 종합 진단 요약 카드 */}
              <section className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">
                      <Activity size={20} color="#03c75a" />
                      {blogResult.blog_title}{' '}
                      <span style={{ fontWeight: 500, fontSize: '0.95rem', color: '#64748b' }}>
                        ({blogResult.blog_id})
                      </span>
                    </h2>
                    {blogResult.description && (
                      <p style={{ margin: '0.25rem 0 0', color: '#475569', fontSize: '0.9rem' }}>
                        {blogResult.description}
                      </p>
                    )}
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                    <span className="badge badge-pass" style={{ fontSize: '0.9rem', padding: '0.4rem 0.85rem' }}>
                      추정 등급: {blogResult.diagnosis.estimated_tier}
                    </span>
                    <span className="badge badge-warn" style={{ fontSize: '0.9rem', padding: '0.4rem 0.85rem' }}>
                      종합 점수: {blogResult.diagnosis.health_score} / 100점
                    </span>
                  </div>
                </div>

                {blogResult.fallback_reason && (
                  <p
                    style={{
                      padding: '0.75rem 1rem',
                      background: '#fef3c7',
                      color: '#92400e',
                      borderRadius: '8px',
                      fontSize: '0.875rem',
                      marginBlockEnd: '1rem',
                    }}
                  >
                    안내: {blogResult.fallback_reason}
                  </p>
                )}

                {/* Subgrid 기반 6대 핵심 지표 */}
                <div className="metric-grid">
                  <div className="metric-card">
                    <div className="metric-label">
                      <span>일평균 방문자 (최근 5일)</span>
                      <TrendingUp size={16} color="#03c75a" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {blogResult.metrics.avg_daily_visitors.toLocaleString()}명
                      </div>
                      <div className="metric-sub">
                        최고 {blogResult.metrics.max_daily_visitors.toLocaleString()}명 / 최저{' '}
                        {blogResult.metrics.min_daily_visitors.toLocaleString()}명
                      </div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>오늘(최근일) 방문자</span>
                      <Activity size={16} color="#0b57d0" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {blogResult.metrics.today_visitors.toLocaleString()}명
                      </div>
                      <div className="metric-sub">
                        누적 방문자:{' '}
                        {blogResult.metrics.total_visitors
                          ? `${blogResult.metrics.total_visitors.toLocaleString()}명`
                          : '집계됨'}
                      </div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>전체 공개 게시글 수</span>
                      <FileText size={16} color="#475569" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {blogResult.metrics.total_posts.toLocaleString()}개
                      </div>
                      <div className="metric-sub">주력 분야: {blogResult.category_topic}</div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>평균 포스팅 발행 주기</span>
                      <BarChart3 size={16} color="#03c75a" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {blogResult.metrics.avg_posting_interval_days > 0
                          ? `${blogResult.metrics.avg_posting_interval_days}일`
                          : '-'}
                      </div>
                      <div className="metric-sub">
                        최근 7일 {blogResult.metrics.recent_7d_posts}건 / 30일{' '}
                        {blogResult.metrics.recent_30d_posts}건
                      </div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>최근 포스트 검색 색인율</span>
                      <CheckCircle2 size={16} color="#166534" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">{blogResult.diagnosis.index_health}</div>
                      <div className="metric-sub">제목 검색 기준 노출 정상 여부</div>
                    </div>
                  </div>
                </div>

                {/* 일별 방문자 추이 바 차트 & 진단 코멘트 */}
                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
                    gap: '1.25rem',
                  }}
                >
                  <div>
                    <h3 style={{ margin: '0 0 0.625rem', fontSize: '0.95rem' }}>
                      최근 5일 방문자 추이 (NVisitorgp4Ajax 기준)
                    </h3>
                    <div className="visitor-bars">
                      {blogResult.visitor_trend.map((v) => {
                        const heightPct = Math.max(12, Math.round((v.count / maxVisitor) * 100));
                        return (
                          <div key={v.date} className="visitor-bar-col">
                            <span style={{ fontSize: '0.78rem', fontWeight: 700 }}>
                              {v.count.toLocaleString()}
                            </span>
                            <div
                              className="visitor-bar-fill"
                              style={{ blockSize: `${heightPct}%` }}
                              title={`${v.date}: ${v.count.toLocaleString()}명`}
                            />
                            <span style={{ fontSize: '0.75rem', color: '#64748b' }}>
                              {v.date.slice(5)}
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  <div>
                    <h3 style={{ margin: '0 0 0.625rem', fontSize: '0.95rem' }}>
                      맞춤형 블로그 성장 진단 코멘트
                    </h3>
                    <ul
                      style={{
                        margin: 0,
                        paddingInlineStart: '1.25rem',
                        background: '#f8fafc',
                        border: '1px solid #e2e8f0',
                        borderRadius: '10px',
                        paddingBlock: '0.875rem',
                        paddingInlineEnd: '1rem',
                      }}
                    >
                      {blogResult.diagnosis.recommendations.map((rec, i) => (
                        <li
                          key={i}
                          style={{ marginBlockEnd: '0.5rem', fontSize: '0.9rem', color: '#334155' }}
                        >
                          {rec}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </section>

              {/* 최근 발행 포스팅 및 노출 상태 반응형 테이블 */}
              <section className="panel-card">
                <div className="panel-header">
                  <h2 className="panel-title">최근 발행 포스팅 & 네이버 검색 노출(색인) 점검</h2>
                </div>
                <div
                  tabIndex={0}
                  role="region"
                  aria-labelledby="recent-posts-caption"
                  className="table-wrapper"
                >
                  <table
                    style={
                      {
                        '--label-2': '"카테고리"',
                        '--label-3': '"발행일시"',
                        '--label-4': '"검색 색인 상태"',
                        '--label-5': '"정밀 분석"',
                      } as React.CSSProperties
                    }
                  >
                    <caption id="recent-posts-caption">
                      최근 발행된 블로그 포스팅 목록 및 제목 검색 시 노출 여부 (상위 5개 자동 점검)
                    </caption>
                    <thead>
                      <tr>
                        <th>포스팅 제목</th>
                        <th>카테고리</th>
                        <th>발행일시</th>
                        <th>검색 색인 상태</th>
                        <th>정밀 분석</th>
                      </tr>
                    </thead>
                    <tbody>
                      {blogResult.recent_posts.map((post, idx) => (
                        <tr key={post.log_no || idx}>
                          <th>
                            <a
                              href={post.link}
                              target="_blank"
                              rel="noreferrer"
                              style={{
                                color: '#0f172a',
                                textDecoration: 'none',
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: '0.35rem',
                              }}
                            >
                              {post.title} <ExternalLink size={14} color="#64748b" />
                            </a>
                          </th>
                          <td>{post.category}</td>
                          <td>{post.published_at}</td>
                          <td>
                            {post.is_indexed === true && (
                              <span className="badge badge-pass">
                                <CheckCircle2 size={13} /> {post.exposure_status}
                              </span>
                            )}
                            {post.is_indexed === false && (
                              <span className="badge badge-fail">
                                <AlertTriangle size={13} /> {post.exposure_status}
                              </span>
                            )}
                            {post.is_indexed === null && (
                              <span className="badge badge-warn">{post.exposure_status}</span>
                            )}
                          </td>
                          <td>
                            <button
                              type="button"
                              className="btn-secondary"
                              style={{ minBlockSize: '36px', padding: '0.35rem 0.75rem', fontSize: '0.825rem' }}
                              onClick={() => {
                                setActiveTab('post');
                                setPostMode('url');
                                setPostUrl(post.link);
                                runPostAnalysisFromUrl(post.link);
                              }}
                            >
                              이 글 분석하기
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </>
          )}
        </main>
      )}

      {/* =========================================================
          TAB 2: 개별 포스팅 정밀 분석 & 금칙어/형태소 필터링
      ========================================================= */}
      {activeTab === 'post' && (
        <main>
          <section className="panel-card">
            <form onSubmit={handlePostSubmit} action="/api/post/analyze" method="POST" noValidate>
              <fieldset>
                <legend>포스팅 원고 / URL 정밀 분석 방식 선택</legend>

                {/* 5개 이하 단일 선택이므로 Radio Button 노출 (forms 가이드 준수) */}
                <div className="radio-group" role="radiogroup" aria-label="분석 방식 선택">
                  <label className="radio-option">
                    <input
                      type="radio"
                      name="post_mode"
                      value="text"
                      checked={postMode === 'text'}
                      onChange={() => {
                        setPostMode('text');
                        setPostFieldError('');
                      }}
                    />
                    발행 전 원고 텍스트 직접 점검 (에디터 모드)
                  </label>
                  <label className="radio-option">
                    <input
                      type="radio"
                      name="post_mode"
                      value="url"
                      checked={postMode === 'url'}
                      onChange={() => {
                        setPostMode('url');
                        setPostFieldError('');
                      }}
                    />
                    발행된 네이버 블로그 포스팅 URL 분석
                  </label>
                </div>

                {postMode === 'url' ? (
                  <div className="form-row">
                    <div className="form-field-grow">
                      <label htmlFor="post-url-input" className="field-label">
                        네이버 블로그 포스팅 URL (필수)
                      </label>
                      <input
                        id="post-url-input"
                        name="post_url"
                        type="url"
                        required
                        value={postUrl}
                        onChange={(e) => {
                          setPostUrl(e.target.value);
                          if (postFieldError) setPostFieldError('');
                        }}
                        onBlur={() => {
                          if (!postUrl.trim()) {
                            setPostFieldError('포스팅 URL을 입력해 주세요.');
                          }
                        }}
                        placeholder="https://blog.naver.com/아이디/223..."
                        autoCorrect="off"
                        autoCapitalize="off"
                        spellCheck={false}
                      />
                    </div>
                    <div style={{ flex: '0 1 260px', minInlineSize: 0 }}>
                      <label htmlFor="post-kw-input" className="field-label">
                        타겟 키워드 순위 동시 점검 (선택)
                      </label>
                      <input
                        id="post-kw-input"
                        name="target_keyword"
                        type="text"
                        value={postTargetKw}
                        onChange={(e) => setPostTargetKw(e.target.value)}
                        placeholder="예: 성수동 브런치 카페"
                        autoCorrect="off"
                        autoCapitalize="off"
                        spellCheck={false}
                      />
                    </div>
                    <button type="submit" className="btn-primary" disabled={postLoading}>
                      <Search size={18} />
                      {postLoading ? '포스팅 분석 중...' : 'URL 정밀 분석'}
                    </button>
                  </div>
                ) : (
                  <div>
                    <div className="form-row" style={{ marginBlockEnd: '1rem' }}>
                      <div className="form-field-grow">
                        <label htmlFor="draft-title-input" className="field-label">
                          포스팅 제목
                        </label>
                        <input
                          id="draft-title-input"
                          name="title"
                          type="text"
                          value={draftTitle}
                          onChange={(e) => setDraftTitle(e.target.value)}
                          placeholder="포스팅 제목을 입력하세요 (핵심 키워드가 앞쪽에 배치될수록 유리합니다)"
                        />
                      </div>
                      <div style={{ flex: '0 1 180px' }}>
                        <label htmlFor="draft-img-count" className="field-label">
                          첨부 예정 사진 수
                        </label>
                        <input
                          id="draft-img-count"
                          name="image_count"
                          type="text"
                          inputMode="numeric"
                          value={draftImageCount}
                          onChange={(e) =>
                            setDraftImageCount(Number(e.target.value.replace(/\D/g, '')) || 0)
                          }
                        />
                      </div>
                    </div>

                    <div className="form-group">
                      <label htmlFor="draft-body-textarea" className="field-label">
                        포스팅 본문 원고 (필수)
                      </label>
                      <textarea
                        id="draft-body-textarea"
                        name="body"
                        required
                        value={draftBody}
                        onChange={(e) => {
                          setDraftBody(e.target.value);
                          if (postFieldError) setPostFieldError('');
                        }}
                        placeholder="블로그에 발행할 원고 본문을 붙여넣으세요. 글자 수, Kiwi 한국어 형태소 밀도, 금칙어·심의 주의어를 즉시 검사합니다."
                      />
                    </div>

                    <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
                      <button type="submit" className="btn-primary" disabled={postLoading}>
                        <Sparkles size={18} />
                        {postLoading ? '형태소·금칙어 분석 중...' : '원고 정밀 진단 실행'}
                      </button>
                      <button
                        type="button"
                        className="btn-secondary"
                        onClick={() => {
                          setDraftTitle(SAMPLE_DRAFT_TITLE);
                          setDraftBody(SAMPLE_DRAFT_BODY);
                          setDraftImageCount(8);
                        }}
                      >
                        샘플 원고 복원
                      </button>
                    </div>
                  </div>
                )}

                {postFieldError && (
                  <span className="field-error" role="alert" aria-live="polite">
                    {postFieldError}
                  </span>
                )}
              </fieldset>
            </form>
          </section>

          {postResult && (
            <>
              {/* 포스팅 종합 최적화 점수 및 핵심 체크리스트 */}
              <section className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">
                      포스팅 진단 결과: {postResult.post_info.title}
                    </h2>
                    <span style={{ fontSize: '0.85rem', color: '#64748b' }}>
                      형태소 엔진: {postResult.morphemes.engine} | 분량 판정:{' '}
                      {postResult.morphemes.length_grade}
                    </span>
                  </div>
                  <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <span className="badge badge-pass" style={{ fontSize: '0.95rem', padding: '0.45rem 0.9rem' }}>
                      포스팅 최적화 점수: {postResult.seo_evaluation.total_score} / 100점
                    </span>
                    <span
                      className={`badge ${
                        postResult.forbidden.risk_level === 'safe'
                          ? 'badge-pass'
                          : postResult.forbidden.risk_level === 'warning'
                          ? 'badge-warn'
                          : 'badge-fail'
                      }`}
                      style={{ fontSize: '0.95rem', padding: '0.45rem 0.9rem' }}
                    >
                      금칙어 안전도: {postResult.forbidden.risk_score}점 (검출{' '}
                      {postResult.forbidden.total_occurrences}건)
                    </span>
                  </div>
                </div>

                {/* 5대 정밀 수치 카드 (Subgrid) */}
                <div className="metric-grid">
                  <div className="metric-card">
                    <div className="metric-label">
                      <span>공백 제외 글자 수</span>
                      <FileText size={16} color="#03c75a" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {postResult.morphemes.char_without_spaces.toLocaleString()}자
                      </div>
                      <div className="metric-sub">
                        공백 포함 {postResult.morphemes.char_with_spaces.toLocaleString()}자
                      </div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>어절 / 문단 / 읽기 시간</span>
                      <Activity size={16} color="#0b57d0" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {postResult.morphemes.word_count.toLocaleString()}어절
                      </div>
                      <div className="metric-sub">
                        {postResult.morphemes.paragraph_count}문단 · 약{' '}
                        {Math.ceil(postResult.morphemes.reading_time_sec / 60)}분 소요
                      </div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>본문 미디어 구성</span>
                      <BarChart3 size={16} color="#03c75a" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        사진 {postResult.structure.image_count}장
                      </div>
                      <div className="metric-sub">
                        스티커 {postResult.structure.sticker_count} · 동영상{' '}
                        {postResult.structure.video_count} · 링크 {postResult.structure.link_count}
                      </div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>추출된 고유 명사 수</span>
                      <Sparkles size={16} color="#0b57d0" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {postResult.morphemes.total_unique_nouns}종
                      </div>
                      <div className="metric-sub">
                        제목 일치 상위 키워드:{' '}
                        {postResult.morphemes.title_matched_top5.join(', ') || '없음'}
                      </div>
                    </div>
                  </div>
                </div>

                {/* SEO & 품질 점검 체크리스트 */}
                <h3 style={{ margin: '0 0 0.75rem', fontSize: '1rem' }}>
                  네이버 상위노출 품질 체크리스트
                </h3>
                <div className="checklist-grid">
                  {postResult.seo_evaluation.checklist.map((item, idx) => (
                    <div key={idx} className="checklist-item">
                      {item.status === 'pass' && (
                        <CheckCircle2 size={20} color="#166534" style={{ flexShrink: 0 }} />
                      )}
                      {item.status === 'warn' && (
                        <AlertTriangle size={20} color="#92400e" style={{ flexShrink: 0 }} />
                      )}
                      {item.status === 'fail' && (
                        <XCircle size={20} color="#991b1b" style={{ flexShrink: 0 }} />
                      )}
                      <div>
                        <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>{item.label}</div>
                        <div style={{ fontSize: '0.825rem', color: '#475569' }}>{item.detail}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </section>

              {/* 금칙어·심의 주의어 필터링 상세 섹션 */}
              <section className="panel-card">
                <div className="panel-header">
                  <h2 className="panel-title">
                    <ShieldAlert size={20} color="#dc2626" />
                    금칙어 · 의료/금융/상업성 심의 주의어 · 비속어 검사
                  </h2>
                  {postResult.forbidden.sponsorship_detected.length > 0 && (
                    <span className="badge badge-pass">
                      협찬/내돈내산 표기 감지: {postResult.forbidden.sponsorship_detected.join(', ')}
                    </span>
                  )}
                </div>

                {postResult.forbidden.findings.length === 0 ? (
                  <p
                    style={{
                      margin: 0,
                      padding: '1rem',
                      background: '#dcfce7',
                      color: '#166534',
                      borderRadius: '10px',
                      fontWeight: 600,
                    }}
                  >
                    검출된 금칙어나 상업성/심의 주의어가 없습니다. 안심하고 발행하셔도 좋습니다!
                  </p>
                ) : (
                  <div
                    tabIndex={0}
                    role="region"
                    aria-labelledby="forbidden-words-caption"
                    className="table-wrapper"
                  >
                    <table
                      style={
                        {
                          '--label-2': '"분류"',
                          '--label-3': '"위험도"',
                          '--label-4': '"출현 횟수"',
                          '--label-5': '"권장 대체 표현"',
                          '--label-6': '"발견된 문맥"',
                        } as React.CSSProperties
                      }
                    >
                      <caption id="forbidden-words-caption">
                        본문에서 감지된 저품질·심의 주의 단어 및 대체어 가이드
                      </caption>
                      <thead>
                        <tr>
                          <th>검출 단어</th>
                          <th>분류</th>
                          <th>위험도</th>
                          <th>출현 횟수</th>
                          <th>권장 대체 표현</th>
                          <th>발견된 문맥</th>
                        </tr>
                      </thead>
                      <tbody>
                        {postResult.forbidden.findings.map((f) => (
                          <tr key={f.word}>
                            <th style={{ color: '#991b1b' }}>{f.word}</th>
                            <td>{f.category_label}</td>
                            <td>
                              <span
                                className={`badge ${
                                  f.severity === 'high' ? 'badge-fail' : 'badge-warn'
                                }`}
                              >
                                {f.severity === 'high' ? '고위험 (수정 필수)' : '주의 (과다 반복 지양)'}
                              </span>
                            </td>
                            <td>{f.count}회</td>
                            <td style={{ fontWeight: 600, color: '#065f46' }}>{f.suggestion}</td>
                            <td style={{ fontSize: '0.825rem', color: '#475569' }}>
                              {f.snippets.join(' / ')}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>

              {/* 한국어 형태소 & 키워드 빈도 분석 테이블 */}
              <section className="panel-card">
                <div className="panel-header">
                  <h2 className="panel-title">
                    한국어 형태소(명사) 빈도 및 키워드 밀도 분석 (상위 25개)
                  </h2>
                </div>

                {postResult.morphemes.top_verbs.length > 0 && (
                  <div style={{ marginBlockEnd: '1rem' }}>
                    <span
                      style={{
                        display: 'block',
                        fontSize: '0.85rem',
                        fontWeight: 700,
                        color: '#475569',
                        marginBlockEnd: '0.5rem',
                      }}
                    >
                      주요 서술어(동사·형용사) 분포:
                    </span>
                    <div className="tag-list">
                      {postResult.morphemes.top_verbs.map((v) => (
                        <span key={v.word} className="tag-chip">
                          {v.word} <strong>{v.count}회</strong>
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                <div
                  tabIndex={0}
                  role="region"
                  aria-labelledby="morpheme-table-caption"
                  className="table-wrapper"
                >
                  <table
                    style={
                      {
                        '--label-2': '"출현 빈도"',
                        '--label-3': '"명사 내 비중"',
                        '--label-4': '"1,000자당 빈도"',
                        '--label-5': '"제목/첫문단 포함"',
                        '--label-6': '"밀도 진단"',
                      } as React.CSSProperties
                    }
                  >
                    <caption id="morpheme-table-caption">
                      본문 내 핵심 명사 형태소 출현 빈도 및 제목·첫 문단 배치 여부
                    </caption>
                    <thead>
                      <tr>
                        <th>순위 · 키워드</th>
                        <th>출현 빈도</th>
                        <th>명사 내 비중</th>
                        <th>1,000자당 빈도</th>
                        <th>제목 / 첫문단 포함</th>
                        <th>밀도 진단</th>
                      </tr>
                    </thead>
                    <tbody>
                      {postResult.morphemes.top_keywords.map((kw) => (
                        <tr key={kw.keyword}>
                          <th>
                            #{kw.rank} {kw.keyword}
                          </th>
                          <td>
                            <strong>{kw.count}회</strong>
                          </td>
                          <td>{kw.density_pct}%</td>
                          <td>{kw.per_1000_chars}회</td>
                          <td>
                            <span
                              className={`badge ${kw.in_title ? 'badge-pass' : 'badge-warn'}`}
                              style={{ marginInlineEnd: '0.35rem' }}
                            >
                              제목 {kw.in_title ? '포함' : '미포함'}
                            </span>
                            <span
                              className={`badge ${
                                kw.in_first_paragraph ? 'badge-pass' : 'badge-warn'
                              }`}
                            >
                              첫문단 {kw.in_first_paragraph ? '포함' : '미포함'}
                            </span>
                          </td>
                          <td>
                            {kw.status === 'optimal' && (
                              <span className="badge badge-pass">적정 반복 (3~12회)</span>
                            )}
                            {kw.status === 'normal' && (
                              <span className="badge" style={{ background: '#e2e8f0', color: '#334155' }}>
                                일반 빈도
                              </span>
                            )}
                            {kw.status === 'warning' && (
                              <span className="badge badge-fail">과다 반복 주의</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </>
          )}
        </main>
      )}

      {/* =========================================================
          TAB 3: 포스팅 노출(색인/누락) 여부 단독 점검
      ========================================================= */}
      {activeTab === 'exposure' && (
        <main>
          <section className="panel-card">
            <form onSubmit={handleExposureSubmit} action="/api/post/check-exposure" method="POST" noValidate>
              <fieldset>
                <legend>네이버 검색 노출(색인/누락) 및 키워드 순위 점검</legend>
                <div className="form-row">
                  <div className="form-field-grow">
                    <label htmlFor="exp-query-input" className="field-label">
                      점검할 포스팅 제목 또는 타겟 키워드 (필수)
                    </label>
                    <input
                      id="exp-query-input"
                      name="query"
                      type="text"
                      required
                      value={expQuery}
                      onChange={(e) => {
                        setExpQuery(e.target.value);
                        if (expError) setExpError('');
                      }}
                      placeholder="예: 맥북 프로 M4 실사용 후기"
                      autoCorrect="off"
                      autoCapitalize="off"
                      spellCheck={false}
                    />
                  </div>
                  <div style={{ flex: '0 1 300px', minInlineSize: 0 }}>
                    <label htmlFor="exp-blog-input" className="field-label">
                      내 블로그 ID 또는 포스팅 URL (선택)
                    </label>
                    <input
                      id="exp-blog-input"
                      name="blog_input"
                      type="text"
                      value={expBlogInput}
                      onChange={(e) => setExpBlogInput(e.target.value)}
                      placeholder="예: my_blog_id"
                      autoCorrect="off"
                      autoCapitalize="off"
                      spellCheck={false}
                    />
                  </div>
                  <button type="submit" className="btn-primary" disabled={expLoading}>
                    <FileSearch size={18} />
                    {expLoading ? '네이버 검색 확인 중...' : '노출 여부 점검'}
                  </button>
                </div>
                {expError && (
                  <span className="field-error" role="alert" aria-live="polite">
                    {expError}
                  </span>
                )}
              </fieldset>
            </form>
          </section>

          {expResult && (
            <section className="panel-card">
              <div className="panel-header">
                <h2 className="panel-title">
                  &lsquo;{expResult.query}&rsquo; 네이버 블로그 탭 검색 결과
                </h2>
                <span
                  className={`badge ${expResult.is_indexed ? 'badge-pass' : 'badge-warn'}`}
                  style={{ fontSize: '0.95rem', padding: '0.45rem 0.9rem' }}
                >
                  {expResult.status_label}
                </span>
              </div>

              {expResult.top_competitors && expResult.top_competitors.length > 0 && (
                <div
                  tabIndex={0}
                  role="region"
                  aria-labelledby="competitors-caption"
                  className="table-wrapper"
                >
                  <table
                    style={
                      {
                        '--label-2': '"블로그 ID"',
                        '--label-3': '"포스팅 번호(logNo)"',
                        '--label-4': '"포스팅 이동"',
                      } as React.CSSProperties
                    }
                  >
                    <caption id="competitors-caption">
                      현재 해당 검색어로 상위 노출 중인 블로그 포스트 (상위 5개)
                    </caption>
                    <thead>
                      <tr>
                        <th>노출 순위</th>
                        <th>블로그 ID</th>
                        <th>포스팅 번호(logNo)</th>
                        <th>포스팅 이동</th>
                      </tr>
                    </thead>
                    <tbody>
                      {expResult.top_competitors.map((comp) => (
                        <tr key={comp.url}>
                          <th>{comp.rank}위</th>
                          <td>{comp.blog_id}</td>
                          <td>{comp.log_no}</td>
                          <td>
                            <a
                              href={comp.url}
                              target="_blank"
                              rel="noreferrer"
                              style={{
                                color: '#0b57d0',
                                fontWeight: 600,
                                textDecoration: 'none',
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: '0.3rem',
                              }}
                            >
                              원문 보기 <ExternalLink size={14} />
                            </a>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}
        </main>
      )}
    </div>
  );
}
