#!/usr/bin/env python3
"""[클로드] 공개 저장소 올리기 전 개인정보·비밀값 검사 — 효숲판 (2db4aa v04 + 297 v2: docs/ 전체 공개 금지)
원본: 우편함 초안 2db4aa_공개전_개인정보검사_시험판_v04.py (SHA-256 앞 43550017751aa0e9) — 바꾼 곳은 FORBID 한 줄뿐
v02 = 피트 v01 판정 '보완' P1~P4 반영:
  P1 git 명령이 하나라도 실패하면 '검사 실패'(종료 2) — 절대 통과로 끝나지 않음
  P2 마지막 결과만이 아니라 <기준>..HEAD 의 커밋 하나하나를 검사(중간에 넣었다 뺀 개인정보도 잡음)
  P3 공개 금지 폴더의 새 파일·수정·이름 변경·복사 모두 위반
  P4 메일은 모든 도메인 검사(허용: noreply·example 계열·허용메일.txt) · 자동 수집 폴더도 비밀값은 위반, 개인 메일은 경고(건수)
     · 그림 파일 중 관리자·캡처 이름이거나 docs/ 아래 새·수정 그림은 '사람 확인 필요' 위반(허용그림.txt 에 지문 등록 시 통과)
v03 = 피트 v02 판정 '보완' P6·P7 반영:
  P6 한글·공백·특수문자 파일 이름: git 경로 따옴표·8진수 변환을 끄고(core.quotepath=off) 파일 목록은 NUL(-z) 로 나눠 읽음
  P7 자동 수집 폴더의 메일도 '승인된 기관 메일'(기관메일.txt 주소 또는 기관도메인.txt 끝자리 — 기본 go.kr·or.kr·ac.kr·re.kr·es.kr·ms.kr·hs.kr·sc.kr·kg.kr)이 아니면 위반(검토 완료 전 차단)
v04 = 피트 v03 판정 '보완'(P7 승인 방식) 반영:
  자동 수집 폴더에서는 기관메일.txt 에 올린 주소(공개 근거를 확인한 기관 대표 메일)만 통과. noreply·example 예외와 기관 도메인 자동 허용은 쓰지 않음
  → 기관 도메인(go.kr 등) 메일은 '검토 후보'로 표시하고 위반(검토 완료 전 차단)
사용: python3 공개전_개인정보검사.py <기준>      결과: 0 통과 / 1 위반 / 2 검사 실패·입력 오류
한계: 이 도구 하나로 개인정보 노출이 없다고 보장하지 않음(그림 속 글자·자료 속 개인정보는 사람 확인)."""
import re, subprocess, sys, os, hashlib
def git(*a, binary=False):
    r = subprocess.run(["git", "-c", "core.quotepath=off", *a], capture_output=True)
    if r.returncode != 0:
        print(f"[검사 실패] git {' '.join(a[:3])} … → {r.stderr.decode(errors='ignore').strip()[:200]}")
        print("결과: 검사 실패 (통과 아님)"); sys.exit(2)
    return r.stdout if binary else r.stdout.decode("utf-8", errors="ignore")
if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
    print("사용: 공개전_개인정보검사.py <기준>"); print("결과: 검사 실패 (통과 아님)"); sys.exit(2)
base = sys.argv[1]
git("rev-parse", "--verify", "-q", base + "^{commit}")
here = os.path.dirname(os.path.abspath(__file__))
def load(n):
    p = os.path.join(here, n)
    return {l.strip().lower() for l in open(p, encoding="utf-8") if l.strip() and not l.startswith("#")} if os.path.exists(p) else set()
allow_mail, allow_img = load("허용메일.txt"), load("허용그림.txt")
inst_mail = load("기관메일.txt")
inst_dom = load("기관도메인.txt") or {"go.kr", "or.kr", "ac.kr", "re.kr", "es.kr", "ms.kr", "hs.kr", "sc.kr", "kg.kr"}
def is_inst(m):
    m = m.lower(); d = m.split("@", 1)[1]
    return any(d == x or d.endswith("." + x) for x in inst_dom)   # v04: 검토 후보 판별용(자동 허용 아님)
MAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
OKMAIL = re.compile(r"(^|[._+-])(noreply|no-reply)([._+-]|@)|@users\.noreply\.github\.com$|@(example\.(com|org|net)|test|invalid|localhost)$", re.I)
SECRET = re.compile(r"AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|gh[ousr]_[A-Za-z0-9]{30,}|github_pat_\w{20,}|sk-[A-Za-z0-9_-]{30,}|AIza[0-9A-Za-z_-]{35}|xox[abp]-[A-Za-z0-9-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
RRN = re.compile(r"\b\d{6}-[1-4]\d{6}\b")
FORBID = re.compile(r"^(test-results/|tests/results/|tests/report/|docs/)")   # 297 v2(피트 2db4aa v05 보완): 효숲 공개 저장소는 docs/ 전체가 공개 금지(내부 문서는 비공개 드라이브)
DATA = re.compile(r"^(data|review|backup|staging|logs|ops)/")
IMG = re.compile(r"\.(png|jpe?g|gif|webp|bmp|heic)$", re.I)
ADMINIMG = re.compile(r"(admin|관리자|capture|캡처|screenshot|스크린샷)", re.I)
mask = lambda m: (m[:3] + "***@" + m.split("@", 1)[1]) if "@" in m else m[:6] + "…"
bad, warn, data_mail = [], [], 0
commits = git("rev-list", "--reverse", f"{base}..HEAD").split()
for c in commits:
    h = c[:7]
    for e in sorted(set(git("show", "-s", "--format=%ae%n%ce", c).split())):
        if not OKMAIL.search(e) and e.lower() not in allow_mail:
            bad.append(f"① {h} 작성자 메일 {mask(e)}")
    toks = git("show", "--format=", "--name-status", "-z", "-M", "-C", c).split("\0")
    entries, i = [], 0
    while i < len(toks):
        t = toks[i]
        if not t: i += 1; continue
        st = t[:1]
        if st in "RC": entries.append((st, toks[i + 2])); i += 3
        else: entries.append((st, toks[i + 1])); i += 2
    for st, path in entries:
        if st == "D": continue
        if FORBID.match(path):
            bad.append(f"③ {h} 공개 금지 폴더 {('새 파일' if st=='A' else '수정' if st=='M' else '이름 변경' if st=='R' else '복사' if st=='C' else st)} {path}")
        if IMG.search(path) and (ADMINIMG.search(path) or path.startswith("docs/")):
            blob = git("show", f"{c}:{path}", binary=True)
            if hashlib.sha256(blob).hexdigest() not in allow_img:
                bad.append(f"④ {h} 그림 사람 확인 필요 {path} (확인 뒤 허용그림.txt 에 지문 등록)")
    cur = None
    for l in git("show", "--format=", "-U0", "--no-color", c).splitlines():
        if l.startswith("+++ "):
            x = l[4:].rstrip("\t")
            if x.startswith('"') and x.endswith('"'): x = x[1:-1].encode("latin-1", "backslashreplace").decode("unicode_escape").encode("latin-1").decode("utf-8", "replace")
            cur = x[2:] if x.startswith("b/") else x; continue
        if not l.startswith("+") or l.startswith("+++"): continue
        l = l[1:]   # 줄 앞 '+' 표시 떼기(메일 앞 글자로 붙어 읽히던 문제)
        isdata = bool(cur and DATA.match(cur))
        for m in SECRET.findall(l):
            bad.append(f"③ {h} {cur} 비밀값 형태 {mask(m)}")
        for m in MAIL.findall(l):
            if isdata:   # v04: 자동 수집 폴더는 기관메일.txt 승인만 인정(다른 예외보다 우선)
                if m.lower() in inst_mail: data_mail += 1
                elif is_inst(m): bad.append(f"② {h} {cur} 자동 수집 폴더 기관 도메인 메일 — 검토 후보(공개 근거 확인 뒤 기관메일.txt 등록) {mask(m)}")
                else: bad.append(f"② {h} {cur} 자동 수집 폴더 메일(승인 안 됨) {mask(m)}")
                continue
            if OKMAIL.search(m) or m.lower() in allow_mail: continue
            bad.append(f"② {h} {cur} 메일 {mask(m)}")
        if not isdata:
            for m in RRN.findall(l):
                (warn if (cur or "").startswith("tests/") else bad).append(f"④ {h} {cur} 주민번호 형태 {mask(m)}")
if data_mail: warn.append(f"자동 수집 폴더의 승인된 기관 메일 {data_mail}건(기관메일.txt)")
for b in dict.fromkeys(bad): print("[위반]", b)
for w in warn: print("[경고]", w)
print(f"검사 커밋 {len(commits)}개")
print(f"결과: {'통과' if not bad else '실패'} (위반 {len(set(bad))} · 경고 {len(warn)})")
sys.exit(1 if bad else 0)
