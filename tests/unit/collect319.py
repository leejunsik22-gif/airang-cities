"""319: 혜택(benefits.py)·병원(hospitals.py) 수집 안정화 — 가짜 서버·가짜 시계만 씀(키·인터넷·공공데이터포털 호출 0).
실행: python3 tests/unit/collect319.py     (저장소 맨 위에서, 약 10초)
A) netguard: 연결 장애 판정 · 연속 3번이면 미시도 · 빠른 확인 · 시간 예산 · 결과 코드
B) hospitals.py 한 구: 정상 / 전부 시간 초과(종료 3·호출 수·시간 제한·직전 파일 보존) / 약국만 장애(성공·일부 지난번) /
   빠른 확인(첫 요청 장애면 바로 멈춤) / 시간 예산(종료 4) / 한 번 장애 뒤 회복(포기 안 함)
C) benefits.py 한 구: 정상 / 전부 시간 초과(저장 안 함·종료 3) / 예전 버그 — 나라 혜택 '빌림' + 구 혜택 '지난번'이면 오늘 날짜로 저장되던 것 → 저장 안 함
D) hospitals.yml 수집 단계(셸)를 가짜 수집기로 실행: 연결 장애면 60초 뒤 한 번만 더 · 회복 · 자료 부족은 다시 안 함 · 혜택 장애 → 병원 빠른 확인
E) tools/monitor.py(오프라인 fixtures): 구별 결과 파일에 실패가 있으면 '장애 P2'(설명 맨 앞에 결과), 성공이면 없음(→ 복구 완료 자동 기록)"""
import hashlib, io, json, os, re, shutil, subprocess, sys, tempfile, urllib.error
from datetime import datetime, timedelta, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
os.environ["CITY"] = "유성"
for k in ("COLLECT_BUDGET_S", "COLLECT_REQ_TIMEOUT", "COLLECT_STREAK", "COLLECT_QUICK", "COLLECT_TRIES", "COLLECT_FOLDER"):
    os.environ.pop(k, None)
fails = []
def chk(ok, m): print(("통과 | " if ok else "실패 | ") + m); ok or fails.append(m)
def fp(path): return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16] if os.path.exists(path) else "없음"

import netguard as ng

# ---------------- A) netguard ----------------
chk(ng.conn_error(urllib.error.URLError(TimeoutError("timed out"))) and ng.conn_error(TimeoutError()) and ng.conn_error(ConnectionResetError()),
    "A 시간 초과·연결 끊김 = 연결 장애")
chk(not ng.conn_error(urllib.error.HTTPError("u", 403, "x", {}, None)) and not ng.conn_error(urllib.error.HTTPError("u", 500, "x", {}, None)) and not ng.conn_error(ValueError()),
    "A HTTP 403·500·해석 오류 = 연결 장애 아님(서버가 대답함)")
clk = {"t": 0.0}
g = ng.Guard(budget_s=100, req_timeout=20, streak=3, quick=False, clock=lambda: clk["t"])
for _ in range(3):
    g.begin(); g.done(TimeoutError())
try:
    g.begin(); chk(False, "A 연속 3번 연결 장애 뒤 미시도여야 함")
except ng.Skip as e:
    chk("미시도" in str(e) and g.skipped == 1, f"A 연결 장애 3번 연속 → 남은 요청 미시도: {e}")
chk(g.verdict(False)[2] == 3, "A 결과 = 수집 실패(서버 연결 장애), 종료 코드 3")
g = ng.Guard(budget_s=100, streak=3, quick=False, clock=lambda: clk["t"])
g.begin(); g.done(TimeoutError()); g.begin(); g.done(TimeoutError()); g.begin(); g.done()
g.begin(); g.done(TimeoutError()); g.begin(); g.done(TimeoutError())
try:
    g.begin(); chk(True, "A 장애 2번 → 성공 → 장애 2번: 연속이 끊겨 계속 시도(한 번 실패로 포기 안 함)")
except ng.Skip:
    chk(False, "A 연속이 끊겼는데 멈춤")
gq = ng.Guard(budget_s=100, streak=3, quick=True, clock=lambda: clk["t"])
gq.begin(); gq.done(TimeoutError())
try:
    gq.begin(); chk(False, "A 빠른 확인: 첫 요청 장애면 바로 멈춰야 함")
except ng.Skip:
    chk(gq.calls == 1, "A 빠른 확인: 첫 요청이 연결 장애면 1번만 하고 멈춤")
gq2 = ng.Guard(budget_s=100, streak=3, quick=True, clock=lambda: clk["t"])
gq2.begin(); gq2.done(); gq2.begin(); gq2.done(TimeoutError()); gq2.begin(); gq2.done(TimeoutError()); gq2.begin()
chk(gq2.calls == 4, "A 빠른 확인: 첫 요청이 되면 평소처럼 3번 연속까지 기다림")
clk["t"] = 0.0
gb = ng.Guard(budget_s=30, req_timeout=20, streak=9, quick=False, clock=lambda: clk["t"])
t1 = gb.begin(); clk["t"] += 20; gb.done(TimeoutError()); t2 = gb.begin()
chk(t1 == 20 and t2 == 10, f"A 요청 제한 시간은 남은 예산을 넘지 않음({t1}초 → {t2}초)")
clk["t"] += 8
try:
    gb.begin(); chk(False, "A 예산 소진이면 새 요청 안 함")
except ng.Skip:
    chk(gb.budget_hit and gb.verdict(False)[2] == 4, "A 예산 소진 → 미시도, 종료 코드 4")
os.environ["COLLECT_BUDGET_S"] = "77"; os.environ["COLLECT_REQ_TIMEOUT"] = "9"
ge = ng.Guard(budget_s=300, req_timeout=20)
chk(ge.budget == 77 and ge.req_timeout == 9, "A 워크플로 환경값(COLLECT_BUDGET_S·COLLECT_REQ_TIMEOUT)이 기본값보다 우선")
del os.environ["COLLECT_BUDGET_S"], os.environ["COLLECT_REQ_TIMEOUT"]

# ---------------- 가짜 서버 ----------------
def xml(items, total=None):
    body = "".join("<item>" + "".join(f"<{k}>{v}</{k}>" for k, v in it.items()) + "</item>" for it in items)
    return f"<response><header><resultCode>00</resultCode></header><body><items>{body}</items><totalCount>{len(items) if total is None else total}</totalCount></body></response>"
CLINICS = [{"hpid": f"A{i:03d}", "dutyName": f"가상{i}내과의원", "dutyDivNam": "의원", "dutyAddr": f"대전광역시 유성구 가상로 {i}",
            "dutyTel1": f"042-000-1{i:03d}", "wgs84Lat": "36.36", "wgs84Lon": "127.35", "dutyTime1s": "0900", "dutyTime1c": "1800", "dutyEryn": "2"} for i in range(12)]
CLINICS.append({"hpid": "H001", "dutyName": "가상종합병원", "dutyDivNam": "종합병원", "dutyAddr": "대전광역시 유성구 가상로 99", "dutyTel1": "042-000-9999",
                "dutyTel3": "042-000-9119", "wgs84Lat": "36.36", "wgs84Lon": "127.35", "dutyEryn": "1", "dutyEmclsName": "지역응급의료기관"})
ER = [{"hpid": "H001", "dutyName": "가상종합병원", "dutyAddr": "대전광역시 유성구 가상로 99", "dutyTel3": "042-000-9119", "dutyEmclsName": "지역응급의료기관", "wgs84Lat": "36.36", "wgs84Lon": "127.35"}]
PH = [{"hpid": f"P{i}", "dutyName": f"가상약국{i}", "dutyAddr": f"대전광역시 유성구 약국로 {i}", "dutyTel1": f"042-111-2{i:03d}", "wgs84Lat": "36.36", "wgs84Lon": "127.35"} for i in range(4)]
def nat_xml(n=15):
    its = [{"servId": f"WLF9{i:04d}", "servNm": f"가상 아동 출산 지원 {i}", "servDgst": "아이 출산 가정 지원", "lifeArray": "임신 · 출산", "trgterIndvdlArray": "다자녀"} for i in range(n)]
    return "<wantedList><totalCount>%d</totalCount>" % n + "".join("<servList>" + "".join(f"<{k}>{v}</{k}>" for k, v in it.items()) + "</servList>" for it in its) + "</wantedList>"
def loc_xml(n=12):
    its = [{"servId": f"LOC9{i:04d}", "servNm": f"가상 유성구 아동 돌봄 {i}", "servDgst": "아동 돌봄", "lifeNmArray": "아동", "sggNm": "유성구", "ctpvNm": "대전광역시"} for i in range(n)]
    return "<wantedList><totalCount>%d</totalCount>" % n + "".join("<servList>" + "".join(f"<{k}>{v}</{k}>" for k, v in it.items()) + "</servList>" for it in its) + "</wantedList>"

class _Res(io.BytesIO):
    def __init__(self, t): super().__init__(t.encode())
    def __enter__(self): return self
    def __exit__(self, *a): return False
class FakeOpener:
    """mode(url, n) → 'ok' | 'timeout' | 'http500'. 시간 초과면 가짜 시계를 제한 시간만큼 넘긴다."""
    def __init__(self, mode, clock): self.mode, self.clock, self.n, self.seen = mode, clock, 0, []
    def open(self, req, timeout=None):
        url = req.full_url; self.n += 1; self.seen.append((url.split("?")[0].rsplit("/", 1)[-1], timeout))
        m = self.mode(url, self.n)
        if m == "timeout":
            self.clock["t"] += timeout or 0; raise urllib.error.URLError(TimeoutError("timed out"))
        if m == "http500":
            raise urllib.error.HTTPError(url.split("?")[0], 500, "err", {}, None)
        self.clock["t"] += 0.5
        if "getHsptlMdcncListInfoInqire" in url: return _Res(xml(CLINICS if "QD=" not in url else CLINICS[:3]))
        if "getEgytListInfoInqire" in url: return _Res(xml(ER))
        if "getParmacyListInfoInqire" in url: return _Res(xml(PH))
        if "NationalWelfarelist" in url: return _Res(nat_xml())
        if "LcgvWelfarelist" in url: return _Res(loc_xml(12 if "sggNm=" in url else 0))
        if "LcgvWelfaredetailed" in url: return _Res("<wantedDtl><servId>x</servId></wantedDtl>")
        return _Res("<response><header><resultCode>00</resultCode></header><body><items></items><totalCount>0</totalCount></body></response>")

WORK = tempfile.mkdtemp(prefix="c319_")
os.chdir(WORK); os.makedirs("output"); os.makedirs("data/daedeok")
import hospitals as H, benefits as B
clock = {"t": 0.0}
for mod in (H, B):
    mod.time.sleep = lambda s: clock.__setitem__("t", clock["t"] + s)   # 같은 time 모듈 — 가짜 잠
def run(mod, mode, fname, quick=False, budget=None, prev=None):
    clock["t"] = 0.0
    if prev is not None:
        open(f"output/{fname}", "w", encoding="utf-8").write(prev)
    elif os.path.exists(f"output/{fname}"):
        os.remove(f"output/{fname}")
    mod.KEY = "test-not-a-key"; mod.FOLDER = "yuseong"
    os.environ["COLLECT_QUICK"] = "1" if quick else "0"            # main() 이 실행마다 새 지킴이를 만들며 환경값을 읽음(워크플로와 같은 길)
    if budget: os.environ["COLLECT_BUDGET_S"] = str(budget)
    else: os.environ.pop("COLLECT_BUDGET_S", None)
    mod.GUARD = ng.Guard(clock=lambda: clock["t"])                     # 가짜 시계만 넘겨 줌
    op = FakeOpener(mode, clock); mod._NO_REDIRECT = op
    if os.path.exists("logs/collect_yuseong.json"): os.remove("logs/collect_yuseong.json")
    code = 0
    try:
        mod.main()
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    os.environ.pop("COLLECT_QUICK", None); os.environ.pop("COLLECT_BUDGET_S", None)
    rec = json.load(open("logs/collect_yuseong.json", encoding="utf-8")) if os.path.exists("logs/collect_yuseong.json") else {}
    return code, op, rec.get("hospitals" if mod is H else "benefits", {})

# ---------------- B) hospitals.py ----------------
code, op, r = run(H, lambda u, n: "ok", "hospitals.json")
out = json.load(open("output/hospitals.json", encoding="utf-8")) if os.path.exists("output/hospitals.json") else {}
chk(code == 0 and r.get("result") == "성공" and len(out.get("clinics", [])) == 12 and len(out.get("er", [])) == 1 and len(out.get("pharm", [])) == 4,
    f"B 정상: 저장·결과 성공 (의원 {len(out.get('clinics', []))}·응급 {len(out.get('er', []))}·약국 {len(out.get('pharm', []))}, 호출 {op.n})")
chk(all(t == 20 for _, t in op.seen), "B 요청 제한 시간 20초(예전 60초)")
PREV = '{"city":"유성","updated":"2026-12-20 23:00","src":{"nmc":true},"clinics":[],"hospitals":[],"er":[],"pharm":[{"n":"옛약국"}]}'
code, op, r = run(H, lambda u, n: "timeout", "hospitals.json", prev=PREV)
chk(code == 3 and r.get("result") == "수집 실패" and "연결 장애" in r.get("reason", ""), f"B 전부 시간 초과: 종료 3 · {r.get('result')}({r.get('reason')})")
chk(op.n <= 3 and clock["t"] <= 80, f"B 전부 시간 초과: 실제 요청 {op.n}번 · 가짜 시간 {clock['t']:.0f}초 (예전: 요청 3번×60초 × 병원·진료과 8·응급·약국 ≈ 16분)")
chk(open("output/hospitals.json", encoding="utf-8").read() == PREV, "B 실패하면 출력 파일을 새로 쓰지 않음 → 직전 공개본 유지(지문 같음)")
chk(r.get("skipped", 0) >= 2, f"B 남은 요청(응급·약국 — 진료과는 병·의원 목록이 있어야 부름)은 '미시도'로 셈: {r.get('skipped')}번")
code, op, r = run(H, lambda u, n: "timeout" if "Parmacy" in u else "ok", "hospitals.json", prev=PREV)
out = json.load(open("output/hospitals.json", encoding="utf-8"))
chk(code == 0 and r.get("result") == "성공" and "pharm" in r.get("reason", "") and out["pharm"] == [{"n": "옛약국"}],
    f"B 약국만 장애: 저장·성공, 약국은 지난번 것 유지 · 이유 '{r.get('reason')}'")
code, op, r = run(H, lambda u, n: "timeout", "hospitals.json", quick=True, prev=PREV)
chk(code == 3 and op.n == 1, f"B 빠른 확인(앞 수집기가 연결 장애를 봄): 첫 요청 장애면 1번만 하고 멈춤 — 요청 {op.n}번")
code, op, r = run(H, lambda u, n: "timeout" if n in (2, 3) else "ok", "hospitals.json", quick=True, prev=PREV)
chk(code == 0 and r.get("result") == "성공" and r.get("conn_fail") == 2, f"B 빠른 확인이라도 첫 요청이 되면 평소대로(뒤 장애 2번도 견딤) → 성공 (요청 {op.n}번)")
code, op, r = run(H, lambda u, n: "timeout" if n <= 2 else "ok", "hospitals.json", prev=PREV)
chk(code == 0 and r.get("conn_fail") == 2 and r.get("result") == "성공", f"B 장애 2번 뒤 회복: 포기하지 않고 받음(연결 장애 {r.get('conn_fail')}번 · 성공)")
code, op, r = run(H, lambda u, n: "timeout", "hospitals.json", budget=15, prev=PREV)
chk(code == 4 and r.get("result") == "미시도" and op.n <= 1, f"B 시간 예산 15초: 종료 4 · {r.get('result')}({r.get('reason')}) · 요청 {op.n}번")
code, op, r = run(H, lambda u, n: "http500", "hospitals.json", prev=PREV)
chk(code == 2 and r.get("reason", "").startswith("자료 부족"), f"B HTTP 500 만: 종료 2(연결 장애 아님 → 워크플로가 다시 안 함) · {r.get('reason')}")

# ---------------- C) benefits.py ----------------
code, op, r = run(B, lambda u, n: "ok", "benefits.json")
bo = json.load(open("output/benefits.json", encoding="utf-8")) if os.path.exists("output/benefits.json") else {}
chk(code == 0 and r.get("result") == "성공" and bo.get("src", {}).get("nat") is True and len(bo.get("items", [])) >= 20,
    f"C 정상: 저장·성공 (항목 {len(bo.get('items', []))} · src {bo.get('src')})")
OLDB = json.dumps({"city": "유성", "updated": "2026-12-20 20:00", "src": {"nat": True, "local": 5},
                   "items": [{"id": f"L{i}", "n": f"옛 구 사업 {i}", "scope": "local"} for i in range(11)] + [{"id": "N1", "n": "옛 나라 사업", "scope": "nat"}]}, ensure_ascii=False)
code, op, r = run(B, lambda u, n: "timeout", "benefits.json", prev=OLDB)
chk(code == 3 and r.get("result") == "수집 실패" and open("output/benefits.json", encoding="utf-8").read() == OLDB,
    f"C 전부 시간 초과: 저장 안 함(직전 파일 그대로)·종료 3 · 요청 {op.n}번 · 가짜 {clock['t']:.0f}초")
json.dump({"city": "대덕", "updated": datetime.now().strftime("%Y-%m-%d %H:%M"), "src": {"nat": True}, "items": [{"id": "NB", "n": "빌린 나라 사업", "scope": "nat"}]},
          open("data/daedeok/benefits.json", "w", encoding="utf-8"), ensure_ascii=False)
code, op, r = run(B, lambda u, n: "timeout", "benefits.json", prev=OLDB)
chk(code == 3 and open("output/benefits.json", encoding="utf-8").read() == OLDB,
    "C 예전 버그 막음: 나라 혜택 '다른 구에서 빌림' + 구 혜택 '지난번' 이면 예전엔 오늘 날짜로 저장(검문 '오늘 갱신' 통과) → 이제 저장 안 함")
code, op, r = run(B, lambda u, n: "timeout" if "Lcgv" in u else "ok", "benefits.json", prev=OLDB)
bo = json.load(open("output/benefits.json", encoding="utf-8"))
chk(code == 0 and r.get("result") == "성공" and "local=prev" in r.get("reason", "") and bo["src"]["local"] == "prev",
    f"C 나라 혜택만 새로 받음: 저장(나라 혜택은 오늘 자료)·이유 '{r.get('reason')}'")

# ---------------- D) hospitals.yml 수집 단계(셸) ----------------
import yaml
wf = yaml.safe_load(open(os.path.join(ROOT, ".github", "workflows", "hospitals.yml"), encoding="utf-8"))
job = wf["jobs"]["hospitals"]
chk(job.get("timeout-minutes") == 20, "D 작업 제한 20분(스스로 약 16분 안에 끝냄)")
step = next(s["run"] for s in job["steps"] if "run" in s and "hospitals.py" in s["run"])
D = tempfile.mkdtemp(prefix="c319d_")
STUB = r'''import json, os, sys
kind = "benefits" if "benefits" in sys.argv[0] else "hospitals"
seq = os.environ.get("PLAN_" + kind.upper(), "0").split(",")
cnt_f = f"cnt_{kind}"; n = int(open(cnt_f).read()) if os.path.exists(cnt_f) else 0
open(cnt_f, "w").write(str(n + 1))
code = int(seq[min(n, len(seq) - 1)])
open("quick_" + kind, "a").write(os.environ.get("COLLECT_QUICK", "-") + "/" + os.environ.get("COLLECT_BUDGET_S", "-") + "\n")
os.makedirs("logs", exist_ok=True)
p = "logs/collect_" + os.environ["COLLECT_FOLDER"] + ".json"
d = json.load(open(p)) if os.path.exists(p) else {}
d[kind] = {"result": "성공" if code == 0 else ("미시도" if code == 4 else "수집 실패"), "reason": str(code)}
json.dump(d, open(p, "w"), ensure_ascii=False)
print(kind, "가짜 종료", code); sys.exit(code)
'''
def shell(pb, ph):
    w = tempfile.mkdtemp(dir=D); os.makedirs(f"{w}/data/yuseong")
    for f in ("benefits.py", "hospitals.py"): open(f"{w}/{f}", "w").write(STUB)
    src = step.replace("${{ matrix.d }}", "yuseong").replace("sleep 60", "echo 잠깐쉼")
    p = subprocess.run(["bash", "-e", "-c", src], cwd=w, capture_output=True, text=True, timeout=60,
                       env={**os.environ, "PLAN_BENEFITS": pb, "PLAN_HOSPITALS": ph})
    n = int(open(f"{w}/cnt_hospitals").read()) if os.path.exists(f"{w}/cnt_hospitals") else 0
    q = open(f"{w}/quick_hospitals").read().split() if os.path.exists(f"{w}/quick_hospitals") else []
    return p.returncode, n, q, p.stdout + p.stderr
rc, n, q, lg = shell("0", "3,3")
chk(rc == 3 and n == 2 and "잠깐쉼" in lg, f"D 병원 연결 장애 → 60초 쉬고 한 번만 더 → 또 장애면 종료 3 (병원 실행 {n}번, 무한 반복 없음)")
rc, n, q, lg = shell("0", "3,0")
chk(rc == 0 and n == 2 and q == ["0/420", "0/240"], f"D 두 번째에 회복 → 성공(종료 0), 두 번째는 예산 240초 · 실행 설정 {q}")
rc, n, q, lg = shell("0", "2")
chk(rc == 2 and n == 1, "D 자료 부족(2)은 다시 안 함 → 종료 2")
rc, n, q, lg = shell("3", "0")
chk(rc == 0 and q and q[0] == "1/420", f"D 혜택이 연결 장애(3)면 병원은 빠른 확인으로 시작(COLLECT_QUICK=1) · {q}")
rc, n, q, lg = shell("2", "0")
chk(rc == 0 and q and q[0] == "0/420", "D 혜택 실패가 연결 장애가 아니면 병원은 평소대로")
chk("구별 결과:" in lg, "D 작업 기록에 구별 결과 한 줄")

# ---------------- E) monitor ----------------
API, RAW = "https://api.github.com", "https://raw.githubusercontent.com"
CR, SR = "leejunsik22-gif/airang-cities", "leejunsik22-gif/airang-stats"
def monitor(col):
    fx = {f"{API}/repos/{CR}": {"body": json.dumps({"default_branch": "main"})},
          f"{API}/repos/{CR}/actions/runs?per_page=60": {"body": json.dumps({"workflow_runs": []})},
          f"{API}/repos/{SR}/actions/runs?per_page=60": {"body": json.dumps({"workflow_runs": []})},
          f"{RAW}/{CR}/main/logs/collect_yuseong.json": {"body": json.dumps(col, ensure_ascii=False)}}
    fx_dir = tempfile.mkdtemp(dir=D); fp_ = os.path.join(fx_dir, "fx.json"); json.dump(fx, open(fp_, "w", encoding="utf-8"), ensure_ascii=False)
    out = os.path.join(fx_dir, "m.json"); lg = os.path.join(fx_dir, "l.json")
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "monitor.py"), "--out", out, "--log", lg, "--fixtures", fp_], capture_output=True, text=True, timeout=120, cwd=ROOT)
    m = json.load(open(out, encoding="utf-8"))
    return [i for i in m["incidents"] if i["kind"] == "collect_result"]
inc = monitor({"folder": "yuseong", "run_at": "2027-01-02 04:55", "hospitals": {"result": "수집 실패", "reason": "서버 연결 장애(시간 초과·연결 끊김)"},
               "benefits": {"result": "성공", "reason": ""}})
chk(len(inc) == 1 and inc[0]["city"] == "yuseong" and inc[0]["state"] == "장애" and inc[0]["severity"] == "P2", f"E 병원 수집 실패 → 감시 '장애 P2' 1건: {inc[0]['title'] if inc else '없음'}")
chk(bool(inc) and inc[0]["detail"].startswith("병원 수집 실패(서버 연결 장애") and "직전 공개본 유지" in inc[0]["detail"], f"E 설명 맨 앞에 결과: {inc[0]['detail'][:120] if inc else ''}")
inc = monitor({"folder": "yuseong", "hospitals": {"result": "성공"}, "benefits": {"result": "성공"}})
chk(not inc, "E 다음 수집이 성공하면 항목 없음 → 직전 집계와 비교해 '복구 완료' 자동 기록")
inc = monitor({"bad": 1})
chk(not inc, "E 결과 파일 형식이 달라도 감시는 멈추지 않음")

os.chdir(ROOT)
for t in (WORK, D): shutil.rmtree(t, ignore_errors=True)
print("합계: 실패", len(fails)); sys.exit(1 if fails else 0)
