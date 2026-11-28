# 발행·전달·기록 운영 규칙 (ops-publish)

⑦(전달)·⑧(발행)·⑧-1(백업)·시트·registry 단계에서 오케스트레이터가 읽는다. 모두 사용자 확정 지시다.

## 최종 HTML 산출물 = embedded 형식 기본(2026-10-25 사용자 확정 — post37 실측)

네이버 스마트에디터 붙여넣기 시 `<style>` 태그는 제거되고 `<h1>/<h2>` 서식이 소실돼 "평문 덩어리"로 깨져 보이는 실측(post37) → 이후 런의 `post_final_styled.html`은 **embedded 형식으로 생성한다**: ① `<style>` 태그 완전 배제 ② 제목·소제목을 `<div style="font-size:24px;font-weight:bold…">`·`<div style="font-size:19px;font-weight:bold;color:#12545A…">` 인라인 스타일로 ③ 이미지 `style="width:100%;max-width:700px;display:block;margin:12px auto;border-radius:8px;"` 고정 ④ 그 외 구조(메인 실사 상단·인포는 소제목 다음·`<img>` 개수 검증)는 기존 규칙 그대로. 브라우저 보관용 구버전 병행 보관 가능하나 발행 입력은 embedded 1종. 기존 post32~37분 재생성은 사용자 지시 시에만.

---

## 최종 HTML 산출물 = `post_final_styled.html` 1종만(2026-10-24 사용자 확정 — base64 임베드 버전 폐지)

이미지는 `<img src="https://www.genspark.ai/api/files/s/...">` 영구 URL로만 삽입한다. `[IMG_N]` 표시자 대신 생성된 이미지의 영구 플랫폼 URL을 `<img src>`로 직접 넣는다(2026-10-20 사용자 지시) — 메인 이미지는 상단, 소제목별 이미지(인포그래픽)는 **해당 소제목(헤더) 바로 다음** 배치(본문 앞)·실사는 상단 메인 1장만(2026-10-21 사용자 지시). data URI(base64) 임베드 버전은 **만들지 않는다**(원격 URL 의존 버전 1종만 유지).

**이미지 누락 방지 검증 필수(2026-10-20 사용자 지시)**: 전달 직전 최종 HTML 원문을 스캔해 `<img src="https://...api/files/s/...">`가 **메인 1 + 소제목별 전부** 존재하는지 확인하고, 생성된 이미지 수와 `<img>` 태그 수가 일치하는지 대조 — 하나라도 누락되면 전달하지 말고 삽입 후 재검증. 이미지 없는 HTML 전달은 게이트 위반.

**HTML 다운로드 시 이미지 비노출 현상 안내(2026-10-20 사용자 지시)**: 전달된 HTML을 **다운로드해서 로컬에서 열면 영구 URL이라도 이미지가 정상 노출되지 않을 수 있다**(로컬 file:// origin에서 리다이렉트·인증·hotlink 보호) — 정상이며 결함이 아니다. 이미지 파일은 항상 **개별 파일로 함께 전달**되므로(00_메인 + NN_소제목명) 최종 확인은 첨부 이미지 파일과 채팅 인라인 미리보기로 한다. 발행용 원본은 네이버 에디터에 이미지 파일을 직접 업로드하는 구조라 영향 없음을 알린다.

**네이버 발행 방식**: 사용자가 최종본을 복사해 네이버 블로그에 붙여넣는 흐름이 기본이다 — **네이버 API 자동 발행은 하지 않는다**(Genspark 흐름). Mac 측 자동 발행 스크립트(`scripts/naver_blog_publish.py`, 자격 있을 때 post 발행·토큰 자동 갱신·URL 접속 200 확인)는 사용자가 명시적으로 요청할 때만 쓴다.

## 발행 패키지 전달 — 이메일 임시저장 기본 / 텔레그램은 지시 시에만(2026-10-24 사용자 재확정)

자동 입력(로그인·본문 타이핑)은 진행하지 않는다. 전달 경로는 **① 이메일 = 기본 경로**(`gsk gmail draft --args-file <json> --yes` — 인자: `from_account`·`to`·`subject`·`body`·`body_type`(html|text)·`attachments` 배열. **`content_type`은 draft에서 오류**(send/reply/forward 전용)이므로 `body_type`을 쓴다. 로컬 파일 ≤5MiB/개, Gmail raw 상한 18MiB) ② **텔레그램은 사용자가 명시적으로 지시할 때만** 전송(`scripts/notify.py`) — 지시가 없으면 **보내지 않는다**(임의 전송 금지, 2026-10-24 사용자 지시). 이메일 본문은 아래 순서를 HTML로 구성하고 이미지는 **실제 첨부**(링크 아님)로 붙인다.

**패키지 순서(공통)** — 제목 → 도입 → 메인 사진(캡션: 썸네일) → 소제목별 (인포 사진[NN/5 캡션] + 본문 2문단[인용 소제목]) — **실사는 전체 글을 반영한 대표 1장만 생성·전송(2026-10-21 사용자 지시)·소제목별 인포그래픽은 유지** → 반응 문구 → 태그 10개.

**전달 파일 목록 — `genspark_deliver_files`로 개별 파일(zip 금지, 2026-10-19 사용자 지시)**: 최종본 HTML(`post_final_styled.html` 1종), Mac 입력 JSON(`input_postNN.json`), 이미지 파일 각 1장씩(00_메인 실사 확정 1장 + NN_소제목명 인포), 이미지 프롬프트, 검증 요약.

**Mac 임시저장 자동화(브릿지 러너)는 사용자가 요청할 때만**: `scripts/harness_post.py`(v2) — 입력 JSON(제목·body(`\n\n` 문단)·subtitles·**sections(소제목별 문단 그룹)**·image_files·tags·category·temp_save_only)를 네이버 스마트에디터ONE에 입력해 **임시저장까지만** 실행(발행 버튼은 사용자 직접). 로컬 이미지(`_workspace/postNN/04_publish/0*.png`) 우선, 원격 URL은 403으로 다운로드 불가. 실행: Mac 리포지토리에서 `.venv/bin/python harness_post.py --input input_postNN.json`(백그라운드 기동 후 publish_run.log 폴링). 검수에서 소제목당 문단 2개 분할 시 반드시 sections 구조를 만들어 브릿지에 전달.

## Gmail send 실패 — draft 표준(2026-10-24 실측 확정)

이 샌드박스에서 **`gsk gmail send`는 항상 `send_failed`(temporary provider error)로 실패**한다(본문 형식·첨부·계정 플래그와 무관). 같은 계정의 **읽기(`search`/`read`)와 `draft`(임시저장)는 정상**이며 첨부 6장 포함 저장 확인됨(2026-10-24 post26). 따라서 **전달은 `gsk gmail draft`로 임시저장하고 사용자가 Gmail에서 확인 후 직접 발송**한다. `send`를 먼저 시도해 실패를 기다리지 않는다(같은 오류 반복). `send`가 필요한 경우는 사용자가 커넥터를 재연결한 뒤이며, 그때도 실패하면 draft로 폴백하고 실패 사유를 1줄 보고. 원인은 Gmail send-as `verified: false` 또는 발신 OAuth 경로 제공자 장애로 추정 — **샌드박스에서 고칠 수 없으므로** 사용자가 Genspark 설정 → Connectors에서 Gmail 재연결이 필요하다.

## 텔레그램 운영 세부

- **지시 시에만(2026-10-24 사용자 확정)**: `scripts/notify.py` 전송은 사용자가 "텔레그램으로 보내" 같이 **명시적으로 요청한 턴에만** 실행. 기본 전달은 이메일 임시저장 + `genspark_deliver_files` 파일 첨부. 지시 없이 전송하면 과잉 실행.
- **인증 자동 확보(2026-10-20 사용자 지시)**: 전송 전 `TELEGRAM_BOT_TOKEN`·`TELEGRAM_CHAT_ID`가 환경변수에 없으면 반드시 `load_credentials.py`의 `ensure_env()`로 복호화해 확보한다. 전송 실패 시 재발급을 요청하지 말고 ① ensure_env 실행 → ② `notify.py chat-id --token <token>`으로 chat id 재확인 → ③ 재전송. 둘 다 복호화 실패 시에만 사용자에게 전달을 요청.
- **실측 불일치 주의(2026-10-22 확인)**: 현재 `credentials.json.enc`에는 네이버 키만 있고 `TELEGRAM_*`이 없다 → `notify.py`는 "Telegram 미설정 — 전송 스킵"을 출력하고 **exit 0으로 끝난다**. **전송 로그 성공 건수만으로 성공을 판정하지 말 것**(스킵도 성공 집계됨). 전송 여부는 토큰·chat id 존재를 먼저 확인해 판정, 미설정이면 사용자에게 그대로 보고.
- **라우팅 옵션(notify.py 사용 시)**: 작업 알림·지시·답장은 Telegram 전용, 카톡은 `KAKAO_NOTIFY_PHASES`(기본 `분석`) 단계에만 함께. 알림은 **fire-and-forget** — 미설정·실패여도 파이프라인 중단하지 않는다. 대화형 제목 선택(`BLOG_NOTIFY_INTERACTIVE=true` + `notify.py wait-reply --timeout 1800`)은 사용자가 설정한 경우에만.

## 구글 시트 「블로그 히스토리」 마스터 기록(2026-10-22 사용자 지시)

사용자의 전체 발행 기록 마스터는 구글 시트 **「블로그 히스토리」**(ID `1USC8f684-GcnMMVS8lGg_QvnjFKTzM_ccs3cdk_rVKw`, 시트1, 열: **A=No · B=블로그 ID · C=주제 영역 · D=키워드 · E=블로그 제목 · F=블로그 URL · G=작성일**)다. **7컬럼 구조(2026-10-25 사용자 지시 — D열 키워드(제목 앞)·G열 작성일(URL 뒤) 추가, 전 행 백필 완료)**.

- **7컬럼 append 표준(2026-10-25)**: append는 `시트1!A{n}:G{n}`에 7개 값을 순서대로 — `No · 블로그 ID · 주제 영역 · 키워드 · 제목 · URL(빈칸) · 작성일(런 날짜)`. 예: `["33","khnav0516","건강","키워드","제목","","2026-10-25"]`. URL 갱신은 `F`열, 제목 확인은 `E`열, 키워드 확인은 `D`열. 값 형식 주의: `--values`는 **중첩 배열**(행의 배열)만 허용 — `[["33",...]]` 형태(2026-10-25 post31 실측: 평면 배열은 400).
- **① 단계에서 시트를 먼저 읽어**(gsk google_sheets read) 기발행 제목·주제영역과 대조 — 중복 판정은 registry와 시트 **둘 다**로 하고, registry에 없어도 시트에 있으면 중복. **중복 판정 필수 게이트(2026-10-23 실패 사례 — 예외 없음)**: 후보 키워드를 제시하기 **전에 반드시 시트를 읽는다** — 2026-10-22 세션에서 시트 확인 없이 기발행 「이석증 재활운동」(No.15)·「심근경색 전조증상」(No.14)을 후보 1·2순위로 잘못 추천한 실측. 시트를 못 읽었으면 후보 제시문에 **"시트 대조 보류(중복 가능성 있음)"** 명시 + 미확인 주제는 순위 하향.
- **시리즈 판단**: 시트 제목에서 같은 질환·증상·상황의 기발행 글을 묶어 **시리즈 잠재그룹**으로 파악(예: 식은땀·어지럼 2건)하고 남은 확장 편을 제안.
- **작업 완료 시 제목 먼저 기입(2026-10-23 사용자 확정)**: ⑦ 전달이 끝나면 **URL을 기다리지 않고** 제목만 먼저 append(값: No(마지막+1)·블로그 ID·주제 영역·블로그 제목·URL 빈칸). append 전 **동일 제목 존재 확인 필수** — 이미 있으면 URL 칸만 채우고 "기존 행 갱신" 보고. 사용자가 발행 후 URL을 주면 **그 행의 URL 칸만 업데이트**(새 행 추가 금지). 시트를 못 읽으면 append하지 말고 "시트 접근 실패 — 제목 기입 보류" 보고. 시트가 **항상 최신 발행 상태의 SSOT** — ① 단계마다 매번 다시 읽는다(캐시 금지). AI append는 사용자 URL 전달 시점에만.
- **No는 연속 채번(2026-10-24 사용자 정정)**: append 전 **No 열의 마지막 값과 빈 행을 확인**해 **마지막 No+1이 실제 빈 행 번호와 일치**하는지 검증(post26을 27이 아닌 28로 append해 No.27이 빈 오류 실측 — 이후 정정). 결번 발견 시 이후 행 번호를 당겨 일괄 교정. **B열 블로그 ID는 registry의 `blog_id`(`khnav0516`)를 쓰고** 다른 블로그(`lifenknow` 등)는 그대로 둔다 — 일괄 치환 시 URL 도메인과 대조해 실제 블로그가 다른 행은 제외.

## postNN 채번 규칙

- **postNN ≠ 시트 No.(2026-10-23 사용자 정정)**: 작업 폴더 번호는 리포지토리 `posts/{blog_id}/`의 postNN, 시트 No는 발행 순번 — **둘을 같다고 가정해 시트 마지막 No.+1로 postNN을 채번하지 않는다.** 사용자가 번호를 지정하면 그 번호를 그대로 쓰고(예: 시트 No.22인 글을 post23으로), 지정이 없으면 registry의 마지막 postNN+1로 채번한 뒤 **첫 응답에서 "이번 포스트: postNN"으로 알리고 사용자 확인을 받는다**. 시트 마지막 행과 어긋나 보여도 임의로 맞추지 말고 한 줄로 확인.
- **registry 최신값 + 1(2026-10-24 실패 사례)**: 저장소 `posts/{blog_id}/post_registry.md`의 **마지막 postNN을 직접 확인**한 뒤 +1로 채번 — 스킬 본문·과거 대화의 번호는 근거가 아니다(스킬 기재 post19를 믿고 post20으로 채번했다가 registry 최신 post23 → post24로 정정한 실측). 시트 No.는 별개.
- **원격 registry 접근 불가 시 폴백(2026-10-24 post27 실측)**: raw 404·커넥터 읽기 전용으로 registry를 못 읽으면 스킬 기재 최신값+1로 채번하되, `_workspace/00_input/post_registry_대기.md`에 상태(URL 대기·채번 근거)를 기록해 Mac 연결 턴에 실제 registry와 대조·병합. 번호가 다르면 산출물 폴더명과 registry를 일괄 정정.
- **블로그별 독립 채번(2026-10-20 사용자 확정)**: 새 블로그는 `posts/{blog_id}/post_registry.md`에서 post01부터. "포스트 작성"만 입력하면 기본 블로그(ACCOUNT_1 = khnav0516, 건강)로 진행.

## 멀티 블로그 구조(2026-10-20 사용자 확정)

- **폴더**: `posts/{blog_id}/post{NN}/` — 블로그 최상위 단위, 블로그=주제 1:1. 기존 `posts/health/post01~08`은 khnav0516 분 (마이그레이션 대상).
- **registry**: 블로그별 분리 — `posts/{blog_id}/post_registry.md`(블로그별 SSOT). 채번·중복 회피·D+7 기준 모두 블로그 단위.
- **benchmark**: `benchmark/{blog_id}/{벤치마크블로그명}/`.
- **Mac .env**: 블로그 추가 시 `ACCOUNT_2_*`~ 순차 확장(사용자 직접 입력).
- **리포지토리 주제 폴더 규칙(2026-10-19 사용자 지시)**: GitHub 리포지토리(ppkhong/blogHarness)에 **주제 영역별 폴더로** 업로드 — `posts/{주제영역}/post{NN}/`(원고·이미지·입력 JSON·검증 기록), `benchmark/{주제영역}/{블로그명}/`. 커밋·푸시는 Mac 연결 턴에서 수행.

## 리포지토리 백업 2단계(2026-10-20 사용자 지시 — 예약발행 흐름 반영)

사용자는 보통 **예약발행**이므로 작업 완료 직후에는 블로그 URL이 나오지 않는다. 푸시를 URL 수령까지 미루지 않고 2단계로:

- **1단계(작업 완료 즉시 — ⑦ 전달과 동시에)**: AI가 만든 원본을 **먼저 푸시** — `posts/{blog_id}/post{NN}/`(00_research~04_publish 전 단계 산출물) + `post_final_styled.html` + 이미지 + 입력 JSON. URL 칸은 비우고 상태 `예약발행 대기`. 이 시점에 registry에도 postNN 행을 URL 없이 등록.
- **2단계(URL 수령 후 — ⑧-1)**: 사용자가 URL을 전달하면 그때 **사용자 발행 최종본을 보강 푸시** — `posts/{blog_id}/post{NN}/ai/`(원고·이미지 프롬프트·검증 기록·입력 JSON) + `posts/{blog_id}/post{NN}/published/`(URL·발행일·사용자 수정 차이 메모) + `README.md`(제목·URL·발행일·키워드·A/B 선택 이력) + `post_registry.md` 기록 + 성과 분석(D+7) 등록. **모든 발행 URL은 사용자가 전달한 대로 registry에 기록**(하네스 미경유 발행분 포함 — AI 제작본이 없는 글은 `제작 출처: 사용자 직접` 표기 + 성과분석 동일 등록). URL을 주기 전에는 푸시하지 않는다.

## GitHub 접근 경로(2026-10-19 사용자 지시)

새 채팅 세션에서는 Mac 데스크톱 커넥션(desktop_run_shell)이 꺼져 있어 `cd /Users/pkh/workspace/blogHarness`·git 명령이 실패하는 경우가 기본이다. 이때 바로 실패 보고하지 말고 아래 순서로:

1. `gsk connector list` + `gsk connector search github`로 GitHub 커넥터 확인 — 연결돼 있으면 `gsk mcp` 또는 커넥터 도구로 리포지토리 파일 조회·커밋. 미연결이면(현재 미연결) Settings → Connectors에서 GitHub 연결을 **한 번만** 안내.
2. 커넥터를 쓸 수 없으면 **사용자가 직접 접속한 턴**에서 Mac 작업(desktop_run_shell로 git 커밋·푸시)을 수행 — 푸시는 "Mac 연결 턴"에서만 가능하며, Mac이 꺼져 있으면 **푸시 단계만 보류**하고 나머지(키워드·리서치·원고·이미지·전달)는 전부 진행.
3. 보류한 푸시는 `post_registry.md`·`posts/{blog_id}/postNN/ai/` 산출물을 완성 상태로 두고, ⑧ 발행 URL 수신 후 사용자가 Mac을 켠 턴(또는 GitHub 커넥터 연결 후)에 **한 번에** 커밋·푸시. "푸시 대기" 상태를 응답에 명시.
4. GitHub 기준 데이터(registry·기발행 키워드)를 못 읽어도 스킬에 기록된 기발행 목록(독감접종·뱃살BMI·아토피·일교차·수족냉증·비염천식·대상포진)과 마지막 postNN 기준으로 작업을 멈추지 않는다(정확 채번은 위 채번 규칙 우선).

## 자격정보 보관

- **enc·key의 내구 사본 = AI Drive `/blogharness-secrets/`(2026-10-24 확정)**: 서버 스킬 카탈로그는 시크릿을 저장하지 않아 `gsk skills save`·신규 세션 동기화마다 `scripts/credentials.json.enc`·`cred_passphrase.key`가 로컬에서 **제거**된다(실측). 복원 절차: `python3 scripts/restore_secrets.py` — AI Drive 사본에서 내려박아 권한 600 세팅 + 복호화 검증(키 이름만 출력). `load_credentials.py`의 `load()`·`_passphrase()`에 자동 복원 훅이 있어 부재 시 먼저 자동 시도. **자격 회전·재암호화 후에는 `python3 scripts/restore_secrets.py --push`로 Drive 사본을 반드시 갱신**(안 하면 다음 세션에 구자격으로 복원됨). GitHub 리포지토리에는 여전히 절대 올리지 않는다.
- **Fernet 암호화 표준(2026-10-23 사용자 재확인)**: 모든 자격정보(텔레그램 토큰·네이버 키 등)는 **평문 파일·환경변수 파일·스킬 본문에 두지 않고** `scripts/credentials.json.enc`(Fernet)에만 저장 — 패스프레이즈는 `scripts/cred_passphrase.key`(스킬 패키지 전용·평문 미기재·git 미포함)에서 읽는다. 토큰을 새로 받으면 그 턴에 즉시 `python3 scripts/save_credentials.py --set KEY=...`로 병합 저장(기존 키 보존, 권한 600), `--list`로 키 존재만 확인(값 출력 금지). 저장 후 `gsk skills save ~/.opencode/skills/blog-harness`로 스킬을 커밋해야 새 세션에서도 유지(enc 파일이 스킬 패키지에 포함). **실측 주의(post18)**: enc에 키가 없어 전송이 차단된 사례 — 전송 단계 진입 전 `--list`로 키 존재 확인, 없으면 전송 시도 없이 사용자에게 토큰 1회 요청.
- **패스프레이즈 = `scripts/cred_passphrase.key`(2026-10-24 회전)**: 평문 패스프레이즈를 SKILL.md·스크립트·git 저장소에 쓰지 않는다. `load_credentials.py`·`save_credentials.py`는 `CREDS_PASSPHRASE` 환경변수 → `scripts/cred_passphrase.key` 순으로 해석. **패스프레이즈 교체 시 `credentials.json.enc`도 반드시 재암호화**(안 하면 복호화 불가), 회전 후 `load()`로 8개 키 복호화 검증. 저장소에는 enc·key 파일을 절대 올리지 않는다(2026-10-24 기존 enc를 히스토리에서 제거 — filter-repo — 하고 패스프레이즈 회전 완료).
- **GitHub 푸시 = GITHUB_PAT 암호화 보관(2026-10-24 사용자 확정)**: PAT는 `scripts/credentials.json.enc`에 `GITHUB_PAT` 키로만 보관(`save_credentials.py --set GITHUB_PAT=...`). 사용법: `from load_credentials import load; token=load()['GITHUB_PAT']` → `git clone/push https://x-access-token:$TOKEN@github.com/ppkhong/blogHarness.git`. **토큰 평문을 채팅·커밋·스킬 본문·env 파일에 남기지 않는다**(파이프 임시 파일은 즉시 삭제). `credentials.json.enc`는 GitHub에 푸시하지 않는다 — 스킬 패키지에만 두고 `gsk skills save`로 유지. 푸시 단위는 `posts/{blog_id}/post{NN}/`(ai/ 전 단계 + README.md) + `post_registry.md` 갱신.
- **load_credentials.py 버그 수정 이력(2026-10-21)**: `ensure_env()`가 `os.environ.setdefault`를 4인자로 호출해 `TypeError`로 죽던 문제 수정(NAVER_CLIENT_SECRET·TELEGRAM_BOT_TOKEN·TELEGRAM_CHAT_ID 각각 분리). 인증 로드 실패 시 이 함수를 먼저 확인. 호출부에서 `ensure_env()`가 실패해도 `load()`는 정상 동작 — 긴급 시 `from load_credentials import load; load()`로 우회.

## 관련 글 자동 추천(2026-10-20 사용자 지시)

⑦ 패키지·최종 HTML 말미(태그 바로 앞)에 「함께 보면 좋은 글」 섹션을 넣는다 — 대상 블로그 `posts/{blog_id}/post_registry.md`의 기발행 포스트 중 **현재 주제와 연관 3개**(키워드 유사·같은 질환군 우선)를 골라 제목+URL 링크로 자동 삽입. 기발행이 3개 미만이면 있는 만큼만. 체류시간·페이지뷰(D.I.A.+) 향상 목적.

## 지식교양(knowledge · lifenknow) 주제 예외

knowledge(`lifenknow`) 블로그의 대량·주간 일괄 작업 시 시트(`1j0CP2YXZnlnxqhzC8qk91iEHqXl3W8p9Ib4bbSr-I4o`의 `작성 히스토리` 탭 `gid=1999520091`) 일괄 업데이트 및 실발행 URL 기반 관련 글 추천 규칙은 `genspark-skill/references/topics/knowledge/transfer.md`를 따른다(**건강 블로그 `khnav0516` 등 다른 주제에는 적용하지 않으며, 건강 블로그는 기존 발행·시트·관련 글 지침을 그대로 유지한다**).

## 발행 시간대 참고(구 platform-analyst 이관 — 2026-10-25)

구 platform-analyst 스폰 폐지에 따른 이관 자리. 현재 **실측 데이터 없음** — 사용자가 관측치(홈판 유입 시간대 등)를 제공하면 관측 일자와 함께 이곳에 기록하고, 없으면 시간대 근거 없이 발행 시점을 정한다(추정 금지 — ⑧ 발행은 사용자 예약발행).

## 발행·분석 에러 처리

- 발행 API 실패(자동 발행 사용 시): 재시도 1회 후 중단·보고. **URL 미확인이면 registry 갱신 금지.**
- 분석 데이터 부족: 최소 관찰 기간을 명시하고 중단 — 추정으로 수치를 채우지 않는다.
- 데이터 충돌: 출처 병기, 삭제 금지.
- 네이버광고 키워드 도구 API 키 오류(401/403): "수집 불가(사유)" 명시 + 검색광고 관리툴 재발급 안내, 공개 지표(스크린샷·조회수·방문자 수) 기반으로만 분석.

## 이중 스킬 동기화(2026-10-19 사용자 지시)

운영 규칙이 바뀌면 **Genspark 스킬(blog-harness)과 GitHub 리포지토리의 Claude 측 스킬(`.claude/skills/`, 특히 blog-orchestrator/SKILL.md) 양쪽 모두** 갱신한다 — Genspark 측은 `gsk skills save`로 저장(`saved: true` 확인), Claude 측은 Mac 리포지토리에서 패치 후 커밋·푸시.

## 새 포스트 시작 방식(2026-10-22 확정)

새 포스트는 **사용자가 새 채팅을 수동 생성**한다(사용자가 텔레그램으로 주제를 받으면 직접 Genspark에서 새 채팅을 열어 채팅 명령어 입력 — 이 스킬이 자동 적용). topic_watcher.py 자동 생성은 보류(Mac 항시 가동 불가 — 사용자 결정).
