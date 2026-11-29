import React, { useState, useEffect } from 'react';
import {
  Activity,
  AlertTriangle,
  Award,
  BarChart3,
  CheckCircle2,
  Compass,
  ExternalLink,
  FileSearch,
  Filter,
  Flame,
  Layers,
  Link2,
  ListOrdered,
  Pin,
  PlusCircle,
  RefreshCw,
  Search,
  Sparkles,
  Target,
  Trash2,
  TrendingUp,
  Users,
  XCircle,
} from 'lucide-react';

export interface SuitePanelProps {
  activeMenu: string;
  apiPost: <T = any>(path: string, payload: unknown, fallbackError: string) => Promise<T>;
  onNavigate?: (menu: string) => void;
}

const SAMPLE_TITLE = '성수동 브런치 카페 내돈내산 방문기! 주말 웨이팅 팁과 대표 메뉴 총정리';
const SAMPLE_BODY = `이번 주말에는 성수동 브런치 카페로 유명한 곳에 직접 다녀왔습니다. 성수역 3번 출구에서 도보로 5분 정도 걸리는 위치라 접근성이 무척 좋았고, 매장 앞 주차 공간도 안내받을 수 있어 편리했습니다.

많은 분들이 성수동 브런치 맛집을 찾으실 때 주말 웨이팅 시간을 가장 궁금해하시는데요. 저희는 오전 10시 30분쯤 도착해서 대기 없이 바로 창가 자리에 안내받을 수 있었습니다. 예약 없이 방문하실 분들은 오픈 시간대에 맞춰 방문하시는 것을 추천합니다.

대표 메뉴인 프렌치토스트와 잠봉뵈르 플레이트를 주문했습니다. 가격 대비 양도 푸짐하고 바게트 식감이 겉은 바삭하고 속은 촉촉해서 브런치 메뉴로 손색이 없었습니다.

성수동 브런치 약속이나 주말 데이트 코스를 고민 중이시라면 한 번쯤 방문해 보시길 바랍니다. 이상 직접 결제하고 다녀온 내돈내산 솔직 후기였습니다!`;

// 네이버 블로그 공식 4대 대분류 · 32개 상세 분야 전체
const NAVER_BLOG_CATEGORY_GROUPS: Record<string, string[]> = {
  '엔터테인먼트·예술': [
    '문학·책', '영화', '미술·디자인', '공연·전시', '음악',
    '드라마', '스타·연예인', '만화·애니', '방송',
  ],
  '생활·노하우·쇼핑': [
    '일상·생각', '육아·결혼', '반려동물', '좋은글·이미지',
    '패션·미용', '인테리어·DIY', '요리·레시피', '상품리뷰', '원예·재배',
  ],
  '취미·여가·여행': [
    '게임', '스포츠', '사진', '자동차', '취미',
    '국내여행', '세계여행', '맛집',
  ],
  '지식·동향': [
    'IT·컴퓨터', '사회·정치', '건강·의학', '비즈니스·경제',
    '어학·외국어', '교육·학문',
  ],
};

// 네이버 인플루언서 공식 20개 분야 전체
const NAVER_INFLUENCER_CATEGORIES: string[] = [
  '전체',
  '여행', '푸드', '뷰티', '리빙', '육아',
  '패션', '경제/비즈니스', '운동/레저', '동물/펫', 'IT테크',
  '공연/전시/예술', '어학/교육', '도서', '게임', '생활건강',
  '자동차', '프로스포츠', '영화', '방송/연예', '대중음악',
];

export const SuitePanels: React.FC<SuitePanelProps> = ({ activeMenu, apiPost, onNavigate }) => {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // 공식 API 키 연동 상태 (저장된 키 값은 절대 포함하지 않고 boolean 등록 여부만 보관)
  const [apiStatus, setApiStatus] = useState<any>(null);
  const [adApiKey, setAdApiKey] = useState('');
  const [adSecretKey, setAdSecretKey] = useState('');
  const [adCustomerId, setAdCustomerId] = useState('');
  const [openClientId, setOpenClientId] = useState('');
  const [openClientSecret, setOpenClientSecret] = useState('');
  const [geminiKey, setGeminiKey] = useState('');
  const [apiSaveMsg, setApiSaveMsg] = useState('');
  const [blogGroupFilter, setBlogGroupFilter] = useState<string>('전체');

  // 등록한 블로그 영구 저장 목록 상태
  const [savedBlogs, setSavedBlogs] = useState<any[]>([]);
  const [newBlogToSave, setNewBlogToSave] = useState('');
  const [blogSaveMsg, setBlogSaveMsg] = useState('');

  // 1-2. 블로그 랭킹 상태
  const [brCategory, setBrCategory] = useState('전체');
  const [brMyBlog, setBrMyBlog] = useState('lifenknow');
  const [brTab, setBrTab] = useState<'all' | 'my'>('all');
  const [brData, setBrData] = useState<any>(null);

  // 1-3. 블로그 노출 성과 상태
  const [beBlogInput, setBeBlogInput] = useState('lifenknow');
  const [beData, setBeData] = useState<any>(null);

  // 2-2. 키워드 연결 분석 상태
  const [kcKeyword, setKcKeyword] = useState('성수동 브런치');
  const [kcTab, setKcTab] = useState<'network' | 'extract'>('network');
  const [kcFilter, setKcFilter] = useState<'all' | 'blue_ocean' | 'commercial' | 'high_volume'>('all');
  const [kcData, setKcData] = useState<any>(null);

  // 2-3. 키워드 인사이트 상태
  const [kiSeed, setKiSeed] = useState('성수동 브런치');
  const [kiTab, setKiTab] = useState<'mining' | 'compare'>('mining');
  const [kiSelectedKws, setKiSelectedKws] = useState<string[]>([]);
  const [kiMaxSatFilter, setKiMaxSatFilter] = useState<number>(10);
  const [kiData, setKiData] = useState<any>(null);

  // 2-4. 블루오션 키워드 상태
  const [boCategory, setBoCategory] = useState('전체');
  const [boTier, setBoTier] = useState('전체');
  const [boSeed, setBoSeed] = useState('');
  const [boData, setBoData] = useState<any>(null);

  // 2-5. 통합검색 영역 분석 상태
  const [saArea, setSaArea] = useState('전체');
  const [saCustomKws, setSaCustomKws] = useState('');
  const [saData, setSaData] = useState<any>(null);

  // 2-6. 고단가 상업 키워드 상태
  const [hvGrade, setHvGrade] = useState('전체');
  const [hvQuery, setHvQuery] = useState('');
  const [hvExpandedRow, setHvExpandedRow] = useState<string | null>(null);
  const [hvData, setHvData] = useState<any>(null);

  // 2-7. 키워드 노출 내역 상태
  const [khKeyword, setKhKeyword] = useState('성수동 브런치 카페');
  const [khData, setKhData] = useState<any>(null);

  // 3-1. 포스팅 통합 분석 상태
  const [piMode, setPiMode] = useState<'text' | 'url'>('text');
  const [piTitle, setPiTitle] = useState(SAMPLE_TITLE);
  const [piBody, setPiBody] = useState(SAMPLE_BODY);
  const [piImgCount, setPiImgCount] = useState(9);
  const [piUrl, setPiUrl] = useState('https://blog.naver.com/lifenknow/224469649938');
  const [piData, setPiData] = useState<any>(null);

  // 3-2. 경쟁 포스팅 분석 상태
  const [cpKeyword, setCpKeyword] = useState('성수동 브런치 카페');
  const [cpMode, setCpMode] = useState<'text' | 'url'>('text');
  const [cpTitle, setCpTitle] = useState(SAMPLE_TITLE);
  const [cpBody, setCpBody] = useState(SAMPLE_BODY);
  const [cpImgCount, setCpImgCount] = useState(8);
  const [cpUrl, setCpUrl] = useState('https://blog.naver.com/lifenknow/224469649938');
  const [cpData, setCpData] = useState<any>(null);

  // 3-3. 자완 색인 분석 상태
  const [acKeyword, setAcKeyword] = useState('성수동 브런치');
  const [acMode, setAcMode] = useState<'text' | 'url'>('text');
  const [acTitle, setAcTitle] = useState(SAMPLE_TITLE);
  const [acBody, setAcBody] = useState(SAMPLE_BODY);
  const [acUrl, setAcUrl] = useState('https://blog.naver.com/lifenknow/224469649938');
  const [acData, setAcData] = useState<any>(null);

  // 4-2. 순위 모니터링 상태
  const [rmBlogId, setRmBlogId] = useState('lifenknow');
  const [rmNewKw, setRmNewKw] = useState('');
  const [rmData, setRmData] = useState<any>(null);

  // 4-3. 통합검색 노출 분석 상태
  const [seType, setSeType] = useState<'blog' | 'cafe' | 'website' | 'place'>('blog');
  const [seTarget, setSeTarget] = useState('lifenknow');
  const [seKeywords, setSeKeywords] = useState(
    '성수동 브런치 카페\n성수역 데이트 코스\n맥북 프로 M4 후기\n네이버 블로그 형태소 분석',
  );
  const [seData, setSeData] = useState<any>(null);

  // 5-1. 키워드 챌린지 상태
  const [chCategory, setChCategory] = useState('전체');
  const [chSort, setChSort] = useState('opportunity');
  const [chQuery, setChQuery] = useState('');
  const [chData, setChData] = useState<any>(null);

  // 5-2. 인플 순위 분석 상태
  const [irInput, setIrInput] = useState('in.naver.com/seongsu_master');
  const [irData, setIrData] = useState<any>(null);

  // 5-3. 키챌 색인 분석 상태
  const [ceMode, setCeMode] = useState<'text' | 'url'>('text');
  const [ceTitle, setCeTitle] = useState(SAMPLE_TITLE);
  const [ceBody, setCeBody] = useState(SAMPLE_BODY);
  const [ceUrl, setCeUrl] = useState('https://blog.naver.com/lifenknow/224469649938');
  const [ceData, setCeData] = useState<any>(null);

  // 6-1. 메이트 랭킹 상태
  const [mrCategory, setMrCategory] = useState('전체');
  const [mrData, setMrData] = useState<any>(null);

  // 6-2. 메이트 월간 변동 상태
  const [mtSearch, setMtSearch] = useState('');
  const [mtTab, setMtTab] = useState<'retained' | 'new_entries' | 'dropped'>('retained');
  const [mtData, setMtData] = useState<any>(null);

  // 메뉴 진입 시 기본 데이터 자동 로드 (사전 수집형 화면들)
  useEffect(() => {
    setError('');
    if (!apiStatus) {
      apiPost('/api/config/status', {}, 'API 상태 조회 실패')
        .then((res) => setApiStatus(res))
        .catch(() => {});
    }
    apiPost('/api/blogs/list', {}, '저장된 블로그 목록 조회 실패')
      .then((res) => {
        const list = res.blogs || [];
        setSavedBlogs(list);
        if (list.length > 0) {
          const primaryId = list[0].blog_id;
          setBrMyBlog((prev) => prev || primaryId);
          setBeBlogInput((prev) => prev || primaryId);
          setRmBlogId((prev) => (prev === 'demo' || !prev ? primaryId : prev));
          setSeTarget((prev) => (prev === 'demo' || !prev ? primaryId : prev));
          setIrInput((prev) => (prev === 'in.naver.com/seongsu_master' || !prev ? primaryId : prev));
        }
      })
      .catch(() => {});

    if (activeMenu === 'blog-ranking' && !brData) {
      loadBlogRanking('전체', brMyBlog);
    } else if (activeMenu === 'blog-exposure' && !beData) {
      loadBlogExposure(beBlogInput);
    } else if (activeMenu === 'blue-ocean' && !boData) {
      loadBlueOcean('전체', '전체', '');
    } else if (activeMenu === 'search-area' && !saData) {
      loadSearchArea('전체', '');
    } else if (activeMenu === 'high-value' && !hvData) {
      loadHighValue('전체', '');
    } else if (activeMenu === 'rank-monitoring' && !rmData) {
      loadRankMonitoring(rmBlogId);
    } else if (activeMenu === 'keyword-challenge' && !chData) {
      loadKeywordChallenge('전체', 'opportunity', '');
    } else if (activeMenu === 'mate-ranking' && !mrData) {
      loadMateRanking('전체');
    } else if (activeMenu === 'mate-trend' && !mtData) {
      loadMateTrend('');
    }
  }, [activeMenu]);

  const applySelectedBlogEverywhere = (blogId: string) => {
    setBrMyBlog(blogId);
    setBeBlogInput(blogId);
    setRmBlogId(blogId);
    setSeTarget(blogId);
    setIrInput(blogId);
    setMtSearch(blogId);
    if (activeMenu === 'blog-ranking') {
      setBrTab('my');
      loadBlogRanking(brCategory, blogId);
    } else if (activeMenu === 'blog-exposure') {
      loadBlogExposure(blogId);
    } else if (activeMenu === 'rank-monitoring') {
      loadRankMonitoring(blogId);
    } else if (activeMenu === 'influencer-ranking') {
      loadInfluencerRanking(blogId);
    } else if (activeMenu === 'mate-trend') {
      loadMateTrend(blogId);
    }
  };

  const handleSaveBlog = async () => {
    if (!newBlogToSave.trim()) return;
    setBlogSaveMsg('');
    try {
      const res = await apiPost(
        '/api/blogs/save',
        { blog_input: newBlogToSave.trim(), is_primary: true },
        '블로그 저장 실패',
      );
      setSavedBlogs(res.blogs || []);
      setNewBlogToSave('');
      if (res.saved_blog_id) {
        setBlogSaveMsg(`@${res.saved_blog_id} 블로그가 영구 등록되었습니다!`);
        applySelectedBlogEverywhere(res.saved_blog_id);
      }
    } catch (e: any) {
      setBlogSaveMsg(e.message || '블로그 저장 중 오류 발생');
    }
  };

  const handleDeleteSavedBlog = async (blogId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      const res = await apiPost('/api/blogs/delete', { blog_id: blogId }, '블로그 삭제 실패');
      setSavedBlogs(res.blogs || []);
    } catch {}
  };

  const handleSaveApiConfig = async () => {
    setApiSaveMsg('');
    try {
      const res = await apiPost(
        '/api/config/save',
        {
          naver_ad_api_key: adApiKey || undefined,
          naver_ad_secret_key: adSecretKey || undefined,
          naver_ad_customer_id: adCustomerId || undefined,
          naver_client_id: openClientId || undefined,
          naver_client_secret: openClientSecret || undefined,
          gemini_api_key: geminiKey || undefined,
        },
        'API 키 저장 실패',
      );
      // 저장 즉시 입력창의 모든 키 값을 메모리와 화면에서 완전히 비움 (재노출 원천 차단)
      setAdApiKey('');
      setAdSecretKey('');
      setAdCustomerId('');
      setOpenClientId('');
      setOpenClientSecret('');
      setGeminiKey('');
      setApiStatus(res);
      setApiSaveMsg('API 키가 보안 저장소에 저장되었습니다. 보안을 위해 저장된 키는 화면에 다시 표시되지 않습니다.');
    } catch (e: any) {
      setApiSaveMsg(e.message || 'API 키 저장 중 오류 발생');
    }
  };

  const handleClearApiConfig = async (group: string, label: string) => {
    setApiSaveMsg('');
    try {
      const res = await apiPost('/api/config/clear', { group }, 'API 키 삭제 실패');
      setAdApiKey('');
      setAdSecretKey('');
      setAdCustomerId('');
      setOpenClientId('');
      setOpenClientSecret('');
      setGeminiKey('');
      setApiStatus(res);
      setApiSaveMsg(`${label} 키가 삭제(초기화)되었습니다.`);
    } catch (e: any) {
      setApiSaveMsg(e.message || 'API 키 초기화 중 오류 발생');
    }
  };

  // 네이버 블로그 4대 대분류 · 32개 공식 상세 카테고리 선택기
  const renderNaverBlogCategories = (
    selectedCat: string,
    onSelect: (cat: string) => void,
  ) => {
    const groupNames = ['전체', ...Object.keys(NAVER_BLOG_CATEGORY_GROUPS)];
    const subCategories =
      blogGroupFilter === '전체'
        ? Object.values(NAVER_BLOG_CATEGORY_GROUPS).flat()
        : NAVER_BLOG_CATEGORY_GROUPS[blogGroupFilter] || [];

    return (
      <div style={{ marginTop: '0.85rem', marginBottom: '1rem' }}>
        <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap', alignItems: 'center', marginBottom: '0.6rem' }}>
          <span className="text-muted" style={{ fontSize: '0.82rem', fontWeight: 600 }}>
            네이버 공식 4대 대분류:
          </span>
          {groupNames.map((grp) => (
            <button
              key={grp}
              type="button"
              className={`btn-secondary ${blogGroupFilter === grp && (grp !== '전체' || selectedCat === '전체') ? 'active-chip' : ''}`}
              onClick={() => {
                setBlogGroupFilter(grp);
                if (grp === '전체') {
                  onSelect('전체');
                } else {
                  onSelect(grp);
                }
              }}
            >
              {grp}
            </button>
          ))}
        </div>

        <div
          style={{
            display: 'flex',
            gap: '0.4rem',
            flexWrap: 'wrap',
            padding: '0.75rem',
            background: '#f8fafc',
            borderRadius: '10px',
            border: '1px solid #e2e8f0',
          }}
        >
          <button
            type="button"
            className={`btn-secondary ${selectedCat === '전체' ? 'active-chip' : ''}`}
            style={{ fontSize: '0.8rem', padding: '0.3rem 0.65rem' }}
            onClick={() => onSelect('전체')}
          >
            전체 (32개 분야 통합)
          </button>
          {subCategories.map((cat) => (
            <button
              key={cat}
              type="button"
              className={`btn-secondary ${selectedCat === cat ? 'active-chip' : ''}`}
              style={{ fontSize: '0.8rem', padding: '0.3rem 0.65rem' }}
              onClick={() => onSelect(cat)}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>
    );
  };

  // 상단 실시간 크롤링 & 공식 API 키 연동 상태 배너 + 등록된 내 블로그 영구 보관 바
  const renderApiConfigBanner = () => (
    <div
      className="card-box"
      style={{
        marginBottom: '1rem',
        padding: '0.8rem 1.1rem',
        background: '#f8fafc',
        border: '1px solid #cbd5e1',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', flexWrap: 'wrap', fontSize: '0.84rem' }}>
          <strong>실시간 데이터 연동:</strong>
          <span className="pill-badge pass">네이버 통합검색·자동완성·RSS 라이브 크롤러: 활성</span>
          <span className={`pill-badge ${apiStatus?.searchad_configured ? 'pass' : 'warn'}`}>
            검색광고 API: {apiStatus?.searchad_configured ? '등록 완료 (비공개 잠금)' : '미등록'}
          </span>
          <span className={`pill-badge ${apiStatus?.openapi_configured ? 'pass' : 'warn'}`}>
            오픈 API: {apiStatus?.openapi_configured ? '등록 완료 (비공개 잠금)' : '미등록'}
          </span>
          <span className={`pill-badge ${apiStatus?.gemini_configured ? 'pass' : 'neutral'}`}>
            Gemini API: {apiStatus?.gemini_configured ? '등록 완료 (비공개 잠금)' : '미등록'}
          </span>
        </div>
        {onNavigate && activeMenu !== 'api-settings' && (
          <button
            type="button"
            className="btn-secondary"
            style={{ fontSize: '0.8rem', padding: '0.32rem 0.75rem' }}
            onClick={() => onNavigate('api-settings')}
          >
            API 키 입력 화면 이동 🔒
          </button>
        )}
      </div>

      {/* 등록한 블로그 영구 저장 및 원클릭 선택 바 */}
      <div
        style={{
          marginTop: '0.7rem',
          paddingTop: '0.7rem',
          borderTop: '1px dashed #cbd5e1',
          display: 'flex',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '0.5rem',
        }}
      >
        <strong style={{ fontSize: '0.84rem' }}>등록된 블로그 ({savedBlogs.length}):</strong>
        {savedBlogs.length === 0 ? (
          <span className="text-muted" style={{ fontSize: '0.82rem' }}>
            아직 저장된 블로그가 없습니다. 우측에서 내 블로그 ID를 등록하면 계속 유지됩니다.
          </span>
        ) : (
          savedBlogs.map((b: any) => (
            <button
              key={b.blog_id}
              type="button"
              className={`btn-secondary ${brMyBlog === b.blog_id ? 'active-chip' : ''}`}
              style={{ fontSize: '0.8rem', padding: '0.26rem 0.65rem', display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}
              onClick={() => applySelectedBlogEverywhere(b.blog_id)}
              title={`${b.blog_title} (${b.category}) — 클릭하면 현재 메뉴에 즉시 적용됩니다`}
            >
              <span>{b.is_primary ? '★' : '•'} @{b.blog_id} ({b.blog_title.slice(0, 12)})</span>
              <span
                style={{ marginLeft: '0.2rem', color: '#dc2626', fontWeight: 700 }}
                onClick={(e) => handleDeleteSavedBlog(b.blog_id, e)}
                title="저장 목록에서 삭제"
              >
                ×
              </span>
            </button>
          ))
        )}

        <div style={{ display: 'flex', gap: '0.4rem', marginLeft: 'auto', alignItems: 'center' }}>
          <input
            type="text"
            className="text-input"
            style={{ width: '210px', padding: '0.3rem 0.6rem', fontSize: '0.82rem' }}
            value={newBlogToSave}
            onChange={(e) => setNewBlogToSave(e.target.value)}
            placeholder="블로그 ID 또는 URL 영구 등록"
          />
          <button
            type="button"
            className="btn-primary"
            style={{ fontSize: '0.8rem', padding: '0.32rem 0.75rem' }}
            onClick={handleSaveBlog}
          >
            + 블로그 저장
          </button>
          {blogSaveMsg && (
            <span style={{ fontSize: '0.8rem', color: '#059669', fontWeight: 600 }}>{blogSaveMsg}</span>
          )}
        </div>
      </div>
    </div>
  );

  const wrapCall = async (fn: () => Promise<void>) => {
    setError('');
    setLoading(true);
    try {
      await fn();
    } catch (e: any) {
      setError(e.message || '요청 처리 중 오류가 발생했습니다.');
    } finally {
      setLoading(false);
    }
  };

  const loadBlogRanking = (cat: string, myBlog: string) =>
    wrapCall(async () => {
      const res = await apiPost('/api/blog/ranking', { category: cat, my_blog_input: myBlog }, '블로그 랭킹 조회 실패');
      setBrData(res);
    });

  const loadBlogExposure = (blogIn: string) =>
    wrapCall(async () => {
      const res = await apiPost('/api/blog/exposure-performance', { blog_input: blogIn }, '블로그 노출 성과 조회 실패');
      setBeData(res);
    });

  const loadKeywordConnection = (kw: string) =>
    wrapCall(async () => {
      const res = await apiPost('/api/keyword/connection', { keyword: kw }, '키워드 연결 분석 실패');
      setKcData(res);
    });

  const loadKeywordInsight = (seed: string, bulkList?: string[]) =>
    wrapCall(async () => {
      const res = await apiPost('/api/keyword/insight', { seed_keyword: seed, bulk_keywords: bulkList }, '키워드 인사이트 분석 실패');
      setKiData(res);
      if (!bulkList && res.mining_items) {
        setKiSelectedKws(res.mining_items.slice(0, 10).map((i: any) => i.keyword));
      }
    });

  const loadBlueOcean = (cat: string, tier: string, seed: string) =>
    wrapCall(async () => {
      const res = await apiPost('/api/keyword/blue-ocean', { category: cat, tier_filter: tier, custom_seed: seed || null }, '블루오션 키워드 조회 실패');
      setBoData(res);
    });

  const loadSearchArea = (area: string, customText: string) =>
    wrapCall(async () => {
      const kws = customText.split(/[\n,]+/).map((s) => s.trim()).filter(Boolean);
      const res = await apiPost('/api/keyword/search-area', { area_filter: area, custom_keywords: kws.length ? kws : null }, '통합검색 영역 분석 실패');
      setSaData(res);
    });

  const loadHighValue = (grade: string, q: string) =>
    wrapCall(async () => {
      const res = await apiPost('/api/keyword/high-value', { grade_filter: grade, search_query: q || null }, '고단가 키워드 조회 실패');
      setHvData(res);
    });

  const loadKeywordHistory = (kw: string) =>
    wrapCall(async () => {
      const res = await apiPost('/api/keyword/history', { keyword: kw }, '키워드 노출 내역 조회 실패');
      setKhData(res);
    });

  const loadPostIntegrated = () =>
    wrapCall(async () => {
      const res = await apiPost(
        '/api/post/integrated',
        { mode: piMode, title: piTitle, body: piBody, image_count: piImgCount, post_url: piUrl },
        '포스팅 통합 분석 실패',
      );
      setPiData(res);
    });

  const loadCompetitorAnalysis = () =>
    wrapCall(async () => {
      const res = await apiPost(
        '/api/post/competitor',
        {
          keyword: cpKeyword,
          my_mode: cpMode,
          my_title: cpTitle,
          my_body: cpBody,
          my_image_count: cpImgCount,
          my_post_url: cpUrl,
        },
        '경쟁 포스팅 비교 분석 실패',
      );
      setCpData(res);
    });

  const loadAutocompleteIndex = () =>
    wrapCall(async () => {
      const res = await apiPost(
        '/api/post/autocomplete-index',
        { seed_keyword: acKeyword, mode: acMode, title: acTitle, body: acBody, post_url: acUrl },
        '자완 색인 분석 실패',
      );
      setAcData(res);
    });

  const loadRankMonitoring = (blogIn: string) =>
    wrapCall(async () => {
      const res = await apiPost('/api/rank/monitoring/list', { blog_input: blogIn }, '순위 모니터링 조회 실패');
      setRmData(res);
    });

  const addMonitorKw = () =>
    wrapCall(async () => {
      const res = await apiPost('/api/rank/monitoring/add', { blog_input: rmBlogId, keyword: rmNewKw }, '모니터링 키워드 추가 실패');
      setRmNewKw('');
      setRmData(res);
    });

  const removeMonitorKw = (kw: string) =>
    wrapCall(async () => {
      const res = await apiPost('/api/rank/monitoring/remove', { blog_input: rmBlogId, keyword: kw }, '모니터링 키워드 삭제 실패');
      setRmData(res);
    });

  const refreshMonitorKws = () =>
    wrapCall(async () => {
      const res = await apiPost('/api/rank/monitoring/refresh', { blog_input: rmBlogId }, '전체 순위 갱신 실패');
      setRmData(res);
    });

  const loadSearchExposure = () =>
    wrapCall(async () => {
      const kws = seKeywords.split(/[\n,]+/).map((s) => s.trim()).filter(Boolean);
      const res = await apiPost(
        '/api/rank/search-exposure',
        { target_type: seType, target_input: seTarget, keywords: kws },
        '통합검색 노출 분석 실패',
      );
      setSeData(res);
    });

  const loadKeywordChallenge = (cat: string, sort: string, q: string) =>
    wrapCall(async () => {
      const res = await apiPost(
        '/api/influencer/challenge',
        { category: cat, sort_by: sort, search_query: q || null },
        '키워드 챌린지 분석 실패',
      );
      setChData(res);
    });

  const loadInfluencerRanking = (infIn: string) =>
    wrapCall(async () => {
      const res = await apiPost('/api/influencer/ranking', { influencer_input: infIn }, '인플루언서 순위 조회 실패');
      setIrData(res);
    });

  const loadChallengeExtract = () =>
    wrapCall(async () => {
      const res = await apiPost(
        '/api/influencer/extract',
        { mode: ceMode, title: ceTitle, body: ceBody, post_url: ceUrl },
        '키챌 색인 분석 실패',
      );
      setCeData(res);
    });

  const loadMateRanking = (cat: string) =>
    wrapCall(async () => {
      const res = await apiPost('/api/mate/ranking', { category: cat }, '메이트 랭킹 조회 실패');
      setMrData(res);
    });

  const loadMateTrend = (q: string) =>
    wrapCall(async () => {
      const res = await apiPost('/api/mate/trend', { blog_search: q || null }, '메이트 월간 변동 조회 실패');
      setMtData(res);
    });

  const renderError = () => (
    <>
      {renderApiConfigBanner()}
      {error ? (
        <div className="alert-banner danger" role="alert" style={{ marginBottom: '1rem' }}>
          <AlertTriangle size={18} />
          <span>{error}</span>
        </div>
      ) : null}
    </>
  );

  // =====================================================================
  // 1-2. 블로그 랭킹 (/guide/blog-ranking)
  // =====================================================================
  if (activeMenu === 'blog-ranking') {
    return (
      <section className="panel-section">
        <div className="card-box">
          <div className="section-header-row">
            <div>
              <h2 className="section-title">
                <Award size={20} /> 블로그 랭킹 — 주차별 네이버 통합검색 상위 노출 순위 (4대 대분류 · 32개 공식 주제)
              </h2>
              <p className="section-desc">
                일일 방문자 수가 아닌, 실제 네이버 통합검색 첫 화면에 상위 노출된 키워드 실적을 기준으로 매긴 전체 블로그 순위와 내 랭킹 백분율을 32개 네이버 블로그 공식 분야별로 확인합니다.
              </p>
            </div>
            {brData && <span className="pill-badge pass">{brData.round_label}</span>}
          </div>

          <div className="mode-switch" style={{ marginBottom: '1rem' }}>
            <button
              type="button"
              className={`mode-btn ${brTab === 'all' ? 'active' : ''}`}
              onClick={() => setBrTab('all')}
            >
              전체 블로그 랭킹 리더보드
            </button>
            <button
              type="button"
              className={`mode-btn ${brTab === 'my' ? 'active' : ''}`}
              onClick={() => setBrTab('my')}
            >
              내 랭킹 &amp; 상위 백분율 확인
            </button>
          </div>

          {renderNaverBlogCategories(brCategory, (cat) => {
            setBrCategory(cat);
            loadBlogRanking(cat, brMyBlog);
          })}

          <div style={{ display: 'flex', gap: '0.6rem', alignItems: 'center' }}>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '320px' }}
              value={brMyBlog}
              onChange={(e) => setBrMyBlog(e.target.value)}
              placeholder="내 블로그 ID 또는 URL (예: demo)"
            />
            <button
              type="button"
              className="btn-primary"
              disabled={loading}
              onClick={() => {
                setBrTab('my');
                loadBlogRanking(brCategory, brMyBlog);
              }}
            >
              {loading ? '산출 중...' : '내 블로그 랭킹 측정'}
            </button>
          </div>
        </div>

        {renderError()}

        {brData && brTab === 'my' && brData.my_ranking && (
          <div className="card-box" style={{ marginTop: '1.25rem' }}>
            <h3 className="subsection-title">
              내 블로그 실전 체급 진단: {brData.my_ranking.blog_title} (@{brData.my_ranking.blog_id})
            </h3>
            <div className="kpi-grid" style={{ marginTop: '0.85rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">실전 블로그 체급 (15단계)</span>
                <strong className="kpi-value" style={{ fontSize: '1.25rem' }}>{brData.my_ranking.tier_grade}</strong>
                <span className="kpi-sub">체급 종합 점수: {brData.my_ranking.ranking_score} / 1,000점 (상위 {brData.my_ranking.top_percentile_pct}%)</span>
              </div>
              <div className="kpi-card highlight" style={{ borderColor: '#2563eb', background: '#eff6ff' }}>
                <span className="kpi-label">1페이지 진입 가능 적정 검색량</span>
                <strong className="kpi-value" style={{ color: '#1d4ed8', fontSize: '1.25rem' }}>
                  {brData.my_ranking.winnable_volume_range || '월 400 ~ 1,200회'}
                </strong>
                <span className="kpi-sub">{brData.my_ranking.winnable_doc_limit || '경쟁 문서수 2,500건 이하 권장'}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">일평균 조회 · 누적 방문</span>
                <strong className="kpi-value">{brData.my_ranking.avg_daily_visitors ?? 0}명 / 일</strong>
                <span className="kpi-sub">누적 {(brData.my_ranking.total_visitors || 0).toLocaleString()}명 · 총 게시글 {brData.my_ranking.total_posts || 0}개</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">실유입 키워드 최고 검색량</span>
                <strong className="kpi-value">월 {(brData.my_ranking.max_inflow_kw_volume || 0).toLocaleString()}회</strong>
                <span className="kpi-sub">확인된 실유입 키워드 {brData.my_ranking.inflow_keywords_count || 0}개 · 검색유입 {brData.my_ranking.search_inflow_ratio_pct || 0}%</span>
              </div>
            </div>

            {brData.my_ranking.score_breakdown && (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.6rem', marginTop: '0.85rem', padding: '0.75rem', background: '#f8fafc', borderRadius: '10px', border: '1px solid #e2e8f0', fontSize: '0.84rem' }}>
                <div><strong>① 트래픽 체급:</strong> {brData.my_ranking.score_breakdown.traffic_score} / {brData.my_ranking.score_breakdown.traffic_max}점</div>
                <div><strong>② 콘텐츠 축적:</strong> {brData.my_ranking.score_breakdown.content_score} / {brData.my_ranking.score_breakdown.content_max}점</div>
                <div><strong>③ 유입키워드 검색량:</strong> {brData.my_ranking.score_breakdown.keyword_volume_score} / {brData.my_ranking.score_breakdown.keyword_volume_max}점</div>
                <div><strong>④ 색인·검색유입 비중:</strong> {brData.my_ranking.score_breakdown.index_inflow_score} / {brData.my_ranking.score_breakdown.index_inflow_max}점</div>
              </div>
            )}

            <div className="alert-banner pass" style={{ marginTop: '1rem' }}>
              <CheckCircle2 size={18} />
              <span>{brData.my_ranking.improvement_advice}</span>
            </div>
          </div>
        )}

        {brData && (
          <div className="card-box" style={{ marginTop: '1.25rem' }}>
            <h3 className="subsection-title">주차별 통합검색 노출 랭킹 리더보드 ({brData.selected_category})</h3>
            <div className="table-scroll-container" tabIndex={0}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>순위</th>
                    <th>블로그명 (ID)</th>
                    <th>주제 분야</th>
                    <th>티어</th>
                    <th className="num-col">체급 점수(1000점)</th>
                    <th className="num-col">통합검색 노출 키워드</th>
                    <th className="num-col">TOP 3 키워드</th>
                    <th className="num-col">평균 순위</th>
                    <th>1P 노출 키워드 (월 검색량)</th>
                  </tr>
                </thead>
                <tbody>
                  {brData.leaderboard.map((row: any) => (
                    <tr key={row.blog_id}>
                      <td><strong>{row.rank}위</strong></td>
                      <td>
                        <strong>{row.blog_title}</strong>
                        <div className="text-muted">@{row.blog_id} ({row.nickname})</div>
                      </td>
                      <td><span className="pill-badge neutral">{row.category}</span></td>
                      <td><span className="pill-badge pass">{row.tier_grade}</span></td>
                      <td className="num-col"><strong>{row.ranking_score.toLocaleString()}</strong></td>
                      <td className="num-col">{row.exposed_keywords_count}개</td>
                      <td className="num-col">{row.top3_count}개</td>
                      <td className="num-col">{row.avg_rank}위</td>
                      <td>
                        <span className={`pill-badge ${row.rank_delta.startsWith('+') ? 'pass' : 'neutral'}`}>
                          {row.rank_delta}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    );
  }

  // =====================================================================
  // 1-3. 블로그 노출 성과 (/guide/blog-exposure)
  // =====================================================================
  if (activeMenu === 'blog-exposure') {
    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <TrendingUp size={20} /> 블로그 노출 성과 — 노출 키워드 및 글별 회차 기록
          </h2>
          <p className="section-desc">
            내 블로그의 글들이 네이버 통합검색 첫 화면에서 어떤 키워드로 몇 번째 자리에 노출되었는지 회차별로 모아 확인하고, 순위에서 밀려난 '다시 써볼 키워드'를 발굴합니다.
          </p>
          <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.85rem' }}>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '340px' }}
              value={beBlogInput}
              onChange={(e) => setBeBlogInput(e.target.value)}
              placeholder="블로그 ID 또는 URL (예: demo)"
            />
            <button
              type="button"
              className="btn-primary"
              disabled={loading}
              onClick={() => loadBlogExposure(beBlogInput)}
            >
              {loading ? '조회 중...' : '노출 성과 기록 조회'}
            </button>
          </div>
        </div>

        {renderError()}

        {beData && (
          <>
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">누적 추적 키워드</span>
                <strong className="kpi-value">{beData.summary.total_tracked_keywords}개</strong>
                <span className="kpi-sub">{beData.round_info}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">현재 통합검색 노출 중</span>
                <strong className="kpi-value">{beData.summary.currently_exposed_count}개</strong>
                <span className="kpi-sub">1페이지 유지 키워드</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">TOP 3 상위 안착</span>
                <strong className="kpi-value">{beData.summary.top3_exposed_count}개</strong>
                <span className="kpi-sub">핵심 트래픽 유입원</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">회차 이탈 (재공략 추천)</span>
                <strong className="kpi-value">{beData.summary.dropped_retry_count}개</strong>
                <span className="kpi-sub">다시 글을 써볼 기회 키워드</span>
              </div>
            </div>

            <div className="card-box" style={{ marginTop: '1.25rem' }}>
              <h3 className="subsection-title">모든 노출 키워드 &amp; 회차별 순위 기록표</h3>
              <div className="table-scroll-container" tabIndex={0}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>노출 키워드</th>
                      <th className="num-col">월간 검색량</th>
                      <th>매칭된 포스팅 제목</th>
                      {beData.rounds.map((r: string) => (
                        <th key={r} className="num-col">{r} 회차</th>
                      ))}
                      <th className="num-col">최고 순위</th>
                      <th>현재 상태</th>
                    </tr>
                  </thead>
                  <tbody>
                    {beData.keyword_records.map((rec: any, i: number) => (
                      <tr key={i}>
                        <td><strong>{rec.keyword}</strong></td>
                        <td className="num-col">{rec.total_volume.toLocaleString()}</td>
                        <td>
                          <a href={rec.post_url} target="_blank" rel="noreferrer" className="table-link">
                            {rec.post_title} <ExternalLink size={12} />
                          </a>
                          <div className="text-muted">발행일: {rec.published_date}</div>
                        </td>
                        {rec.round_ranks.map((rk: number | null, rIdx: number) => (
                          <td key={rIdx} className="num-col">
                            {rk ? <span className="pill-badge pass">{rk}위</span> : <span className="text-muted">-</span>}
                          </td>
                        ))}
                        <td className="num-col"><strong>{rec.best_rank}위</strong></td>
                        <td>
                          <span className={`pill-badge ${rec.current_rank ? 'pass' : 'warn'}`}>
                            {rec.status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </section>
    );
  }

  // =====================================================================
  // 2-2. 키워드 연결 분석 (/guide/keyword-connection)
  // =====================================================================
  if (activeMenu === 'keyword-connection') {
    const filteredNodes = kcData?.network_tab?.nodes?.filter(
      (n: any) => kcFilter === 'all' || n.group === 'center' || n.category_tag === kcFilter,
    ) || [];

    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <Link2 size={20} /> 키워드 연결 분석 — 연관 검색어 네트워크 &amp; 상위노출 글 서브 키워드 추출
          </h2>
          <p className="section-desc">
            단일 키워드만 반복하지 않고 검색 엔진이 문서의 전문성을 높이 평가하도록 연관 검색어 연결망(탭 1)과 현재 상위 노출 글들이 공통으로 포함하고 있는 서브 키워드(탭 2)를 추출합니다.
          </p>
          <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.85rem' }}>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '340px' }}
              value={kcKeyword}
              onChange={(e) => setKcKeyword(e.target.value)}
              placeholder="분석할 중심 키워드 (예: 성수동 브런치)"
            />
            <button
              type="button"
              className="btn-primary"
              disabled={loading}
              onClick={() => loadKeywordConnection(kcKeyword)}
            >
              {loading ? '분석 중...' : '키워드 연결 분석 실행'}
            </button>
          </div>
        </div>

        {renderError()}

        {kcData && (
          <div className="card-box" style={{ marginTop: '1.25rem' }}>
            <div className="mode-switch" style={{ marginBottom: '1rem' }}>
              <button
                type="button"
                className={`mode-btn ${kcTab === 'network' ? 'active' : ''}`}
                onClick={() => setKcTab('network')}
              >
                탭 1: 연관 검색어 연결 그래프 (Basic)
              </button>
              <button
                type="button"
                className={`mode-btn ${kcTab === 'extract' ? 'active' : ''}`}
                onClick={() => setKcTab('extract')}
              >
                탭 2: 상위노출 글에서 서브 키워드 추출 (Premium)
              </button>
            </div>

            {kcTab === 'network' ? (
              <>
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
                  {[
                    ['all', '전체 연결 키워드'],
                    ['blue_ocean', '블루오션 (포화도 낮음)'],
                    ['commercial', '상업성·전환 키워드'],
                    ['high_volume', '고검색량 핵심어'],
                  ].map(([k, label]) => (
                    <button
                      key={k}
                      type="button"
                      className={`btn-secondary ${kcFilter === k ? 'active-chip' : ''}`}
                      onClick={() => setKcFilter(k as any)}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                {/* 시각적 노드 맵 */}
                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fill, minmax(210px, 1fr))',
                    gap: '0.75rem',
                    padding: '1rem',
                    background: '#f8fafc',
                    borderRadius: '12px',
                    border: '1px solid #e2e8f0',
                  }}
                >
                  {filteredNodes.map((node: any) => (
                    <div
                      key={node.id}
                      style={{
                        padding: '0.85rem',
                        borderRadius: '10px',
                        background: node.group === 'center' ? '#ecfdf5' : '#ffffff',
                        border: node.group === 'center' ? '2px solid #059669' : '1px solid #cbd5e1',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <strong>{node.label}</strong>
                        <span className={`pill-badge ${node.category_tag === 'blue_ocean' ? 'pass' : 'neutral'}`}>
                          {node.group === 'center' ? '중심어' : node.category_tag === 'blue_ocean' ? '블루오션' : node.category_tag === 'commercial' ? '상업성' : '연관어'}
                        </span>
                      </div>
                      <div className="text-muted" style={{ marginTop: '0.4rem', fontSize: '0.82rem' }}>
                        검색량 {node.total_volume.toLocaleString()} · 문서 {node.monthly_docs.toLocaleString()} · 포화도 {node.saturation_ratio}
                      </div>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <div className="table-scroll-container" tabIndex={0}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>순위</th>
                      <th>상위글 공통 서브 키워드</th>
                      <th>조합 예시</th>
                      <th className="num-col">상위글 포함률</th>
                      <th className="num-col">평균 등장 횟수</th>
                      <th>권장 배치 위치</th>
                      <th>선정 이유 및 SEO 효과</th>
                    </tr>
                  </thead>
                  <tbody>
                    {kcData.top_posts_extract_tab.extracted_subkeywords.map((row: any) => (
                      <tr key={row.rank}>
                        <td><strong>{row.rank}</strong></td>
                        <td><strong>{row.sub_keyword}</strong></td>
                        <td><span className="pill-badge pass">{row.combined_keyword}</span></td>
                        <td className="num-col"><strong>{row.doc_inclusion_rate_pct}%</strong></td>
                        <td className="num-col">{row.avg_frequency}회</td>
                        <td>{row.recommended_section}</td>
                        <td>{row.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </section>
    );
  }

  // =====================================================================
  // 2-3. 키워드 인사이트 (/guide/keyword-insight)
  // =====================================================================
  if (activeMenu === 'keyword-insight') {
    const toggleSelectKw = (kw: string) => {
      setKiSelectedKws((prev) => (prev.includes(kw) ? prev.filter((x) => x !== kw) : [...prev, kw]));
    };

    const filteredCompare = (kiData?.comparison_table || []).filter(
      (r: any) => r.saturation_ratio <= kiMaxSatFilter,
    );

    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <Compass size={20} /> 키워드 인사이트 — 키워드 마이닝(확장) &amp; 최대 100개 대량 비교
          </h2>
          <p className="section-desc">
            키워드를 넓게 펼쳐 후보를 찾는 <strong>마이닝 탭</strong>과, 고른 후보들을 한 표에 나란히 놓고 검색량·문서수·입찰가를 수치로 견주는 <strong>대량비교 탭</strong>으로 구성됩니다.
          </p>
          <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.85rem' }}>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '340px' }}
              value={kiSeed}
              onChange={(e) => setKiSeed(e.target.value)}
              placeholder="마이닝 시드 키워드 (예: 성수동 브런치)"
            />
            <button
              type="button"
              className="btn-primary"
              disabled={loading}
              onClick={() => loadKeywordInsight(kiSeed)}
            >
              {loading ? '마이닝 중...' : '후보 키워드 대량 마이닝'}
            </button>
          </div>
        </div>

        {renderError()}

        {kiData && (
          <div className="card-box" style={{ marginTop: '1.25rem' }}>
            <div className="mode-switch" style={{ marginBottom: '1rem' }}>
              <button
                type="button"
                className={`mode-btn ${kiTab === 'mining' ? 'active' : ''}`}
                onClick={() => setKiTab('mining')}
              >
                탭 1: 키워드 마이닝 ({kiData.mining_count}개 발굴 · 선택 {kiSelectedKws.length}개)
              </button>
              <button
                type="button"
                className={`mode-btn ${kiTab === 'compare' ? 'active' : ''}`}
                onClick={() => {
                  setKiTab('compare');
                  if (kiSelectedKws.length > 0) {
                    loadKeywordInsight(kiSeed, kiSelectedKws);
                  }
                }}
              >
                탭 2: 선택한 키워드 나란히 대량 비교 ({kiSelectedKws.length}개)
              </button>
            </div>

            {kiTab === 'mining' ? (
              <div>
                <p className="text-muted" style={{ marginBottom: '0.75rem' }}>
                  비교할 키워드 카드를 클릭해 체크한 뒤 상단 <strong>[탭 2: 선택한 키워드 나란히 대량 비교]</strong>를 누르세요.
                </p>
                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))',
                    gap: '0.7rem',
                  }}
                >
                  {kiData.mining_items.map((item: any) => {
                    const checked = kiSelectedKws.includes(item.keyword);
                    return (
                      <div
                        key={item.keyword}
                        onClick={() => toggleSelectKw(item.keyword)}
                        style={{
                          cursor: 'pointer',
                          padding: '0.8rem',
                          borderRadius: '10px',
                          border: checked ? '2px solid #059669' : '1px solid #e2e8f0',
                          background: checked ? '#f0fdf4' : '#ffffff',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                          <strong>{item.keyword}</strong>
                          <input type="checkbox" checked={checked} readOnly />
                        </div>
                        <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap', marginTop: '0.45rem' }}>
                          {item.chips.map((c: string) => (
                            <span
                              key={c}
                              className={`pill-badge ${c === '블루오션' ? 'pass' : c === '상업성' ? 'warn' : 'neutral'}`}
                            >
                              {c}
                            </span>
                          ))}
                        </div>
                        <div className="text-muted" style={{ marginTop: '0.4rem', fontSize: '0.8rem' }}>
                          총 검색 {item.total_volume.toLocaleString()} · 포화도 {item.saturation_ratio}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : (
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
                  <Filter size={16} />
                  <span>포화도 필터 (최대 허용 포화도):</span>
                  {[1.5, 3.0, 5.0, 10.0].map((v) => (
                    <button
                      key={v}
                      type="button"
                      className={`btn-secondary ${kiMaxSatFilter === v ? 'active-chip' : ''}`}
                      onClick={() => setKiMaxSatFilter(v)}
                    >
                      {v === 10.0 ? '전체 보기' : `포화도 ≤ ${v}`}
                    </button>
                  ))}
                </div>
                <div className="table-scroll-container" tabIndex={0}>
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>#</th>
                        <th>키워드</th>
                        <th className="num-col">PC 검색량</th>
                        <th className="num-col">모바일 검색량</th>
                        <th className="num-col">총 검색량</th>
                        <th className="num-col">월간 문서수</th>
                        <th className="num-col">포화도</th>
                        <th>경쟁 강도</th>
                        <th className="num-col">1P 블로그 영역수</th>
                        <th className="num-col">3순위 입찰가</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredCompare.map((r: any) => (
                        <tr key={r.keyword}>
                          <td>{r.index}</td>
                          <td><strong>{r.keyword}</strong></td>
                          <td className="num-col">{r.pc_volume.toLocaleString()}</td>
                          <td className="num-col">{r.mobile_volume.toLocaleString()}</td>
                          <td className="num-col"><strong>{r.total_volume.toLocaleString()}</strong></td>
                          <td className="num-col">{r.monthly_blog_docs.toLocaleString()}</td>
                          <td className="num-col">{r.saturation_ratio}</td>
                          <td>
                            <span className={`pill-badge ${r.competition_level.includes('낮음') ? 'pass' : 'neutral'}`}>
                              {r.competition_level}
                            </span>
                          </td>
                          <td className="num-col">{r.blog_slots_in_top10}칸</td>
                          <td className="num-col">{r.max_bid_3rd.toLocaleString()}원</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}
      </section>
    );
  }

  // =====================================================================
  // 2-4. 블루오션 키워드 (/guide/blue-ocean-keyword)
  // =====================================================================
  if (activeMenu === 'blue-ocean') {
    const tiers = ['전체', '입문', '초급', '중급'];
    return (
      <section className="panel-section">
        <div className="card-box">
          <div className="section-header-row">
            <div>
              <h2 className="section-title">
                <Sparkles size={20} /> 블루오션 키워드 — 통합검색 1페이지 빈자리 찾기 (32개 공식 주제 전체)
              </h2>
              <p className="section-desc">
                통합검색 1페이지 상위 10칸 가운데 블로그 칸이 열려 있거나 카페·지식iN·하위 지수 블로그가 섞여 있어 신규 진입이 수월한 알짜 키워드를 네이버 32개 공식 주제별·체급별로 모았습니다.
              </p>
            </div>
            {boData && <span className="pill-badge pass">{boData.round_label}</span>}
          </div>

          {renderNaverBlogCategories(boCategory, (cat) => {
            setBoCategory(cat);
            loadBlueOcean(cat, boTier, boSeed);
          })}

          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginTop: '0.6rem', alignItems: 'center' }}>
            <span className="text-muted">권장 블로그 체급:</span>
            {tiers.map((t) => (
              <button
                key={t}
                type="button"
                className={`btn-secondary ${boTier === t ? 'active-chip' : ''}`}
                onClick={() => {
                  setBoTier(t);
                  loadBlueOcean(boCategory, t, boSeed);
                }}
              >
                {t}
              </button>
            ))}
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '240px', marginLeft: 'auto' }}
              value={boSeed}
              onChange={(e) => setBoSeed(e.target.value)}
              placeholder="특정 주제어 추가 탐색 (선택)"
            />
            <button
              type="button"
              className="btn-primary"
              disabled={loading}
              onClick={() => loadBlueOcean(boCategory, boTier, boSeed)}
            >
              탐색
            </button>
          </div>
        </div>

        {renderError()}

        {boData && (
          <div className="card-box" style={{ marginTop: '1.25rem' }}>
            <div className="section-header-row" style={{ marginBottom: '0.75rem' }}>
              <h3 className="subsection-title">
                발굴된 1페이지 빈자리 키워드 ({boData.total_count}개 · 직전 회차 대비 NEW {boData.new_count}개)
              </h3>
            </div>
            <div className="table-scroll-container" tabIndex={0}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>주제</th>
                    <th>블루오션 키워드</th>
                    <th className="num-col">총 검색량</th>
                    <th className="num-col">월간 문서수</th>
                    <th className="num-col">1P 블로그 칸</th>
                    <th className="num-col">공략 가능 빈자리</th>
                    <th>빈자리 구성 (약체 유형)</th>
                    <th>권장 진입 체급</th>
                    <th className="num-col">기회 점수</th>
                  </tr>
                </thead>
                <tbody>
                  {boData.items.map((item: any) => (
                    <tr key={item.keyword}>
                      <td>{item.rank}</td>
                      <td><span className="pill-badge neutral">{item.category}</span></td>
                      <td>
                        <strong>{item.keyword}</strong>{' '}
                        {item.is_new && <span className="pill-badge pass">NEW</span>}
                      </td>
                      <td className="num-col"><strong>{item.total_volume.toLocaleString()}</strong></td>
                      <td className="num-col">{item.monthly_blog_docs.toLocaleString()}</td>
                      <td className="num-col">{item.top10_blog_slots}칸</td>
                      <td className="num-col">
                        <span className="pill-badge pass">빈자리 {item.open_opportunity_slots}칸</span>
                      </td>
                      <td>{item.weak_competitor_types}</td>
                      <td>{item.recommended_tier}</td>
                      <td className="num-col"><strong>{item.opportunity_score}점</strong></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    );
  }

  // =====================================================================
  // 2-5. 통합검색 영역 분석 (/guide/search-area)
  // =====================================================================
  if (activeMenu === 'search-area') {
    const areaTabs = ['전체', 'AI 브리핑', '플레이스', '클립', '인플루언서'];
    const stripColor = (secName: string) => {
      if (secName.includes('AI')) return '#dbeafe';
      if (secName.includes('플레이스')) return '#fef3c7';
      if (secName.includes('클립')) return '#fce7f3';
      if (secName.includes('인플루언서')) return '#ede9fe';
      if (secName.includes('블로그')) return '#d1fae5';
      return '#f1f5f9';
    };

    return (
      <section className="panel-section">
        <div className="card-box">
          <div className="section-header-row">
            <div>
              <h2 className="section-title">
                <Layers size={20} /> 통합검색 영역 분석 — 클립·플레이스·AI 브리핑 자리 보기
              </h2>
              <p className="section-desc">
                특정 키워드를 검색했을 때 클립·스마트플레이스·AI 브리핑·인플루언서 영역이 통합랭킹(블로그)보다 위쪽에 뜨는지 아래쪽에 뜨는지 섹션 배치 순서 띠로 한눈에 파악합니다.
              </p>
            </div>
            {saData && <span className="pill-badge pass">{saData.round_label}</span>}
          </div>

          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginTop: '0.85rem' }}>
            {areaTabs.map((a) => (
              <button
                key={a}
                type="button"
                className={`btn-secondary ${saArea === a ? 'active-chip' : ''}`}
                onClick={() => {
                  setSaArea(a);
                  loadSearchArea(a, saCustomKws);
                }}
              >
                {a} {saData?.area_counts?.[a] !== undefined ? `(${saData.area_counts[a]})` : ''}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.85rem' }}>
            <input
              type="text"
              className="text-input"
              value={saCustomKws}
              onChange={(e) => setSaCustomKws(e.target.value)}
              placeholder="직접 확인할 키워드 입력 (쉼표 구분, 비워두면 주간 수집 목록 표시)"
            />
            <button
              type="button"
              className="btn-primary"
              disabled={loading}
              onClick={() => loadSearchArea(saArea, saCustomKws)}
            >
              영역 순서 분석
            </button>
          </div>
        </div>

        {renderError()}

        {saData && (
          <div className="card-box" style={{ marginTop: '1.25rem' }}>
            <h3 className="subsection-title">
              영역 배치 순서 띠 목록 ({saData.total_count}개 · 지난 회차에 없던 키워드 {saData.new_count}개)
            </h3>
            <div className="table-scroll-container" tabIndex={0}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>키워드</th>
                    <th className="num-col">총 검색량</th>
                    <th>통합검색 상단 → 하단 영역 배치 순서 띠</th>
                    <th className="num-col">블로그 영역 위치</th>
                    <th>매체 연계 전략 가이드</th>
                  </tr>
                </thead>
                <tbody>
                  {saData.items.map((item: any) => (
                    <tr key={item.keyword}>
                      <td>
                        <strong>{item.keyword}</strong>{' '}
                        {item.is_new && <span className="pill-badge pass">NEW</span>}
                      </td>
                      <td className="num-col">{item.total_volume.toLocaleString()}</td>
                      <td>
                        <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center', flexWrap: 'wrap' }}>
                          {item.section_strip.map((sec: string, idx: number) => (
                            <React.Fragment key={sec}>
                              <span
                                style={{
                                  padding: '0.25rem 0.55rem',
                                  borderRadius: '6px',
                                  fontSize: '0.78rem',
                                  fontWeight: 600,
                                  background: stripColor(sec),
                                  border: sec.includes('블로그') ? '1.5px solid #059669' : '1px solid #cbd5e1',
                                }}
                              >
                                {idx + 1}. {sec}
                              </span>
                              {idx < item.section_strip.length - 1 && <span className="text-muted">→</span>}
                            </React.Fragment>
                          ))}
                        </div>
                      </td>
                      <td className="num-col"><strong>{item.blog_section_position}번째 블록</strong></td>
                      <td>{item.strategy_advice}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    );
  }

  // =====================================================================
  // 2-6. 고단가 상업 키워드 (/guide/high-value-keyword)
  // =====================================================================
  if (activeMenu === 'high-value') {
    const grades = ['전체', '입문', '중위', '상위', '최상위'];
    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <Flame size={20} /> 고단가 상업 키워드 — 파워링크 3순위 광고 입찰가 등급 분류
          </h2>
          <p className="section-desc">
            광고주 한 명이 과도하게 높인 1순위 입찰가에 끌려가지 않도록, 파워링크 PC·모바일 <strong>3순위 입찰가 중 큰 값</strong>을 기준으로 상업적 가치가 높은 키워드를 4등급(입문·중위·상위·최상위)으로 나누어 보여줍니다.
          </p>

          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginTop: '0.85rem' }}>
            {grades.map((g) => (
              <button
                key={g}
                type="button"
                className={`btn-secondary ${hvGrade === g ? 'active-chip' : ''}`}
                onClick={() => {
                  setHvGrade(g);
                  loadHighValue(g, hvQuery);
                }}
              >
                {g} {hvData?.grade_counts?.[g] !== undefined ? `(${hvData.grade_counts[g]})` : ''}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.85rem' }}>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '340px' }}
              value={hvQuery}
              onChange={(e) => setHvQuery(e.target.value)}
              placeholder="업종/주제 키워드 검색 (예: 임플란트, 렌트카, 세무)"
            />
            <button
              type="button"
              className="btn-primary"
              disabled={loading}
              onClick={() => loadHighValue(hvGrade, hvQuery)}
            >
              입찰가 등급 조회
            </button>
          </div>
        </div>

        {renderError()}

        {hvData && (
          <div className="card-box" style={{ marginTop: '1.25rem' }}>
            <h3 className="subsection-title">
              상업 키워드 목록 (행을 클릭하면 PC·모바일 1~5순위 상세 입찰가가 펼쳐집니다)
            </h3>
            <div className="table-scroll-container" tabIndex={0}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>업종 분야</th>
                    <th>키워드</th>
                    <th>입찰가 등급</th>
                    <th className="num-col">기준 단가 (3순위 최대)</th>
                    <th className="num-col">PC 3순위</th>
                    <th className="num-col">모바일 3순위</th>
                    <th className="num-col">월간 검색량</th>
                    <th className="num-col">포화도</th>
                  </tr>
                </thead>
                <tbody>
                  {hvData.items.map((item: any) => {
                    const expanded = hvExpandedRow === item.keyword;
                    return (
                      <React.Fragment key={item.keyword}>
                        <tr
                          style={{ cursor: 'pointer' }}
                          onClick={() => setHvExpandedRow(expanded ? null : item.keyword)}
                        >
                          <td><span className="pill-badge neutral">{item.category}</span></td>
                          <td><strong>{item.keyword}</strong> <span className="text-muted">{expanded ? '▲' : '▼'}</span></td>
                          <td>
                            <span className={`pill-badge ${item.grade === '최상위' ? 'danger' : item.grade === '상위' ? 'warn' : 'pass'}`}>
                              {item.grade}
                            </span>
                          </td>
                          <td className="num-col"><strong>{item.max_bid_3rd.toLocaleString()}원</strong></td>
                          <td className="num-col">{item.pc_bid_3rd.toLocaleString()}원</td>
                          <td className="num-col">{item.mo_bid_3rd.toLocaleString()}원</td>
                          <td className="num-col">{item.total_volume.toLocaleString()}</td>
                          <td className="num-col">{item.saturation_ratio}</td>
                        </tr>
                        {expanded && (
                          <tr>
                            <td colSpan={8} style={{ background: '#f8fafc', padding: '0.85rem 1.2rem' }}>
                              <div style={{ display: 'flex', gap: '2rem', flexWrap: 'wrap' }}>
                                <div>
                                  <strong>PC 파워링크 1~5순위 입찰가:</strong>{' '}
                                  {item.pc_bids_1_to_5.map((b: number, idx: number) => (
                                    <span key={idx} className="pill-badge neutral" style={{ marginRight: '0.4rem' }}>
                                      {idx + 1}위: {b.toLocaleString()}원
                                    </span>
                                  ))}
                                </div>
                                <div>
                                  <strong>모바일 파워링크 1~5순위 입찰가:</strong>{' '}
                                  {item.mo_bids_1_to_5.map((b: number, idx: number) => (
                                    <span key={idx} className="pill-badge pass" style={{ marginRight: '0.4rem' }}>
                                      {idx + 1}위: {b.toLocaleString()}원
                                    </span>
                                  ))}
                                </div>
                              </div>
                            </td>
                          </tr>
                        )}
                      </React.Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    );
  }

  // =====================================================================
  // 2-7. 키워드 노출 내역 (/guide/keyword-history)
  // =====================================================================
  if (activeMenu === 'keyword-history') {
    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <Activity size={20} /> 키워드 노출 내역 — 회차별 노출 블로그·카페·인플루언서 비교
          </h2>
          <p className="section-desc">
            특정 키워드의 통합검색 1페이지에 지난 회차들 동안 같은 블로그들이 계속 버티고 있는지(고착 키워드), 아니면 매주 새 블로그가 진입하는 키워드인지 회차별 노출 내역을 확인합니다.
          </p>
          <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.85rem' }}>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '340px' }}
              value={khKeyword}
              onChange={(e) => setKhKeyword(e.target.value)}
              placeholder="조회할 키워드 입력 (예: 성수동 브런치 카페)"
            />
            <button
              type="button"
              className="btn-primary"
              disabled={loading}
              onClick={() => loadKeywordHistory(khKeyword)}
            >
              {loading ? '조회 중...' : '회차별 노출 내역 조회'}
            </button>
          </div>
        </div>

        {renderError()}

        {khData && (
          <>
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">추적된 노출 문서</span>
                <strong className="kpi-value">{khData.summary.total_tracked_docs}건</strong>
                <span className="kpi-sub">{khData.round_range_label}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">일반 블로그 문서</span>
                <strong className="kpi-value">{khData.summary.blog_count}건</strong>
                <span className="kpi-sub">일반 블로거 진입 비중</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">인플루언서 문서</span>
                <strong className="kpi-value">{khData.summary.influencer_count}건</strong>
                <span className="kpi-sub">인플루언서 점유 수</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">카페 · 웹사이트</span>
                <strong className="kpi-value">{khData.summary.cafe_web_count}건</strong>
                <span className="kpi-sub">외부 매체 노출 수</span>
              </div>
            </div>

            <div className="card-box" style={{ marginTop: '1.25rem' }}>
              <h3 className="subsection-title">회차별 노출 순위 변화 표</h3>
              <div className="table-scroll-container" tabIndex={0}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>구분</th>
                      <th>채널명 (ID)</th>
                      <th>노출 문서 제목</th>
                      {khData.rounds.map((r: string) => (
                        <th key={r} className="num-col">{r}</th>
                      ))}
                      <th className="num-col">등장 횟수</th>
                      <th>유지 유형</th>
                    </tr>
                  </thead>
                  <tbody>
                    {khData.entities.map((ent: any, idx: number) => (
                      <tr key={idx}>
                        <td><span className="pill-badge neutral">{ent.source_type}</span></td>
                        <td>
                          <strong>{ent.author_name}</strong>
                          <div className="text-muted">@{ent.blog_id}</div>
                        </td>
                        <td>
                          <a href={ent.post_url} target="_blank" rel="noreferrer" className="table-link">
                            {ent.post_title} <ExternalLink size={12} />
                          </a>
                        </td>
                        {ent.ranks_by_round.map((rk: number | null, rIdx: number) => (
                          <td key={rIdx} className="num-col">
                            {rk ? <span className="pill-badge pass">{rk}위</span> : <span className="text-muted">-</span>}
                          </td>
                        ))}
                        <td className="num-col"><strong>{ent.appearance_count}회</strong></td>
                        <td>
                          <span className={`pill-badge ${ent.retention_type.includes('신규') ? 'pass' : 'warn'}`}>
                            {ent.retention_type}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </section>
    );
  }

  // =====================================================================
  // 3-1. 포스팅 통합 분석 (/guide/post-analysis)
  // =====================================================================
  if (activeMenu === 'post-integrated') {
    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <FileSearch size={20} /> 포스팅 통합 분석 — 제목 형태소 분해 · 제목-본문 연관성 · AI SEO/법률 리스크 점검
          </h2>
          <p className="section-desc">
            검색 엔진이 제목을 어떻게 형태소로 쪼개는지, 그 단어가 본문에 실제로 들어 있는지(제목-본문 연관성), 비속어·법률/의료 리스크와 깨진 링크·이미지 오류까지 한 번에 점검합니다.
          </p>

          <div className="mode-switch" style={{ marginBottom: '1rem' }}>
            <button
              type="button"
              className={`mode-btn ${piMode === 'text' ? 'active' : ''}`}
              onClick={() => setPiMode('text')}
            >
              탭 1: 발행 전 점검 (제목 + 본문 직접 입력)
            </button>
            <button
              type="button"
              className={`mode-btn ${piMode === 'url' ? 'active' : ''}`}
              onClick={() => setPiMode('url')}
            >
              탭 2: 발행 후 점검 (블로그 포스팅 URL 입력)
            </button>
          </div>

          {piMode === 'text' ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              <input
                type="text"
                className="text-input"
                value={piTitle}
                onChange={(e) => setPiTitle(e.target.value)}
                placeholder="포스팅 제목을 입력하세요"
              />
              <textarea
                className="text-area"
                rows={7}
                value={piBody}
                onChange={(e) => setPiBody(e.target.value)}
                placeholder="포스팅 본문 원고를 입력하세요"
              />
              <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
                <label>예정 첨부 이미지 수:</label>
                <input
                  type="number"
                  className="text-input"
                  style={{ width: '90px' }}
                  value={piImgCount}
                  onChange={(e) => setPiImgCount(Number(e.target.value))}
                />
                <button type="button" className="btn-primary" disabled={loading} onClick={loadPostIntegrated}>
                  {loading ? '통합 분석 중...' : '포스팅 통합 분석 실행'}
                </button>
              </div>
            </div>
          ) : (
            <div style={{ display: 'flex', gap: '0.6rem' }}>
              <input
                type="url"
                className="text-input"
                value={piUrl}
                onChange={(e) => setPiUrl(e.target.value)}
                placeholder="https://blog.naver.com/아이디/글번호"
              />
              <button type="button" className="btn-primary" disabled={loading} onClick={loadPostIntegrated}>
                {loading ? '크롤링 및 분석 중...' : '발행 글 통합 분석'}
              </button>
            </div>
          )}
        </div>

        {renderError()}

        {piData && (
          <>
            {/* 최우선 수정 가이드 */}
            <div className="card-box" style={{ marginTop: '1.25rem' }}>
              <h3 className="subsection-title">고칠 게 여러 개일 때 손대야 할 우선순위 처방</h3>
              <ul style={{ margin: '0.5rem 0 0 1.2rem', lineHeight: 1.7 }}>
                {piData.priority_actions.map((act: string, idx: number) => (
                  <li key={idx}><strong>{act}</strong></li>
                ))}
              </ul>
            </div>

            {/* 제목 형태소 분해 & 본문 매칭 */}
            <div className="card-box" style={{ marginTop: '1.25rem' }}>
              <div className="section-header-row">
                <h3 className="subsection-title">
                  1. 제목 형태소 분해 &amp; 제목-본문 연관성 ({piData.title_alignment.alignment_score}%)
                </h3>
                <span className={`pill-badge ${piData.title_alignment.alignment_score >= 80 ? 'pass' : 'warn'}`}>
                  제목 형태소 {piData.title_alignment.total_title_tokens}개 중 {piData.title_alignment.matched_tokens_count}개 본문 포함
                </span>
              </div>
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginTop: '0.85rem' }}>
                {piData.title_alignment.tokens.map((t: any) => (
                  <div
                    key={t.token}
                    style={{
                      padding: '0.55rem 0.85rem',
                      borderRadius: '8px',
                      border: t.matched ? '1px solid #059669' : '1px solid #dc2626',
                      background: t.matched ? '#ecfdf5' : '#fef2f2',
                    }}
                  >
                    <strong>{t.token}</strong>{' '}
                    <span className="text-muted">({t.status} · 본문 {t.body_count}회)</span>
                  </div>
                ))}
              </div>
            </div>

            {/* AI SEO · 법률 리스크 · 링크/이미지 점검 */}
            <div className="card-box" style={{ marginTop: '1.25rem' }}>
              <h3 className="subsection-title">2. AI SEO 구조 · 법률/심의 리스크 · 링크/이미지 상태 점검</h3>
              <div className="table-scroll-container" tabIndex={0}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>점검 항목</th>
                      <th>판정</th>
                      <th>측정 수치</th>
                      <th>상세 진단 및 개선 가이드</th>
                    </tr>
                  </thead>
                  <tbody>
                    {piData.ai_seo_checks.map((c: any) => (
                      <tr key={c.check_name}>
                        <td><strong>{c.check_name}</strong></td>
                        <td>
                          <span className={`pill-badge ${c.passed ? 'pass' : 'warn'}`}>
                            {c.passed ? '통과' : '보완 필요'}
                          </span>
                        </td>
                        <td>{c.value}</td>
                        <td>{c.advice}</td>
                      </tr>
                    ))}
                    <tr>
                      <td><strong>본문 링크 &amp; 이미지 무결성</strong></td>
                      <td>
                        <span className={`pill-badge ${piData.link_image_audit.broken_links_count === 0 ? 'pass' : 'danger'}`}>
                          {piData.link_image_audit.broken_links_count === 0 ? '정상' : '오류 감지'}
                        </span>
                      </td>
                      <td>링크 {piData.link_image_audit.total_links}개 / 이미지 {piData.link_image_audit.image_total}장</td>
                      <td>{piData.link_image_audit.status_summary}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </section>
    );
  }

  // =====================================================================
  // 3-2. 경쟁 포스팅 분석 (/guide/competitor-analysis)
  // =====================================================================
  if (activeMenu === 'competitor-analysis') {
    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <Target size={20} /> 경쟁 포스팅 분석 — 상위 노출 글 공통점 추출 및 내 글과 1:N 비교
          </h2>
          <p className="section-desc">
            타겟 키워드로 현재 상위에 떠 있는 글들의 평균 글자수·이미지수·키워드 반복수·공통 핵심 형태소를 추출하여 내 글과 나란히 비교하고 부족한 요소를 진단합니다.
          </p>

          <div style={{ display: 'flex', gap: '0.6rem', marginBottom: '0.85rem', marginTop: '0.85rem' }}>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '320px' }}
              value={cpKeyword}
              onChange={(e) => setCpKeyword(e.target.value)}
              placeholder="비교할 타겟 키워드 (예: 성수동 브런치 카페)"
            />
            <button type="button" className="btn-primary" disabled={loading} onClick={loadCompetitorAnalysis}>
              {loading ? '상위 글 수집 및 비교 중...' : '상위 노출 글과 비교 분석'}
            </button>
          </div>

          <div className="mode-switch" style={{ marginBottom: '0.75rem' }}>
            <button
              type="button"
              className={`mode-btn ${cpMode === 'text' ? 'active' : ''}`}
              onClick={() => setCpMode('text')}
            >
              내 원고 텍스트로 비교
            </button>
            <button
              type="button"
              className={`mode-btn ${cpMode === 'url' ? 'active' : ''}`}
              onClick={() => setCpMode('url')}
            >
              내 포스팅 URL로 비교
            </button>
          </div>

          {cpMode === 'text' ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
              <input
                type="text"
                className="text-input"
                value={cpTitle}
                onChange={(e) => setCpTitle(e.target.value)}
                placeholder="내 글 제목"
              />
              <textarea
                className="text-area"
                rows={4}
                value={cpBody}
                onChange={(e) => setCpBody(e.target.value)}
                placeholder="내 글 본문"
              />
            </div>
          ) : (
            <input
              type="url"
              className="text-input"
              value={cpUrl}
              onChange={(e) => setCpUrl(e.target.value)}
              placeholder="내 블로그 포스팅 URL"
            />
          )}
        </div>

        {renderError()}

        {cpData && (
          <>
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">공백 제외 글자 수 (상위평균 vs 내 글)</span>
                <strong className="kpi-value">
                  {cpData.summary_comparison.avg_char_no_space.toLocaleString()}자 vs {cpData.summary_comparison.my_char_no_space.toLocaleString()}자
                </strong>
                <span className="kpi-sub">상위 {cpData.summary_comparison.competitor_count}개 포스팅 평균 기준</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">이미지 장수 (상위평균 vs 내 글)</span>
                <strong className="kpi-value">
                  {cpData.summary_comparison.avg_image_count}장 vs {cpData.summary_comparison.my_image_count}장
                </strong>
                <span className="kpi-sub">직접 촬영 사진 권장</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">타겟 키워드 반복 (상위평균 vs 내 글)</span>
                <strong className="kpi-value">
                  {cpData.summary_comparison.avg_keyword_count}회 vs {cpData.summary_comparison.my_keyword_count}회
                </strong>
                <span className="kpi-sub">제목+본문 합산 등장</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">내 글에 빠진 상위글 필수 단어</span>
                <strong className="kpi-value">{cpData.missing_must_have_terms.length}개</strong>
                <span className="kpi-sub">{cpData.missing_must_have_terms.slice(0, 4).join(', ') || '모두 포함됨'}</span>
              </div>
            </div>

            <div className="card-box" style={{ marginTop: '1.25rem' }}>
              <h3 className="subsection-title">상위 글 대비 내 글 수정 처방</h3>
              <ul style={{ margin: '0.5rem 0 0 1.2rem', lineHeight: 1.7 }}>
                {cpData.gap_guides.map((g: string, i: number) => (
                  <li key={i}><strong>{g}</strong></li>
                ))}
              </ul>
            </div>

            <div className="card-box" style={{ marginTop: '1.25rem' }}>
              <h3 className="subsection-title">상위 노출 글 공통 핵심 형태소 Top 15 vs 내 글 사용 횟수</h3>
              <div className="table-scroll-container" tabIndex={0}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>핵심 형태소(단어)</th>
                      <th className="num-col">상위글 채택 비율</th>
                      <th className="num-col">상위글 평균 횟수</th>
                      <th className="num-col">내 글 사용 횟수</th>
                      <th>진단 상태</th>
                    </tr>
                  </thead>
                  <tbody>
                    {cpData.common_terms_comparison.map((t: any) => (
                      <tr key={t.word}>
                        <td><strong>{t.word}</strong></td>
                        <td className="num-col">{t.competitor_doc_rate}%</td>
                        <td className="num-col">{t.competitor_avg_count}회</td>
                        <td className="num-col"><strong>{t.my_count}회</strong></td>
                        <td>
                          <span className={`pill-badge ${t.status === '충분' ? 'pass' : t.status === '부족' ? 'warn' : 'danger'}`}>
                            {t.status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </section>
    );
  }

  // =====================================================================
  // 3-3. 자완 색인 분석 (/guide/autocomplete-index)
  // =====================================================================
  if (activeMenu === 'autocomplete-index') {
    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <Search size={20} /> 자완 색인 분석 — 네이버 자동완성 검색어 기준 색인 가능 여부 점검
          </h2>
          <p className="section-desc">
            사람들이 실제로 검색창에 입력하는 '자동완성 검색어'들과 내 글의 제목·본문 형태소를 대조하여, 어떤 단어만 보강하면 자동완성 검색어 유입을 전부 흡수할 수 있는지 점검합니다.
          </p>

          <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.85rem', marginBottom: '0.75rem' }}>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '300px' }}
              value={acKeyword}
              onChange={(e) => setAcKeyword(e.target.value)}
              placeholder="시드 검색어 (예: 성수동 브런치)"
            />
            <button type="button" className="btn-primary" disabled={loading} onClick={loadAutocompleteIndex}>
              {loading ? '자동완성 대조 중...' : '자완 색인 분석 실행'}
            </button>
          </div>

          <input
            type="text"
            className="text-input"
            style={{ marginBottom: '0.5rem' }}
            value={acTitle}
            onChange={(e) => setAcTitle(e.target.value)}
            placeholder="내 포스팅 제목"
          />
          <textarea
            className="text-area"
            rows={4}
            value={acBody}
            onChange={(e) => setAcBody(e.target.value)}
            placeholder="내 포스팅 본문"
          />
        </div>

        {renderError()}

        {acData && (
          <>
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">점검한 자동완성 검색어</span>
                <strong className="kpi-value">{acData.summary.total_autocomplete}개</strong>
                <span className="kpi-sub">시드: {acData.seed_keyword}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">제목 완전색인 완료</span>
                <strong className="kpi-value">{acData.summary.title_indexed_count}개</strong>
                <span className="kpi-sub">즉시 상위 경쟁 가능</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">제목+본문 결합 색인</span>
                <strong className="kpi-value">{acData.summary.body_indexed_count}개</strong>
                <span className="kpi-sub">본문 형태소 포함</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">단어 누락 (색인 불가)</span>
                <strong className="kpi-value">{acData.summary.unindexed_count}개</strong>
                <span className="kpi-sub">단어 1~2개 추가로 해결 가능</span>
              </div>
            </div>

            <div className="card-box" style={{ marginTop: '1.25rem' }}>
              <h3 className="subsection-title">자동완성 검색어별 색인 판정 및 보완할 단어 표</h3>
              <div className="table-scroll-container" tabIndex={0}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>자동완성 검색어</th>
                      <th>색인 판정</th>
                      <th className="num-col">제목 매칭률</th>
                      <th className="num-col">본문 매칭률</th>
                      <th>제목에 빠진 단어</th>
                      <th className="num-col">추정 광고입찰가</th>
                      <th>최적화 수정 가이드</th>
                    </tr>
                  </thead>
                  <tbody>
                    {acData.items.map((item: any) => (
                      <tr key={item.autocomplete_keyword}>
                        <td><strong>{item.autocomplete_keyword}</strong></td>
                        <td>
                          <span
                            className={`pill-badge ${
                              item.index_status.includes('완전')
                                ? 'pass'
                                : item.index_status.includes('본문')
                                ? 'neutral'
                                : 'warn'
                            }`}
                          >
                            {item.index_status}
                          </span>
                        </td>
                        <td className="num-col">{item.title_match_rate}%</td>
                        <td className="num-col">{item.body_match_rate}%</td>
                        <td>
                          {item.missing_in_title.length > 0 ? (
                            <span className="pill-badge warn">{item.missing_in_title.join(', ')}</span>
                          ) : (
                            <span className="text-muted">모두 포함됨</span>
                          )}
                        </td>
                        <td className="num-col">{item.estimated_bid_krw.toLocaleString()}원</td>
                        <td>{item.action_tip}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </section>
    );
  }

  // =====================================================================
  // 4-2. 순위 모니터링 (/guide/rank-monitoring)
  // =====================================================================
  if (activeMenu === 'rank-monitoring') {
    return (
      <section className="panel-section">
        <div className="card-box">
          <div className="section-header-row">
            <div>
              <h2 className="section-title">
                <Pin size={20} /> 순위 모니터링 — 핀고정 키워드 순위 궤적 추적
              </h2>
              <p className="section-desc">
                계속 지켜볼 핵심 키워드를 핀고정해 두고, 순위를 측정할 때마다 쌓이는 기록을 선 궤적으로 확인하여 상승세인지 서서히 밀리고 있는지 추적합니다.
              </p>
            </div>
            <button
              type="button"
              className="btn-primary"
              disabled={loading}
              onClick={refreshMonitorKws}
            >
              <RefreshCw size={15} /> {loading ? '갱신 중...' : '핀고정 순위 전체 갱신'}
            </button>
          </div>

          <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.85rem', flexWrap: 'wrap' }}>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '220px' }}
              value={rmBlogId}
              onChange={(e) => setRmBlogId(e.target.value)}
              placeholder="내 블로그 ID (예: demo)"
            />
            <button
              type="button"
              className="btn-secondary"
              onClick={() => loadRankMonitoring(rmBlogId)}
            >
              블로그 불러오기
            </button>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '280px', marginLeft: 'auto' }}
              value={rmNewKw}
              onChange={(e) => setRmNewKw(e.target.value)}
              placeholder="새 핀고정 키워드 추가"
            />
            <button type="button" className="btn-primary" disabled={loading} onClick={addMonitorKw}>
              <PlusCircle size={15} /> 키워드 핀고정 &amp; 즉시 측정
            </button>
          </div>
        </div>

        {renderError()}

        {rmData && (
          <div className="card-box" style={{ marginTop: '1.25rem' }}>
            <h3 className="subsection-title">
              핀고정 모니터링 키워드 목록 ({rmData.total_monitored}개 · 블로그 @{rmData.blog_id})
            </h3>
            <div className="table-scroll-container" tabIndex={0}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>핀고정 키워드</th>
                    <th className="num-col">현재 통합검색</th>
                    <th className="num-col">현재 블로그탭</th>
                    <th className="num-col">최고 순위</th>
                    <th>첫 측정 대비 변동</th>
                    <th>회차별 순위 궤적 (과거 → 현재)</th>
                    <th>관리</th>
                  </tr>
                </thead>
                <tbody>
                  {rmData.items.map((item: any) => (
                    <tr key={item.keyword}>
                      <td>
                        <strong>{item.keyword}</strong>
                        <div className="text-muted">{item.latest_post_title}</div>
                      </td>
                      <td className="num-col">
                        {item.latest_main_rank ? (
                          <span className="pill-badge pass">{item.latest_main_rank}위</span>
                        ) : (
                          <span className="text-muted">권외</span>
                        )}
                      </td>
                      <td className="num-col">
                        {item.latest_blog_tab_rank ? `${item.latest_blog_tab_rank}위` : '-'}
                      </td>
                      <td className="num-col"><strong>{item.best_rank ? `${item.best_rank}위` : '-'}</strong></td>
                      <td>
                        <span
                          className={`pill-badge ${
                            item.change_from_start > 0 ? 'pass' : item.change_from_start < 0 ? 'danger' : 'neutral'
                          }`}
                        >
                          {item.change_from_start > 0
                            ? `▲${item.change_from_start}계단 상승`
                            : item.change_from_start < 0
                            ? `▼${Math.abs(item.change_from_start)}계단 하락`
                            : '보합 (-)'}
                        </span>
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center', flexWrap: 'wrap' }}>
                          {item.trajectory.map((pt: any, idx: number) => (
                            <React.Fragment key={idx}>
                              <span
                                title={pt.measured_at}
                                className={`pill-badge ${pt.main_rank && pt.main_rank <= 3 ? 'pass' : 'neutral'}`}
                              >
                                {pt.main_rank ? `${pt.main_rank}위` : '권외'}
                              </span>
                              {idx < item.trajectory.length - 1 && <span className="text-muted">→</span>}
                            </React.Fragment>
                          ))}
                        </div>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn-secondary"
                          onClick={() => removeMonitorKw(item.keyword)}
                        >
                          <Trash2 size={14} /> 해제
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    );
  }

  // =====================================================================
  // 4-3. 통합검색 노출 분석 (/guide/search-exposure)
  // =====================================================================
  if (activeMenu === 'search-exposure') {
    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <Layers size={20} /> 통합검색 노출 분석 — 블로그·카페·웹사이트·플레이스 영역별 노출 확인
          </h2>
          <p className="section-desc">
            블로그뿐만 아니라 네이버 카페, 회사 홈페이지(웹사이트), 매장 스마트플레이스 주소를 넣고 키워드마다 PC 네이버 통합검색 어느 영역 몇 번째에 걸리는지 한 번에 확인합니다.
          </p>

          <div className="mode-switch" style={{ marginTop: '0.85rem', marginBottom: '0.85rem' }}>
            {[
              ['blog', '네이버 블로그'],
              ['cafe', '네이버 카페'],
              ['website', '웹사이트 (도메인)'],
              ['place', '스마트플레이스'],
            ].map(([tKey, tLabel]) => (
              <button
                key={tKey}
                type="button"
                className={`mode-btn ${seType === tKey ? 'active' : ''}`}
                onClick={() => setSeType(tKey as any)}
              >
                {tLabel}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
            <input
              type="text"
              className="text-input"
              value={seTarget}
              onChange={(e) => setSeTarget(e.target.value)}
              placeholder="대상 ID, 도메인 또는 주소 (예: demo, cafe.naver.com/mycafe, example.com)"
            />
            <textarea
              className="text-area"
              rows={4}
              value={seKeywords}
              onChange={(e) => setSeKeywords(e.target.value)}
              placeholder="확인할 키워드를 줄바꿈으로 입력하세요"
            />
            <div>
              <button type="button" className="btn-primary" disabled={loading} onClick={loadSearchExposure}>
                {loading ? '통합검색 영역 스캔 중...' : 'PC 통합검색 노출 일괄 확인'}
              </button>
            </div>
          </div>
        </div>

        {renderError()}

        {seData && (
          <div className="card-box" style={{ marginTop: '1.25rem' }}>
            <h3 className="subsection-title">
              [{seData.target_identifier}] 통합검색 노출 결과 (노출률 {seData.summary.exposure_rate_pct}% · AI 브리핑 인용 {seData.summary.ai_briefing_cited_count}건)
            </h3>
            <div className="table-scroll-container" tabIndex={0}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>키워드</th>
                    <th>노출 여부</th>
                    <th>노출된 통합검색 영역</th>
                    <th className="num-col">영역 배치 순서</th>
                    <th className="num-col">영역 내 순위</th>
                    <th>AI 브리핑 인용</th>
                    <th>매칭된 문서 제목</th>
                  </tr>
                </thead>
                <tbody>
                  {seData.results.map((r: any) => (
                    <tr key={r.keyword}>
                      <td><strong>{r.keyword}</strong></td>
                      <td>
                        <span className={`pill-badge ${r.exposed ? 'pass' : 'neutral'}`}>
                          {r.exposed ? '노출 확인' : '미노출'}
                        </span>
                      </td>
                      <td>{r.section_name}</td>
                      <td className="num-col">{r.section_order ? `${r.section_order}번째 블록` : '-'}</td>
                      <td className="num-col"><strong>{r.rank_in_section ? `${r.rank_in_section}위` : '-'}</strong></td>
                      <td>
                        {r.ai_briefing_cited ? (
                          <span className="pill-badge pass">AI 브리핑 인용</span>
                        ) : (
                          <span className="text-muted">-</span>
                        )}
                      </td>
                      <td>{r.matched_title}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    );
  }

  // =====================================================================
  // 5-1. 키워드 챌린지 (/guide/keyword-challenge)
  // =====================================================================
  if (activeMenu === 'keyword-challenge') {
    const categories = NAVER_INFLUENCER_CATEGORIES;
    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <Award size={20} /> 키워드 챌린지 — 네이버 인플루언서 20개 공식 분야 전체 기회 분석
          </h2>
          <p className="section-desc">
            검색량은 충분하지만 참여 인플루언서 수가 적고 TOP 3에 B·C 하위 등급이 포함되어 있어 순위권 진입이 수월한 <strong>블루오션 키챌</strong>을 네이버 인플루언서 20개 공식 분야 전체에서 발굴합니다.
          </p>

          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginTop: '0.85rem' }}>
            {categories.map((cat) => (
              <button
                key={cat}
                type="button"
                className={`btn-secondary ${chCategory === cat ? 'active-chip' : ''}`}
                onClick={() => {
                  setChCategory(cat);
                  loadKeywordChallenge(cat, chSort, chQuery);
                }}
              >
                {cat}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.75rem', flexWrap: 'wrap' }}>
            <select
              className="text-input"
              style={{ maxWidth: '220px' }}
              value={chSort}
              onChange={(e) => {
                setChSort(e.target.value);
                loadKeywordChallenge(chCategory, e.target.value, chQuery);
              }}
            >
              <option value="opportunity">기회 점수 높은순</option>
              <option value="participants_asc">참여자 적은순</option>
              <option value="volume_desc">월간 검색량 높은순</option>
            </select>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '280px' }}
              value={chQuery}
              onChange={(e) => setChQuery(e.target.value)}
              placeholder="챌린지 키워드 검색"
            />
            <button
              type="button"
              className="btn-primary"
              disabled={loading}
              onClick={() => loadKeywordChallenge(chCategory, chSort, chQuery)}
            >
              조회
            </button>
          </div>
        </div>

        {renderError()}

        {chData && (
          <>
            {chData.blue_ocean_highlights?.length > 0 && (
              <div className="card-box" style={{ marginTop: '1.25rem', background: '#f0fdf4', border: '1px solid #86efac' }}>
                <h3 className="subsection-title">추천 블루오션 키챌 상자 (참여 인원 적음 + TOP3 하위 등급 다수)</h3>
                <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', marginTop: '0.65rem' }}>
                  {chData.blue_ocean_highlights.map((b: any) => (
                    <div
                      key={b.keyword}
                      style={{
                        background: '#ffffff',
                        padding: '0.75rem 1rem',
                        borderRadius: '10px',
                        border: '1px solid #059669',
                      }}
                    >
                      <strong>{b.keyword}</strong>{' '}
                      <span className="pill-badge pass">기회 {b.opportunity_score}점</span>
                      <div className="text-muted" style={{ fontSize: '0.82rem', marginTop: '0.25rem' }}>
                        검색량 {b.monthly_volume.toLocaleString()} · 참여 {b.participant_count}명 · TOP3 등급 [{b.top3_grades.join('/')}]
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="card-box" style={{ marginTop: '1.25rem' }}>
              <h3 className="subsection-title">키워드 챌린지 상세 목록 ({chData.total_keywords}개)</h3>
              <div className="table-scroll-container" tabIndex={0}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>분야</th>
                      <th>챌린지 키워드</th>
                      <th className="num-col">월간 검색량</th>
                      <th className="num-col">참여 인플루언서 수</th>
                      <th className="num-col">1인당 잠재 검색량</th>
                      <th>현재 TOP 3 등급 분포</th>
                      <th className="num-col">기회 점수</th>
                    </tr>
                  </thead>
                  <tbody>
                    {chData.items.map((item: any) => (
                      <tr key={item.keyword}>
                        <td><span className="pill-badge neutral">{item.category}</span></td>
                        <td>
                          <strong>{item.keyword}</strong>{' '}
                          {item.is_blue_ocean_challenge && <span className="pill-badge pass">블루오션 키챌</span>}
                        </td>
                        <td className="num-col"><strong>{item.monthly_volume.toLocaleString()}</strong></td>
                        <td className="num-col">{item.participant_count}명</td>
                        <td className="num-col">{item.volume_per_participant.toLocaleString()}</td>
                        <td>{item.top3_grades.join(' / ')}</td>
                        <td className="num-col"><strong>{item.opportunity_score}점</strong></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </section>
    );
  }

  // =====================================================================
  // 5-2. 인플 순위 분석 (/guide/influencer-ranking)
  // =====================================================================
  if (activeMenu === 'influencer-ranking') {
    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <Users size={20} /> 인플 순위 분석 — 인플루언서별 챌린지 성과 및 노출강도 확인
          </h2>
          <p className="section-desc">
            나 또는 벤치마킹할 인플루언서의 `in.naver.com` 주소나 ID를 넣어 어떤 키워드 챌린지에 참여해 몇 위를 기록하고 있는지 한눈에 분석합니다.
          </p>
          <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.85rem' }}>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '360px' }}
              value={irInput}
              onChange={(e) => setIrInput(e.target.value)}
              placeholder="in.naver.com/아이디 또는 인플루언서 ID"
            />
            <button
              type="button"
              className="btn-primary"
              disabled={loading}
              onClick={() => loadInfluencerRanking(irInput)}
            >
              {loading ? '분석 중...' : '인플루언서 챌린지 성과 분석'}
            </button>
          </div>
        </div>

        {renderError()}

        {irData && (
          <>
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">참여 챌린지 키워드</span>
                <strong className="kpi-value">{irData.summary_cards.total_participated}개</strong>
                <span className="kpi-sub">@{irData.influencer_id} ({irData.grade} · 팬 {irData.fan_count.toLocaleString()}명)</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">TOP 3 안착 키워드</span>
                <strong className="kpi-value">
                  {irData.summary_cards.top3_count}개 ({irData.summary_cards.top3_rate_pct}%)
                </strong>
                <span className="kpi-sub">평균 순위 {irData.summary_cards.avg_rank}위</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">종합 노출강도 점수</span>
                <strong className="kpi-value">{irData.summary_cards.exposure_intensity_score}</strong>
                <span className="kpi-sub">검색량 × 상위 순위 가중치</span>
              </div>
            </div>

            <div className="card-box" style={{ marginTop: '1.25rem' }}>
              <h3 className="subsection-title">참여 중인 키워드 챌린지 순위 목록</h3>
              <div className="table-scroll-container" tabIndex={0}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>챌린지 키워드</th>
                      <th className="num-col">현재 챌린지 순위</th>
                      <th className="num-col">월간 검색량</th>
                      <th className="num-col">참여자 수</th>
                      <th className="num-col">노출강도</th>
                      <th>참여 포스팅 제목</th>
                      <th>등록일</th>
                    </tr>
                  </thead>
                  <tbody>
                    {irData.challenges.map((c: any) => (
                      <tr key={c.keyword}>
                        <td><strong>{c.keyword}</strong></td>
                        <td className="num-col">
                          <span className={`pill-badge ${c.is_top3 ? 'pass' : 'neutral'}`}>
                            {c.current_rank}위 {c.is_top3 ? '(TOP 3)' : ''}
                          </span>
                        </td>
                        <td className="num-col">{c.monthly_volume.toLocaleString()}</td>
                        <td className="num-col">{c.participant_count}명</td>
                        <td className="num-col"><strong>{c.exposure_intensity}</strong></td>
                        <td>{c.post_title}</td>
                        <td>{c.registered_date}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </section>
    );
  }

  // =====================================================================
  // 5-3. 키챌 색인 분석 (/guide/challenge-keyword-extract)
  // =====================================================================
  if (activeMenu === 'challenge-extract') {
    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <Sparkles size={20} /> 키챌 색인 분석 — 이미 쓴 글에서 참여 가능한 챌린지 키워드 찾기
          </h2>
          <p className="section-desc">
            새 글을 쓰지 않더라도 이미 발행한 포스팅이나 작성 중인 원고에 들어 있는 단어를 오픈된 챌린지 키워드 목록과 대조하여 즉시 참여할 수 있는 챌린지를 찾아줍니다.
          </p>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem', marginTop: '0.85rem' }}>
            <input
              type="text"
              className="text-input"
              value={ceTitle}
              onChange={(e) => setCeTitle(e.target.value)}
              placeholder="포스팅 제목"
            />
            <textarea
              className="text-area"
              rows={4}
              value={ceBody}
              onChange={(e) => setCeBody(e.target.value)}
              placeholder="포스팅 본문"
            />
            <div>
              <button type="button" className="btn-primary" disabled={loading} onClick={loadChallengeExtract}>
                {loading ? '챌린지 키워드 매칭 중...' : '참여 가능한 챌린지 키워드 추출'}
              </button>
            </div>
          </div>
        </div>

        {renderError()}

        {ceData && (
          <div className="card-box" style={{ marginTop: '1.25rem' }}>
            <h3 className="subsection-title">
              매칭된 챌린지 키워드 ({ceData.summary.total_candidates}개 중 즉시 참여 가능 {ceData.summary.ready_to_join_count}개)
            </h3>
            <div className="table-scroll-container" tabIndex={0}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>챌린지 키워드</th>
                    <th>참여 가능 판정</th>
                    <th className="num-col">월간 검색량</th>
                    <th className="num-col">현재 참여자 수</th>
                    <th>보완할 단어</th>
                    <th>참여 전략 가이드</th>
                  </tr>
                </thead>
                <tbody>
                  {ceData.items.map((item: any) => (
                    <tr key={item.challenge_keyword}>
                      <td><strong>{item.challenge_keyword}</strong></td>
                      <td>
                        <span className={`pill-badge ${item.in_title ? 'pass' : 'warn'}`}>
                          {item.match_status}
                        </span>
                      </td>
                      <td className="num-col">{item.monthly_volume.toLocaleString()}</td>
                      <td className="num-col">{item.participant_count}명</td>
                      <td>{item.missing_words.join(', ') || '없음 (완벽 매칭)'}</td>
                      <td>{item.recommendation}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    );
  }

  // =====================================================================
  // 6-1. 메이트 랭킹 (/guide/mate-ranking)
  // =====================================================================
  if (activeMenu === 'mate-ranking') {
    return (
      <section className="panel-section">
        <div className="card-box">
          <div className="section-header-row">
            <div>
              <h2 className="section-title">
                <BarChart3 size={20} /> 메이트 랭킹 — 네이버 AI 브리핑 인용수 기반 월간 메이트 순위 (32개 공식 주제)
              </h2>
              <p className="section-desc">
                네이버 검색 결과 최상단 AI 브리핑에 글이 인용된 횟수(총 인용수 · 대표 상단 인용 · 서브 인용)를 바탕으로 선정된 월간 메이트 블로그 순위를 32개 네이버 블로그 공식 분야별로 확인합니다.
              </p>
            </div>
            {mrData && <span className="pill-badge pass">{mrData.month_label}</span>}
          </div>

          {renderNaverBlogCategories(mrCategory, (cat) => {
            setMrCategory(cat);
            loadMateRanking(cat);
          })}
        </div>

        {renderError()}

        {mrData && (
          <div className="card-box" style={{ marginTop: '1.25rem' }}>
            <h3 className="subsection-title">AI 브리핑 인용 메이트 순위표 ({mrData.selected_category})</h3>
            <div className="table-scroll-container" tabIndex={0}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>순위</th>
                    <th>메이트 블로그 (ID)</th>
                    <th>주제 분야</th>
                    <th className="num-col">총 AI 인용수</th>
                    <th className="num-col">대표(상단) 인용</th>
                    <th className="num-col">서브 인용</th>
                    <th className="num-col">대표 인용 비율</th>
                    <th className="num-col">AI 신뢰도 점수</th>
                  </tr>
                </thead>
                <tbody>
                  {mrData.items.map((item: any) => (
                    <tr key={item.blog_id}>
                      <td><strong>{item.rank}위</strong></td>
                      <td>
                        <strong>{item.nickname}</strong>
                        <div className="text-muted">@{item.blog_id}</div>
                      </td>
                      <td><span className="pill-badge neutral">{item.category}</span></td>
                      <td className="num-col"><strong>{item.total_citations}회</strong></td>
                      <td className="num-col">{item.primary_citations}회</td>
                      <td className="num-col">{item.secondary_citations}회</td>
                      <td className="num-col">{item.primary_ratio_pct}%</td>
                      <td className="num-col"><span className="pill-badge pass">{item.ai_trust_score}점</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    );
  }

  // =====================================================================
  // 6-2. 메이트 월간 변동 (/guide/mate-trend)
  // =====================================================================
  if (activeMenu === 'mate-trend') {
    const activeList = mtData?.tabs?.[mtTab] || [];
    return (
      <section className="panel-section">
        <div className="card-box">
          <h2 className="section-title">
            <TrendingUp size={20} /> 메이트 월간 변동 — 지난달 vs 이번 달 신규·탈락·유지율 비교
          </h2>
          <p className="section-desc">
            한 달마다 새로 선정되는 AI 브리핑 메이트 명단에서 지난달 대비 누가 새로 진입했고 누가 탈락했는지, 어느 주제의 유지율이 높은지 추적합니다.
          </p>
          <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.85rem' }}>
            <input
              type="text"
              className="text-input"
              style={{ maxWidth: '340px' }}
              value={mtSearch}
              onChange={(e) => setMtSearch(e.target.value)}
              placeholder="내 블로그 ID 또는 닉네임 명단 포함 여부 확인"
            />
            <button
              type="button"
              className="btn-primary"
              disabled={loading}
              onClick={() => loadMateTrend(mtSearch)}
            >
              명단 이력 검색
            </button>
          </div>
        </div>

        {renderError()}

        {mtData && (
          <>
            <div className="kpi-grid" style={{ marginTop: '1.25rem' }}>
              <div className="kpi-card highlight">
                <span className="kpi-label">이번 달 신규 진입</span>
                <strong className="kpi-value">+{mtData.top_metrics.new_entry_count}명</strong>
                <span className="kpi-sub">{mtData.comparison_period}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">이번 달 명단 제외(탈락)</span>
                <strong className="kpi-value">-{mtData.top_metrics.dropped_count}명</strong>
                <span className="kpi-sub">월간 자격 교체</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">전월 대비 유지율</span>
                <strong className="kpi-value">{mtData.top_metrics.retention_rate_pct}%</strong>
                <span className="kpi-sub">연속 선정 비율</span>
              </div>
            </div>

            {mtData.my_search_result && (
              <div className="alert-banner pass" style={{ marginTop: '1rem' }}>
                <CheckCircle2 size={18} />
                <span>
                  <strong>[{mtData.my_search_result.blog_id}] 조회 결과:</strong> {mtData.my_search_result.status}
                </span>
              </div>
            )}

            <div className="card-box" style={{ marginTop: '1.25rem' }}>
              <div className="mode-switch" style={{ marginBottom: '1rem' }}>
                <button
                  type="button"
                  className={`mode-btn ${mtTab === 'retained' ? 'active' : ''}`}
                  onClick={() => setMtTab('retained')}
                >
                  유지된 메이트 ({mtData.tabs.retained.length})
                </button>
                <button
                  type="button"
                  className={`mode-btn ${mtTab === 'new_entries' ? 'active' : ''}`}
                  onClick={() => setMtTab('new_entries')}
                >
                  이번 달 신규 진입 ({mtData.tabs.new_entries.length})
                </button>
                <button
                  type="button"
                  className={`mode-btn ${mtTab === 'dropped' ? 'active' : ''}`}
                  onClick={() => setMtTab('dropped')}
                >
                  이번 달 탈락 ({mtData.tabs.dropped.length})
                </button>
              </div>

              <div className="table-scroll-container" tabIndex={0}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>블로그 (ID)</th>
                      <th>주제 분야</th>
                      <th className="num-col">지난달 순위</th>
                      <th className="num-col">이번 달 순위</th>
                      <th>변동 상태</th>
                    </tr>
                  </thead>
                  <tbody>
                    {activeList.map((row: any) => (
                      <tr key={row.blog_id}>
                        <td>
                          <strong>{row.nickname}</strong>
                          <div className="text-muted">@{row.blog_id}</div>
                        </td>
                        <td><span className="pill-badge neutral">{row.category}</span></td>
                        <td className="num-col">{row.prev_rank ? `${row.prev_rank}위` : '-'}</td>
                        <td className="num-col"><strong>{row.curr_rank ? `${row.curr_rank}위` : '-'}</strong></td>
                        <td><span className="pill-badge pass">{row.status}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </section>
    );
  }

  // =====================================================================
  // 7-1. 공식 API 키 입력 전용 화면 (Write-Only: 저장 후 키 재표시 기능 없음)
  // =====================================================================
  if (activeMenu === 'api-settings') {
    const reg = apiStatus?.registered_fields || {};
    const badgeFor = (isReg: boolean) => (
      <span className={`pill-badge ${isReg ? 'pass' : 'warn'}`}>
        {isReg ? '등록 완료 (키 값 비공개 잠금)' : '미등록'}
      </span>
    );

    return (
      <section className="panel-section">
        <div className="card-box">
          <div className="section-header-row">
            <div>
              <h2 className="section-title">
                <CheckCircle2 size={20} /> 공식 API 키 입력 및 보안 관리 (단방향 저장 전용)
              </h2>
              <p className="section-desc">
                네이버 검색광고 API · 네이버 개발자 오픈 API · Google Gemini API 키를 입력하여 로컬 서버(<code>backend/.env</code>)에 저장합니다.
                <strong> 보안 정책상 한 번 저장된 키는 화면에 다시 표시하거나 조회하는 기능이 일절 제공되지 않으며(마스킹 문자열도 비공개), 오직 등록 여부만 표시됩니다.</strong>
              </p>
            </div>
          </div>

          {apiSaveMsg && (
            <div className="alert-banner pass" style={{ marginTop: '1rem' }}>
              <CheckCircle2 size={18} />
              <span>{apiSaveMsg}</span>
            </div>
          )}
        </div>

        {error && (
          <div className="alert-banner danger" role="alert" style={{ marginTop: '1rem' }}>
            <AlertTriangle size={18} />
            <span>{error}</span>
          </div>
        )}

        {/* 1. 네이버 검색광고 API */}
        <div className="card-box" style={{ marginTop: '1.25rem' }}>
          <div className="section-header-row" style={{ marginBottom: '0.85rem' }}>
            <div>
              <h3 className="subsection-title" style={{ marginBottom: '0.25rem' }}>
                1. 네이버 검색광고 API (실제 월간 검색량 · 경쟁도 · 파워링크 1~5순위 입찰가)
              </h3>
              <p className="text-muted" style={{ fontSize: '0.84rem' }}>
                발급처: 네이버 검색광고 시스템 (manage.searchad.naver.com) &gt; 도구 &gt; API 사용관리
              </p>
            </div>
            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
              <span className={`pill-badge ${apiStatus?.searchad_configured ? 'pass' : 'warn'}`}>
                {apiStatus?.searchad_configured ? '3종 키 모두 등록됨 (실제 API 활성)' : '미등록 항목 있음'}
              </span>
              {apiStatus?.searchad_configured && (
                <button
                  type="button"
                  className="btn-secondary"
                  style={{ fontSize: '0.78rem', padding: '0.28rem 0.65rem' }}
                  onClick={() => handleClearApiConfig('searchad', '네이버 검색광고 API')}
                >
                  저장된 키 삭제
                </button>
              )}
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '0.9rem' }}>
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.35rem', fontSize: '0.84rem' }}>
                <strong>액세스 라이선스 (NAVER_AD_API_KEY)</strong>
                {badgeFor(!!reg.NAVER_AD_API_KEY)}
              </div>
              <input
                type="password"
                autoComplete="new-password"
                className="text-input"
                value={adApiKey}
                onChange={(e) => setAdApiKey(e.target.value)}
                placeholder={reg.NAVER_AD_API_KEY ? '새 키로 변경할 때만 입력 (저장된 키 비공개)' : '액세스 라이선스 키 입력'}
              />
            </div>

            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.35rem', fontSize: '0.84rem' }}>
                <strong>비밀키 (NAVER_AD_SECRET_KEY)</strong>
                {badgeFor(!!reg.NAVER_AD_SECRET_KEY)}
              </div>
              <input
                type="password"
                autoComplete="new-password"
                className="text-input"
                value={adSecretKey}
                onChange={(e) => setAdSecretKey(e.target.value)}
                placeholder={reg.NAVER_AD_SECRET_KEY ? '새 키로 변경할 때만 입력 (저장된 키 비공개)' : '비밀키(Secret Key) 입력'}
              />
            </div>

            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.35rem', fontSize: '0.84rem' }}>
                <strong>고객 ID (NAVER_AD_CUSTOMER_ID)</strong>
                {badgeFor(!!reg.NAVER_AD_CUSTOMER_ID)}
              </div>
              <input
                type="password"
                autoComplete="new-password"
                className="text-input"
                value={adCustomerId}
                onChange={(e) => setAdCustomerId(e.target.value)}
                placeholder={reg.NAVER_AD_CUSTOMER_ID ? '새 ID로 변경할 때만 입력 (저장된 값 비공개)' : 'CUSTOMER_ID 숫자 입력'}
              />
            </div>
          </div>
        </div>

        {/* 2. 네이버 개발자 오픈 API */}
        <div className="card-box" style={{ marginTop: '1.25rem' }}>
          <div className="section-header-row" style={{ marginBottom: '0.85rem' }}>
            <div>
              <h3 className="subsection-title" style={{ marginBottom: '0.25rem' }}>
                2. 네이버 개발자 오픈 API (블로그 누적 총 문서수 · 검색 API 실측)
              </h3>
              <p className="text-muted" style={{ fontSize: '0.84rem' }}>
                발급처: 네이버 개발자 센터 (developers.naver.com) &gt; Application 등록 (검색 API 체크)
              </p>
            </div>
            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
              <span className={`pill-badge ${apiStatus?.openapi_configured ? 'pass' : 'warn'}`}>
                {apiStatus?.openapi_configured ? '2종 키 모두 등록됨 (실제 API 활성)' : '미등록 항목 있음'}
              </span>
              {apiStatus?.openapi_configured && (
                <button
                  type="button"
                  className="btn-secondary"
                  style={{ fontSize: '0.78rem', padding: '0.28rem 0.65rem' }}
                  onClick={() => handleClearApiConfig('openapi', '네이버 오픈 API')}
                >
                  저장된 키 삭제
                </button>
              )}
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '0.9rem' }}>
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.35rem', fontSize: '0.84rem' }}>
                <strong>Client ID (NAVER_CLIENT_ID)</strong>
                {badgeFor(!!reg.NAVER_CLIENT_ID)}
              </div>
              <input
                type="password"
                autoComplete="new-password"
                className="text-input"
                value={openClientId}
                onChange={(e) => setOpenClientId(e.target.value)}
                placeholder={reg.NAVER_CLIENT_ID ? '새 키로 변경할 때만 입력 (저장된 키 비공개)' : 'Client ID 입력'}
              />
            </div>

            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.35rem', fontSize: '0.84rem' }}>
                <strong>Client Secret (NAVER_CLIENT_SECRET)</strong>
                {badgeFor(!!reg.NAVER_CLIENT_SECRET)}
              </div>
              <input
                type="password"
                autoComplete="new-password"
                className="text-input"
                value={openClientSecret}
                onChange={(e) => setOpenClientSecret(e.target.value)}
                placeholder={reg.NAVER_CLIENT_SECRET ? '새 키로 변경할 때만 입력 (저장된 키 비공개)' : 'Client Secret 입력'}
              />
            </div>
          </div>
        </div>

        {/* 3. Google Gemini API */}
        <div className="card-box" style={{ marginTop: '1.25rem' }}>
          <div className="section-header-row" style={{ marginBottom: '0.85rem' }}>
            <div>
              <h3 className="subsection-title" style={{ marginBottom: '0.25rem' }}>
                3. Google Gemini API (AI 내 말투 블로그 원고 생성)
              </h3>
              <p className="text-muted" style={{ fontSize: '0.84rem' }}>
                발급처: Google AI Studio (aistudio.google.com) &gt; Get API key
              </p>
            </div>
            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
              <span className={`pill-badge ${apiStatus?.gemini_configured ? 'pass' : 'neutral'}`}>
                {apiStatus?.gemini_configured ? '등록 완료 (실제 API 활성)' : '미등록'}
              </span>
              {apiStatus?.gemini_configured && (
                <button
                  type="button"
                  className="btn-secondary"
                  style={{ fontSize: '0.78rem', padding: '0.28rem 0.65rem' }}
                  onClick={() => handleClearApiConfig('gemini', 'Google Gemini API')}
                >
                  저장된 키 삭제
                </button>
              )}
            </div>
          </div>

          <div style={{ maxWidth: '480px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.35rem', fontSize: '0.84rem' }}>
              <strong>Gemini API Key (GEMINI_API_KEY)</strong>
              {badgeFor(!!reg.GEMINI_API_KEY)}
            </div>
            <input
              type="password"
              autoComplete="new-password"
              className="text-input"
              value={geminiKey}
              onChange={(e) => setGeminiKey(e.target.value)}
              placeholder={reg.GEMINI_API_KEY ? '새 키로 변경할 때만 입력 (저장된 키 비공개)' : 'AIza... 형식의 Gemini API 키 입력'}
            />
          </div>
        </div>

        {/* 하단 저장 액션 바 */}
        <div className="card-box" style={{ marginTop: '1.25rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
          <span className="text-muted" style={{ fontSize: '0.84rem' }}>
            * 입력란에 값을 넣은 항목만 덮어쓰기 저장되며, 저장 즉시 입력란은 초기화되어 화면에서 다시 볼 수 없습니다.
          </span>
          <button
            type="button"
            className="btn-primary"
            disabled={
              !adApiKey.trim() &&
              !adSecretKey.trim() &&
              !adCustomerId.trim() &&
              !openClientId.trim() &&
              !openClientSecret.trim() &&
              !geminiKey.trim()
            }
            onClick={handleSaveApiConfig}
          >
            입력한 API 키 단방향 보안 저장 🔒
          </button>
        </div>
      </section>
    );
  }

  return null;
};
