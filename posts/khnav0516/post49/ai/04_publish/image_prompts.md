# post49 이미지 프롬프트 — 7장 (실사 A·B + 인포 5) · 모델 gpt-image-2 · -r 1:1

## 공통 고정부 (모든 프롬프트 끝에 결합)

- 실사 추가: `The text block must occupy 30-40% of the image height and at least 60% of its width, bold and clearly readable as a thumbnail.`
- 인포 추가: `Flat vector infographic, ivory #F7F4EE background, deep teal #12545A and coral #E4816B accents, rounded 24px cards, clean Noto Sans KR style, dense grid layout, thin table borders, consistent 8px spacing.`
- 타이포 락(인포): `Typography lock: main card title height EXACTLY 110px on the 1024px canvas (10.7% of image height) — identical across the series; data/body text 72px; takeaway bar 75px; footer 44px. Use generous card spacing so the larger text never overlaps or clips. Do not enlarge or shrink the title.`
- 문구 락: `Render ONLY the Korean strings listed above, spelled exactly as given. No English words, no Chinese characters, no extra text, no watermark, no logo, no URL.`

## 실사 A안 (인물) — 00_메인_실사_A_주방_아연영양제.png

`Photorealistic portrait-style photo: a Korean woman in her 50s in a home kitchen, holding a supplement bottle of zinc, one hand resting on her stomach with a mild queasy expression, morning window light, warm ivory tones. Bottom 35% teal panel with bold white Korean headline "공복에 먹었는데 왜 더 불편하지?" and sub line "아연 복용 습관 점검". The text block must occupy 30-40% of the image height and at least 60% of its width, bold and clearly readable as a thumbnail. Render ONLY the Korean strings listed above, spelled exactly as given. No English words, no Chinese characters, no extra text, no watermark, no logo, no URL.`

## 실사 B안 (무얼굴) — 00_메인_실사_B_탑뷰_약통물컵.png

`Photorealistic top-view flat lay, no face: a zinc supplement bottle, a glass of water and a plate of toast on an ivory tablecloth, fingertips of one hand reaching for the bottle, soft clinical daylight, teal #12545A accent, blurred fine print, absolutely no legible letters. Bottom 35% teal panel with bold white Korean headline "빈속에 먹고 속이 더부룩하다면.." and sub line "아연은 순서를 점검해 보세요". The text block must occupy 30-40% of the image height and at least 60% of its width, bold and clearly readable as a thumbnail. Render ONLY the Korean strings listed above, spelled exactly as given. No English words, no Chinese characters, no extra text, no watermark, no logo, no URL.`

## 인포 1 — 01_속이불편하다고요.png (소제목 1)

`Title: "아연, 공복이 문제예요". Checklist card: "공복에 먹으면 구역질이 나올 수 있어요", "과잉 신호: 메스꺼움·속 불편·어지러움·두통", "입안 쇠맛도 점검 신호예요". Bottom banner in Korean only: "속이 불편하면 복용 습관부터 봐요". [공통 고정부·인포 + 타이포 락 + 문구 락 결합]`

## 인포 2 — 02_왜빈속엔더불편할까.png (소제목 2)

`Title: "하루 얼마까지?". Comparison table: "권장 6~10mg (2020 섭취기준)", "상한 35mg (국내 기준)", "미국 남성 11mg·여성 8mg", "미국 상한 40mg (원천 합산)". Bottom banner in Korean only: "겹쳐 먹으면 상한에 가까워져요". [공통 고정부 동일]`

## 인포 3 — 03_식후로바꿔보세요.png (소제목 3)

`Title: "이렇게 바꿔보세요". Three-step arrow: "복용 시간을 식후로 옮겨요", "그래도 불편하면 용량을 조절해요", "지속되면 복용을 중지해요". Bottom banner in Korean only: "미네랄은 식후가 기본이에요". [공통 고정부 동일]`

## 인포 4 — 04_같이먹으면흡수방해.png (소제목 4)

`Title: "이것과는 간격을". Four-row table: "퀴놀론계 항생제 — 2시간 전", "테트라사이클린계 — 4~6시간 후", "페니실라민 — 1시간 간격", "철분제 — 함께 먹지 않아요". Bottom banner in Korean only: "혈압약 장기 복용자도 체크". [공통 고정부 동일]`

## 인포 5 — 05_이런신호면잠깐중단.png (소제목 5)

`Title: "이런 신호면 중단". Checklist card: "메스꺼움·구토·설사·복통", "식욕감퇴가 함께될 때", "오한·기침·두통(독감 유사)", "용량 조절 후에도 지속될 때". Bottom banner in Korean only: "반복되면 병원 진료가 우선이에요". [공통 고정부 동일]`

## 재생성용 축약 프롬프트 (판독 실패 시 즉시 사용 — 라벨 키워드 제거)

- 인포 1~5: 위 프롬프트에서 "Checklist card/table/arrow" 형식 지시만 남기고 항목 3개로 축소, 타이포 락 유지
- 실사: 문구 축약판 — 헤드 "왜 더 불편하지?" + 서브 "아연 복용 습관 점검"
