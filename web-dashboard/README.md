# Blog Harness Web Dashboard Prototype

이 디렉터리는 `posts/` 데이터를 보여주는 로컬 대시보드이며, 계정과 세션을 검증하는 Python 인증 서버를 포함합니다.

## 구성

- `index.html`: 대시보드 + 포스트 목록
- `detail.html`: 단일 포스트 상세 뷰
- `login.html`: 이메일/비밀번호 로그인 화면
- `styles.css`: dashboard/detail 스타일
- `app.js`: 로그인 세션과 JSON 기반 목록/상세 렌더링
- `auth_server.py`: 로컬 인증 서버, 계정 등록 및 세션 관리
- `data/posts.json`: 생성된 대시보드 데이터
- `generate_posts.py`: 로컬 포스트 폴더 또는 Google Sheets CSV에서 데이터 생성

## 실행

먼저 계정을 등록합니다. 비밀번호를 두 번 입력하며, 파일에는 salt가 포함된 PBKDF2 해시만 기록됩니다.

```bash
python3 web-dashboard/auth_server.py --add-user you@example.com
```

그 다음 인증 서버를 실행하고 `http://127.0.0.1:8001/`을 엽니다.

```bash
python3 web-dashboard/auth_server.py
```

## 목적

- `posts/{blog_id}/post_registry.md` 기반의 포스트 메타 확인
- `posts/{blog_id}/postNN/ai/` 안의 원고/이미지/최종 HTML 측면 관리
- 관리자용 대시보드 형태의 빠른 검토

## 로그인 및 비밀번호 파일

계정은 `web-dashboard/users.properties`에 `이메일=pbkdf2_sha256$반복횟수$salt$해시` 형식으로 저장됩니다. 실제 비밀번호는 저장되지 않으며, 이 파일은 `.gitignore`에 포함되어 커밋되지 않습니다. 사용자를 추가하거나 비밀번호를 변경하려면 `--add-user` 명령을 다시 실행하세요. 서버는 기본적으로 `127.0.0.1`에만 바인딩하므로 로컬 컴퓨터에서만 접속할 수 있습니다.

이 방식은 정적 GitHub Pages에서는 동작하지 않습니다. 외부 배포에는 HTTPS를 사용하는 운영 서버와 추가 보안 설정이 필요합니다. 대시보드 데이터는 로그인 세션 없이 서버에서 제공되지 않습니다. 원본 JSON은 저장소 루트에서 `python3 web-dashboard/generate_posts.py`로 다시 생성할 수 있습니다. 공개 Google Sheets CSV에서 갱신하려면 다음처럼 실행합니다.

```bash
python3 web-dashboard/generate_posts.py \
  --sheet-url 'https://docs.google.com/spreadsheets/d/1j0CP2YXZnlnxqhzC8qk91iEHqXl3W8p9Ib4bbSr-I4o/export?format=csv&gid=1999520091'
```

`.github/workflows/sync-dashboard.yml`은 이 공개 CSV를 30분마다 가져와 `data/posts.json`을 갱신하고 GitHub Pages에 배포합니다. GitHub Actions의 `workflow_dispatch`로 수동 실행도 가능합니다. Pages 저장소 설정에서 게시 소스를 **GitHub Actions**로 한 번 지정해야 합니다. 공개 CSV를 사용하므로 API 키나 GitHub Secret은 필요하지 않습니다. Pages의 대시보드와 JSON은 공개되며, 로컬 Python 서버의 계정 로그인은 Pages 배포에는 적용되지 않습니다.

서버 로그인은 로컬 실행 경로만 보호합니다. GitHub 저장소 자체가 공개라면 커밋된 원고와 JSON은 저장소에서 계속 열람할 수 있으므로, 비공개 데이터 보호는 저장소 접근 권한도 별도로 제한해야 합니다.
