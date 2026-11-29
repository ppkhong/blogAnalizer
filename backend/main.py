"""
Blai Clone - Step 1, Step 2 & Step 3 Backend API (FastAPI)
[Step 1]
1. 블로그 기본 지표 진단 (/api/blog/diagnose)
2. 개별 포스팅 URL 정밀 분석 (/api/post/analyze-url)
3. 발행 전 원고(텍스트) 정밀 분석 및 금칙어 점검 (/api/post/analyze-text)
4. 포스팅 노출(색인/누락) 여부 점검 (/api/post/check-exposure)

[Step 2]
5. 키워드 정밀 분석·자동완성 확장·황금키워드 발굴 (/api/keyword/analyze)
6. 다중 키워드 노출 순위 대량 추적 (/api/keyword/bulk-rank)

[Step 3]
7. 내 블로그 말투(문체) 추출 (/api/ai/extract-style)
8. 내 사진·말투·정보 기반 AI 원고 작성 및 자동 검수 (/api/ai/generate)
"""
from typing import Any, Optional, List, Dict
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from analyzers.post_suite_analyzer import (
    fetch_post_content,
    check_post_exposure,
    parse_naver_blog_input,
)
from analyzers.morpheme_analyzer import analyze_text_morphemes
from analyzers.forbidden_words import analyze_forbidden_words
from analyzers.keyword_analyzer import (
    analyze_keyword_strategy,
    check_bulk_keyword_ranks,
)
from analyzers.ai_writer import (
    extract_blog_writing_style,
    generate_ai_blog_post,
)
from analyzers.pumasi_tracker import analyze_pumasi_comments

app = FastAPI(
    title="Blai Studio API - Step 1 to 5",
    version="5.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class BlogDiagnoseRequest(BaseModel):
    blog_input: str = Field(..., description="네이버 블로그 ID 또는 블로그 URL")


class PostUrlAnalyzeRequest(BaseModel):
    post_url: str = Field(..., description="네이버 블로그 개별 포스팅 URL")
    target_keyword: Optional[str] = Field(None, description="노출 순위를 함께 점검할 타겟 키워드 (선택)")


class PostTextAnalyzeRequest(BaseModel):
    title: str = Field("", description="포스팅 제목")
    body: str = Field(..., description="포스팅 본문 원고 텍스트")
    image_count: int = Field(0, description="예상 첨부 이미지 개수")


class ExposureCheckRequest(BaseModel):
    query: str = Field(..., description="검색할 포스팅 제목 또는 타겟 키워드")
    blog_input: Optional[str] = Field(None, description="내 블로그 ID 또는 포스팅 URL")


class KeywordAnalyzeRequest(BaseModel):
    keyword: str = Field(..., description="분석할 시드 키워드")
    ad_api_key: Optional[str] = Field(None, description="네이버 검색광고 API 액세스 라이선스 (선택)")
    ad_secret_key: Optional[str] = Field(None, description="네이버 검색광고 API 비밀키 (선택)")
    ad_customer_id: Optional[str] = Field(None, description="네이버 검색광고 CUSTOMER_ID (선택)")
    naver_client_id: Optional[str] = Field(None, description="네이버 오픈 API Client ID (선택)")
    naver_client_secret: Optional[str] = Field(None, description="네이버 오픈 API Client Secret (선택)")


class BulkRankCheckRequest(BaseModel):
    blog_input: str = Field(..., description="순위를 추적할 내 네이버 블로그 ID 또는 URL")
    keywords: List[str] = Field(..., description="조회할 키워드 목록 (줄바꿈 또는 배열)")


class StyleExtractRequest(BaseModel):
    style_url_or_id: Optional[str] = Field(None, description="참고할 내 블로그 포스팅 URL 또는 블로그 ID")
    tone_preset: str = Field("friendly_neighbor", description="말투 프리셋 키")


class UploadedImageInput(BaseModel):
    data: str = Field(..., description="Base64 인코딩된 이미지 데이터")
    mime_type: str = Field("image/jpeg", description="이미지 MIME 타입")
    note: str = Field("", description="사진에 대한 간단한 설명/메모")


class AiGenerateRequest(BaseModel):
    target_keyword: str = Field(..., description="메인 타겟 키워드")
    sub_keywords: List[str] = Field(default_factory=list, description="보조 키워드 목록")
    topic_summary: str = Field("", description="포스팅 주제 한줄 요약")
    key_points: str = Field("", description="본문에 포함할 핵심 정보/메모")
    style_url_or_id: Optional[str] = Field(None, description="내 블로그 말투 참고 URL 또는 ID")
    tone_preset: str = Field("friendly_neighbor", description="말투 프리셋")
    images: List[UploadedImageInput] = Field(default_factory=list, description="업로드한 이미지 목록")
    sponsorship_type: str = Field("내돈내산", description="내돈내산 / 협찬 / 없음")
    gemini_api_key: Optional[str] = Field(None, description="Google Gemini API Key (선택)")


def _compute_post_seo_score(
    morphemes: dict,
    forbidden: dict,
    structure: dict,
    exposure: Optional[dict] = None,
) -> dict:
    """
    포스팅의 글자 수, 이미지 수, 제목-본문 키워드 일치도, 금칙어 유무 등을 종합하여
    100점 만점의 포스팅 최적화 점수와 체크리스트를 생성합니다.
    """
    score = 50
    checks = []

    char_no_space = morphemes.get("char_without_spaces", 0)
    if 1200 <= char_no_space <= 2800:
        score += 18
        checks.append({
            "label": "본문 글자 수 (공백 제외)",
            "status": "pass",
            "detail": f"{char_no_space:,}자 (권장 1,200~2,800자 구간 충족)",
        })
    elif 700 <= char_no_space < 1200 or 2800 < char_no_space <= 3800:
        score += 10
        checks.append({
            "label": "본문 글자 수 (공백 제외)",
            "status": "warn",
            "detail": f"{char_no_space:,}자 (권장 1,200~2,800자 대비 다소 짧거나 김)",
        })
    else:
        checks.append({
            "label": "본문 글자 수 (공백 제외)",
            "status": "fail",
            "detail": f"{char_no_space:,}자 (최소 800~1,200자 이상 작성을 권장합니다)",
        })

    img_count = structure.get("image_count", 0)
    if img_count >= 6:
        score += 12
        checks.append({
            "label": "본문 이미지 구성",
            "status": "pass",
            "detail": f"실제 이미지 {img_count}장 포함 (시각 자료 풍부)",
        })
    elif img_count >= 3:
        score += 7
        checks.append({
            "label": "본문 이미지 구성",
            "status": "warn",
            "detail": f"이미지 {img_count}장 (상위 노출을 위해 6~15장 내외 첨부 권장)",
        })
    else:
        checks.append({
            "label": "본문 이미지 구성",
            "status": "fail",
            "detail": f"이미지 {img_count}장 (직접 촬영/편집한 사진 추가 필요)",
        })

    matched_top5 = morphemes.get("title_matched_top5", [])
    if len(matched_top5) >= 2:
        score += 10
        checks.append({
            "label": "제목-본문 핵심 키워드 일관성",
            "status": "pass",
            "detail": f"본문 상위 키워드({', '.join(matched_top5[:3])})가 제목에 정확히 반영됨",
        })
    elif len(matched_top5) == 1:
        score += 5
        checks.append({
            "label": "제목-본문 핵심 키워드 일관성",
            "status": "warn",
            "detail": f"본문 상위 키워드 중 '{matched_top5[0]}' 1개만 제목에 포함됨",
        })
    else:
        checks.append({
            "label": "제목-본문 핵심 키워드 일관성",
            "status": "fail",
            "detail": "본문 최다 빈도 명사가 제목에 포함되지 않았습니다.",
        })

    stuffing = morphemes.get("stuffing_warnings", [])
    if not stuffing:
        score += 5
        checks.append({
            "label": "키워드 과다 반복(어뷰징) 안전성",
            "status": "pass",
            "detail": "특정 단어 과다 반복 없이 자연스러운 형태소 분포",
        })
    else:
        score -= 8
        checks.append({
            "label": "키워드 과다 반복(어뷰징) 안전성",
            "status": "fail",
            "detail": stuffing[0],
        })

    if forbidden.get("risk_level") == "safe":
        score += 5
        checks.append({
            "label": "금칙어·심의 위험 단어 필터링",
            "status": "pass",
            "detail": f"위험 단어 {forbidden.get('total_occurrences', 0)}건 (안전)",
        })
    else:
        score -= min(25, forbidden.get("total_occurrences", 1) * 5)
        checks.append({
            "label": "금칙어·심의 위험 단어 필터링",
            "status": "fail",
            "detail": f"주의/위험 단어 {forbidden.get('total_flagged_types', 0)}종 ({forbidden.get('total_occurrences', 0)}회) 발견 — 대체어 수정 권장",
        })

    if exposure and exposure.get("checked"):
        if exposure.get("is_indexed"):
            checks.append({
                "label": "네이버 검색 노출(색인) 상태",
                "status": "pass",
                "detail": exposure.get("status_label", "정상 노출"),
            })
        else:
            checks.append({
                "label": "네이버 검색 노출(색인) 상태",
                "status": "fail",
                "detail": exposure.get("status_label", "미노출 의심"),
            })

    score = max(10, min(100, score))
    return {"total_score": score, "checklist": checks}


@app.get("/api/health")
async def health():
    return {"status": "ok", "step": 3, "service": "Blai Clone Backend"}


@app.post("/api/post/analyze-url")
async def api_analyze_post_url(req: PostUrlAnalyzeRequest):
    try:
        post_data = await fetch_post_content(req.post_url)
        morphemes = analyze_text_morphemes(post_data["title"], post_data["body_text"])
        forbidden = analyze_forbidden_words(post_data["title"] + "\n" + post_data["body_text"])

        title_exposure = await check_post_exposure(
            title=post_data["title"],
            blog_id=post_data["blog_id"],
            log_no=post_data["log_no"],
        )
        keyword_exposure = None
        if req.target_keyword and req.target_keyword.strip():
            keyword_exposure = await check_post_exposure(
                title=post_data["title"],
                blog_id=post_data["blog_id"],
                log_no=post_data["log_no"],
                keyword=req.target_keyword.strip(),
            )

        seo_evaluation = _compute_post_seo_score(
            morphemes=morphemes,
            forbidden=forbidden,
            structure=post_data["structure"],
            exposure=title_exposure,
        )

        return {
            "mode": "url",
            "post_info": {
                "blog_id": post_data["blog_id"],
                "log_no": post_data["log_no"],
                "post_url": post_data["post_url"],
                "title": post_data["title"],
                "category": post_data["category"],
                "published_at": post_data["published_at"],
            },
            "structure": post_data["structure"],
            "morphemes": morphemes,
            "forbidden": forbidden,
            "title_exposure": title_exposure,
            "keyword_exposure": keyword_exposure,
            "seo_evaluation": seo_evaluation,
            "body_preview": post_data["body_text"][:600],
            "full_body": post_data["body_text"],
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"포스팅 URL 분석 중 오류가 발생했습니다: {e}")


@app.post("/api/post/analyze-text")
async def api_analyze_post_text(req: PostTextAnalyzeRequest):
    if not req.body or not req.body.strip():
        raise HTTPException(status_code=400, detail="분석할 본문 텍스트를 입력해 주세요.")

    morphemes = analyze_text_morphemes(req.title, req.body)
    forbidden = analyze_forbidden_words(req.title + "\n" + req.body)
    structure = {
        "image_count": req.image_count,
        "sticker_count": 0,
        "video_count": 0,
        "map_count": 0,
        "quote_count": 0,
        "subheading_count": 0,
        "link_count": len(
            [w for w in req.body.split() if w.startswith("http://") or w.startswith("https://")]
        ),
        "links": [],
    }
    seo_evaluation = _compute_post_seo_score(
        morphemes=morphemes,
        forbidden=forbidden,
        structure=structure,
        exposure=None,
    )

    return {
        "mode": "text",
        "post_info": {
            "blog_id": "draft",
            "log_no": None,
            "post_url": None,
            "title": req.title or "(제목 미입력)",
            "category": "발행 전 초안 점검",
            "published_at": "작성 중",
        },
        "structure": structure,
        "morphemes": morphemes,
        "forbidden": forbidden,
        "title_exposure": None,
        "keyword_exposure": None,
        "seo_evaluation": seo_evaluation,
        "body_preview": req.body[:600],
        "full_body": req.body,
    }


@app.post("/api/post/check-exposure")
async def api_check_exposure(req: ExposureCheckRequest):
    blog_id = None
    log_no = None
    if req.blog_input and req.blog_input.strip():
        try:
            blog_id, log_no = parse_naver_blog_input(req.blog_input.strip())
        except ValueError:
            blog_id = req.blog_input.strip()

    result = await check_post_exposure(
        title=req.query,
        blog_id=blog_id,
        log_no=log_no,
        keyword=req.query,
    )
    return result


@app.post("/api/keyword/analyze")
async def api_analyze_keyword(req: KeywordAnalyzeRequest):
    try:
        result = await analyze_keyword_strategy(
            seed_keyword=req.keyword,
            ad_api_key=req.ad_api_key,
            ad_secret_key=req.ad_secret_key,
            ad_customer_id=req.ad_customer_id,
            naver_client_id=req.naver_client_id,
            naver_client_secret=req.naver_client_secret,
        )
        return result
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"키워드 분석 중 오류가 발생했습니다: {e}")


@app.post("/api/keyword/bulk-rank")
async def api_bulk_rank(req: BulkRankCheckRequest):
    try:
        result = await check_bulk_keyword_ranks(
            blog_input=req.blog_input,
            keywords=req.keywords,
        )
        return result
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"순위 대량 조회 중 오류가 발생했습니다: {e}")


@app.post("/api/ai/extract-style")
async def api_extract_style(req: StyleExtractRequest):
    try:
        profile = await extract_blog_writing_style(
            style_url_or_id=req.style_url_or_id,
            tone_preset=req.tone_preset,
        )
        return profile
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"말투 분석 중 오류가 발생했습니다: {e}")


class PumasiCheckRequest(BaseModel):
    post_urls: List[str] = Field(..., description="댓글을 집계할 블로그 포스팅 URL 목록")
    participants: List[str] = Field(default_factory=list, description="품앗이 참여 블로그 ID 또는 닉네임 목록")
    min_char_length: int = Field(15, description="성의 댓글 인정 최소 글자 수 (공백 제외)")


@app.post("/api/ai/generate")
async def api_ai_generate(req: AiGenerateRequest):
    try:
        result = await generate_ai_blog_post(
            target_keyword=req.target_keyword,
            sub_keywords=req.sub_keywords,
            topic_summary=req.topic_summary,
            key_points=req.key_points,
            style_url_or_id=req.style_url_or_id,
            tone_preset=req.tone_preset,
            images=[img.model_dump() for img in req.images],
            sponsorship_type=req.sponsorship_type,
            gemini_api_key=req.gemini_api_key,
        )
        seo_eval = _compute_post_seo_score(
            morphemes=result["verification"]["morphemes"],
            forbidden=result["verification"]["forbidden"],
            structure={"image_count": max(len(req.images), 6)},
            exposure=None,
        )
        result["verification"]["seo_evaluation"] = seo_eval
        return result
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI 원고 생성 중 오류가 발생했습니다: {e}")


@app.post("/api/pumasi/check")
async def api_pumasi_check(req: PumasiCheckRequest):
    try:
        result = await analyze_pumasi_comments(
            post_urls=req.post_urls,
            participants=req.participants,
            min_char_length=max(1, req.min_char_length),
        )
        return result
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"품앗이 댓글 현황 점검 중 오류가 발생했습니다: {e}")


# =====================================================================
# 전체 20종 기능 확장 API 라우트 (카테고리 1 ~ 카테고리 6)
# =====================================================================
from database import (
    init_db,
    list_saved_blogs,
    upsert_saved_blog,
    delete_saved_blog,
    set_primary_saved_blog,
)
from analyzers.post_suite_analyzer import (
    analyze_integrated_post,
    analyze_competitor_posts,
    analyze_autocomplete_index,
)
from analyzers.rank_suite_analyzer import (
    analyze_bulk_rank_enhanced,
    get_rank_monitoring_dashboard,
    add_and_measure_monitor_keyword,
    remove_monitor_keyword,
    refresh_all_monitored_keywords,
    analyze_integrated_search_exposure,
)
from analyzers.keyword_suite_analyzer import (
    analyze_keyword_connection,
    analyze_keyword_insight,
    discover_blue_ocean_keywords,
    analyze_search_area_strips,
    analyze_high_value_keywords,
    analyze_keyword_exposure_history,
)
from analyzers.influencer_mate_analyzer import (
    analyze_keyword_challenge,
    analyze_influencer_ranking,
    analyze_challenge_keyword_extract,
    analyze_mate_ranking,
    analyze_mate_monthly_trend,
)
from analyzers.naver_api_client import (
    get_api_status,
    save_env_config,
    clear_env_config,
    extract_clean_blog_id,
    fetch_live_blog_rss_info,
)

init_db()


class SavedBlogAddRequest(BaseModel):
    blog_input: str
    memo: Optional[str] = ""
    is_primary: bool = True


class SavedBlogIdRequest(BaseModel):
    blog_id: str


@app.post("/api/blogs/list")
async def api_blogs_list():
    return {"blogs": list_saved_blogs()}


@app.post("/api/blogs/save")
async def api_blogs_save(req: SavedBlogAddRequest):
    bid = extract_clean_blog_id(req.blog_input)
    if not bid:
        raise HTTPException(status_code=400, detail="유효한 네이버 블로그 ID 또는 주소를 입력해 주세요.")
    rss_info = await fetch_live_blog_rss_info(bid)
    blogs = upsert_saved_blog(
        blog_id=rss_info["blog_id"] or bid,
        blog_title=rss_info["blog_title"],
        nickname=rss_info["nickname"],
        category=rss_info["category"],
        is_primary=req.is_primary,
        memo=req.memo or "",
    )
    return {"blogs": blogs, "saved_blog_id": rss_info["blog_id"] or bid}


@app.post("/api/blogs/delete")
async def api_blogs_delete(req: SavedBlogIdRequest):
    return {"blogs": delete_saved_blog(req.blog_id)}


@app.post("/api/blogs/primary")
async def api_blogs_primary(req: SavedBlogIdRequest):
    return {"blogs": set_primary_saved_blog(req.blog_id)}


class ApiConfigSaveRequest(BaseModel):
    naver_ad_api_key: Optional[str] = None
    naver_ad_secret_key: Optional[str] = None
    naver_ad_customer_id: Optional[str] = None
    naver_client_id: Optional[str] = None
    naver_client_secret: Optional[str] = None
    gemini_api_key: Optional[str] = None


class ApiConfigClearRequest(BaseModel):
    group: str = "all"


@app.post("/api/config/status")
async def api_config_status():
    return get_api_status()


@app.post("/api/config/save")
async def api_config_save(req: ApiConfigSaveRequest):
    updates = {}
    if req.naver_ad_api_key is not None and req.naver_ad_api_key.strip():
        updates["NAVER_AD_API_KEY"] = req.naver_ad_api_key.strip()
    if req.naver_ad_secret_key is not None and req.naver_ad_secret_key.strip():
        updates["NAVER_AD_SECRET_KEY"] = req.naver_ad_secret_key.strip()
    if req.naver_ad_customer_id is not None and req.naver_ad_customer_id.strip():
        updates["NAVER_AD_CUSTOMER_ID"] = req.naver_ad_customer_id.strip()
    if req.naver_client_id is not None and req.naver_client_id.strip():
        updates["NAVER_CLIENT_ID"] = req.naver_client_id.strip()
    if req.naver_client_secret is not None and req.naver_client_secret.strip():
        updates["NAVER_CLIENT_SECRET"] = req.naver_client_secret.strip()
    if req.gemini_api_key is not None and req.gemini_api_key.strip():
        updates["GEMINI_API_KEY"] = req.gemini_api_key.strip()
    return save_env_config(updates)


@app.post("/api/config/clear")
async def api_config_clear(req: ApiConfigClearRequest):
    return clear_env_config(req.group)


class KeywordConnectionRequest(BaseModel):
    keyword: str


class KeywordInsightRequest(BaseModel):
    seed_keyword: str
    bulk_keywords: Optional[List[str]] = None


class BlueOceanRequest(BaseModel):
    category: str = "전체"
    tier_filter: str = "전체"
    custom_seed: Optional[str] = None


class SearchAreaRequest(BaseModel):
    area_filter: str = "전체"
    custom_keywords: Optional[List[str]] = None


class HighValueKeywordRequest(BaseModel):
    grade_filter: str = "전체"
    search_query: Optional[str] = None


class KeywordHistoryRequest(BaseModel):
    keyword: str


class IntegratedPostRequest(BaseModel):
    mode: str = "text"
    title: str = ""
    body: str = ""
    image_count: int = 8
    post_url: Optional[str] = None


class CompetitorPostRequest(BaseModel):
    keyword: str
    my_mode: str = "text"
    my_title: str = ""
    my_body: str = ""
    my_image_count: int = 8
    my_post_url: Optional[str] = None


class AutocompleteIndexRequest(BaseModel):
    seed_keyword: str = ""
    mode: str = "text"
    title: str = ""
    body: str = ""
    post_url: Optional[str] = None


class RankMonitorListRequest(BaseModel):
    blog_input: str = "lifenknow"


class RankMonitorModifyRequest(BaseModel):
    blog_input: str = "lifenknow"
    keyword: str


class IntegratedSearchExposureRequest(BaseModel):
    target_type: str = "blog"
    target_input: str = "lifenknow"
    keywords: List[str]


class KeywordChallengeRequest(BaseModel):
    category: str = "전체"
    sort_by: str = "opportunity"
    search_query: Optional[str] = None


class InfluencerRankingRequest(BaseModel):
    influencer_input: str = "demo_influencer"


class ChallengeExtractRequest(BaseModel):
    mode: str = "text"
    title: str = ""
    body: str = ""
    post_url: Optional[str] = None


class MateRankingRequest(BaseModel):
    category: str = "전체"


class MateTrendRequest(BaseModel):
    blog_search: Optional[str] = None


@app.post("/api/keyword/connection")
async def api_keyword_connection(req: KeywordConnectionRequest):
    try:
        return await analyze_keyword_connection(req.keyword)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/keyword/insight")
async def api_keyword_insight(req: KeywordInsightRequest):
    try:
        return await analyze_keyword_insight(req.seed_keyword, req.bulk_keywords)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/keyword/blue-ocean")
async def api_keyword_blue_ocean(req: BlueOceanRequest):
    try:
        return await discover_blue_ocean_keywords(req.category, req.tier_filter, req.custom_seed)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/keyword/search-area")
async def api_keyword_search_area(req: SearchAreaRequest):
    try:
        return await analyze_search_area_strips(req.area_filter, req.custom_keywords)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/keyword/high-value")
async def api_keyword_high_value(req: HighValueKeywordRequest):
    try:
        return await analyze_high_value_keywords(req.grade_filter, req.search_query)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/keyword/history")
async def api_keyword_history(req: KeywordHistoryRequest):
    try:
        return await analyze_keyword_exposure_history(req.keyword)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/post/integrated")
async def api_post_integrated(req: IntegratedPostRequest):
    try:
        return await analyze_integrated_post(
            mode=req.mode,
            title=req.title,
            body=req.body,
            image_count=req.image_count,
            post_url=req.post_url,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/post/competitor")
async def api_post_competitor(req: CompetitorPostRequest):
    try:
        return await analyze_competitor_posts(
            keyword=req.keyword,
            my_mode=req.my_mode,
            my_title=req.my_title,
            my_body=req.my_body,
            my_image_count=req.my_image_count,
            my_post_url=req.my_post_url,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/post/autocomplete-index")
async def api_post_autocomplete_index(req: AutocompleteIndexRequest):
    try:
        return await analyze_autocomplete_index(
            seed_keyword=req.seed_keyword,
            mode=req.mode,
            title=req.title,
            body=req.body,
            post_url=req.post_url,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rank/bulk-enhanced")
async def api_rank_bulk_enhanced(req: BulkRankCheckRequest):
    try:
        return await analyze_bulk_rank_enhanced(req.blog_input, req.keywords)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rank/monitoring/list")
async def api_rank_monitoring_list(req: RankMonitorListRequest):
    try:
        return get_rank_monitoring_dashboard(req.blog_input)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rank/monitoring/add")
async def api_rank_monitoring_add(req: RankMonitorModifyRequest):
    try:
        return await add_and_measure_monitor_keyword(req.blog_input, req.keyword)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rank/monitoring/remove")
async def api_rank_monitoring_remove(req: RankMonitorModifyRequest):
    try:
        return remove_monitor_keyword(req.blog_input, req.keyword)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rank/monitoring/refresh")
async def api_rank_monitoring_refresh(req: RankMonitorListRequest):
    try:
        return await refresh_all_monitored_keywords(req.blog_input)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rank/search-exposure")
async def api_rank_search_exposure(req: IntegratedSearchExposureRequest):
    try:
        return await analyze_integrated_search_exposure(
            req.target_type, req.target_input, req.keywords
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/influencer/challenge")
async def api_influencer_challenge(req: KeywordChallengeRequest):
    try:
        return await analyze_keyword_challenge(req.category, req.sort_by, req.search_query)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/influencer/ranking")
async def api_influencer_ranking(req: InfluencerRankingRequest):
    try:
        return await analyze_influencer_ranking(req.influencer_input)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/influencer/extract")
async def api_influencer_extract(req: ChallengeExtractRequest):
    try:
        return await analyze_challenge_keyword_extract(
            req.mode, req.title, req.body, req.post_url
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/mate/ranking")
async def api_mate_ranking(req: MateRankingRequest):
    try:
        return await analyze_mate_ranking(req.category)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/mate/trend")
async def api_mate_trend(req: MateTrendRequest):
    try:
        return await analyze_mate_monthly_trend(req.blog_search)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =====================================================================
# 통합 데이터 수집 & 발행 콘텐츠 포털 API (구 8001번 web-dashboard 통합)
# =====================================================================
from pathlib import Path
import json

PROJECT_ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_REPO_DIR = PROJECT_ROOT_DIR / "data"
POSTS_DASHBOARD_JSON = DATA_REPO_DIR / "posts_dashboard.json"


class AnalyticsFileRequest(BaseModel):
    name: str


def _build_unified_analytics_payload() -> Dict[str, Any]:
    files: List[Dict[str, Any]] = []
    channel_stats_by_channel: Dict[str, Any] = {}
    channel_stats_list: List[Dict[str, Any]] = []
    trends_list: List[Dict[str, Any]] = []
    latest_channel_stats = None
    latest_trends = None
    latest_serp = None
    latest_mate = None

    if DATA_REPO_DIR.is_dir():
        for p in sorted(DATA_REPO_DIR.iterdir(), reverse=True):
            if (
                not p.is_file()
                or p.name.startswith(".")
                or p.name == "posts_dashboard.json"
                or not p.name.endswith((".json", ".md"))
            ):
                continue
            category = "other"
            if p.name.startswith("creator_advisor_channel_stats_"):
                category = "channel_stats"
            elif p.name.startswith("creator_advisor_trends_"):
                category = "trends"
            elif p.name.startswith("serp_analysis_"):
                category = "serp"
            elif p.name.startswith("naver_mate_"):
                category = "mate"
            elif p.name == "DATA_GUIDE_AND_SCHEMA.md":
                category = "guide"

            files.append({
                "name": p.name,
                "category": category,
                "format": "json" if p.name.endswith(".json") else "md",
                "size": p.stat().st_size,
            })

            if category == "channel_stats" and p.name.endswith(".json"):
                try:
                    cs_obj = json.loads(p.read_text(encoding="utf-8"))
                    cs_obj["_file_name"] = p.name
                    channel_stats_list.append({
                        "file_name": p.name,
                        "channel_id": cs_obj.get("channel_id", ""),
                        "date": cs_obj.get("date", ""),
                        "data": cs_obj,
                    })
                    cid = cs_obj.get("channel_id") or "default"
                    if cid not in channel_stats_by_channel:
                        channel_stats_by_channel[cid] = cs_obj
                    if latest_channel_stats is None:
                        latest_channel_stats = cs_obj
                except Exception:
                    pass

            elif category == "trends" and p.name.endswith(".json"):
                try:
                    raw_t = json.loads(p.read_text(encoding="utf-8"))
                    raw_demo = raw_t.get("demo_queries") or raw_t.get("demographic_queries") or {}
                    norm_demo = {}
                    for dk, dv in raw_demo.items():
                        if isinstance(dv, dict):
                            lbl = dv.get("label") or dk
                            norm_demo[f"{lbl} ({dk})"] = dv.get("queries") or []
                        elif isinstance(dv, list):
                            norm_demo[dk] = dv
                    t_summary = {
                        "file_name": p.name,
                        "target_date": raw_t.get("target_date"),
                        "channel_id": raw_t.get("channel_id"),
                        "interest_categories": raw_t.get("interest_categories", []),
                        "category_inflow_ranks": raw_t.get("category_inflow_ranks") or [],
                        "main_inflow_referrer_domains": raw_t.get("main_inflow_referrer_domains") or [],
                        "main_inflow_contents": (raw_t.get("main_inflow_contents") or [])[:20],
                        "category_queries": raw_t.get("category_queries") or {},
                        "demographic_queries": norm_demo,
                    }
                    trends_list.append({
                        "file_name": p.name,
                        "target_date": raw_t.get("target_date"),
                        "channel_id": raw_t.get("channel_id"),
                    })
                    if latest_trends is None:
                        latest_trends = t_summary
                except Exception:
                    pass

            elif category == "serp" and p.name.endswith(".json") and latest_serp is None:
                try:
                    latest_serp = json.loads(p.read_text(encoding="utf-8"))
                    latest_serp["_file_name"] = p.name
                except Exception:
                    pass

            elif category == "mate" and p.name.endswith(".json") and latest_mate is None:
                try:
                    latest_mate = json.loads(p.read_text(encoding="utf-8"))
                    latest_mate["_file_name"] = p.name
                except Exception:
                    pass

    return {
        "files": files,
        "latest_channel_stats": latest_channel_stats,
        "channel_stats_by_channel": channel_stats_by_channel,
        "channel_stats_snapshots": channel_stats_list,
        "latest_trends": latest_trends,
        "trends_snapshots": trends_list,
        "latest_serp": latest_serp,
        "latest_mate": latest_mate,
    }


@app.get("/api/analytics")
@app.post("/api/analytics")
async def api_get_analytics():
    return _build_unified_analytics_payload()


@app.get("/api/analytics/file")
async def api_get_analytics_file_get(name: str = ""):
    return _read_analytics_file(name)


@app.post("/api/analytics/file")
async def api_get_analytics_file_post(req: AnalyticsFileRequest):
    return _read_analytics_file(req.name)


def _read_analytics_file(fname: str) -> Dict[str, Any]:
    fname = (fname or "").strip()
    if (
        not fname
        or "/" in fname
        or "\\" in fname
        or fname.startswith(".")
        or not fname.endswith((".json", ".md"))
    ):
        raise HTTPException(status_code=400, detail="유효하지 않은 파일명입니다.")
    fpath = DATA_REPO_DIR / fname
    if not fpath.is_file():
        raise HTTPException(status_code=404, detail="요청한 수집 파일을 찾을 수 없습니다.")
    raw_text = fpath.read_text(encoding="utf-8", errors="ignore")
    parsed = None
    if fname.endswith(".json"):
        try:
            parsed = json.loads(raw_text)
        except Exception:
            parsed = None
    return {"name": fname, "content": raw_text, "parsed": parsed}


def _load_or_generate_posts() -> List[Dict[str, Any]]:
    if not POSTS_DASHBOARD_JSON.is_file():
        try:
            import subprocess, sys
            gen_script = PROJECT_ROOT_DIR / "scripts" / "generate_posts.py"
            if gen_script.is_file():
                subprocess.run([sys.executable, str(gen_script)], check=False, timeout=15)
        except Exception:
            pass
    if POSTS_DASHBOARD_JSON.is_file():
        try:
            payload = json.loads(POSTS_DASHBOARD_JSON.read_text(encoding="utf-8"))
            if isinstance(payload.get("posts"), list):
                return payload["posts"]
        except Exception:
            pass
    return []


@app.get("/api/posts")
@app.post("/api/posts")
async def api_get_posts():
    posts = _load_or_generate_posts()
    return {"posts": posts, "total": len(posts)}


@app.post("/api/posts/refresh")
async def api_refresh_posts():
    import subprocess, sys
    gen_script = PROJECT_ROOT_DIR / "scripts" / "generate_posts.py"
    if gen_script.is_file():
        subprocess.run([sys.executable, str(gen_script)], check=False, timeout=20)
    posts = _load_or_generate_posts()
    return {"posts": posts, "total": len(posts)}
