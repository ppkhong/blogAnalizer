# blogAnalizer — 네이버 블로그 통합 분석 · 크리에이터 어드바이저 자동 수집 · 콘텐츠 운영 플랫폼

**`blogAnalysis`**(네이버 블로그 20대 정밀 진단·형태소/금칙어 분석·키워드/순위 추적·AI 글쓰기·크롬 확장 웹 플랫폼)와 **`blogHarness`**(크리에이터 어드바이저 트렌드/내 채널 성과 자동 수집기·통합검색 SERP/메이트 분석기·콘텐츠 운영 대시보드)를 하나로 통합한 리포지토리입니다.

- **GitHub Repository**: https://github.com/ppkhong/blogAnalizer
- **Local Workspace**: `/Users/pkh/workspace/blogAnalizer`

---

## 1. 디렉터리 구조

| 경로 | 역할 및 설명 |
|---|---|
| `backend/` | **FastAPI 분석 백엔드 (`http://127.0.0.1:8010`)** — 블로그 지수·방문자 진단, Kiwi 형태소 분석, 금칙어 필터링, 키워드·순위 대량 추적, AI 문체 추출·원고 작성, 품앗이 댓글 추적, SQLite 이력 DB |
| `frontend/` | **React + Vite 분석 프론트엔드 (`http://127.0.0.1:5173`)** — 6대 카테고리 20개 블로그 분석·키워드·순위·AI 글쓰기 통합 웹 UI |
| `chrome-extension/` | **Manifest V3 크롬 확장 프로그램** — 네이버 스마트에디터 ONE 사이드패널 연동 |
| `scripts/generate_posts.py` | **콘텐츠 운영 & 수집 데이터 포털 (`http://127.0.0.1:5173`)** — 블로그별 포스트 현황(`posts/`) 및 수집 데이터(`data/*.json`, `data/*.md`) 실시간 열람 |
| `scripts/` | **데이터 자동 수집기 & 멀티 환경 스케줄러**<br>• `collect_creator_advisor_channel_stats.py`: 내 블로그(최대 3개 이상 멀티 계정/프로필) 일별 조회수·인기글·유입경로·유입검색어 수집 (Human Pacing)<br>• `collect_creator_advisor_trends.py`: 네이버 크리에이터 어드바이저 32개 주제별·성별·연령별 인기 유입 검색어 및 홈판 인기글 수집 (Human Pacing)<br>• `analyze_naver_serp.py`: 통합검색 1페이지 영역 배치·스마트블록·AI 브리핑·작성자 영향력(15단계)·블로그/카페 탭 TOP 7·파워컨텐츠 입찰가 분석<br>• `collect_naver_mate_and_challenge.py`: 인플루언서 키워드 챌린지 및 공식 네이버 메이트 명단 수집<br>• `setup_collector.sh`: 다른 컴퓨터에서 클론 시 스케줄러(매일 09:00 무인 자동 수집 + `--backfill` 누락일 자동 보충) 원클릭 설정 |
| `data/` | 수집된 모든 데이터의 **`.json` (원본)** 및 **`.md` (리포트)** 저장소 + `DATA_GUIDE_AND_SCHEMA.md` 스키마 가이드 |
| `posts/` · `automation/` | 블로그별(`lifenknow`, `khnav0516` 등) 원고 패키지 및 네이버 블로그 자동 발행 모듈 |

---

## 2. 실행 방법

### ① 전체 웹 포털 통합 기동 (8010 · 8001 · 5173 포트 동시 실행)
```bash
chmod +x start.sh
./start.sh
```
- **블로그 정밀 분석 웹 (BLAI Studio)**: http://127.0.0.1:5173/ (백엔드 API: http://127.0.0.1:8010/)
- **콘텐츠 & 수집 데이터 대시보드**: http://127.0.0.1:5173/

### ② 다른 컴퓨터(새 환경)에서 클론 후 자동 수집 스케줄러 설정
```bash
git clone https://github.com/ppkhong/blogAnalizer.git
cd blogAnalizer

# 1. 현재 컴퓨터 경로에 맞게 매일 09:00 무인 자동 수집(LaunchAgent / crontab) 등록
./scripts/setup_collector.sh

# 2. (최초 1회) Chrome 멀티 프로필(1~3개 네이버 계정) 쿠키 동기화
#    Chrome 주소창에 chrome://inspect/#remote-debugging 이동 -> 원격 디버깅 허용 체크 후:
./scripts/setup_collector.sh --sync-profiles
```
