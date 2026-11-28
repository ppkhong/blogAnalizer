# post50 이미지 프롬프트 — 7장 (실사 A·B + 인포 5) · gpt-image-2 · -r 1:1

## 공통 고정부

- 실사 추가: `The text block must occupy 30-40% of the image height and at least 60% of its width, bold and clearly readable as a thumbnail.`
- 인포 추가: `Flat vector infographic, ivory #F7F4EE background, deep teal #12545A and coral #E4816B accents, rounded 24px cards, clean Noto Sans KR style, dense grid layout, thin table borders, consistent 8px spacing.`
- 타이포 락(인포): `Typography lock: main card title height EXACTLY 110px on the 1024px canvas (10.7% of image height) — identical across the series; data/body text 72px; takeaway bar 75px; footer 44px. Use generous card spacing so the larger text never overlaps or clips. Do not enlarge or shrink the title.`
- 문구 락: `Render ONLY the Korean strings listed above, spelled exactly as given. No English words, no Chinese characters, no extra text, no watermark, no logo, no URL.`

## 실사 A안 (인물) — 00_메인_실사_A_결과지독해.png

`Photorealistic portrait-style photo: a Korean man in his 50s sitting at a home dining table, reading a medical checkup report with a puzzled expression, one hand on his lower abdomen, soft morning window light, warm ivory tones. Bottom 35% teal panel with bold white Korean headline "국가검진인데 왜 내시경은 없지?" and sub line "분변잠혈검사와 대장내시경의 갈림길". The text block must occupy 30-40% of the image height and at least 60% of its width, bold and clearly readable as a thumbnail. Render ONLY the Korean strings listed above, spelled exactly as given. No English words, no Chinese characters, no extra text, no watermark, no logo, no URL.`

## 실사 B안 (무얼굴) — 00_메인_실사_B_탑뷰_검진서류.png

`Photorealistic top-view flat lay, no face: a folded medical checkup report, a small calendar and reading glasses on an ivory desk, fingertips holding the report corner, blurred fine print, absolutely no legible letters, soft clinical daylight, teal #12545A accent. Bottom 35% teal panel with bold white Korean headline "검진표에 없어서 놓쳤다면.." and sub line "대장내시경은 주기가 따로예요". The text block must occupy 30-40% of the image height and at least 60% of its width, bold and clearly readable as a thumbnail. Render ONLY the Korean strings listed above, spelled exactly as given. No English words, no Chinese characters, no extra text, no watermark, no logo, no URL.`

## 인포 1 — 01_검진표에없는이유.png

`Title: "검진에 내시경이 없는 이유". Two-step flow: "매년 분변잠혈검사 (국가 검진 1차)", "이상 소견이 나오면 대장내시경 정밀검사". Bottom banner in Korean only: "권고안의 주기 검사는 별개예요". [공통 고정부·인포 + 타이포 락 + 문구 락 결합]`

## 인포 2 — 02_주기는이렇게갈라요.png

`Title: "주기는 이렇게". Four-row table: "용종 없음 — 5~10년", "선종성 1cm 미만 — 3년", "1cm 이상·다발성 — 1년", "증식성 — 평균 위험군 준용". Bottom banner in Korean only: "기준은 마지막 결과지예요". [공통 고정부 동일]`

## 인포 3 — 03_가족력이면달라져요.png

`Title: "가족력이면 앞당겨요". Checklist card: "가족 대장암 55세 이하 — 40세부터 5년 주기", "가족 2명 이상 — 40세부터", "유전성 비용종증 — 최연소 발병 나이 10년 앞", "가족력 없음 — 45세 이후 권고". Bottom banner in Korean only: "가족 검사 이력부터 확인해요". [공통 고정부 동일]`

## 인포 4 — 04_2028년에바뀐다는데.png

`Title: "이렇게 바뀌려고 해요". Timeline: "지금 — 만 50세 이상 매년 분변잠혈검사", "2025 — 국립암센터 45~74세 10년 개정안", "2028 목표 — 45세 확대·10년 내시경 검토". Bottom banner in Korean only: "올해 기준은 지금 체계 그대로". [공통 고정부 동일]`

## 인포 5 — 05_이신호는바로진료.png

`Title: "이 신호는 기다리지 마세요". Checklist card: "혈변이 보일 때", "원인을 모르는 빈혈", "배변 습관이 계속 달라질 때". Bottom banner in Korean only: "주기 전이라도 진료가 먼저예요". [공통 고정부 동일]`

## 재생성용 축약 프롬프트 (판독 실패 시)

- 인포별 항목 3개로 축소 + 타이포 락 유지 · 실사: 헤드 "왜 내시경은 없지?" + 서브 "대장내시경 주기 점검"
