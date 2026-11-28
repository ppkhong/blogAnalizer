# post29 이미지 프롬프트 — 2026-10-25 오케스트레이터 직접 작성 (image-prompt-template 슬롯 채움 · 고정부 편집 없음)

- 이미지 6장 = 실사 대표 1장(3안) + 인포그래픽 5장(소제목 수)
- 인포 공통 고정부: Flat vector infographic, ivory #F7F4EE background, deep teal #12545A and coral #E4816B accents, rounded 24px cards, clean Noto Sans KR style, dense grid layout, thin table borders, consistent 8px spacing.
- 공통 마감 고정부: Render ONLY the Korean strings listed above, spelled exactly as given. No English words, no Chinese characters, no extra text, no watermark, no logo, no URL.
- 실사 공통 고정부: The text block must occupy 30-40% of the image height and at least 60% of its width, bold and clearly readable as a thumbnail.

## 확정 제목 (헤드라인 재료)
"뇌 혈액 80% 지나가는 길목.. 일교차 큰 날 아침 산책은 잠깐 미뤄본다"

## A. 실사 대표 3안 (같은 후킹 카피 공유 — 단, B안은 장면형 대안 병기)

**공통 후킹 카피**: 헤드 "목 혈관이 보내는 신호" / 서브 "절반 막혀도 모른다고는 정말일까?" (F2·F5 기반, 전언형)

- **A안(인물 중심)**: `Photorealistic portrait-style photo: 50대 한국인 남성이 아침 거실 창가에서 운동화를 신다 멈춰 한쪽 손을 흔들리는 눈가를 짚는 모습, 걱정 어린 표정, natural window light, warm ivory tones.` + 하단 35% 틸 패널 + 굵은 백색 헤드 "목 혈관이 보내는 신호" + 서브 "절반 막혀도 모른다고는 정말일까?" + 공통 마감 고정부 + 실사 고정부
- **B안(무얼굴 정보형)**: `Photorealistic close-up, no face: 50대의 손끝이 경동맥 초음파 검사 결과지 위 항목을 가리키는 클로즈업, blurred fine print, absolutely no legible letters, soft clinical daylight, teal #12545A accent.` + 하단 35% 틸 패널 + 헤드 "검진 결과지에 이 말이 있다면" / 서브 "내-중막 두께 1.0mm — 오해하기 쉬운 수치" (F17 기반 장면형) + 공통 마감 고정부 + 실사 고정부
- **C안(세대·가족·시즌)**: `Photorealistic scene: 60대 어머니와 마흔 자녀가 낙엽 쌓인 아침 공원 산길에서 걸음을 멈춰 대화하는 장면, 서리 내린 벤치, 차가운 아침 공기와 따뜻한 조트백 대비, warm tones.` + 하단 35% 틸 패널 + 헤드 "일교차 큰 날, 아침 산책 잠깐 미루셨어요?" / 서브 "뇌 혈액 80%가 지나가는 그 길목 이야기" (F1·F24 기반) + 공통 마감 고정부 + 실사 고정부

## B. 인포그래픽 5장 (1:1 1024x1024 · 팩트체크 통과 수치만)

**[메인 — 소제목1 겸용]** `{공통 고정부·인포} Title: "목 혈관이 보내는 신호". 체크리스트 카드: "한쪽 눈 갑자기 캄캄" ,"한쪽 팔다리 힘 빠짐", "말이 꼬이거나 어눌", "저절로 사라져도 방심 금지". TAKEAWAY: "신호가 사라져도 진료는 남아 있어요". FOOTER: "정확한 진단은 병원 진료가 우선".` + 공통 마감 고정부 (F3·F4·F5 기반)

**[소제목2 — 혈관이 좁아지는 이유]** `{공통 고정부·인포} Title: "혈관이 좁아지는 이유". 통계 카드: "전체 뇌졸중 원인의 20~30%", "성인 100명 중 5.5명", "환자 수 4년 새 43% 증가", "40대 급증 · 60대 절정". VISUAL: 혈관 단면에 플라크 쌓이는 3단계 일러스트.` + 공통 마감 고정부 (F7·F11·F12·F13 기반)

**[소제목3 — 목이 보내는 신호들]** `{공통 고정부·인포} Title: "이런 신호라면 목 혈관일 수 있어요". 신호 체크 카드: "흑암시 — 한쪽 눈 30초 어둠", "일과성 허혈 발작 — 수분~수시간 사라짐", "어지럼증 · 감각 이상", "언어장애 · 운동실조". TAKEAWAY: "신호 체크 후 병원 진료가 우선".` + 공통 마감 고정부 (F3·F4·F5 기반)

**[소제목4 — 초음파 결과지 볼 때]** `{공통 고정부·인포} Title: "경동맥 초음파 결과지 볼 때". 용어 카드: "협착도 단계 — 50~69% · 70% 이상", "PSV 혈류 속도 기준 판정", "내-중막 두께 1.0mm 이상 = 두꺼워진 상태", "두께 1.0mm가 곧 50% 협착은 아님". TAKEAWAY: "판독과 치료 결정은 의사 몫".` + 공통 마감 고정부 (F15·F16·F17 기반 — F16은 일부 연구라 "연구 결과도 있다고" 수치 해석 유지)

**[소제목5 — 겨울 전에 챙기세요]** `{공통 고정부·인포} Title: "겨울 전에 챙기세요". 단계 가이드: "LDL 콜레스테롤 100mg/dL 미만 목표", "금연 · 혈압 · 혈당 조절", "주 3회 이상 · 30분 이상 숨찬 운동", "일교차 큰 날 아침 운동은 조절", "40세 이후 정기 초음파". TAKEAWAY: "정확한 진단은 병원 진료가 우선".` + 공통 마감 고정부 (F22·F24·F25 기반)
