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
from datetime import date, datetime, timedelta
import json
import re
import subprocess
import sys
import threading

PROJECT_ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_REPO_DIR = PROJECT_ROOT_DIR / "data"
POSTS_DASHBOARD_JSON = DATA_REPO_DIR / "posts_dashboard.json"

_COLLECTION_LOCK = threading.Lock()
_COLLECTION_STATE: Dict[str, Any] = {
    "running": False,
    "target": "",
    "dates": [],
    "channel_id": "",
    "started_at": None,
    "finished_at": None,
    "status": "idle",
    "logs": [],
    "saved_files": [],
    "error": None,
}


class AnalyticsFileRequest(BaseModel):
    name: str


class AnalyticsCollectRequest(BaseModel):
    target: str = "both"  # "channel_stats" | "trends" | "both"
    dates: List[str] = Field(default_factory=list)  # ["2026-11-28", "2026-11-26"]
    channel_id: str = "lifenknow"
    fast: bool = False  # 기본값 False: AI/봇처럼 보이지 않도록 항상 사람 속도(Human Pacing)로 시간차를 두고 수집


def _normalize_trends_obj(raw_t: Dict[str, Any], file_name: str) -> Dict[str, Any]:
    raw_demo = raw_t.get("demo_queries") or raw_t.get("demographic_queries") or {}
    norm_demo = {}
    for dk, dv in raw_demo.items():
        if isinstance(dv, dict):
            lbl = dv.get("label") or dk
            norm_demo[f"{lbl} ({dk})"] = dv.get("queries") or []
        elif isinstance(dv, list):
            norm_demo[dk] = dv

    comp_list = raw_t.get("category_comparison") or []
    inflow_ranks = list(raw_t.get("category_inflow_ranks") or [])
    rank_source = "category-inflow-ranks (검색유입 순위 API)"
    if not inflow_ranks and comp_list:
        sorted_comp = sorted(comp_list, key=lambda r: -(r.get("cv_index") or 0))
        inflow_ranks = [r.get("category") for r in sorted_comp if r.get("category")]
        rank_source = "category-comparison (조회수 지수 순위 복원)"

    raw_date = str(raw_t.get("target_date") or "")
    m_date = re.search(r"(\d{4})\D+(\d{1,2})\D+(\d{1,2})", raw_date)
    clean_date = (
        f"{int(m_date.group(1)):04d}-{int(m_date.group(2)):02d}-{int(m_date.group(3)):02d}"
        if m_date
        else raw_date
    )

    return {
        "file_name": file_name,
        "target_date": clean_date,
        "channel_id": raw_t.get("channel_id"),
        "collected_at": raw_t.get("collected_at"),
        "interest_categories": raw_t.get("interest_categories", []),
        "category_inflow_ranks": inflow_ranks,
        "category_rank_source": rank_source,
        "category_comparison": comp_list,
        "main_inflow_referrer_domains": raw_t.get("main_inflow_referrer_domains") or [],
        "main_inflow_contents": (raw_t.get("main_inflow_contents") or [])[:20],
        "category_queries": raw_t.get("category_queries") or {},
        "demographic_queries": norm_demo,
    }


def _compute_date_coverage(
    collected_channel_dates: Dict[str, List[str]],
    collected_trend_dates: List[str],
    lookback_days: int = 30,
) -> Dict[str, Any]:
    today_d = date.today()
    recent_dates: List[str] = [
        (today_d - timedelta(days=offset)).strftime("%Y-%m-%d")
        for offset in range(1, lookback_days + 1)
    ]
    trend_set = set(collected_trend_dates)
    missing_trends = [d for d in recent_dates if d not in trend_set]

    missing_by_channel: Dict[str, List[str]] = {}
    saved_blog_rows = list_saved_blogs()
    saved_ids = [r["blog_id"] for r in saved_blog_rows if r.get("blog_id")]
    post_dir_ids = [
        p.name for p in (PROJECT_ROOT_DIR / "posts").iterdir()
        if p.is_dir() and not p.name.startswith(".")
    ] if (PROJECT_ROOT_DIR / "posts").is_dir() else []
    ordered_channels: List[str] = []
    for cid in saved_ids + post_dir_ids + list(collected_channel_dates.keys()) + ["lifenknow"]:
        if cid and cid not in ordered_channels:
            ordered_channels.append(cid)
    all_channels = ordered_channels
    for ch in all_channels:
        c_set = set(collected_channel_dates.get(ch, []))
        missing_by_channel[ch] = [d for d in recent_dates if d not in c_set]

    calendar_rows: List[Dict[str, Any]] = []
    for d in recent_dates:
        ch_status = {
            ch: (d in set(collected_channel_dates.get(ch, [])))
            for ch in all_channels
        }
        calendar_rows.append({
            "date": d,
            "trends_collected": d in trend_set,
            "channels_collected": ch_status,
        })

    return {
        "lookback_days": lookback_days,
        "latest_target_date": recent_dates[0] if recent_dates else "",
        "recent_dates": recent_dates,
        "available_channels": all_channels,
        "collected_trend_dates": sorted(trend_set, reverse=True),
        "missing_trend_dates": missing_trends,
        "collected_channel_dates": {
            ch: sorted(set(dts), reverse=True)
            for ch, dts in collected_channel_dates.items()
        },
        "missing_channel_dates": missing_by_channel,
        "calendar_rows": calendar_rows,
    }


def _build_unified_analytics_payload() -> Dict[str, Any]:
    files: List[Dict[str, Any]] = []
    channel_stats_by_channel: Dict[str, Any] = {}
    channel_stats_list: List[Dict[str, Any]] = []
    blog_stats_list: List[Dict[str, Any]] = []
    trends_list: List[Dict[str, Any]] = []
    collected_channel_dates: Dict[str, List[str]] = {}
    collected_blog_stat_dates: Dict[str, List[str]] = {}
    collected_trend_dates: List[str] = []
    latest_channel_stats = None
    latest_blog_stats = None
    latest_trends = None
    latest_serp = None
    latest_mate = None

    if DATA_REPO_DIR.is_dir():
        # Detect cached cookie channels as well
        for cp in DATA_REPO_DIR.glob(".ca_cookies_*.json"):
            ch_name = cp.stem.replace(".ca_cookies_", "").strip()
            if ch_name:
                collected_channel_dates.setdefault(ch_name, [])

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
            elif p.name.startswith("naver_blog_stats_"):
                category = "blog_stats"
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
                    cid = cs_obj.get("channel_id") or "lifenknow"
                    d_str = cs_obj.get("date") or ""
                    if d_str:
                        collected_channel_dates.setdefault(cid, []).append(d_str)
                    channel_stats_list.append({
                        "file_name": p.name,
                        "channel_id": cid,
                        "date": d_str,
                        "data": cs_obj,
                    })
                    if cid not in channel_stats_by_channel:
                        channel_stats_by_channel[cid] = cs_obj
                    if latest_channel_stats is None:
                        latest_channel_stats = cs_obj
                except Exception:
                    pass

            elif category == "blog_stats" and p.name.endswith(".json"):
                try:
                    bs_obj = json.loads(p.read_text(encoding="utf-8"))
                    bs_obj["_file_name"] = p.name
                    bid = bs_obj.get("blog_id") or "lifenknow"
                    d_str = bs_obj.get("target_date") or ""
                    if d_str:
                        collected_blog_stat_dates.setdefault(bid, []).append(d_str)
                    blog_stats_list.append({
                        "file_name": p.name,
                        "blog_id": bid,
                        "target_date": d_str,
                        "data": bs_obj,
                    })
                    if latest_blog_stats is None:
                        latest_blog_stats = bs_obj
                except Exception:
                    pass

            elif category == "trends" and p.name.endswith(".json"):
                try:
                    raw_t = json.loads(p.read_text(encoding="utf-8"))
                    t_summary = _normalize_trends_obj(raw_t, p.name)
                    t_date = t_summary.get("target_date") or ""
                    if t_date:
                        collected_trend_dates.append(t_date)
                    trends_list.append({
                        "file_name": p.name,
                        "target_date": t_date,
                        "channel_id": raw_t.get("channel_id"),
                        "data": t_summary,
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

    # Compute rank change vs previous available trend snapshot for each date
    for idx, t_entry in enumerate(trends_list):
        curr_data = t_entry.get("data") or {}
        curr_ranks: List[str] = curr_data.get("category_inflow_ranks") or []
        prev_ranks: List[str] = (
            (trends_list[idx + 1].get("data") or {}).get("category_inflow_ranks") or []
            if idx + 1 < len(trends_list)
            else []
        )
        prev_date = (
            trends_list[idx + 1].get("target_date")
            if idx + 1 < len(trends_list)
            else None
        )
        prev_pos_map = {c: p_i + 1 for p_i, c in enumerate(prev_ranks)}
        comp_map = {
            r.get("category"): r
            for r in (curr_data.get("category_comparison") or [])
            if r.get("category")
        }
        prev_comp_list = (
            (trends_list[idx + 1].get("data") or {}).get("category_comparison") or []
            if idx + 1 < len(trends_list)
            else []
        )
        prev_comp_map = {
            r.get("category"): r
            for r in prev_comp_list
            if r.get("category")
        }
        detailed_ranks = []
        changed_cnt = 0
        for r_i, c_name in enumerate(curr_ranks):
            curr_pos = r_i + 1
            prev_pos = prev_pos_map.get(c_name)
            rank_diff = (prev_pos - curr_pos) if prev_pos is not None else 0
            if rank_diff != 0:
                changed_cnt += 1
            c_comp = comp_map.get(c_name) or {}
            p_comp = prev_comp_map.get(c_name) or {}
            cv_idx = c_comp.get("cv_index")
            prev_cv_idx = p_comp.get("cv_index")
            cv_diff = (cv_idx - prev_cv_idx) if (cv_idx is not None and prev_cv_idx is not None) else None
            dur_ms = c_comp.get("duration_ms") or 0
            detailed_ranks.append({
                "rank": curr_pos,
                "category": c_name,
                "group": c_comp.get("group") or "",
                "prev_rank": prev_pos,
                "rank_change": rank_diff,
                "cv_index": cv_idx,
                "cv_index_change": cv_diff,
                "avg_duration_sec": round(dur_ms / 1000.0, 1) if dur_ms else None,
            })
        curr_data["category_ranks_detail"] = detailed_ranks
        curr_data["compared_prev_date"] = prev_date
        curr_data["changed_category_count"] = changed_cnt

    coverage = _compute_date_coverage(collected_channel_dates, collected_trend_dates, lookback_days=30)

    today_str = date.today().strftime("%Y-%m-%d")
    d1_recent_dates: List[str] = coverage["recent_dates"]  # D-1 (yesterday) down to D-30
    missing_blog_stats_by_blog: Dict[str, List[str]] = {}
    for ch in coverage["available_channels"]:
        b_set = set(collected_blog_stat_dates.get(ch, []))
        missing_blog_stats_by_blog[ch] = [d for d in d1_recent_dates if d not in b_set]
    coverage["collected_blog_stat_dates"] = {
        ch: sorted(set(dts), reverse=True)
        for ch, dts in collected_blog_stat_dates.items()
    }
    coverage["missing_blog_stat_dates"] = missing_blog_stats_by_blog
    coverage["today_date"] = today_str

    all_chs = coverage["available_channels"]
    trend_set = set(collected_trend_dates)
    full_matrix: List[Dict[str, Any]] = []
    for d in d1_recent_dates:
        full_matrix.append({
            "date": d,
            "is_today": False,
            "trends_collected": (d in trend_set),
            "channels_collected": {
                ch: (d in set(collected_channel_dates.get(ch, [])))
                for ch in all_chs
            },
            "blog_stats_collected": {
                ch: (d in set(collected_blog_stat_dates.get(ch, [])))
                for ch in all_chs
            },
        })
    coverage["calendar_rows"] = full_matrix

    cookie_status: Dict[str, Any] = {}
    for ch in coverage["available_channels"]:
        c_file = DATA_REPO_DIR / f".ca_cookies_{ch}.json"
        has_cookie = False
        updated_at = None
        if c_file.is_file():
            try:
                raw_c = json.loads(c_file.read_text(encoding="utf-8"))
                if isinstance(raw_c, list) and any(c.get("name") == "NID_AUT" and c.get("value") for c in raw_c):
                    has_cookie = True
                elif isinstance(raw_c, dict) and "NID_AUT=" in str(raw_c.get("cookie_header", "")):
                    has_cookie = True
                updated_at = datetime.fromtimestamp(c_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            except Exception:
                pass
        cookie_status[ch] = {
            "has_cookie": has_cookie,
            "cookie_file": c_file.name if has_cookie else None,
            "updated_at": updated_at,
        }
    coverage["cookie_status"] = cookie_status

    return {
        "files": files,
        "saved_blogs": list_saved_blogs(),
        "cookie_status": cookie_status,
        "latest_channel_stats": latest_channel_stats,
        "channel_stats_by_channel": channel_stats_by_channel,
        "channel_stats_snapshots": channel_stats_list,
        "latest_blog_stats": latest_blog_stats,
        "blog_stats_snapshots": blog_stats_list,
        "latest_trends": latest_trends,
        "trends_snapshots": trends_list,
        "latest_serp": latest_serp,
        "latest_mate": latest_mate,
        "date_coverage": coverage,
        "collection_state": _COLLECTION_STATE,
    }


def _run_collection_worker(target: str, clean_dates: List[str], channel_id: str, fast: bool) -> None:
    global _COLLECTION_STATE
    date_arg = ",".join(clean_dates)
    scripts_to_run = []
    if target in ("blog_stats", "all"):
        cmd = [
            sys.executable,
            str(PROJECT_ROOT_DIR / "scripts" / "collect_naver_blog_stats.py"),
            "--blog-id",
            channel_id,
            "--date",
            date_arg,
        ]
        if fast:
            cmd.append("--fast")
        scripts_to_run.append(("네이버 블로그 공식 통계 (stat/today)", cmd))

    if target in ("channel_stats", "both", "all"):
        cmd = [
            sys.executable,
            str(PROJECT_ROOT_DIR / "scripts" / "collect_creator_advisor_channel_stats.py"),
            "--channel-id",
            channel_id,
            "--date",
            date_arg,
        ]
        if fast:
            cmd.append("--fast")
        scripts_to_run.append(("내 채널 유입·조회 성과", cmd))

    if target in ("trends", "both", "all"):
        cmd = [
            sys.executable,
            str(PROJECT_ROOT_DIR / "scripts" / "collect_creator_advisor_trends.py"),
            "--date",
            date_arg,
        ]
        if fast:
            cmd.append("--fast")
        scripts_to_run.append(("네이버 전체 유입 트렌드", cmd))

    saved_files: List[str] = []
    logs: List[str] = []
    has_error = False
    success_services = 0
    err_msg = None
    service_results: List[Dict[str, Any]] = [
        {"service": label, "status": "pending", "message": "대기 중"}
        for label, _ in scripts_to_run
    ]
    _COLLECTION_STATE["service_results"] = list(service_results)

    import random, time
    for s_idx, (label, cmd) in enumerate(scripts_to_run):
        if s_idx > 0 and not fast:
            pause_s = random.uniform(4.5, 8.5)
            logs.append(f"[PACE] 앞선 작업 완료 후 다음 서비스({label})로 독립 이동하기 전 {pause_s:.1f}초 자연 대기...")
            _COLLECTION_STATE["logs"] = list(logs)
            time.sleep(pause_s)
        pace_label = "사람 속도(Human Pacing · 비균일 시간차)" if not fast else "빠른 수집(--fast)"
        service_results[s_idx] = {"service": label, "status": "running", "message": "수집 진행 중"}
        _COLLECTION_STATE["service_results"] = list(service_results)
        logs.append(f"▶ [{s_idx + 1}/{len(scripts_to_run)}] [{label}] 독립 수집 시작 (기준일: {date_arg} · 모드: {pace_label})...")
        _COLLECTION_STATE["logs"] = list(logs)
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(PROJECT_ROOT_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                line_s = raw_line.strip()
                if not line_s:
                    continue
                if "[SAVED JSON]" in line_s or "[SAVED MARKDOWN]" in line_s:
                    saved_files.append(line_s)
                    logs.append(line_s)
                    _COLLECTION_STATE["saved_files"] = list(saved_files)
                    _COLLECTION_STATE["logs"] = list(logs)
                elif any(tag in line_s for tag in ("[INFO]", "[WARN]", "[ERROR]", "[PACE]")):
                    logs.append(line_s)
                    _COLLECTION_STATE["logs"] = list(logs)
            ret = proc.wait(timeout=1800)
            if ret != 0:
                has_error = True
                err_msg = f"{label} 수집 실패 (코드 {ret})"
                service_results[s_idx] = {"service": label, "status": "failed", "message": f"실패 (다음 서비스 계속 진행)"}
                logs.append(f"⚠️ [{label}] 실패 (코드 {ret}) — 중단하지 않고 다음 수집 서비스를 계속 실행합니다.")
            else:
                success_services += 1
                service_results[s_idx] = {"service": label, "status": "completed", "message": "수집 완료"}
                logs.append(f"✅ [{label}] 수집 완료 ({date_arg})")
        except Exception as e:
            has_error = True
            err_msg = str(e)
            service_results[s_idx] = {"service": label, "status": "failed", "message": f"오류: {e}"}
            logs.append(f"⚠️ [{label}] 실행 오류 ({e}) — 중단하지 않고 다음 수집 서비스를 계속 실행합니다.")
        _COLLECTION_STATE["service_results"] = list(service_results)
        _COLLECTION_STATE["logs"] = list(logs)
        _COLLECTION_STATE["saved_files"] = list(saved_files)

    _COLLECTION_STATE["running"] = False
    _COLLECTION_STATE["finished_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if not has_error:
        _COLLECTION_STATE["status"] = "completed"
    elif success_services > 0:
        _COLLECTION_STATE["status"] = "partial"
    else:
        _COLLECTION_STATE["status"] = "error"
    _COLLECTION_STATE["error"] = err_msg


@app.post("/api/analytics/collect")
async def api_trigger_analytics_collect(req: AnalyticsCollectRequest):
    global _COLLECTION_STATE
    clean_dates = []
    for d in req.dates:
        ds = (d or "").strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", ds):
            clean_dates.append(ds)
        elif re.fullmatch(r"\d{8}", ds):
            clean_dates.append(f"{ds[:4]}-{ds[4:6]}-{ds[6:8]}")
    today_str = date.today().strftime("%Y-%m-%d")
    clean_dates = [d for d in clean_dates if d < today_str]
    if not clean_dates:
        raise HTTPException(
            status_code=400,
            detail=f"오늘({today_str}) 통계는 내일 오전에 생성됩니다. 어제(D-1) 이전의 날짜를 선택해 주세요.",
        )

    target = req.target if req.target in ("blog_stats", "channel_stats", "trends", "both", "all") else "both"
    channel_id = (req.channel_id or "lifenknow").strip() or "lifenknow"

    with _COLLECTION_LOCK:
        if _COLLECTION_STATE.get("running"):
            return {
                "started": False,
                "message": "이미 크리에이터 어드바이저 데이터 수집이 진행 중입니다.",
                "collection_state": _COLLECTION_STATE,
            }
        _COLLECTION_STATE = {
            "running": True,
            "target": target,
            "dates": clean_dates,
            "channel_id": channel_id,
            "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "finished_at": None,
            "status": "running",
            "logs": [f"⏳ 크리에이터 어드바이저 재수집 준비 중 ({', '.join(clean_dates)})..."],
            "saved_files": [],
            "error": None,
        }

    # 날짜가 1~2개이고 fast 모드일 때는 즉시 실행 후 결과를 바로 반환하거나, 백그라운드 스레드로 실행
    worker = threading.Thread(
        target=_run_collection_worker,
        args=(target, clean_dates, channel_id, req.fast),
        daemon=True,
    )
    worker.start()
    return {
        "started": True,
        "message": f"선택한 {len(clean_dates)}개 날짜({', '.join(clean_dates)}) 재수집을 시작했습니다.",
        "collection_state": _COLLECTION_STATE,
    }


@app.get("/api/analytics/collect/status")
@app.post("/api/analytics/collect/status")
async def api_get_analytics_collect_status():
    return _COLLECTION_STATE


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
    gen_script = PROJECT_ROOT_DIR / "scripts" / "generate_posts.py"
    if gen_script.is_file():
        subprocess.run([sys.executable, str(gen_script)], check=False, timeout=20)
    posts = _load_or_generate_posts()
    return {"posts": posts, "total": len(posts)}



class BlogCookieSaveRequest(BaseModel):
    blog_id: str
    cookie_input: str = ""
    nid_aut: Optional[str] = None
    nid_ses: Optional[str] = None


@app.post("/api/analytics/cookies/save")
async def api_save_blog_cookie(req: BlogCookieSaveRequest):
    bid = extract_clean_blog_id(req.blog_id)
    if not bid:
        raise HTTPException(status_code=400, detail="유효한 블로그 ID를 입력해 주세요.")

    cookies_list: List[Dict[str, str]] = []
    raw_in = (req.cookie_input or "").strip()

    if req.nid_aut and req.nid_ses:
        cookies_list.append({"name": "NID_AUT", "value": req.nid_aut.strip(), "domain": ".naver.com"})
        cookies_list.append({"name": "NID_SES", "value": req.nid_ses.strip(), "domain": ".naver.com"})
    elif raw_in.startswith("["):
        try:
            parsed = json.loads(raw_in)
            if isinstance(parsed, list):
                for item in parsed:
                    if isinstance(item, dict) and item.get("name") and item.get("value"):
                        cookies_list.append({
                            "name": str(item["name"]).strip(),
                            "value": str(item["value"]).strip(),
                            "domain": item.get("domain") or ".naver.com",
                        })
        except Exception:
            pass
    elif raw_in:
        if raw_in.lower().startswith("cookie:"):
            raw_in = raw_in[7:].strip()
        for pair in raw_in.replace("\n", ";").split(";"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                k_s, v_s = k.strip(), v.strip()
                if k_s and v_s:
                    cookies_list.append({"name": k_s, "value": v_s, "domain": ".naver.com"})

    names_map = {c["name"]: c["value"] for c in cookies_list}
    if not names_map.get("NID_AUT") or not names_map.get("NID_SES"):
        raise HTTPException(
            status_code=400,
            detail="쿠키 데이터에 NID_AUT 및 NID_SES 값이 모두 포함되어야 합니다. (브라우저 개발자도구 Network 탭의 Cookie 헤더 또는 Application > Cookies의 NID_AUT, NID_SES 값을 입력해 주세요.)",
        )

    DATA_REPO_DIR.mkdir(parents=True, exist_ok=True)
    c_file = DATA_REPO_DIR / f".ca_cookies_{bid}.json"
    c_file.write_text(json.dumps(cookies_list, ensure_ascii=False, indent=2), encoding="utf-8")

    # Ensure blog is also registered in saved_blogs
    saved_ids = [b["blog_id"] for b in list_saved_blogs()]
    if bid not in saved_ids:
        try:
            rss_info = await fetch_live_blog_rss_info(bid)
            upsert_saved_blog(
                blog_id=rss_info["blog_id"] or bid,
                blog_title=rss_info["blog_title"],
                nickname=rss_info["nickname"],
                category=rss_info["category"],
                is_primary=False,
            )
        except Exception:
            upsert_saved_blog(blog_id=bid, blog_title=bid, nickname=bid, is_primary=False)

    return {
        "saved": True,
        "blog_id": bid,
        "cookie_file": c_file.name,
        "cookie_count": len(cookies_list),
        "message": f"@{bid} 블로그 전용 로그인 쿠키({c_file.name})가 저장되었습니다.",
    }


@app.post("/api/analytics/cookies/sync-chrome")
async def api_sync_chrome_profile_cookies():
    try:
        sys.path.insert(0, str(PROJECT_ROOT_DIR / "scripts"))
        from collect_creator_advisor_trends import sync_all_chrome_profiles
        discovered = sync_all_chrome_profiles() or {}
        for cid, meta in discovered.items():
            if meta.get("service", "naver_blog") == "naver_blog":
                upsert_saved_blog(
                    blog_id=cid,
                    blog_title=meta.get("channelName") or cid,
                    nickname=meta.get("userId") or cid,
                    category="네이버 블로그",
                    is_primary=(cid == "lifenknow"),
                )
        return {
            "synced": True,
            "discovered_channels": discovered,
            "count": len(discovered),
            "message": (
                f"Chrome 멀티 프로필에서 {len(discovered)}개 채널 쿠키를 동기화했습니다: {', '.join(discovered.keys())}"
                if discovered
                else "열려 있는 Chrome 원격 디버깅 포트(9222 / DevToolsActivePort)를 찾지 못했거나 로그인된 크리에이터 어드바이저 세션을 발견하지 못했습니다. 아래 수동 쿠키(NID_AUT / NID_SES) 등록을 이용해 주세요."
            ),
        }
    except Exception as e:
        return {
            "synced": False,
            "discovered_channels": {},
            "count": 0,
            "message": f"Chrome 프로필 동기화 중 오류: {e}",
        }
