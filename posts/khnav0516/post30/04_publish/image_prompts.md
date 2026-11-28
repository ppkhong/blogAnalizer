# post30 이미지 프롬프트 기록 (gpt-image-2 · 1:1 · 2026-10-25)

생성 10회(실사 3 + 인포 7 — 인포 메인 1회 "밥온" 오탈 FAIL 재생성) · est 30 크레딧
공통 고정부(모든 프롬프트 말미): `Render ONLY the Korean strings listed above, spelled exactly as given. No English words, no Chinese characters, no extra text, no watermark, no logo, no URL.`
실사 추가 고정부: `The text block must occupy 30-40% of the image height and at least 60% of its width, bold and clearly readable as a thumbnail.`
인포 추가 고정부: `Flat vector infographic, ivory #F7F4EE background, deep teal #12545A and coral #E4816B accents, rounded 24px cards, clean Noto Sans KR style, dense grid layout, thin table borders, consistent 8px spacing.`

## 실사 3안 (게이트 → A안 확정)
- **A(확정 — 아침 부엌)**: `Photorealistic portrait-style photo: a Korean man in his 50s standing in a morning kitchen holding a glass of water, one hand gently touching his throat with an uncomfortable expression, natural window light, warm ivory tones. A deep teal #12545A panel occupies the bottom 35% of the image with bold white Korean headline text "가슴쓰림은 없는데.." and below it a smaller white Korean sub-line "목만 답답한 이유 — 역류였다", left-aligned inside the panel.` + 실사 고정부 + 공통 고정부 → 판독 35%·가림 0 PASS
- **B(목과물컵)**: `Photorealistic close-up, no face: the fingertips of a person in their 50s gently touching the side of the neck beside a warm glass of water on a bedside table... headline "빈칸일 때만 걸리는 목" sub "역류 신호일 수 있어요"` → 판독 35~40% PASS (미채택)
- **C(새벽침실)**: `Photorealistic scene: a Korean woman in her 50s lying in bed at dawn slightly propped up... headline "새벽에 목이 칼칼하다면.." sub "밤 역류의 이유"` → 판독 25%(권장 미달, 하한 통과, 미채택)

## 인포그래픽 6장 (개수 = 소제목 수 — 메인이 소제목 1 겸용)
1. **메인(소제목1)**: Title `"밥은 잘 먹는데 목만 답답하다면"` + 체크 카드 `"빈칸일 때만 걸리는 목 이물감", "새벽에 넘어오는 신물", "아침 목 칼칼함"` + 테이크웨이 `"인후두역류일 수 있어요"` + 푸터 `"정확한 진단은 병원 진료가 우선"` — v1 "밥온" FAIL → v2 PASS
2. **소제목2**: Title `"가슴은 멀쩡한 목 이물감"` + `"음식 넘길 땐 멀쩡", "빈칸일 때 이물감", "쉰 목소리", "만성기침", "인후두역류는 점막이 더 예민", "내시경 정상이어도 증상 가능"` PASS
3. **소제목3**: Title `"먹어도 재발하는 이유"` + 수치 카드 `"PPI 8주 치유율 85~96%", "약 중단 시 1년 내 재발 약 60%", "일반 제산제는 중화만", "우유는 2차 위산 자극", "장기 복용은 진료 상의"` PASS
4. **소제목4**: Title `"밤에 더 심해지는 이유"` + 단계 가이드 `"식사 후 3~4시간 눕지 않기", "취침 전 2시간 금식", "상체 전체 10~20cm 높이기", "머리만 높이는 건 효과 없음", "왼쪽으로 눕기"` PASS
5. **소제목5**: Title `"겨울에 조심할 식탁 위"` + 주의 리스트 `"기름진 국물·야식", "술과 담배", "커피·초콜릿·박하", "탄산·산성 음료", "과식·꽉 낀 옷", "체중 10% 감량 시 완화 사례"` PASS
6. **소제목6**: Title `"이럴 땐 내시경부터"` + 체크리스트 `"음식 삼키기 힘듦", "의도 없는 체중 감소", "빈혈·검은 변", "반복 구토", "50세 이후 첫 증상", "정확한 진단은 병원 진료가 우선"` PASS

## 게이트 체크리스트 결과
1. 글자 판독: 9/9 통과(v2 포함) — 깨진 음절·잘린 텍스트·워터마크 0
2. 크기: 전 장 비정방 버킷 반환(1159~1402px) → 배경색(인포 #F7F4EE·실사 가장자리 샘플) 패딩 1024 정사각화 완료
3. 개수: 소제목 6 = 인포 6 ✓ (메인 겸용 포함) + 실사 대표 1 = 7장
4. HTML `<img>`: 7개 (실사 1 + 소제목별 6) — 소제목 헤더 바로 다음 배치 ✓
