#!/usr/bin/env python3
"""Generate dashboard data from post folders and their registries."""

import argparse
import csv
import html
import io
import json
import re
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = ROOT / "posts"
OUTPUT = Path(__file__).resolve().parent / "data" / "posts.json"
POST_ID = re.compile(r"^post\d+$")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
SHEET_HEADERS = {
    "post_no": "postNo",
    "blog_id": "블로그 ID",
    "keyword": "키워드",
    "category": "카테고리",
    "title": "블로그 제목",
    "url": "블로그 URL",
    "date": "작성일",
    "note": "비고",
}


def table_cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def read_registry(path):
    if not path.exists():
        return {}

    lines = path.read_text(encoding="utf-8").splitlines()
    header_index = next(
        (i for i, line in enumerate(lines) if line.startswith("|") and "postNN" in line),
        None,
    )
    if header_index is None:
        return {}

    headers = table_cells(lines[header_index])
    records = {}
    for line in lines[header_index + 1 :]:
        if not line.startswith("|"):
            continue
        cells = table_cells(line)
        if len(cells) != len(headers) or not POST_ID.fullmatch(cells[0]):
            continue

        record = dict(zip(headers, cells))
        post_id = cells[0]
        candidate = {
            "title": html.unescape(record.get("제목", "")).strip(),
            "keyword": html.unescape(record.get("메인 키워드", "")).strip(),
            "url": record.get("URL", "").strip(),
            "date": record.get("발행일", "").strip(),
        }
        completeness = sum(bool(value) for value in candidate.values())
        previous = records.get(post_id)
        if previous is None or completeness > previous["_completeness"]:
            candidate["_completeness"] = completeness
            records[post_id] = candidate
    return records


def read_input_metadata(post_dir, post_id):
    matches = sorted(post_dir.rglob(f"input_{post_id}.json")) if post_dir.exists() else []
    if not matches:
        return {}
    path = matches[0]
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Unable to read post metadata {path}: {error}") from error


def infer_title_and_keyword(post_dir):
    titles_file = post_dir / "ai" / "titles.md"
    if titles_file.is_file():
        content = titles_file.read_text(encoding="utf-8")
        title_match = re.search(r"선택 확정[^\n]*?「([^」]+)」", content)
        keyword_match = re.search(r"키워드:\s*([^\n·]+)", content)
        if title_match or keyword_match:
            return (
                title_match.group(1).strip() if title_match else "",
                keyword_match.group(1).strip() if keyword_match else "",
            )

    for path in (
        post_dir / "ai" / "02_composition" / "manuscript_selected.md",
        post_dir / "ai" / "02_composition" / "manuscript_a.md",
        post_dir / "ai" / "manuscript_selected.md",
        post_dir / "ai" / "manuscript.md",
    ):
        if not path.is_file():
            continue
        first_line = path.read_text(encoding="utf-8").splitlines()[0:1]
        if first_line:
            match = re.search(r"—\s*[「『](.+?)[」』]", first_line[0])
            if match:
                return match.group(1).strip(), ""
    return "", ""


def first_date(value):
    value = value or ""
    match = DATE.search(value)
    if match:
        return match.group(0)
    match = re.search(r"(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})", value)
    if match:
        year, month, day = map(int, match.groups())
        return f"{year:04d}-{month:02d}-{day:02d}"
    return ""


def summary_for(post_dir, title, keyword):
    candidates = [
        post_dir / "ai" / "02_composition" / "manuscript_final.md",
        post_dir / "ai" / "02_composition" / "manuscript_selected.md",
        post_dir / "ai" / "02_composition" / "manuscript_a.md",
        post_dir / "ai" / "manuscript_final.md",
        post_dir / "ai" / "manuscript_selected.md",
        post_dir / "ai" / "02_composition" / "manuscript.md",
        post_dir / "ai" / "manuscript.md",
    ]
    manuscript = next((path for path in candidates if path.is_file()), None)
    if manuscript:
        for line in manuscript.read_text(encoding="utf-8").splitlines():
            text = line.strip()
            if not text or text.startswith(("#", ">", "[", "|")):
                continue
            text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
            text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
            text = re.sub(r"<[^>]+>", "", text)
            text = re.sub(r"[*_`]", "", text).strip()
            if len(text) > 20:
                return text[:280]
    return f"{title} — {keyword}" if keyword else title


def get_status(metadata, registry, post_dir, url):
    raw_status = str(metadata.get("publish_status") or metadata.get("status") or "").lower()
    raw_status += " " + registry.get("date", "").lower()
    if url.startswith(("https://", "http://")):
        return "published"
    if any(token in raw_status for token in ("예약", "대기", "scheduled", "reserved")):
        return "reserved"
    return "draft"


def build_post(blog_id, post_id, registry):
    post_dir = POSTS_DIR / blog_id / post_id
    metadata = read_input_metadata(post_dir, post_id)
    inferred_title, inferred_keyword = infer_title_and_keyword(post_dir)
    title = str(metadata.get("title") or registry.get("title") or inferred_title or post_id).strip()
    keyword = str(metadata.get("keyword") or registry.get("keyword") or inferred_keyword).strip()
    url = str(metadata.get("url") or "").strip()
    if not url.startswith(("https://", "http://")):
        url = registry.get("url", "")
    date = (
        first_date(str(metadata.get("date") or ""))
        or first_date(registry.get("date", ""))
    )
    files = (
        sorted(
            path.relative_to(post_dir).as_posix()
            for path in post_dir.rglob("*")
            if path.is_file() and not any(part.startswith(".") for part in path.relative_to(post_dir).parts)
        )
        if post_dir.is_dir()
        else []
    )

    return {
        "id": f"{blog_id}-{post_id}",
        "blogId": blog_id,
        "blogName": blog_id,
        "postNo": post_id,
        "title": title,
        "keyword": keyword,
        "status": get_status(metadata, registry, post_dir, url),
        "url": url if url.startswith(("https://", "http://")) else "",
        "publishedDate": date,
        "updatedAt": f"{date}T00:00:00Z" if date else "",
        "summary": summary_for(post_dir, title, keyword) if post_dir.is_dir() else (
            f"{title} — {keyword}" if keyword else title
        ),
        "files": files,
    }


def read_sheet_csv(text):
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or not set(SHEET_HEADERS.values()).issubset(reader.fieldnames):
        raise ValueError(
            "The spreadsheet CSV is missing required columns: "
            + ", ".join(SHEET_HEADERS.values())
        )

    rows = []
    seen_keys = set()
    for row_number, row in enumerate(reader, start=2):
        blog_id = (row.get(SHEET_HEADERS["blog_id"]) or "").strip()
        post_no = (row.get(SHEET_HEADERS["post_no"]) or "").strip()
        title = html.unescape((row.get(SHEET_HEADERS["title"]) or "").strip())
        if not any((blog_id, post_no, title)):
            continue
        if not re.fullmatch(r"[A-Za-z0-9_-]+", blog_id):
            raise ValueError(f"Invalid blog ID at spreadsheet row {row_number}")
        if not POST_ID.fullmatch(post_no):
            raise ValueError(f"Invalid post number at spreadsheet row {row_number}")
        if not title:
            raise ValueError(f"Missing title at spreadsheet row {row_number}")

        url = (row.get(SHEET_HEADERS["url"]) or "").strip()
        if url and not url.startswith("https://"):
            raise ValueError(f"Only HTTPS post URLs are allowed (row {row_number})")
        key = (blog_id, post_no)
        if key in seen_keys and not url:
            raise ValueError(
                f"Duplicate {blog_id}/{post_no} has no URL to distinguish it (row {row_number})"
            )
        seen_keys.add(key)
        rows.append(
            {
                "rowNo": (row.get("No") or "").strip(),
                "blogId": blog_id,
                "postNo": post_no,
                "topic": (row.get("주제 영역") or "").strip(),
                "keyword": html.unescape((row.get(SHEET_HEADERS["keyword"]) or "").strip()),
                "category": (row.get(SHEET_HEADERS["category"]) or "").strip(),
                "title": title,
                "url": url,
                "dateText": (row.get(SHEET_HEADERS["date"]) or "").strip(),
                "note": (row.get(SHEET_HEADERS["note"]) or "").strip(),
            }
        )
    if not rows:
        raise ValueError("The spreadsheet CSV contains no post rows")
    return rows


def url_log_no(url):
    parsed = urlparse(url or "")
    query_log_no = parse_qs(parsed.query).get("logNo", [""])[0]
    if query_log_no.isdigit():
        return query_log_no
    match = re.search(r"/(\d{8,})(?:[/?#]|$)", parsed.path)
    return match.group(1) if match else ""


def merge_sheet_posts(sheet_rows, local_posts):
    local_by_url = {}
    local_by_title = {}
    for post in local_posts:
        log_no = url_log_no(post.get("url", ""))
        if log_no:
            local_by_url.setdefault((post["blogId"], log_no), post)
        title = post.get("title", "").strip()
        if title:
            local_by_title.setdefault((post["blogId"], title), post)

    counts = {}
    for row in sheet_rows:
        key = (row["blogId"], row["postNo"])
        counts[key] = counts.get(key, 0) + 1

    posts = []
    generated_ids = set()
    for row in sheet_rows:
        log_no = url_log_no(row["url"])
        local = (
            local_by_url.get((row["blogId"], log_no))
            if log_no
            else None
        ) or local_by_title.get((row["blogId"], row["title"]))
        post_id = row["postNo"]
        if counts[(row["blogId"], post_id)] > 1:
            suffix = log_no or row["rowNo"]
            if not suffix.isdigit():
                raise ValueError(f"Duplicate {row['blogId']}/{post_id} requires a numeric row number")
            post_id += f"-{suffix}"
        generated_id = f"{row['blogId']}-{post_id}"
        if generated_id in generated_ids:
            raise ValueError(f"Spreadsheet rows generate duplicate dashboard ID: {generated_id}")
        generated_ids.add(generated_id)

        status_text = f"{row['dateText']} {row['note']}".lower()
        if row["url"]:
            status = "published"
        elif any(token in status_text for token in ("예약", "대기", "scheduled", "reserved")):
            status = "reserved"
        else:
            status = "draft"

        date = first_date(row["dateText"])
        posts.append(
            {
                "id": generated_id,
                "blogId": row["blogId"],
                "blogName": row["blogId"],
                "postNo": row["postNo"],
                "title": row["title"],
                "keyword": row["keyword"],
                "category": row["category"],
                "topic": row["topic"],
                "status": status,
                "url": row["url"],
                "publishedDate": date,
                "updatedAt": f"{date}T00:00:00Z" if date else "",
                "summary": (
                    local["summary"]
                    if local
                    else " · ".join(part for part in (row["category"], row["keyword"]) if part)
                ) or row["title"],
                "files": local.get("files", []) if local else [],
                "sheetRow": row["rowNo"],
                "note": row["note"],
                **({"metrics": local["metrics"]} if local and "metrics" in local else {}),
            }
        )
    return posts


def generate_posts(sheet_url=None):
    posts = []
    for blog_dir in sorted(path for path in POSTS_DIR.iterdir() if path.is_dir()):
        registry = read_registry(blog_dir / "post_registry.md")
        post_ids = set(registry)
        post_ids.update(
            path.name
            for path in blog_dir.iterdir()
            if path.is_dir()
            and POST_ID.fullmatch(path.name)
            and any(child.is_file() for child in path.rglob("*"))
        )
        for post_id in sorted(post_ids, key=lambda value: int(value[4:]), reverse=True):
            posts.append(build_post(blog_dir.name, post_id, registry.get(post_id, {})))

    if sheet_url:
        request = urllib.request.Request(
            sheet_url,
            headers={"User-Agent": "BlogHarnessDashboard/1.0", "Accept": "text/csv"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            content_type = response.headers.get_content_type()
            if content_type not in ("text/csv", "text/plain", "application/octet-stream"):
                raise ValueError(f"Expected CSV from spreadsheet, got {content_type}")
            sheet_text = response.read(5_000_001).decode("utf-8-sig")
        if len(sheet_text.encode("utf-8")) > 5_000_000:
            raise ValueError("Spreadsheet CSV exceeds the 5 MB safety limit")
        posts = merge_sheet_posts(read_sheet_csv(sheet_text), posts)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps({"posts": posts}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    source = "spreadsheet and local post files" if sheet_url else str(POSTS_DIR)
    print(f"Generated {len(posts)} posts from {source}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheet-url", help="Public Google Sheets CSV export URL")
    arguments = parser.parse_args()
    generate_posts(arguments.sheet_url)
