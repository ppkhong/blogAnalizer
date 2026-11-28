# post48 이미지 생성 로그 (gpt-image-2 · 2026-10-29)

## 확정 프롬프트 요약
- 실사 A(인물): 20대 후반 한국인 직장인·사무실 점심·도시락+캡슐 복용·하단 틸 패널 35%·후킹 문구 2줄 · -r 3:2
- 실사 B(무얼굴): 탑뷰 플랫레이(무라벨 약병·도시락·커피·blurred 결과지)·동일 패널·문구 · -r 3:2
- 인포 5장: 아이보리 #F7F4EE/딥틸 #12545A/코랄 #E4816B·라운드 24px·Render ONLY 규칙 · -r 1:1
- 판독: 7/7 통과(전사 일치·깨짐 0·면적 20~40%) — 재생성 불요

## 재생성용 축약 프롬프트 (판독 실패 시 즉시 사용)
- 실사 A: "Photorealistic 8k, Korean man late 20s office lunch, taking capsule with water, dosirak, bottom teal panel 35%: '매일 먹는데 수치가 그대로라면..' / '비타민D 복용 시간이 문제였다는데'. Render ONLY these Korean strings. -m gpt-image-2 -r 3:2"
- 실사 B: "Top-down flat lay: unlabeled white bottle, dosirak, coffee, blurred report. Bottom teal panel: same two Korean lines. Render ONLY. -m gpt-image-2 -r 3:2"
- 인포 N: "Flat vector Korean infographic 1:1, #F7F4EE/#12545A/#E4816B, rounded 24px. Render ONLY the listed Korean strings. -m gpt-image-2 -r 1:1" (문구는 각 파일 프롬프트 동일 축약)

## 타이틀 크기 락 재생성(2026-10-29 23:16 사용자 지적)
- Typography lock: 제목 88px(8.6%)·본문 55px·테이크어웨이 58px·푸터 36px 고정 문구 삽입 후 5장 재생성
- 판독(px): {1: 83, 2: 90, 3: 78, 4: 80, 5: 104} — 목표 78~98px
- URL 교체: HTML·JSON 갱신 완료

## 글자 크기 확대 재생성 v2 최종확정(2026-10-29 23:27 지시)
- lock: 제목 110px·본문 72px·테이크어웨이 75px·푸터 44px
- 판독(px): {1: 90, 2: 72, 3: 80, 4: 100, 5: 90} — 목표 98~122px 일부 이탈(정보 카드 내 강조수치가 최대값으로 판독된 것일 수 있음)
- HTML·JSON URL 교체 완료

## 135px 재생성 시도 → 사용자 중단·폐기(2026-10-29 23:32)
- 결정: **v2(제목 110px·본문 72px·강조바 75px·푸터 44px) 확정본 그대로 발행 대기 유지** — 추가 재생성 없음. 미완성 재생성분은 사용하지 않음.
