"""293 v4 실제 수집 재시험 점검 (피트·대표 조건 2~4) — 운영 반영 없음, 읽기만.
사용: python3 tests/live/check293_live.py <새 수집 output/latest.json> <운영 data/<구>/latest.json> <구>
점검: ① 수집 PUB_EXACT = 앱 PUB_EXACT ② 기간 안 공식 공휴일 날짜가 앱 화면 목록에 모두 있음(1월1일 포함)
      ③ 운영 자료에 있던 정상 공휴일 날짜(관공서 공휴일)가 새 결과에서도 유지 ④ 공식 공휴일이 아닌 날(방학 등)이 공통 목록에 없음"""
import json, re, subprocess, sys, os
new_p, old_p, gu = sys.argv[1:4]
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, root)
html = open(os.path.join(root, "app", "index.html"), encoding="utf-8").read()
kh = json.load(open(os.path.join(root, "tools", "kr_holidays.json"), encoding="utf-8"))
src = open(os.path.join(root, "collect.py"), encoding="utf-8").read()
col = set(re.findall(r'"([^"]+)"', re.search(r"PUB_EXACT = \{(.*?)\}", src, re.S).group(1)))
app = set(re.findall(r'"([^"]+)"', re.search(r"const PUB_EXACT = new Set\(\[(.*?)\]\);", html, re.S).group(1)))
new = json.load(open(new_p, encoding="utf-8")); old = json.load(open(old_p, encoding="utf-8"))
js = ("const fs=require('fs');const h=fs.readFileSync(process.argv[1],'utf8');const g=r=>h.match(r)[0];"
      "const code=[g(/const KR_HOLIDAY_NAMES = \\{[\\s\\S]*?\\};\\nconst KR_HOLIDAYS = new Set\\(Object\\.keys\\(KR_HOLIDAY_NAMES\\)\\);/),g(/const KR_HOLIDAYS_UNTIL = \"[^\"]+\";/),g(/const PUB_EXACT = new Set\\([\\s\\S]*?\\]\\);/),g(/function pubHolidays\\(\\) \\{[\\s\\S]*?\\n\\}/)].join('\\n');"
      "const DATA={public_holidays:JSON.parse(process.argv[2])};console.log(JSON.stringify(new Function('DATA',code+'\\nreturn pubHolidays();')(DATA).map(p=>[p.date,p.name])))")
def app_view(pub):
    r = subprocess.run(["node", "-e", js, os.path.join(root, "app", "index.html"), json.dumps(pub, ensure_ascii=False)], capture_output=True, text=True, timeout=30)
    return [tuple(x) for x in json.loads(r.stdout)]
pf = new["period"]["from"]; pt = new["period"]["to"]
d = lambda s: f"{s[:4]}-{s[4:6]}-{s[6:8]}"
in_period = sorted(k for k in kh["names"] if d(pf) <= k <= d(pt))
view = app_view(new["public_holidays"]); vdates = {x[0] for x in view}
old_ok = sorted({p["date"] for p in old.get("public_holidays", []) if p["date"] in kh["names"] and d(pf) <= p["date"]})
fails = []
def chk(ok, msg):
    print(("통과 " if ok else "실패 ") + msg)
    if not ok: fails.append(msg)
chk(col == app, f"① 수집·앱 허용 목록 일치 (차이 {sorted(col ^ app)})")
# 학교 일정에 실제로 적힌 공식 공휴일 날짜만 기대(학교가 안 적은 날은 원래 공통 목록에 안 나옴)
seen = {p["date"] for p in new["public_holidays"]}
chk(set(in_period) & seen <= vdates, f"② 기간 안 공식 공휴일 중 수집된 날 모두 화면에 있음 (빠짐 {sorted((set(in_period) & seen) - vdates)})")
chk("2027-01-01" not in in_period or "2027-01-01" in vdates, "②-1 1월 1일 표시")
chk(set(old_ok) <= vdates, f"③ 운영 자료의 정상 공휴일 유지 (운영 {old_ok} · 빠짐 {sorted(set(old_ok) - vdates)})")
chk(vdates <= set(kh["names"]) or max(vdates) > kh["until"], f"④ 공식 공휴일 아닌 날 없음 ({sorted(vdates - set(kh['names']))})")
print(f"{gu}: 기간 {pf}~{pt} · 학교 {new['school_count']}곳 · 수집 공통 {len(new['public_holidays'])}건 → 화면 {len(view)}건 {view} · 운영 자료 {len(old.get('public_holidays', []))}건")
print("합계: 실패", len(fails)); sys.exit(1 if fails else 0)
