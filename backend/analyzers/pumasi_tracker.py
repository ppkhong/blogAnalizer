"""
5단계: 블로그 품앗이 댓글 집계 및 참여자 교차 점검 모듈
- 네이버 블로그 포스팅(복수 URL 지원)의 댓글 목록(작성자 ID/닉네임, 댓글 본문, 글자 수, 작성 시각) 실시간 수집
- 품앗이 참여 블로그 ID/닉네임 목록과 교차 대조하여 참여 완료(O) / 미참여(X) / 성의 부족(글자 수 미달) 자동 판정
"""
from typing import Dict, Any, List, Optional
import asyncio
import json
import re
import httpx

from analyzers.post_suite_analyzer import DEFAULT_HEADERS, parse_naver_blog_input


async def _extract_blog_no(client: httpx.AsyncClient, blog_id: str, log_no: str) -> Optional[str]:
    """
    모바일 포스팅 HTML에서 네이버 댓글 API(cbox) 호출에 필요한 숫자형 blogNo를 추출합니다.
    """
    url = f"https://m.blog.naver.com/{blog_id}/{log_no}"
    try:
        resp = await client.get(url, timeout=8.0)
        if resp.status_code != 200:
            return None
        html = resp.text
        patterns = [
            r'"blogNo"\s*:\s*"?(\d+)"?',
            r"blogNo\s*=\s*'(\d+)'",
            r'blogNo\s*=\s*"(\d+)"',
            r"gsBlogNo\s*=\s*'(\d+)'",
        ]
        for pat in patterns:
            m = re.search(pat, html)
            if m:
                return m.group(1)
        return None
    except Exception:
        return None


async def _fetch_post_comments_cbox(
    client: httpx.AsyncClient,
    blog_id: str,
    log_no: str,
) -> List[Dict[str, Any]]:
    """
    네이버 블로그 cbox API를 통해 특정 포스팅의 댓글 목록을 수집합니다.
    """
    blog_no = await _extract_blog_no(client, blog_id, log_no)
    if not blog_no:
        return []

    object_id = f"{blog_no}_201_{log_no}"
    cbox_url = (
        "https://apis.naver.com/commentBox/cbox/web_neo_list_jsonp.json"
        f"?ticket=blog&templateId=default&pool=cbox9&_callback=_cb"
        f"&lang=ko&country=KR&objectId={object_id}&pageSize=100&indexSize=10&page=1"
    )
    referer = f"https://m.blog.naver.com/CommentList.naver?blogId={blog_id}&logNo={log_no}"

    try:
        resp = await client.get(
            cbox_url,
            headers={**DEFAULT_HEADERS, "Referer": referer},
            timeout=8.0,
        )
        if resp.status_code != 200:
            return []

        raw = resp.text.strip()
        m = re.search(r"_cb\((.*)\)\s*;?$", raw, re.DOTALL)
        json_str = m.group(1) if m else raw
        data = json.loads(json_str)
        comment_list = data.get("result", {}).get("commentList", []) or []

        parsed_comments: List[Dict[str, Any]] = []
        for c in comment_list:
            nickname = (c.get("userName") or "").strip()
            profile_uid = (c.get("profileUserId") or c.get("maskedUserId") or "").strip()
            contents = (c.get("contents") or "").strip()
            is_secret = bool(c.get("secret"))
            reg_time = (c.get("modTime") or c.get("regTime") or "").strip()
            if len(reg_time) >= 16:
                reg_time = reg_time[:16].replace("T", " ")

            char_len = len(re.sub(r"\s+", "", contents))
            parsed_comments.append({
                "comment_no": str(c.get("commentNo", "")),
                "author_id": profile_uid or nickname,
                "nickname": nickname or profile_uid,
                "contents": "[비밀댓글입니다]" if (is_secret and not contents) else contents,
                "char_count": char_len,
                "is_secret": is_secret,
                "registered_at": reg_time,
            })
        return parsed_comments
    except Exception:
        return []


def _build_demo_comments(post_idx: int) -> List[Dict[str, Any]]:
    """데모 포스팅 테스트용 샘플 댓글 목록"""
    base_comments = [
        {
            "comment_no": f"9001{post_idx}",
            "author_id": "tech_lover99",
            "nickname": "테크러버",
            "contents": "성수동 브런치 카페 채광이 정말 좋네요! 주말 오픈런 시간대 팁 참고해서 다녀와야겠습니다 :)",
            "char_count": 43,
            "is_secret": False,
            "registered_at": "2026-11-07 19:12",
        },
        {
            "comment_no": f"9002{post_idx}",
            "author_id": "seoul_foodie",
            "nickname": "서울미식가",
            "contents": "프렌치토스트랑 잠봉뵈르 조합이 너무 맛있어 보여요. 정성스러운 내돈내산 리뷰 잘 보고 공감 누르고 갑니다!",
            "char_count": 48,
            "is_secret": False,
            "registered_at": "2026-11-07 19:45",
        },
        {
            "comment_no": f"9003{post_idx}",
            "author_id": "daily_sunny",
            "nickname": "써니데일",
            "contents": "좋은 글 잘 보고 갑니다~",
            "char_count": 10,
            "is_secret": False,
            "registered_at": "2026-11-07 20:05",
        },
        {
            "comment_no": f"9004{post_idx}",
            "author_id": "camper_jay",
            "nickname": "캠퍼제이",
            "contents": "성수역 3번 출구 근처면 접근성도 최고네요! 주차랑 웨이팅 정보까지 꼼꼼하게 정리해 주셔서 큰 도움이 됐어요.",
            "char_count": 49,
            "is_secret": False,
            "registered_at": "2026-11-07 20:31",
        },
    ]
    if post_idx % 2 == 1:
        return base_comments[:3]
    return base_comments


async def analyze_pumasi_comments(
    post_urls: List[str],
    participants: List[str],
    min_char_length: int = 15,
) -> Dict[str, Any]:
    """
    1개 이상의 대상 포스팅 URL에서 댓글 현황을 집계하고,
    참여자 목록(블로그 ID 또는 닉네임)과 대조하여 품앗이 완료/미참여/성의부족 현황을 반환합니다.
    """
    clean_urls = []
    for u in post_urls:
        for line in re.split(r"[\n,]+", u):
            s = line.strip()
            if s and s not in clean_urls:
                clean_urls.append(s)

    if not clean_urls:
        raise ValueError("점검할 블로그 포스팅 URL을 1개 이상 입력해 주세요.")

    clean_participants = []
    for p in participants:
        for line in re.split(r"[\n,]+", p):
            s = line.strip()
            if s and s not in clean_participants:
                clean_participants.append(s)

    target_urls = clean_urls[:10]
    posts_report: List[Dict[str, Any]] = []

    async with httpx.AsyncClient(headers=DEFAULT_HEADERS, follow_redirects=True) as client:
        for idx, raw_url in enumerate(target_urls):
            try:
                blog_id, log_no = parse_naver_blog_input(raw_url)
            except ValueError:
                blog_id, log_no = ("demo", f"22399001122{idx}")

            is_demo = blog_id.lower() in ("demo", "sample", "blai_demo") or not log_no
            if is_demo:
                comments = _build_demo_comments(idx)
                log_no = log_no or f"22399001122{idx}"
            else:
                comments = await _fetch_post_comments_cbox(client, blog_id, log_no)
                if not comments:
                    # 댓글 API가 비공개이거나 0건일 때 안내
                    comments = []

            sincere_count = sum(1 for c in comments if c["char_count"] >= min_char_length)
            short_count = len(comments) - sincere_count

            posts_report.append({
                "post_url": f"https://blog.naver.com/{blog_id}/{log_no}",
                "blog_id": blog_id,
                "log_no": log_no,
                "is_demo": is_demo,
                "total_comments": len(comments),
                "sincere_comments": sincere_count,
                "short_comments": short_count,
                "comments": comments,
            })

    # 참여자별 교차 검증 매트릭스 산출
    participant_matrix: List[Dict[str, Any]] = []
    total_posts_count = len(posts_report)

    for member in clean_participants:
        member_lower = member.lower()
        completed_posts = 0
        sincere_posts = 0
        short_posts = 0
        total_chars_written = 0
        latest_comment_snippet = ""

        for post in posts_report:
            # 해당 포스트에서 이 멤버가 작성한 댓글 매칭 (아이디 또는 닉네임 부분 일치)
            matched_c = None
            for c in post["comments"]:
                aid = (c["author_id"] or "").lower()
                nick = (c["nickname"] or "").lower()
                if member_lower == aid or member_lower == nick or member_lower in aid or member_lower in nick:
                    matched_c = c
                    break

            if matched_c:
                completed_posts += 1
                total_chars_written += matched_c["char_count"]
                latest_comment_snippet = matched_c["contents"][:60]
                if matched_c["char_count"] >= min_char_length:
                    sincere_posts += 1
                else:
                    short_posts += 1

        missing_posts = total_posts_count - completed_posts
        avg_chars = round(total_chars_written / completed_posts, 1) if completed_posts > 0 else 0.0

        if completed_posts == total_posts_count and short_posts == 0:
            status = "pass"
            status_label = f"참여 완료 ({completed_posts}/{total_posts_count}건 · 성의충족)"
        elif completed_posts > 0 and short_posts > 0:
            status = "warn"
            status_label = f"글자수 미달 포함 ({completed_posts}/{total_posts_count}건 중 단문 {short_posts}건)"
        elif completed_posts > 0:
            status = "warn"
            status_label = f"부분 참여 ({completed_posts}/{total_posts_count}건 완료)"
        else:
            status = "fail"
            status_label = f"미참여 (0/{total_posts_count}건)"

        participant_matrix.append({
            "participant": member,
            "completed_posts": completed_posts,
            "missing_posts": missing_posts,
            "sincere_posts": sincere_posts,
            "short_posts": short_posts,
            "avg_char_count": avg_chars,
            "latest_comment": latest_comment_snippet or "-",
            "status": status,
            "status_label": status_label,
        })

    all_comments_total = sum(p["total_comments"] for p in posts_report)
    all_sincere_total = sum(p["sincere_comments"] for p in posts_report)
    completed_members = sum(1 for m in participant_matrix if m["completed_posts"] == total_posts_count)

    return {
        "min_char_length": min_char_length,
        "summary": {
            "total_posts_checked": total_posts_count,
            "total_comments_collected": all_comments_total,
            "sincere_comments_count": all_sincere_total,
            "short_comments_count": all_comments_total - all_sincere_total,
            "total_participants": len(clean_participants),
            "fully_completed_participants": completed_members,
        },
        "participant_matrix": participant_matrix,
        "posts_report": posts_report,
    }
