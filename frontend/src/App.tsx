import { SuitePanels } from './SuitePanels';
import React, { useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ClipboardCopy,
  Compass,
  Download,
  ExternalLink,
  FileSearch,
  FileText,
  ImagePlus,
  KeyRound,
  ListOrdered,
  PenTool,
  PlusCircle,
  Search,
  ShieldAlert,
  Sparkles,
  Trash2,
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

interface KeywordMetricRow {
  keyword: string;
  pc_search: number;
  mobile_search: number;
  total_search: number;
  mobile_ratio_pct: number;
  blog_doc_count: number;
  saturation_ratio: number;
  in_autocomplete: boolean;
  opportunity_score: number;
  grade: string;
  badge_type: 'pass' | 'warn' | 'fail';
  recommended_tier: string;
}

interface KeywordStrategyResponse {
  seed_keyword: string;
  data_source: string;
  autocomplete_keywords: string[];
  smartblock_sections: string[];
  related_keywords: string[];
  seed_summary: KeywordMetricRow;
  golden_picks: KeywordMetricRow[];
  keyword_table: KeywordMetricRow[];
}

interface BulkRankItem {
  keyword: string;
  is_exposed: boolean;
  main_search_rank: number | null;
  blog_tab_rank: number | null;
  status_badge: 'pass' | 'warn' | 'fail';
  status_text: string;
  matched_post_title: string | null;
  matched_post_url: string | null;
  top1_blog_id: string | null;
  top1_url: string | null;
}

interface BulkRankResponse {
  blog_id: string;
  summary: {
    total_keywords: number;
    exposed_count: number;
    top3_count: number;
    page1_count: number;
    page1_rate_pct: number;
    avg_exposed_rank: number | null;
  };
  results: BulkRankItem[];
}

interface StyleProfile {
  source: string;
  source_url: string | null;
  source_title: string;
  detected_tone: string;
  dominant_preset: string;
  avg_sentence_length: number;
  paragraph_count: number;
  opening_habit: string;
  closing_habit: string;
  sample_excerpt: string;
}

interface UploadedPhotoItem {
  id: string;
  name: string;
  data: string;
  mime_type: string;
  note: string;
}

interface AiWriterResponse {
  style_profile: StyleProfile;
  draft: {
    engine: string;
    suggested_titles: string[];
    title: string;
    body: string;
    hashtags: string[];
  };
  verification: {
    morphemes: PostAnalysisResponse['morphemes'];
    forbidden: PostAnalysisResponse['forbidden'];
    seo_evaluation: PostAnalysisResponse['seo_evaluation'];
    image_count: number;
  };
}

interface PumasiParticipantRow {
  participant: string;
  completed_posts: number;
  missing_posts: number;
  sincere_posts: number;
  short_posts: number;
  avg_char_count: number;
  latest_comment: string;
  status: 'pass' | 'warn' | 'fail';
  status_label: string;
}

interface PumasiPostReport {
  post_url: string;
  blog_id: string;
  log_no: string;
  is_demo: boolean;
  total_comments: number;
  sincere_comments: number;
  short_comments: number;
  comments: Array<{
    comment_no: string;
    author_id: string;
    nickname: string;
    contents: string;
    char_count: number;
    is_secret: boolean;
    registered_at: string;
  }>;
}

interface PumasiCheckResponse {
  min_char_length: number;
  summary: {
    total_posts_checked: number;
    total_comments_collected: number;
    sincere_comments_count: number;
    short_comments_count: number;
    total_participants: number;
    fully_completed_participants: number;
  };
  participant_matrix: PumasiParticipantRow[];
  posts_report: PumasiPostReport[];
}

const SAMPLE_PUMASI_URLS = [
  'https://blog.naver.com/lifenknow/224469649938',
  'https://blog.naver.com/lifenknow/224464057776',
].join('\n');

const SAMPLE_PUMASI_MEMBERS = [
  'tech_lover99',
  'seoul_foodie',
  'daily_sunny',
  'camper_jay',
  'absent_blogger',
].join('\n');

const SAMPLE_DRAFT_TITLE =
  '성수동 브런치 카페 내돈내산 방문기! 주말 웨이팅 팁과 대표 메뉴 총정리';

const SAMPLE_DRAFT_BODY = `이번 주말에는 성수동 브런치 카페로 유명한 곳에 직접 다녀왔습니다. 성수역 3번 출구에서 도보로 5분 정도 걸리는 위치라 접근성이 무척 좋았고, 매장 앞 공간도 여유로워서 사진 찍기에도 좋았습니다.

많은 분들이 성수동 브런치 맛집을 찾으실 때 주말 웨이팅 시간을 가장 궁금해하시는데요. 저희는 오전 10시 30분쯤 도착해서 대기 없이 바로 창가 자리에 안내받을 수 있었습니다. 11시 30분이 넘어가니 웨이팅이 길어지므로 오픈 시간대에 맞춰 방문하시는 것을 추천합니다.

대표 메뉴인 프렌치토스트와 잠봉뵈르 플레이트를 주문했습니다. 바게트 식감이 겉은 바삭하고 속은 촉촉해서 브런치 메뉴로 손색이 없었고, 함께 주문한 아메리카노와도 궁합이 잘 맞았습니다.

참고로 요즘 다이어트 디톡스 주스나 지방분해에 특효라는 음료들도 많지만, 이곳의 착즙 주스는 신선한 과일 본연의 맛에 집중한 점이 인상적이었습니다. 최저가 수준은 아니지만 성수동 카페 물가를 고려하면 100%만족할 만한 브런치 구성이었습니다.

성수동 브런치 약속이나 주말 데이트 코스를 고민 중이시라면 한 번쯤 방문해 보시길 바랍니다. 이상 직접 결제하고 다녀온 내돈내산 후기였습니다!`;

const SAMPLE_BULK_KEYWORDS = [
  '성수동 브런치 카페',
  '성수동 브런치 내돈내산',
  '맥북 프로 M4 후기',
  '맥북 프로 M4 개발자 세팅',
  '네이버 블로그 형태소 분석',
  '블로그 상위노출 키워드 선정',
  '성수역 데이트 코스 추천',
  '직장인 부업 블로그 루틴',
].join('\n');

const API_BASE = 'http://127.0.0.1:8010';

async function apiPost<T = any>(
  path: string,
  payload: unknown,
  fallbackError: string,
): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  } catch {
    throw new Error(
      `백엔드 서버(${API_BASE})에 연결할 수 없습니다. 서버가 실행 중인지 확인해 주세요.`,
    );
  }

  const rawText = await resp.text();
  let data: any = null;
  if (rawText) {
    try {
      data = JSON.parse(rawText);
    } catch {
      throw new Error(
        `서버 응답 파싱에 실패했습니다 (HTTP ${resp.status}). 잠시 후 다시 시도해 주세요.`,
      );
    }
  }

  if (!resp.ok) {
    throw new Error(data?.detail || fallbackError);
  }
  return data as T;
}

export default function App() {
  const [activeTab, setActiveTab] = useState<string>('blog-ranking');

  // 1. 블로그 기본 지표 진단 상태
  const [blogInput, setBlogInput] = useState('lifenknow');
  const [blogFieldError, setBlogFieldError] = useState('');
  const [blogLoading, setBlogLoading] = useState(false);
  const [blogResult, setBlogResult] = useState<BlogDiagnosisResponse | null>(null);

  // 2. 개별 포스팅 정밀 분석 상태
  const [postMode, setPostMode] = useState<'url' | 'text'>('text');
  const [postUrl, setPostUrl] = useState('https://blog.naver.com/lifenknow/224469649938');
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

  // 4. [Step 2] 키워드 정밀 분석 & 황금 키워드 발굴 상태
  const [seedKeyword, setSeedKeyword] = useState('성수동 브런치');
  const [showApiConfig, setShowApiConfig] = useState(false);
  const [adApiKey, setAdApiKey] = useState('');
  const [adSecretKey, setAdSecretKey] = useState('');
  const [adCustomerId, setAdCustomerId] = useState('');
  const [naverClientId, setNaverClientId] = useState('');
  const [naverClientSecret, setNaverClientSecret] = useState('');
  const [kwError, setKwError] = useState('');
  const [kwLoading, setKwLoading] = useState(false);
  const [kwResult, setKwResult] = useState<KeywordStrategyResponse | null>(null);

  // 5. [Step 2] 노출 순위 대량 추적 상태
  const [bulkBlogId, setBulkBlogId] = useState('lifenknow');
  const [bulkKeywordsText, setBulkKeywordsText] = useState(SAMPLE_BULK_KEYWORDS);
  const [bulkError, setBulkError] = useState('');
  const [bulkLoading, setBulkLoading] = useState(false);
  const [bulkResult, setBulkResult] = useState<BulkRankResponse | null>(null);

  // 6. [Step 3] AI 블로그 글쓰기 상태
  const [aiTargetKw, setAiTargetKw] = useState('성수동 브런치 카페');
  const [aiSubKws, setAiSubKws] = useState('성수역 맛집, 주말 웨이팅 팁');
  const [aiTopicSummary, setAiTopicSummary] = useState('주말 오픈런으로 다녀온 성수동 브런치 카페 내돈내산 후기');
  const [aiKeyPoints, setAiKeyPoints] = useState(
    '- 위치: 성수역 3번 출구 도보 5분 거리\n- 대표 메뉴: 프렌치토스트(16,000원), 잠봉뵈르 플레이트(18,500원)\n- 주말 웨이팅: 오전 10시 30분 이전 방문 시 대기 없이 입장 가능\n- 총평: 채광이 좋아 사진이 잘 나오고 빵 식감이 훌륭함',
  );
  const [aiTonePreset, setAiTonePreset] = useState('friendly_neighbor');
  const [aiStyleUrl, setAiStyleUrl] = useState('');
  const [aiSponsorship, setAiSponsorship] = useState('내돈내산');
  const [aiGeminiKey, setAiGeminiKey] = useState('');
  const [aiPhotos, setAiPhotos] = useState<UploadedPhotoItem[]>([]);
  const [aiStylePreview, setAiStylePreview] = useState<StyleProfile | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState('');
  const [aiResult, setAiResult] = useState<AiWriterResponse | null>(null);
  const [editableAiTitle, setEditableAiTitle] = useState('');
  const [editableAiBody, setEditableAiBody] = useState('');
  const [copyToast, setCopyToast] = useState('');

  // 7. [Step 5] 블로그 품앗이 댓글 현황 점검 상태
  const [pumasiUrls, setPumasiUrls] = useState(SAMPLE_PUMASI_URLS);
  const [pumasiMembers, setPumasiMembers] = useState(SAMPLE_PUMASI_MEMBERS);
  const [pumasiMinChars, setPumasiMinChars] = useState(15);
  const [pumasiLoading, setPumasiLoading] = useState(false);
  const [pumasiError, setPumasiError] = useState('');
  const [pumasiResult, setPumasiResult] = useState<PumasiCheckResponse | null>(null);

  const runPumasiCheck = async (urlsText: string, membersText: string, minLen: number) => {
    const urlLines = urlsText
      .split(/[\n,]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    const memberLines = membersText
      .split(/[\n,]+/)
      .map((s) => s.trim())
      .filter(Boolean);

    if (urlLines.length === 0) {
      setPumasiError('댓글을 집계할 블로그 포스팅 URL을 1개 이상 입력해 주세요.');
      return;
    }
    setPumasiError('');
    setPumasiLoading(true);
    try {
      const data = await apiPost<PumasiCheckResponse>(
        '/api/pumasi/check',
        {
          post_urls: urlLines,
          participants: memberLines,
          min_char_length: Number(minLen) || 15,
        },
        '품앗이 댓글 현황 조회에 실패했습니다.',
      );
      setPumasiResult(data);
    } catch (err: any) {
      setPumasiError(err.message || '품앗이 댓글 점검 중 오류가 발생했습니다.');
    } finally {
      setPumasiLoading(false);
    }
  };

  const handlePumasiSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await runPumasiCheck(pumasiUrls, pumasiMembers, pumasiMinChars);
  };

  const downloadPumasiCsv = () => {
    if (!pumasiResult) return;
    const header = ['참여멤버', '이행상태', '완료포스트수', '미참여포스트수', '성의댓글수', '단문댓글수', '평균글자수', '최근댓글내용'];
    const rows = pumasiResult.participant_matrix.map((m) => [
      `"${m.participant.replace(/"/g, '""')}"`,
      `"${m.status_label}"`,
      m.completed_posts,
      m.missing_posts,
      m.sincere_posts,
      m.short_posts,
      m.avg_char_count,
      `"${m.latest_comment.replace(/"/g, '""')}"`,
    ]);
    const csvContent = '\uFEFF' + [header.join(','), ...rows.map((r) => r.join(','))].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `blai_pumasi_report_${new Date().toISOString().slice(0, 10)}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const runBlogDiagnosis = async (targetIdOrUrl: string) => {
    const trimmed = targetIdOrUrl.trim();
    if (!trimmed) {
      setBlogFieldError('네이버 블로그 아이디 또는 블로그 주소를 입력해 주세요.');
      return;
    }
    setBlogFieldError('');
    setBlogLoading(true);
    try {
      const data = await apiPost<BlogDiagnosisResponse>(
        '/api/blog/diagnose',
        { blog_input: trimmed },
        '블로그 진단 요청에 실패했습니다.',
      );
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
      const data = await apiPost<PostAnalysisResponse>(
        '/api/post/analyze-url',
        {
          post_url: trimmed,
          target_keyword: keywordOpt?.trim() || null,
        },
        '포스팅 URL 분석에 실패했습니다.',
      );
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
      const data = await apiPost<PostAnalysisResponse>(
        '/api/post/analyze-text',
        {
          title: draftTitle,
          body: draftBody,
          image_count: Number(draftImageCount) || 0,
        },
        '원고 분석에 실패했습니다.',
      );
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
      const data = await apiPost<ExposureResult>(
        '/api/post/check-exposure',
        {
          query: expQuery.trim(),
          blog_input: expBlogInput.trim() || null,
        },
        '노출 여부 조회에 실패했습니다.',
      );
      setExpResult(data);
    } catch (err: any) {
      setExpError(err.message || '노출 여부 조회 중 오류가 발생했습니다.');
    } finally {
      setExpLoading(false);
    }
  };

  const runKeywordAnalysis = async (targetKw: string) => {
    const trimmed = targetKw.trim();
    if (!trimmed) {
      setKwError('분석할 키워드를 입력해 주세요.');
      return;
    }
    setKwError('');
    setKwLoading(true);
    try {
      const data = await apiPost<KeywordStrategyResponse>(
        '/api/keyword/analyze',
        {
          keyword: trimmed,
          ad_api_key: adApiKey.trim() || null,
          ad_secret_key: adSecretKey.trim() || null,
          ad_customer_id: adCustomerId.trim() || null,
          naver_client_id: naverClientId.trim() || null,
          naver_client_secret: naverClientSecret.trim() || null,
        },
        '키워드 분석에 실패했습니다.',
      );
      setKwResult(data);
    } catch (err: any) {
      setKwError(err.message || '키워드 분석 중 오류가 발생했습니다.');
    } finally {
      setKwLoading(false);
    }
  };

  const handleKeywordSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await runKeywordAnalysis(seedKeyword);
  };

  const runBulkRankCheck = async (blogIdInput: string, rawKeywords: string) => {
    const trimmedBlog = blogIdInput.trim();
    const lines = rawKeywords
      .split(/[\n,]+/)
      .map((s) => s.trim())
      .filter(Boolean);

    if (!trimmedBlog) {
      setBulkError('순위를 추적할 내 블로그 아이디 또는 URL을 입력해 주세요.');
      return;
    }
    if (lines.length === 0) {
      setBulkError('조회할 키워드를 최소 1개 이상 입력해 주세요.');
      return;
    }

    setBulkError('');
    setBulkLoading(true);
    try {
      const data = await apiPost<BulkRankResponse>(
        '/api/keyword/bulk-rank',
        {
          blog_input: trimmedBlog,
          keywords: lines,
        },
        '순위 대량 조회에 실패했습니다.',
      );
      setBulkResult(data);
    } catch (err: any) {
      setBulkError(err.message || '순위 대량 조회 중 오류가 발생했습니다.');
    } finally {
      setBulkLoading(false);
    }
  };

  const handleBulkRankSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await runBulkRankCheck(bulkBlogId, bulkKeywordsText);
  };

  const downloadBulkRankCsv = () => {
    if (!bulkResult) return;
    const header = ['키워드', '노출상태', '통합검색순위', '블로그탭순위', '노출포스팅제목', '노출포스팅URL'];
    const rows = bulkResult.results.map((r) => [
      `"${r.keyword.replace(/"/g, '""')}"`,
      `"${r.status_text}"`,
      r.main_search_rank ?? '-',
      r.blog_tab_rank ?? '-',
      `"${(r.matched_post_title || '').replace(/"/g, '""')}"`,
      r.matched_post_url || '-',
    ]);
    const csvContent = '\uFEFF' + [header.join(','), ...rows.map((row) => row.join(','))].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `blai_rank_${bulkResult.blog_id}_${new Date().toISOString().slice(0, 10)}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const addKeywordToBulkTracker = (kw: string) => {
    const existing = bulkKeywordsText
      .split('\n')
      .map((s) => s.trim())
      .filter(Boolean);
    if (!existing.includes(kw)) {
      setBulkKeywordsText([...existing, kw].join('\n'));
    }
    setActiveTab('bulkrank');
  };

  const handlePhotoUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []).slice(0, 6);
    files.forEach((file) => {
      const reader = new FileReader();
      reader.onload = () => {
        const resultStr = String(reader.result || '');
        setAiPhotos((prev) =>
          [
            ...prev,
            {
              id: `${Date.now()}-${Math.random()}`,
              name: file.name,
              data: resultStr,
              mime_type: file.type || 'image/jpeg',
              note: file.name.replace(/\.[^.]+$/, ''),
            },
          ].slice(0, 6),
        );
      };
      reader.readAsDataURL(file);
    });
    e.target.value = '';
  };

  const handleExtractStylePreview = async () => {
    setAiError('');
    try {
      const data = await apiPost<StyleProfile>(
        '/api/ai/extract-style',
        {
          style_url_or_id: aiStyleUrl.trim() || null,
          tone_preset: aiTonePreset,
        },
        '말투 분석에 실패했습니다.',
      );
      setAiStylePreview(data);
    } catch (err: any) {
      setAiError(err.message || '말투 추출 중 오류가 발생했습니다.');
    }
  };

  const handleAiGenerateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aiTargetKw.trim()) {
      setAiError('메인 타겟 키워드를 입력해 주세요.');
      return;
    }
    setAiError('');
    setAiLoading(true);
    try {
      const subList = aiSubKws
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      const data = await apiPost<AiWriterResponse>(
        '/api/ai/generate',
        {
          target_keyword: aiTargetKw.trim(),
          sub_keywords: subList,
          topic_summary: aiTopicSummary.trim(),
          key_points: aiKeyPoints.trim(),
          style_url_or_id: aiStyleUrl.trim() || null,
          tone_preset: aiTonePreset,
          images: aiPhotos.map((p) => ({
            data: p.data,
            mime_type: p.mime_type,
            note: p.note,
          })),
          sponsorship_type: aiSponsorship,
          gemini_api_key: aiGeminiKey.trim() || null,
        },
        'AI 원고 생성에 실패했습니다.',
      );
      setAiResult(data);
      setEditableAiTitle(data.draft.title);
      setEditableAiBody(data.draft.body);
    } catch (err: any) {
      setAiError(err.message || 'AI 원고 작성 중 오류가 발생했습니다.');
    } finally {
      setAiLoading(false);
    }
  };

  const copyDraftToClipboard = async () => {
    if (!aiResult) return;
    const tagStr = aiResult.draft.hashtags.map((t) => `#${t}`).join(' ');
    const fullText = `${editableAiTitle}\n\n${editableAiBody}\n\n${tagStr}`;
    try {
      await navigator.clipboard.writeText(fullText);
      setCopyToast('원고와 해시태그가 클립보드에 복사되었습니다! 네이버 스마트에디터에 붙여넣으세요.');
      setTimeout(() => setCopyToast(''), 4000);
    } catch {
      setCopyToast('복사에 실패했습니다. 텍스트 영역에서 직접 복사해 주세요.');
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
            <h1 className="brand-title">blogAnalysis</h1>
            <p className="brand-subtitle">
              블로그 지수 진단 · 형태소/금칙어 분석 · 황금키워드/순위 추적 · AI 내 말투 글쓰기
            </p>
          </div>
        </div>

        <nav className="roadmap-bar" aria-label="구현 단계 로드맵">
          <span className="step-pill active">
            <CheckCircle2 size={15} /> 1단계: 블로그·포스팅 진단
          </span>
          <span className="step-pill active">
            <CheckCircle2 size={15} /> 2단계: 키워드·순위 추적
          </span>
          <span className="step-pill active">
            <CheckCircle2 size={15} /> 3단계: AI 내 말투 글쓰기
          </span>
          <span className="step-pill active" aria-current="step">
            <CheckCircle2 size={15} /> 4단계: 크롬 확장 연동 완료
          </span>
        </nav>
      </header>

      {/* 6대 대분류 · 24개 전체 메뉴 좌측 사이드바 & 우측 워크스페이스 */}
      <div className="layout-with-sidebar">
        <aside className="sidebar-nav" aria-label="blogAnalysis 전체 기능 메뉴">
          <div className="sidebar-group">
            <div className="sidebar-cat-title">0. API 키 보안 설정</div>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'api-settings' ? 'active' : ''}`}
              onClick={() => setActiveTab('api-settings')}
            >
              <span>공식 API 키 입력</span>
              <span className="sidebar-menu-tag">단방향잠금</span>
            </button>
          </div>

          <div className="sidebar-group">
            <div className="sidebar-cat-title">1. 블로그 분석</div>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'blog-ranking' ? 'active' : ''}`}
              onClick={() => setActiveTab('blog-ranking')}
            >
              <span>블로그 랭킹</span>
              <span className="sidebar-menu-tag">주간순위</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'blog-exposure' ? 'active' : ''}`}
              onClick={() => setActiveTab('blog-exposure')}
            >
              <span>블로그 노출 성과</span>
              <span className="sidebar-menu-tag">회차기록</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'blog' ? 'active' : ''}`}
              onClick={() => setActiveTab('blog')}
            >
              <span>블로그 기본 진단</span>
              <span className="sidebar-menu-tag">방문자</span>
            </button>
          </div>

          <div className="sidebar-group">
            <div className="sidebar-cat-title">2. 키워드 분석</div>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'keyword' ? 'active' : ''}`}
              onClick={() => setActiveTab('keyword')}
            >
              <span>키워드 기본 조회</span>
              <span className="sidebar-menu-tag">검색량</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'keyword-connection' ? 'active' : ''}`}
              onClick={() => setActiveTab('keyword-connection')}
            >
              <span>키워드 연결 분석</span>
              <span className="sidebar-menu-tag">연관·추출</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'keyword-insight' ? 'active' : ''}`}
              onClick={() => setActiveTab('keyword-insight')}
            >
              <span>키워드 인사이트</span>
              <span className="sidebar-menu-tag">마이닝·비교</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'blue-ocean' ? 'active' : ''}`}
              onClick={() => setActiveTab('blue-ocean')}
            >
              <span>블루오션 키워드</span>
              <span className="sidebar-menu-tag">1P빈자리</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'search-area' ? 'active' : ''}`}
              onClick={() => setActiveTab('search-area')}
            >
              <span>통합검색 영역 분석</span>
              <span className="sidebar-menu-tag">영역순서띠</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'high-value' ? 'active' : ''}`}
              onClick={() => setActiveTab('high-value')}
            >
              <span>고단가 상업 키워드</span>
              <span className="sidebar-menu-tag">3순위입찰가</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'keyword-history' ? 'active' : ''}`}
              onClick={() => setActiveTab('keyword-history')}
            >
              <span>키워드 노출 내역</span>
              <span className="sidebar-menu-tag">12회차</span>
            </button>
          </div>

          <div className="sidebar-group">
            <div className="sidebar-cat-title">3. 포스팅 분석</div>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'post-integrated' ? 'active' : ''}`}
              onClick={() => setActiveTab('post-integrated')}
            >
              <span>포스팅 통합 분석</span>
              <span className="sidebar-menu-tag">제목·링크</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'competitor-analysis' ? 'active' : ''}`}
              onClick={() => setActiveTab('competitor-analysis')}
            >
              <span>경쟁 포스팅 분석</span>
              <span className="sidebar-menu-tag">상위글비교</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'autocomplete-index' ? 'active' : ''}`}
              onClick={() => setActiveTab('autocomplete-index')}
            >
              <span>자완 색인 분석</span>
              <span className="sidebar-menu-tag">자동완성</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'post' ? 'active' : ''}`}
              onClick={() => setActiveTab('post')}
            >
              <span>형태소·금칙어 상세</span>
              <span className="sidebar-menu-tag">Kiwi</span>
            </button>
          </div>

          <div className="sidebar-group">
            <div className="sidebar-cat-title">4. 순위 분석</div>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'bulkrank' ? 'active' : ''}`}
              onClick={() => setActiveTab('bulkrank')}
            >
              <span>순위 대량 분석</span>
              <span className="sidebar-menu-tag">30개조회</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'rank-monitoring' ? 'active' : ''}`}
              onClick={() => setActiveTab('rank-monitoring')}
            >
              <span>순위 모니터링</span>
              <span className="sidebar-menu-tag">핀고정궤적</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'search-exposure' ? 'active' : ''}`}
              onClick={() => setActiveTab('search-exposure')}
            >
              <span>통합검색 노출 분석</span>
              <span className="sidebar-menu-tag">카페·웹·플</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'exposure' ? 'active' : ''}`}
              onClick={() => setActiveTab('exposure')}
            >
              <span>단일 글 누락 점검</span>
              <span className="sidebar-menu-tag">색인확인</span>
            </button>
          </div>

          <div className="sidebar-group">
            <div className="sidebar-cat-title">5. 인플루언서 분석</div>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'keyword-challenge' ? 'active' : ''}`}
              onClick={() => setActiveTab('keyword-challenge')}
            >
              <span>키워드 챌린지</span>
              <span className="sidebar-menu-tag">참여수기회</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'influencer-ranking' ? 'active' : ''}`}
              onClick={() => setActiveTab('influencer-ranking')}
            >
              <span>인플 순위 분석</span>
              <span className="sidebar-menu-tag">챌린지성과</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'challenge-extract' ? 'active' : ''}`}
              onClick={() => setActiveTab('challenge-extract')}
            >
              <span>키챌 색인 분석</span>
              <span className="sidebar-menu-tag">챌린지추출</span>
            </button>
          </div>

          <div className="sidebar-group">
            <div className="sidebar-cat-title">6. 메이트 &amp; 확장도구</div>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'mate-ranking' ? 'active' : ''}`}
              onClick={() => setActiveTab('mate-ranking')}
            >
              <span>메이트 랭킹</span>
              <span className="sidebar-menu-tag">AI브리핑</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'mate-trend' ? 'active' : ''}`}
              onClick={() => setActiveTab('mate-trend')}
            >
              <span>메이트 월간 변동</span>
              <span className="sidebar-menu-tag">신규·탈락</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'aiwriter' ? 'active' : ''}`}
              onClick={() => setActiveTab('aiwriter')}
            >
              <span>AI 내 말투 글쓰기</span>
              <span className="sidebar-menu-tag">멀티모달</span>
            </button>
            <button
              type="button"
              className={`sidebar-menu-btn ${activeTab === 'pumasi' ? 'active' : ''}`}
              onClick={() => setActiveTab('pumasi')}
            >
              <span>품앗이 댓글 점검</span>
              <span className="sidebar-menu-tag">댓글대조</span>
            </button>
          </div>
        </aside>

        <div className="workspace-content">
          <SuitePanels activeMenu={activeTab} apiPost={apiPost} onNavigate={setActiveTab} />

      {/* =========================================================
          TAB 1-1: 블로그 기본 지표 및 지수 진단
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
                      placeholder="예: naver_diary 또는 https://blog.naver.com/아이디"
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

              <section className="panel-card">
                <div className="panel-header">
                  <h2 className="panel-title">최근 발행 포스팅 &amp; 네이버 검색 노출(색인) 점검</h2>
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
          TAB 1-2: 개별 포스팅 정밀 분석 & 금칙어/형태소 필터링
      ========================================================= */}
      {activeTab === 'post' && (
        <main>
          <section className="panel-card">
            <form onSubmit={handlePostSubmit} action="/api/post/analyze" method="POST" noValidate>
              <fieldset>
                <legend>포스팅 원고 / URL 정밀 분석 방식 선택</legend>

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
          TAB 1-3: 포스팅 노출(색인/누락) 여부 단독 점검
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

      {/* =========================================================
          TAB 2-1: 키워드 정밀 분석 · 포화도 · 자동완성(자완) 확장
      ========================================================= */}
      {activeTab === 'keyword' && (
        <main>
          <section className="panel-card">
            <form onSubmit={handleKeywordSubmit} action="/api/keyword/analyze" method="POST" noValidate>
              <fieldset>
                <div className="panel-header" style={{ marginBlockEnd: '0.75rem' }}>
                  <legend style={{ margin: 0 }}>
                    키워드 검색량 · 문서 발행량 · 경쟁강도(포화도) 및 자동완성 분석
                  </legend>
                  <button
                    type="button"
                    className="btn-secondary"
                    style={{ minBlockSize: '38px', padding: '0.4rem 0.85rem', fontSize: '0.85rem' }}
                    aria-expanded={showApiConfig}
                    onClick={() => setShowApiConfig((prev) => !prev)}
                  >
                    <KeyRound size={15} />
                    {showApiConfig ? '네이버 공식 API 설정 닫기' : '네이버 검색광고/오픈API 키 연동 (선택)'}
                  </button>
                </div>

                {showApiConfig && (
                  <div
                    style={{
                      padding: '1rem',
                      background: '#f8fafc',
                      border: '1px solid #cbd5e1',
                      borderRadius: '10px',
                      marginBlockEnd: '1.25rem',
                    }}
                  >
                    <p style={{ margin: '0 0 0.75rem', fontSize: '0.85rem', color: '#475569' }}>
                      API 키를 입력하지 않아도 실시간 네이버 자동완성(ac.search.naver.com)과 추정 모델로 즉시 동작하며,
                      검색광고 API 및 오픈 API 키를 입력하면 공식 월간 검색량 및 정확한 총 문서 수가 연동됩니다.
                    </p>
                    <div className="form-row">
                      <div className="form-field-grow">
                        <label htmlFor="ad-api-key" className="field-label">
                          검색광고 API Access License
                        </label>
                        <input
                          id="ad-api-key"
                          name="ad_api_key"
                          type="text"
                          value={adApiKey}
                          onChange={(e) => setAdApiKey(e.target.value)}
                          autoCorrect="off"
                          autoCapitalize="off"
                          spellCheck={false}
                        />
                      </div>
                      <div className="form-field-grow">
                        <label htmlFor="ad-secret-key" className="field-label">
                          검색광고 Secret Key
                        </label>
                        <input
                          id="ad-secret-key"
                          name="ad_secret_key"
                          type="text"
                          value={adSecretKey}
                          onChange={(e) => setAdSecretKey(e.target.value)}
                          autoCorrect="off"
                          autoCapitalize="off"
                          spellCheck={false}
                        />
                      </div>
                      <div style={{ flex: '0 1 180px' }}>
                        <label htmlFor="ad-cid" className="field-label">
                          Customer ID
                        </label>
                        <input
                          id="ad-cid"
                          name="ad_customer_id"
                          type="text"
                          value={adCustomerId}
                          onChange={(e) => setAdCustomerId(e.target.value)}
                          autoCorrect="off"
                          autoCapitalize="off"
                          spellCheck={false}
                        />
                      </div>
                    </div>
                  </div>
                )}

                <div className="form-row">
                  <div className="form-field-grow">
                    <label htmlFor="seed-kw-input" className="field-label">
                      분석할 메인(시드) 키워드 입력 (필수)
                    </label>
                    <input
                      id="seed-kw-input"
                      name="keyword"
                      type="text"
                      required
                      value={seedKeyword}
                      onChange={(e) => {
                        setSeedKeyword(e.target.value);
                        if (kwError) setKwError('');
                      }}
                      placeholder="예: 성수동 브런치, 맥북 프로 M4, 제주도 가족여행"
                      autoCorrect="off"
                      autoCapitalize="off"
                      spellCheck={false}
                      enterKeyHint="search"
                    />
                  </div>
                  <button type="submit" className="btn-primary" disabled={kwLoading}>
                    <Compass size={18} />
                    {kwLoading ? '키워드·자동완성 분석 중...' : '황금 키워드 발굴 시작'}
                  </button>
                </div>

                <div style={{ marginBlockStart: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                  <span style={{ fontSize: '0.825rem', color: '#64748b', fontWeight: 600 }}>
                    인기 분석 예시:
                  </span>
                  {['성수동 브런치', '맥북 프로 M4', '강남역 데이트 맛집', '네이버 블로그 상위노출'].map(
                    (sampleKw) => (
                      <button
                        key={sampleKw}
                        type="button"
                        className="btn-secondary"
                        style={{ minBlockSize: '34px', padding: '0.25rem 0.7rem', fontSize: '0.8rem' }}
                        onClick={() => {
                          setSeedKeyword(sampleKw);
                          runKeywordAnalysis(sampleKw);
                        }}
                      >
                        {sampleKw}
                      </button>
                    ),
                  )}
                </div>

                {kwError && (
                  <span className="field-error" role="alert" aria-live="polite">
                    {kwError}
                  </span>
                )}
              </fieldset>
            </form>
          </section>

          {kwResult && (
            <>
              <section className="panel-card">
                <div className="panel-header">
                  <div>
                    <h2 className="panel-title">
                      <Compass size={20} color="#03c75a" />
                      &lsquo;{kwResult.seed_keyword}&rsquo; 키워드 정밀 진단
                    </h2>
                    <span style={{ fontSize: '0.825rem', color: '#64748b' }}>
                      데이터 소스: {kwResult.data_source}
                    </span>
                  </div>
                  <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <span
                      className={`badge ${
                        kwResult.seed_summary.badge_type === 'pass'
                          ? 'badge-pass'
                          : kwResult.seed_summary.badge_type === 'warn'
                          ? 'badge-warn'
                          : 'badge-fail'
                      }`}
                      style={{ fontSize: '0.925rem', padding: '0.4rem 0.85rem' }}
                    >
                      판정: {kwResult.seed_summary.grade} (기회점수{' '}
                      {kwResult.seed_summary.opportunity_score}점)
                    </span>
                    <span className="badge badge-warn" style={{ fontSize: '0.925rem', padding: '0.4rem 0.85rem' }}>
                      {kwResult.seed_summary.recommended_tier}
                    </span>
                  </div>
                </div>

                <div className="metric-grid">
                  <div className="metric-card">
                    <div className="metric-label">
                      <span>월간 총 검색량</span>
                      <TrendingUp size={16} color="#03c75a" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {kwResult.seed_summary.total_search.toLocaleString()}회
                      </div>
                      <div className="metric-sub">
                        PC {kwResult.seed_summary.pc_search.toLocaleString()} / 모바일{' '}
                        {kwResult.seed_summary.mobile_search.toLocaleString()} (
                        {kwResult.seed_summary.mobile_ratio_pct}%)
                      </div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>블로그 총 문서 발행량</span>
                      <FileText size={16} color="#0b57d0" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {kwResult.seed_summary.blog_doc_count.toLocaleString()}건
                      </div>
                      <div className="metric-sub">누적 발행된 경쟁 블로그 포스트 수</div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>경쟁 강도 (포화도 지수)</span>
                      <BarChart3 size={16} color="#03c75a" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">{kwResult.seed_summary.saturation_ratio}배</div>
                      <div className="metric-sub">
                        문서수 ÷ 월간검색량 (1.0 이하일수록 블루오션)
                      </div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>추천 진입 블루오션 키워드</span>
                      <Sparkles size={16} color="#166534" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">{kwResult.golden_picks.length}개 발굴</div>
                      <div className="metric-sub">
                        자동완성 {kwResult.autocomplete_keywords.length}개 · 연관어 동시 분석
                      </div>
                    </div>
                  </div>
                </div>

                {kwResult.golden_picks.length > 0 && (
                  <div
                    style={{
                      padding: '1rem 1.25rem',
                      background: '#ecfdf5',
                      border: '1px solid #a7f3d0',
                      borderRadius: '10px',
                      marginBlockEnd: '1rem',
                    }}
                  >
                    <h3 style={{ margin: '0 0 0.5rem', fontSize: '0.95rem', color: '#065f46' }}>
                      블라이 가이드 추천: 검색량 대비 문서 발행량이 적은 블루오션 세부 키워드 TOP{' '}
                      {kwResult.golden_picks.length}
                    </h3>
                    <div className="tag-list">
                      {kwResult.golden_picks.map((gp) => (
                        <button
                          key={gp.keyword}
                          type="button"
                          className="tag-chip"
                          style={{
                            background: '#ffffff',
                            borderColor: '#03c75a',
                            cursor: 'pointer',
                            minBlockSize: '38px',
                          }}
                          onClick={() => {
                            setAiTargetKw(gp.keyword);
                            setActiveTab('aiwriter');
                          }}
                          title="클릭 시 이 황금 키워드로 AI 글쓰기 탭으로 이동합니다"
                        >
                          <Sparkles size={14} color="#03c75a" />
                          <strong>{gp.keyword}</strong>
                          <span style={{ fontSize: '0.78rem', color: '#047857' }}>
                            (검색 {gp.total_search.toLocaleString()} · 포화도 {gp.saturation_ratio})
                          </span>
                          <PenTool size={13} color="#03c75a" />
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </section>

              <section className="panel-card">
                <div className="panel-header">
                  <h2 className="panel-title">
                    자동완성(자완) 및 연관 키워드 경쟁강도 비교표 ({kwResult.keyword_table.length}개)
                  </h2>
                </div>

                <div
                  tabIndex={0}
                  role="region"
                  aria-labelledby="keyword-table-caption"
                  className="table-wrapper"
                >
                  <table
                    style={
                      {
                        '--label-2': '"월간 총검색량 (PC/모바일)"',
                        '--label-3': '"블로그 문서수"',
                        '--label-4': '"경쟁강도(포화도)"',
                        '--label-5': '"블루오션 판정"',
                        '--label-6': '"권장 등급 / 액션"',
                      } as React.CSSProperties
                    }
                  >
                    <caption id="keyword-table-caption">
                      시드 키워드 및 자동완성·연관 검색어별 월간 검색량, 문서 발행량, 포화도 비교
                    </caption>
                    <thead>
                      <tr>
                        <th>키워드 (자완 여부)</th>
                        <th>월간 총검색량 (PC / 모바일)</th>
                        <th>블로그 문서수</th>
                        <th>경쟁강도 (포화도)</th>
                        <th>블루오션 판정</th>
                        <th>권장 블로그 등급 / 액션</th>
                      </tr>
                    </thead>
                    <tbody>
                      {kwResult.keyword_table.map((row) => (
                        <tr key={row.keyword}>
                          <th>
                            <span style={{ marginInlineEnd: '0.4rem' }}>{row.keyword}</span>
                            {row.in_autocomplete && (
                              <span
                                className="badge badge-pass"
                                style={{ fontSize: '0.7rem', padding: '0.15rem 0.45rem' }}
                              >
                                자완
                              </span>
                            )}
                          </th>
                          <td>
                            <strong>{row.total_search.toLocaleString()}회</strong>{' '}
                            <span style={{ fontSize: '0.8rem', color: '#64748b' }}>
                              ({row.pc_search.toLocaleString()} / {row.mobile_search.toLocaleString()})
                            </span>
                          </td>
                          <td>{row.blog_doc_count.toLocaleString()}건</td>
                          <td>
                            <strong>{row.saturation_ratio}배</strong>
                          </td>
                          <td>
                            <span
                              className={`badge ${
                                row.badge_type === 'pass'
                                  ? 'badge-pass'
                                  : row.badge_type === 'warn'
                                  ? 'badge-warn'
                                  : 'badge-fail'
                              }`}
                            >
                              {row.grade} ({row.opportunity_score}점)
                            </span>
                          </td>
                          <td>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
                              <button
                                type="button"
                                className="btn-secondary"
                                style={{ minBlockSize: '32px', padding: '0.25rem 0.55rem', fontSize: '0.78rem' }}
                                onClick={() => addKeywordToBulkTracker(row.keyword)}
                              >
                                <PlusCircle size={13} /> 순위추적
                              </button>
                              <button
                                type="button"
                                className="btn-secondary"
                                style={{ minBlockSize: '32px', padding: '0.25rem 0.55rem', fontSize: '0.78rem' }}
                                onClick={() => {
                                  setAiTargetKw(row.keyword);
                                  setActiveTab('aiwriter');
                                }}
                              >
                                <PenTool size={13} /> AI 글쓰기
                              </button>
                            </div>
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
          TAB 2-2: 다중 키워드 노출 순위 대량 추적
      ========================================================= */}
      {activeTab === 'bulkrank' && (
        <main>
          <section className="panel-card">
            <form onSubmit={handleBulkRankSubmit} action="/api/keyword/bulk-rank" method="POST" noValidate>
              <fieldset>
                <legend>다중 키워드 통합검색 &amp; 블로그 탭 노출 순위 대량 분석 (최대 30개 동시)</legend>

                <div className="form-group">
                  <label htmlFor="bulk-blog-id" className="field-label">
                    내 네이버 블로그 ID 또는 URL (필수)
                  </label>
                  <input
                    id="bulk-blog-id"
                    name="blog_input"
                    type="text"
                    required
                    value={bulkBlogId}
                    onChange={(e) => {
                      setBulkBlogId(e.target.value);
                      if (bulkError) setBulkError('');
                    }}
                    placeholder="예: demo 또는 내 블로그 아이디 (https://blog.naver.com/아이디)"
                    autoCorrect="off"
                    autoCapitalize="off"
                    spellCheck={false}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="bulk-kw-textarea" className="field-label">
                    순위를 추적할 키워드 목록 (줄바꿈 또는 쉼표로 구분, 최대 30개)
                  </label>
                  <textarea
                    id="bulk-kw-textarea"
                    name="keywords"
                    required
                    value={bulkKeywordsText}
                    onChange={(e) => {
                      setBulkKeywordsText(e.target.value);
                      if (bulkError) setBulkError('');
                    }}
                    placeholder="한 줄에 하나씩 키워드를 입력하세요."
                    style={{ minBlockSize: '150px' }}
                  />
                </div>

                <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
                  <button type="submit" className="btn-primary" disabled={bulkLoading}>
                    <ListOrdered size={18} />
                    {bulkLoading ? '키워드 대량 순위 조회 중...' : '노출 순위 일괄 조회 시작'}
                  </button>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => {
                      setBulkBlogId('demo');
                      setBulkKeywordsText(SAMPLE_BULK_KEYWORDS);
                      runBulkRankCheck('demo', SAMPLE_BULK_KEYWORDS);
                    }}
                  >
                    <Sparkles size={16} />
                    데모 블로그로 8개 키워드 즉시 테스트
                  </button>
                  {bulkResult && (
                    <button type="button" className="btn-secondary" onClick={downloadBulkRankCsv}>
                      <Download size={16} />
                      결과 CSV 다운로드
                    </button>
                  )}
                </div>

                {bulkError && (
                  <span className="field-error" role="alert" aria-live="polite">
                    {bulkError}
                  </span>
                )}
              </fieldset>
            </form>
          </section>

          {bulkResult && (
            <>
              <section className="panel-card">
                <div className="panel-header">
                  <h2 className="panel-title">
                    <ListOrdered size={20} color="#03c75a" />
                    &lsquo;{bulkResult.blog_id}&rsquo; 키워드 노출 순위 대량 분석 요약
                  </h2>
                  <span className="badge badge-pass" style={{ fontSize: '0.925rem', padding: '0.4rem 0.85rem' }}>
                    1페이지(1~10위) 진입률: {bulkResult.summary.page1_rate_pct}%
                  </span>
                </div>

                <div className="metric-grid">
                  <div className="metric-card">
                    <div className="metric-label">
                      <span>총 조회 키워드</span>
                      <Search size={16} color="#475569" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">{bulkResult.summary.total_keywords}개</div>
                      <div className="metric-sub">동시 병렬 순위 점검 완료</div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>30위 내 노출 성공</span>
                      <CheckCircle2 size={16} color="#03c75a" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">{bulkResult.summary.exposed_count}개</div>
                      <div className="metric-sub">
                        미노출{' '}
                        {bulkResult.summary.total_keywords - bulkResult.summary.exposed_count}개
                      </div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>TOP 3 최상위 노출</span>
                      <Sparkles size={16} color="#0b57d0" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">{bulkResult.summary.top3_count}개</div>
                      <div className="metric-sub">
                        1페이지(10위 내) {bulkResult.summary.page1_count}개
                      </div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>노출 키워드 평균 순위</span>
                      <TrendingUp size={16} color="#166534" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {bulkResult.summary.avg_exposed_rank
                          ? `${bulkResult.summary.avg_exposed_rank}위`
                          : '-'}
                      </div>
                      <div className="metric-sub">노출된 포스트 기준 평균 순위</div>
                    </div>
                  </div>
                </div>
              </section>

              <section className="panel-card">
                <div className="panel-header">
                  <h2 className="panel-title">키워드별 통합검색 &amp; 블로그 탭 노출 순위 상세</h2>
                </div>

                <div
                  tabIndex={0}
                  role="region"
                  aria-labelledby="bulk-rank-caption"
                  className="table-wrapper"
                >
                  <table
                    style={
                      {
                        '--label-2': '"노출 상태 요약"',
                        '--label-3': '"통합검색 순위"',
                        '--label-4': '"블로그 탭 순위"',
                        '--label-5': '"노출된 내 포스팅"',
                        '--label-6': '"현재 1위 블로그"',
                      } as React.CSSProperties
                    }
                  >
                    <caption id="bulk-rank-caption">
                      입력한 키워드 목록에 대한 내 블로그의 네이버 통합검색 및 블로그 탭 노출 순위
                    </caption>
                    <thead>
                      <tr>
                        <th>키워드</th>
                        <th>노출 상태 요약</th>
                        <th>통합검색(메인)</th>
                        <th>블로그 탭(VIEW)</th>
                        <th>노출된 내 포스팅</th>
                        <th>현재 1위 블로그</th>
                      </tr>
                    </thead>
                    <tbody>
                      {bulkResult.results.map((item) => (
                        <tr key={item.keyword}>
                          <th>{item.keyword}</th>
                          <td>
                            <span
                              className={`badge ${
                                item.status_badge === 'pass'
                                  ? 'badge-pass'
                                  : item.status_badge === 'warn'
                                  ? 'badge-warn'
                                  : 'badge-fail'
                              }`}
                            >
                              {item.status_text}
                            </span>
                          </td>
                          <td>
                            <strong>
                              {item.main_search_rank ? `${item.main_search_rank}위` : '-'}
                            </strong>
                          </td>
                          <td>
                            <strong>
                              {item.blog_tab_rank ? `${item.blog_tab_rank}위` : '순위 밖'}
                            </strong>
                          </td>
                          <td>
                            {item.matched_post_url ? (
                              <a
                                href={item.matched_post_url}
                                target="_blank"
                                rel="noreferrer"
                                style={{
                                  color: '#0b57d0',
                                  textDecoration: 'none',
                                  fontWeight: 600,
                                  display: 'inline-flex',
                                  alignItems: 'center',
                                  gap: '0.3rem',
                                }}
                              >
                                {item.matched_post_title || '내 포스트 보기'}{' '}
                                <ExternalLink size={13} />
                              </a>
                            ) : (
                              <span style={{ color: '#94a3b8' }}>-</span>
                            )}
                          </td>
                          <td>
                            {item.top1_url ? (
                              <a
                                href={item.top1_url}
                                target="_blank"
                                rel="noreferrer"
                                style={{
                                  color: '#475569',
                                  textDecoration: 'none',
                                  fontSize: '0.85rem',
                                  display: 'inline-flex',
                                  alignItems: 'center',
                                  gap: '0.25rem',
                                }}
                              >
                                {item.top1_blog_id} <ExternalLink size={13} />
                              </a>
                            ) : (
                              <span style={{ color: '#94a3b8' }}>-</span>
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
          TAB 3: 내 사진·말투·정보 기반 AI 블로그 글쓰기 & 발행 전 검수
      ========================================================= */}
      {activeTab === 'aiwriter' && (
        <main>
          <section className="panel-card">
            <form onSubmit={handleAiGenerateSubmit} action="/api/ai/generate" method="POST" noValidate>
              <fieldset>
                <legend>내 블로그 말투 &amp; 사진 기반 맞춤형 AI 원고 작성</legend>

                {/* 1. 말투(문체) 프리셋 라디오 선택 (3개 배타 선택 -> radio) */}
                <div className="form-group">
                  <span className="field-label" style={{ display: 'block', marginBlockEnd: '0.5rem' }}>
                    1) 기본 말투(문체) 스타일 선택
                  </span>
                  <div className="radio-group" role="radiogroup" aria-label="말투 스타일 선택">
                    <label className="radio-option">
                      <input
                        type="radio"
                        name="tone_preset"
                        value="friendly_neighbor"
                        checked={aiTonePreset === 'friendly_neighbor'}
                        onChange={() => setAiTonePreset('friendly_neighbor')}
                      />
                      친근한 이웃 공감형 (~해요, ~했답니다)
                    </label>
                    <label className="radio-option">
                      <input
                        type="radio"
                        name="tone_preset"
                        value="honest_review"
                        checked={aiTonePreset === 'honest_review'}
                        onChange={() => setAiTonePreset('honest_review')}
                      />
                      솔직 담백 내돈내산 리뷰형 (~더라고요, ~인 듯!)
                    </label>
                    <label className="radio-option">
                      <input
                        type="radio"
                        name="tone_preset"
                        value="professional_info"
                        checked={aiTonePreset === 'professional_info'}
                        onChange={() => setAiTonePreset('professional_info')}
                      />
                      깔끔한 전문가 정보 전달형 (~습니다, ~합니다)
                    </label>
                  </div>
                </div>

                {/* 참고할 내 블로그 글 URL 입력 */}
                <div className="form-row" style={{ marginBlockEnd: '1.25rem' }}>
                  <div className="form-field-grow">
                    <label htmlFor="ai-style-url" className="field-label">
                      참고할 내 블로그 기존 포스팅 URL 또는 블로그 ID (선택 — 입력 시 실제 말투 추출)
                    </label>
                    <input
                      id="ai-style-url"
                      name="style_url_or_id"
                      type="text"
                      value={aiStyleUrl}
                      onChange={(e) => setAiStyleUrl(e.target.value)}
                      placeholder="예: https://blog.naver.com/내아이디/223... (비워두면 위에서 선택한 말투 적용)"
                      autoCorrect="off"
                      autoCapitalize="off"
                      spellCheck={false}
                    />
                  </div>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={handleExtractStylePreview}
                  >
                    <Sparkles size={16} />
                    말투 프로필 미리 확인
                  </button>
                </div>

                {aiStylePreview && (
                  <div
                    style={{
                      padding: '0.875rem 1rem',
                      background: '#f8fafc',
                      border: '1px solid #cbd5e1',
                      borderRadius: '10px',
                      marginBlockEnd: '1.25rem',
                      fontSize: '0.875rem',
                    }}
                  >
                    <strong>추출된 말투 프로필:</strong> {aiStylePreview.detected_tone} (평균 문장 호흡:{' '}
                    {aiStylePreview.avg_sentence_length}자)
                    <div style={{ color: '#475569', marginBlockStart: '0.25rem' }}>
                      • 도입부 습관: &ldquo;{aiStylePreview.opening_habit}&rdquo;
                    </div>
                  </div>
                )}

                {/* 2. 키워드 및 주제 입력 */}
                <div className="form-row" style={{ marginBlockEnd: '1.25rem' }}>
                  <div className="form-field-grow">
                    <label htmlFor="ai-target-kw" className="field-label">
                      2) 메인 타겟 키워드 (필수)
                    </label>
                    <input
                      id="ai-target-kw"
                      name="target_keyword"
                      type="text"
                      required
                      value={aiTargetKw}
                      onChange={(e) => {
                        setAiTargetKw(e.target.value);
                        if (aiError) setAiError('');
                      }}
                      placeholder="예: 성수동 브런치 카페"
                      autoCorrect="off"
                      autoCapitalize="off"
                      spellCheck={false}
                    />
                  </div>
                  <div className="form-field-grow">
                    <label htmlFor="ai-sub-kws" className="field-label">
                      보조 키워드 (쉼표로 구분)
                    </label>
                    <input
                      id="ai-sub-kws"
                      name="sub_keywords"
                      type="text"
                      value={aiSubKws}
                      onChange={(e) => setAiSubKws(e.target.value)}
                      placeholder="예: 성수역 맛집, 주말 웨이팅 팁"
                      autoCorrect="off"
                      autoCapitalize="off"
                      spellCheck={false}
                    />
                  </div>
                </div>

                <div className="form-group">
                  <label htmlFor="ai-topic-summary" className="field-label">
                    3) 포스팅 한줄 주제 요약
                  </label>
                  <input
                    id="ai-topic-summary"
                    name="topic_summary"
                    type="text"
                    value={aiTopicSummary}
                    onChange={(e) => setAiTopicSummary(e.target.value)}
                    placeholder="예: 주말 오픈런으로 다녀온 성수동 브런치 카페 내돈내산 후기"
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="ai-key-points" className="field-label">
                    4) 본문에 꼭 들어갈 핵심 정보 / 메모 (위치, 가격, 특징, 장단점 등)
                  </label>
                  <textarea
                    id="ai-key-points"
                    name="key_points"
                    value={aiKeyPoints}
                    onChange={(e) => setAiKeyPoints(e.target.value)}
                    style={{ minBlockSize: '130px' }}
                    placeholder="글에 반영할 핵심 메모를 자유롭게 적어주세요."
                  />
                </div>

                {/* 3. 사진 업로드 (멀티모달) */}
                <div className="form-group">
                  <label htmlFor="ai-photo-upload" className="field-label">
                    5) 포스팅할 내 사진 업로드 (선택, 최대 6장 — 사진 내용과 메모를 본문 흐름에 맞게 배치)
                  </label>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                    <label
                      htmlFor="ai-photo-upload"
                      className="btn-secondary"
                      style={{ cursor: 'pointer' }}
                    >
                      <ImagePlus size={17} />
                      내 PC에서 사진 선택 ({aiPhotos.length}/6)
                    </label>
                    <input
                      id="ai-photo-upload"
                      name="photos"
                      type="file"
                      accept="image/*"
                      multiple
                      onChange={handlePhotoUpload}
                      style={{ display: 'none' }}
                    />
                    <span style={{ fontSize: '0.825rem', color: '#64748b' }}>
                      사진을 첨부하면 본문 적재적소에 사진 배치 위치 가이드가 함께 생성됩니다.
                    </span>
                  </div>

                  {aiPhotos.length > 0 && (
                    <div
                      style={{
                        display: 'grid',
                        gridTemplateColumns: 'repeat(auto-fill, minmax(210px, 1fr))',
                        gap: '0.75rem',
                        marginBlockStart: '0.875rem',
                      }}
                    >
                      {aiPhotos.map((photo, idx) => (
                        <div
                          key={photo.id}
                          style={{
                            border: '1px solid #cbd5e1',
                            borderRadius: '10px',
                            padding: '0.625rem',
                            background: '#f8fafc',
                          }}
                        >
                          <img
                            src={photo.data}
                            alt={photo.note || `업로드 사진 ${idx + 1}`}
                            style={{
                              display: 'block',
                              inlineSize: '100%',
                              aspectRatio: '16 / 9',
                              objectFit: 'cover',
                              borderRadius: '6px',
                              marginBlockEnd: '0.5rem',
                            }}
                          />
                          <input
                            type="text"
                            name={`photo_note_${idx}`}
                            aria-label={`사진 ${idx + 1} 설명 메모`}
                            value={photo.note}
                            onChange={(e) => {
                              const val = e.target.value;
                              setAiPhotos((prev) =>
                                prev.map((item) =>
                                  item.id === photo.id ? { ...item, note: val } : item,
                                ),
                              );
                            }}
                            placeholder="사진 한줄 설명 (예: 외관, 대표메뉴)"
                            style={{ minBlockSize: '36px', padding: '0.35rem 0.6rem', fontSize: '0.825rem' }}
                          />
                          <button
                            type="button"
                            className="btn-secondary"
                            style={{
                              minBlockSize: '32px',
                              padding: '0.2rem 0.5rem',
                              fontSize: '0.75rem',
                              marginBlockStart: '0.4rem',
                              inlineSize: '100%',
                            }}
                            onClick={() =>
                              setAiPhotos((prev) => prev.filter((item) => item.id !== photo.id))
                            }
                          >
                            <Trash2 size={13} /> 삭제
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* 4. 공정위 문구 선택 & Gemini API 키 (선택) */}
                <div className="form-row" style={{ marginBlockEnd: '1.25rem' }}>
                  <div>
                    <span className="field-label" style={{ display: 'block', marginBlockEnd: '0.4rem' }}>
                      6) 공정위 표기 / 후기 유형
                    </span>
                    <div className="radio-group" style={{ marginBlockEnd: 0 }}>
                      {['내돈내산', '협찬', '없음'].map((spType) => (
                        <label key={spType} className="radio-option">
                          <input
                            type="radio"
                            name="sponsorship_type"
                            value={spType}
                            checked={aiSponsorship === spType}
                            onChange={() => setAiSponsorship(spType)}
                          />
                          {spType === '내돈내산'
                            ? '내돈내산 표기'
                            : spType === '협찬'
                            ? '원고료·제품 협찬 표기'
                            : '표기 안 함'}
                        </label>
                      ))}
                    </div>
                  </div>

                  <div className="form-field-grow">
                    <label htmlFor="ai-gemini-key" className="field-label">
                      Gemini API Key (선택 — 입력 시 Gemini 3.8 Flash 멀티모달 모델 호출)
                    </label>
                    <input
                      id="ai-gemini-key"
                      name="gemini_api_key"
                      type="text"
                      value={aiGeminiKey}
                      onChange={(e) => setAiGeminiKey(e.target.value)}
                      placeholder="AIza... (미입력 시 내 말투 복제 한국어 템플릿 엔진으로 즉시 작성)"
                      autoCorrect="off"
                      autoCapitalize="off"
                      spellCheck={false}
                    />
                  </div>
                </div>

                <button type="submit" className="btn-primary" disabled={aiLoading}>
                  <PenTool size={18} />
                  {aiLoading
                    ? '내 말투 학습 및 원고 작성·검수 중...'
                    : 'AI 맞춤형 블로그 원고 생성 & 자동 검수'}
                </button>

                {aiError && (
                  <span className="field-error" role="alert" aria-live="polite">
                    {aiError}
                  </span>
                )}
              </fieldset>
            </form>
          </section>

          {aiResult && (
            <section className="panel-card">
              <div className="panel-header">
                <div>
                  <h2 className="panel-title">
                    <Sparkles size={20} color="#03c75a" />
                    생성된 블로그 초안 &amp; 발행 전 자동 검수 리포트
                  </h2>
                  <span style={{ fontSize: '0.825rem', color: '#64748b' }}>
                    생성 엔진: {aiResult.draft.engine} | 적용 말투:{' '}
                    {aiResult.style_profile.detected_tone}
                  </span>
                </div>
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                  <span className="badge badge-pass" style={{ fontSize: '0.925rem', padding: '0.4rem 0.85rem' }}>
                    자동 검수 SEO 점수: {aiResult.verification.seo_evaluation.total_score} / 100점
                  </span>
                  <span className="badge badge-pass" style={{ fontSize: '0.925rem', padding: '0.4rem 0.85rem' }}>
                    공백 제외 {aiResult.verification.morphemes.char_without_spaces.toLocaleString()}자
                  </span>
                  <span className="badge badge-pass" style={{ fontSize: '0.925rem', padding: '0.4rem 0.85rem' }}>
                    금칙어 {aiResult.verification.forbidden.total_occurrences}건 (안전)
                  </span>
                </div>
              </div>

              {/* AI 추천 제목 3선 선택 */}
              <div style={{ marginBlockEnd: '1.25rem' }}>
                <span style={{ display: 'block', fontSize: '0.875rem', fontWeight: 700, marginBlockEnd: '0.5rem' }}>
                  추천 제목 3선 (클릭하면 아래 에디터 제목에 즉시 적용됩니다):
                </span>
                <div className="tag-list">
                  {aiResult.draft.suggested_titles.map((t, idx) => (
                    <button
                      key={idx}
                      type="button"
                      className="tag-chip"
                      style={{
                        cursor: 'pointer',
                        background: editableAiTitle === t ? '#ecfdf5' : '#f8fafc',
                        borderColor: editableAiTitle === t ? '#03c75a' : '#cbd5e1',
                      }}
                      onClick={() => setEditableAiTitle(t)}
                    >
                      {idx + 1}. {t}
                    </button>
                  ))}
                </div>
              </div>

              {/* 편집 가능한 최종 검수 에디터 */}
              <div className="form-group">
                <label htmlFor="editable-ai-title" className="field-label">
                  최종 발행 제목 (직접 다듬기 가능)
                </label>
                <input
                  id="editable-ai-title"
                  name="final_title"
                  type="text"
                  value={editableAiTitle}
                  onChange={(e) => setEditableAiTitle(e.target.value)}
                />
              </div>

              <div className="form-group">
                <label htmlFor="editable-ai-body" className="field-label">
                  최종 발행 본문 원고 (사진 배치 위치 및 문맥 확인 후 스마트에디터로 복사하세요)
                </label>
                <textarea
                  id="editable-ai-body"
                  name="final_body"
                  value={editableAiBody}
                  onChange={(e) => setEditableAiBody(e.target.value)}
                  style={{ minBlockSize: '340px' }}
                />
              </div>

              {/* 추천 해시태그 */}
              <div style={{ marginBlockEnd: '1.25rem' }}>
                <span style={{ display: 'block', fontSize: '0.875rem', fontWeight: 700, marginBlockEnd: '0.4rem' }}>
                  추천 해시태그:
                </span>
                <div className="tag-list">
                  {aiResult.draft.hashtags.map((tag) => (
                    <span key={tag} className="tag-chip">
                      #{tag}
                    </span>
                  ))}
                </div>
              </div>

              {/* 액션 버튼: 스마트에디터 복사 & 1-2 정밀 분석 탭에서 재검수 */}
              <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'center' }}>
                <button type="button" className="btn-primary" onClick={copyDraftToClipboard}>
                  <ClipboardCopy size={18} />
                  제목 + 본문 + 태그 한 번에 복사하기
                </button>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => {
                    setDraftTitle(editableAiTitle);
                    setDraftBody(editableAiBody);
                    setPostMode('text');
                    setActiveTab('post');
                  }}
                >
                  <FileText size={17} />
                  1-2. 형태소·금칙어 정밀 분석기로 보내서 재검수
                </button>
                {copyToast && (
                  <span style={{ fontWeight: 700, color: '#065f46', fontSize: '0.9rem' }}>
                    {copyToast}
                  </span>
                )}
              </div>
            </section>
          )}
        </main>
      )}

      {/* =========================================================
          TAB 5: 블로그 품앗이 댓글 집계 및 참여 현황 교차 점검
      ========================================================= */}
      {activeTab === 'pumasi' && (
        <main>
          <section className="panel-card">
            <form onSubmit={handlePumasiSubmit} action="/api/pumasi/check" method="POST" noValidate>
              <fieldset>
                <legend>블로그 품앗이 댓글 현황 집계 &amp; 참여자 교차 검증</legend>

                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
                    gap: '1.25rem',
                    marginBlockEnd: '1.25rem',
                  }}
                >
                  <div>
                    <label htmlFor="pumasi-urls" className="field-label">
                      1) 댓글을 점검할 블로그 포스팅 URL 목록 (줄바꿈 구분, 최대 10개)
                    </label>
                    <textarea
                      id="pumasi-urls"
                      name="post_urls"
                      required
                      value={pumasiUrls}
                      onChange={(e) => {
                        setPumasiUrls(e.target.value);
                        if (pumasiError) setPumasiError('');
                      }}
                      placeholder="https://blog.naver.com/아이디/223..."
                      style={{ minBlockSize: '140px' }}
                    />
                  </div>

                  <div>
                    <label htmlFor="pumasi-members" className="field-label">
                      2) 품앗이 참여 멤버 목록 (블로그 ID 또는 닉네임, 줄바꿈 구분)
                    </label>
                    <textarea
                      id="pumasi-members"
                      name="participants"
                      value={pumasiMembers}
                      onChange={(e) => setPumasiMembers(e.target.value)}
                      placeholder="참여하기로 한 블로거의 아이디 또는 닉네임을 한 줄에 하나씩 입력하세요."
                      style={{ minBlockSize: '140px' }}
                    />
                  </div>
                </div>

                <div className="form-row" style={{ marginBlockEnd: '1rem' }}>
                  <div style={{ flex: '0 1 260px' }}>
                    <label htmlFor="pumasi-min-chars" className="field-label">
                      성의 댓글 인정 최소 글자 수 (공백 제외)
                    </label>
                    <input
                      id="pumasi-min-chars"
                      name="min_char_length"
                      type="text"
                      inputMode="numeric"
                      value={pumasiMinChars}
                      onChange={(e) =>
                        setPumasiMinChars(Number(e.target.value.replace(/\D/g, '')) || 15)
                      }
                    />
                  </div>

                  <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
                    <button type="submit" className="btn-primary" disabled={pumasiLoading}>
                      <Search size={18} />
                      {pumasiLoading ? '댓글 수집 및 교차 검증 중...' : '품앗이 댓글 현황 점검 시작'}
                    </button>
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => {
                        setPumasiUrls(SAMPLE_PUMASI_URLS);
                        setPumasiMembers(SAMPLE_PUMASI_MEMBERS);
                        setPumasiMinChars(15);
                        runPumasiCheck(SAMPLE_PUMASI_URLS, SAMPLE_PUMASI_MEMBERS, 15);
                      }}
                    >
                      <Sparkles size={16} />
                      샘플 품앗이 데이터로 즉시 테스트
                    </button>
                    {pumasiResult && (
                      <button type="button" className="btn-secondary" onClick={downloadPumasiCsv}>
                        <Download size={16} />
                        품앗이 결과 CSV 다운로드
                      </button>
                    )}
                  </div>
                </div>

                {pumasiError && (
                  <span className="field-error" role="alert" aria-live="polite">
                    {pumasiError}
                  </span>
                )}
              </fieldset>
            </form>
          </section>

          {pumasiResult && (
            <>
              {/* 품앗이 종합 요약 지표 */}
              <section className="panel-card">
                <div className="panel-header">
                  <h2 className="panel-title">
                    <Activity size={20} color="#03c75a" />
                    품앗이 댓글 집계 및 성의도 요약 (최소 {pumasiResult.min_char_length}자 기준)
                  </h2>
                </div>

                <div className="metric-grid">
                  <div className="metric-card">
                    <div className="metric-label">
                      <span>점검 포스팅 수</span>
                      <FileText size={16} color="#475569" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {pumasiResult.summary.total_posts_checked}개
                      </div>
                      <div className="metric-sub">포스팅 댓글 실시간 집계</div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>수집된 총 댓글 수</span>
                      <BarChart3 size={16} color="#0b57d0" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {pumasiResult.summary.total_comments_collected}건
                      </div>
                      <div className="metric-sub">
                        성의 댓글 {pumasiResult.summary.sincere_comments_count}건 / 단문{' '}
                        {pumasiResult.summary.short_comments_count}건
                      </div>
                    </div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-label">
                      <span>참여 멤버 전원 완료</span>
                      <CheckCircle2 size={16} color="#03c75a" />
                    </div>
                    <div className="metric-value-box">
                      <div className="metric-value">
                        {pumasiResult.summary.fully_completed_participants} /{' '}
                        {pumasiResult.summary.total_participants}명
                      </div>
                      <div className="metric-sub">
                        미참여·부분참여{' '}
                        {pumasiResult.summary.total_participants -
                          pumasiResult.summary.fully_completed_participants}
                        명
                      </div>
                    </div>
                  </div>
                </div>
              </section>

              {/* 참여 멤버별 교차 검증 매트릭스 테이블 */}
              {pumasiResult.participant_matrix.length > 0 && (
                <section className="panel-card">
                  <div className="panel-header">
                    <h2 className="panel-title">참여 멤버별 품앗이 이행 현황 교차 검증표</h2>
                  </div>

                  <div
                    tabIndex={0}
                    role="region"
                    aria-labelledby="pumasi-matrix-caption"
                    className="table-wrapper"
                  >
                    <table
                      style={
                        {
                          '--label-2': '"이행 상태 판정"',
                          '--label-3': '"완료 / 미참여 포스트"',
                          '--label-4': '"성의 / 단문 댓글"',
                          '--label-5': '"평균 댓글 글자 수"',
                          '--label-6': '"최근 작성 댓글 미리보기"',
                        } as React.CSSProperties
                      }
                    >
                      <caption id="pumasi-matrix-caption">
                        품앗이 참여 블로거별 댓글 작성 완료 여부 및 평균 글자 수 검증 결과
                      </caption>
                      <thead>
                        <tr>
                          <th>참여 멤버 (ID/닉네임)</th>
                          <th>이행 상태 판정</th>
                          <th>완료 / 미참여</th>
                          <th>성의 / 단문</th>
                          <th>평균 글자 수</th>
                          <th>최근 작성 댓글 미리보기</th>
                        </tr>
                      </thead>
                      <tbody>
                        {pumasiResult.participant_matrix.map((row) => (
                          <tr key={row.participant}>
                            <th>{row.participant}</th>
                            <td>
                              <span
                                className={`badge ${
                                  row.status === 'pass'
                                    ? 'badge-pass'
                                    : row.status === 'warn'
                                    ? 'badge-warn'
                                    : 'badge-fail'
                                }`}
                              >
                                {row.status_label}
                              </span>
                            </td>
                            <td>
                              완료 <strong>{row.completed_posts}건</strong> / 미참여{' '}
                              <span style={{ color: row.missing_posts > 0 ? '#991b1b' : '#64748b' }}>
                                {row.missing_posts}건
                              </span>
                            </td>
                            <td>
                              성의 {row.sincere_posts}건 / 단문 {row.short_posts}건
                            </td>
                            <td>
                              <strong>{row.avg_char_count}자</strong>
                            </td>
                            <td style={{ fontSize: '0.825rem', color: '#475569' }}>
                              {row.latest_comment}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}

              {/* 포스팅별 전체 댓글 상세 내역 */}
              {pumasiResult.posts_report.map((post, pIdx) => (
                <section key={post.post_url} className="panel-card">
                  <div className="panel-header">
                    <h2 className="panel-title">
                      포스팅 #{pIdx + 1} 댓글 목록 ({post.blog_id}/{post.log_no}) — 총{' '}
                      {post.total_comments}건
                    </h2>
                    <a
                      href={post.post_url}
                      target="_blank"
                      rel="noreferrer"
                      style={{
                        color: '#0b57d0',
                        fontWeight: 600,
                        fontSize: '0.875rem',
                        textDecoration: 'none',
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '0.3rem',
                      }}
                    >
                      포스팅 열기 <ExternalLink size={14} />
                    </a>
                  </div>

                  <div
                    tabIndex={0}
                    role="region"
                    aria-labelledby={`post-comments-caption-${pIdx}`}
                    className="table-wrapper"
                  >
                    <table
                      style={
                        {
                          '--label-2': '"댓글 본문"',
                          '--label-3': '"공백제외 글자수"',
                          '--label-4': '"성의 판정"',
                          '--label-5': '"작성 시각"',
                        } as React.CSSProperties
                      }
                    >
                      <caption id={`post-comments-caption-${pIdx}`}>
                        {post.post_url} 에 등록된 댓글 목록 및 글자 수 분석
                      </caption>
                      <thead>
                        <tr>
                          <th>작성자 (닉네임 / ID)</th>
                          <th>댓글 본문</th>
                          <th>공백제외 글자수</th>
                          <th>성의 판정</th>
                          <th>작성 시각</th>
                        </tr>
                      </thead>
                      <tbody>
                        {post.comments.map((c) => (
                          <tr key={c.comment_no}>
                            <th>
                              {c.nickname}{' '}
                              <span style={{ fontWeight: 500, color: '#64748b', fontSize: '0.8rem' }}>
                                ({c.author_id})
                              </span>
                            </th>
                            <td>{c.contents}</td>
                            <td>
                              <strong>{c.char_count}자</strong>
                            </td>
                            <td>
                              {c.char_count >= pumasiResult.min_char_length ? (
                                <span className="badge badge-pass">성의 댓글</span>
                              ) : (
                                <span className="badge badge-warn">
                                  단문 주의 ({pumasiResult.min_char_length}자 미만)
                                </span>
                              )}
                            </td>
                            <td style={{ fontSize: '0.825rem', color: '#64748b' }}>
                              {c.registered_at}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              ))}
            </>
          )}
        </main>
      )}
        </div>
      </div>
    </div>
  );
}
