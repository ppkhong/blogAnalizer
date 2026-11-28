#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""발행 7건 registry 동기화 + post08 백업 + 전체 푸시"""
import json, re, urllib.request, shutil, datetime, os, subprocess, sys
from pathlib import Path

os.chdir(os.path.expanduser('~/workspace/blogHarness'))
today = datetime.date.today().isoformat()

PUBLISHED = [
 (224445436019, 'post01', '독감접종', '2026-10-18'),
 (224445540154, 'post03', '아토피', '2026-10-18'),
 (224445628952, 'post02', '뱃살·BMI', '2026-10-18'),
 (224445690999, 'post04', '일교차 건강관리', '2026-10-18'),
 (224445693135, 'post05', '수족냉증', '2026-10-18'),
 (224445696253, 'post06', '비염·천식', '2026-10-18'),
 (224446949249, 'post08', '대상포진·전염', today),
]

def fetch_title(logno):
    try:
        req = urllib.request.Request(
            f'https://blog.naver.com/PostView.naver?blogId=khnav0516&logNo={logno}',
            headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read().decode('utf-8', 'replace')
        m = re.search(r'<title>([^<]+)</title>', body)
        t = re.sub(r'\s*:\s*네이버 블로그\s*$', '', m.group(1)).strip() if m else ''
        return t or '제목 미확인'
    except Exception as e:
        print(f'fetch fail {logno}:', e)
        return '제목 미확인'

reg = Path('post_registry.md')
s = reg.read_text(encoding='utf-8') if reg.exists() else '# post_registry.md — 발행 이력 (시리즈 연속성 SSOT)\n'

header = '# post_registry.md — 발행 이력 (시리즈 연속성 SSOT)\n\n'
header += '| postNN | 제목 | 메인 키워드 | logNo | URL | 발행일 | 성과분석(D+7) | 비고 |\n'
header += '|--------|------|------------|-------|-----|--------|--------------|------|\n'

rows = []
for logno, pid, kw, d in PUBLISHED:
    title = fetch_title(logno)
    d7 = (datetime.date.fromisoformat(d) + datetime.timedelta(days=7)).isoformat()
    url = f'https://blog.naver.com/khnav0516/{logno}'
    note = '제작 출처: 사용자 직접' if pid == 'post02' else '하네스 제작'
    rows.append(f'| {pid} | {title} | {kw} | {logno} | {url} | {d} | {d7} | {note} |\n')
    print(pid, logno, title[:40])

body_start = s.find('## post01')
detail = s[body_start:] if body_start != -1 else ''
new_s = header + ''.join(rows) + '\n---\n\n' + detail

if '## post08' not in new_s:
    inp = json.loads(Path('input_post08.json').read_text(encoding='utf-8'))
    d7 = (datetime.date.today() + datetime.timedelta(days=7)).isoformat()
    new_s += f'\n\n---\n\n## post08 — 대상포진·전염 ({today} 발행, 텔레그램 패키지 기반 사용자 직접 발행)\n\n'
    new_s += '| 항목 | 값 |\n|------|-----|\n'
    new_s += f"| 제목 | {inp['title']} |\n"
    new_s += '| URL | https://blog.naver.com/khnav0516/224446949249 |\n'
    new_s += '| 주제 프로필 | 건강 정보 (기본 주제 규칙 첫 적용) |\n'
    new_s += '| 리서치 | F목록 25개·출처 14개·인지도 등급 B |\n'
    new_s += '| 제목 | 45개 생성 → 22번 선택 |\n'
    new_s += '| 원고 | A안 1,248자 / B안 1,341자(공백 제외, 동일 말투) → B안 선택 |\n'
    new_s += '| 검수 | REWRITE 2항목 → 루프 1회 → PASS |\n'
    new_s += '| 이미지 | 인포그래픽 6 + 실사 5 (둘다 전달 — 사용자 선택 삽입) |\n'
    new_s += '| 전달 | 텔레그램 발행 패키지 21건 ✓ |\n'
    new_s += f'| 발행일 | {today} |\n| 성과 분석 | **D+7 = {d7}** |\n'
reg.write_text(new_s, encoding='utf-8')
print('post_registry.md 갱신 완료')

url08 = 'https://blog.naver.com/khnav0516/224446949249'
area = Path('posts/health/post08')
(area / 'ai').mkdir(parents=True, exist_ok=True)
(area / 'published').mkdir(parents=True, exist_ok=True)
if Path('input_post08.json').exists():
    shutil.copy('input_post08.json', area / 'ai/input_post08.json')
src_pub = Path('_workspace/post08/04_publish')
if src_pub.exists():
    if (src_pub / 'image_prompts.md').exists():
        shutil.copy(src_pub / 'image_prompts.md', area / 'ai/image_prompts.md')
    for f in sorted(src_pub.glob('*.png')):
        shutil.copy(f, area / 'ai/' / f.name)
src_comp = Path('_workspace/post08/02_composition')
if src_comp.exists():
    for f in sorted(src_comp.glob('draft_*.md')):
        shutil.copy(f, area / 'ai/' / f.name)
n_img = len(sorted((area / 'ai').glob('*.png')))
try:
    inp = json.loads(Path('input_post08.json').read_text(encoding='utf-8'))
    title = inp['title']; tags = ' '.join(inp['tags'])
except Exception:
    title = '대상포진 전염'; tags = '대상포진'
d7 = (datetime.date.today() + datetime.timedelta(days=7)).isoformat()
(area / 'README.md').write_text(
    f'# post08 — 대상포진·전염\n\n| 항목 | 값 |\n|------|-----|\n'
    f'| 제목 | {title} |\n| 발행 URL | {url08} |\n| 발행일 | {today} |\n'
    f'| 주제영역 | health (건강) |\n| 메인 키워드 | 대상포진 |\n| 태그 | {tags} |\n'
    f'| 원고 | B안 선택 (A/B 동일 말투) — 1,341자(공백 제외) |\n'
    f'| 이미지 | 인포그래픽 6 + 실사 5 |\n| 성과 분석 | D+7 = {d7} |\n'
    f'| 폴더 | ai/ = AI 생성물 · published/ = 발행 기록 |\n', encoding='utf-8')
(area / 'published/publish_record.md').write_text(
    f'- 발행 URL: {url08}\n- 발행일: {today}\n- 발행 방식: 사용자 직접(텔레그램 패키지 21건 기반)\n- 성과 분석: {d7}\n', encoding='utf-8')
print(f'posts/health/post08 구성 — 이미지 {n_img}장')

subprocess.run(['git', 'add', '-A'], check=True)
subprocess.run(['git', 'commit', '-q', '-m', 'post_registry 7 published posts + post08 ai/published backup + login/browser fixes'], check=True)
subprocess.run(['git', 'push', '-q'], check=True)
print('PUSHED —', subprocess.run(['git', 'log', '--oneline', '-1'], capture_output=True, text=True).stdout.strip())
