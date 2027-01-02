"""318: 날씨 수집 안정화 — 기상청 서버 연결 장애(시간 초과) 대응. 가짜 서버만 씀(키·인터넷·기상청 호출 0).
실행: python3 tests/unit/weather318.py     (저장소 맨 위에서, 약 1~2분)
A) weather.py 한 구: 시간 초과 → 종료 코드 3·호출 수 제한 / 빠른 확인 1번 / 시간 예산 / 정상 / HTTP 500(자료 부족)
B) tools/weather_run.sh 5개 구(저장소 임시 사본): ① 전부 장애 ② 일부 구만 장애 ③ 회복 ④ 시간 예산 ⑤ 섞인 장애(무조건 건너뛰지 않음)
   — 구별 결과(logs/weather_run.json)·직전 자료 보존(data/·review/ 날씨 파일 지문)·실패 구 목록
C) tools/monitor.py: 마지막 날씨 실행 실패 + B① 결과 → 장애 P1 설명에 구별 결과가 붙는지(관리자 화면은 incidents 의 title·detail 을 그대로 보여 줌)"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, time
from datetime import datetime, timedelta, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
os.environ.setdefault("CITY", "유성")
KST = timezone(timedelta(hours=9))
fails = []
def chk(ok, m): print(("통과 | " if ok else "실패 | ") + m); ok or fails.append(m)

FAKE_SRC = r'''
import io, json, os, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
KST = timezone(timedelta(hours=9))
def _today(): return datetime.now(KST).strftime("%Y%m%d")
def fcst_body():
    T = _today(); hrs = ["%02d00" % h for h in range(0, 24)]
    rows = [{"fcstDate": T, "fcstTime": h, "category": c, "fcstValue": v} for h in hrs for c, v in (("SKY", "3"), ("POP", "20"), ("PTY", "0"), ("TMP", "2"))]
    rows += [{"fcstDate": T, "fcstTime": "0600", "category": "TMN", "fcstValue": "-3.0"}, {"fcstDate": T, "fcstTime": "1500", "category": "TMX", "fcstValue": "6.0"}]
    return {"response": {"header": {"resultCode": "00"}, "body": {"items": {"item": rows}}}}
EMPTY = {"response": {"header": {"resultCode": "00"}, "body": {"items": []}}}
class _Res(io.BytesIO):
    def __init__(self, url, data): super().__init__(json.dumps(data).encode()); self._u = url
    def geturl(self): return self._u
    def __enter__(self): return self
    def __exit__(self, *a): return False
class FakeOpener:
    def __init__(self, mode_fn): self.mode_fn = mode_fn
    def open(self, req, timeout=None):
        url = req.full_url if hasattr(req, "full_url") else req
        m = self.mode_fn()
        if m == "timeout": raise urllib.error.URLError(TimeoutError("timed out"))
        if m == "http500": raise urllib.error.HTTPError(url.split("?")[0], 500, "err", {}, None)
        return _Res(url, fcst_body() if "getVilageFcst" in url else EMPTY)
def plan_mode():
    plan = dict(p.split("=") for p in os.environ.get("WX_FAKE_PLAN", "").split(",") if "=" in p)
    return plan.get(os.environ.get("CITY", ""), "ok")
'''

# ---------------- A) weather.py 한 구 (같은 프로세스, 가짜 시계) ----------------
ns = {}; exec(FAKE_SRC, ns)
import weather as w
clock = {"t": 1_000_000.0}
w.time.time = lambda: clock["t"]
def _sleep(s): clock["t"] += s
w.time.sleep = _sleep
class TimedOpener(ns["FakeOpener"]):
    def open(self, req, timeout=None):
        if self.mode_fn() == "timeout": clock["t"] += timeout or 0
        return super().open(req, timeout)
tmp_a = tempfile.mkdtemp(prefix="wx318a_")
def run(mode, quick=False, deadline_in=None):
    w.KEY = "test-not-a-key"; w.CITY = "유성"; w.CALLS["n"] = 0
    w.STATE.update(ok=0, conn_fail=0, other_fail=0, deadline=False, first_done=False)
    w.QUICK = quick; w.DEADLINE = clock["t"] + deadline_in if deadline_in is not None else 0
    w._OPENER = TimedOpener(lambda: mode)
    cwd = os.getcwd(); os.chdir(tmp_a); shutil.rmtree("output", ignore_errors=True)
    t0 = clock["t"]
    try: rc = w.main()
    finally: os.chdir(cwd)
    return rc, w.CALLS["n"], clock["t"] - t0, os.path.exists(os.path.join(tmp_a, "output", "weather.json"))
rc, n, el, out = run("timeout")
chk(rc == 3 and n == 3 and not out, f"A1 기상청 응답 없음(시간 초과): 종료 코드 3(연결 장애)·요청 3번만(한 발표 전·02시 자료로 더 안 기다림)·출력 없음(직전 공개본 유지) → rc {rc}·{n}번·{el:.0f}초·출력 {out}")
chk(el <= 3 * 12 + 9, f"A1 한 구 최대 대기 {el:.0f}초 ≤ 45초(이전 구조는 요청마다 20초×4번+대체 발표·02시 자료까지 → 구당 수 분)")
rc, n, el, out = run("timeout", quick=True)
chk(rc == 3 and n == 1 and el <= 10, f"A2 빠른 확인(앞 구가 연결 장애): 1번·10초만 시도하고 연결 장애 판정 → rc {rc}·{n}번·{el:.0f}초")
rc, n, el, out = run("ok", deadline_in=5)
chk(rc == 4 and n == 0 and not out, f"A3 시간 예산 5초 남음: 요청을 시작하지 않고 미시도(4) → rc {rc}·{n}번")
rc, n, el, out = run("ok")
d = json.load(open(os.path.join(tmp_a, "output", "weather.json"), encoding="utf-8")) if out else {}
chk(rc == 0 and out and d.get("now", {}).get("lo") == -3 and d["now"].get("hi") == 6, f"A4 정상: 종료 코드 0·출력 있음·최저 -3/최고 6 → rc {rc}·{(d.get('now') or {}).get('lo')}/{(d.get('now') or {}).get('hi')}")
rc, n, el, out = run("http500")
chk(rc == 2 and not out, f"A5 서버가 HTTP 500(응답은 옴): 연결 장애가 아니라 '자료 부족'(2)으로 구분 → rc {rc}·{n}번")
rc, n, el, out = run("ok", quick=True)
chk(rc == 0 and out, f"A6 빠른 확인 중 첫 요청이 되면 평소대로 끝까지 받음 → rc {rc}·{n}번")
if datetime.now(KST).hour >= 3:
    seq = iter(["ok"] + ["ok"] * 50)
    w.KEY = "x"; w.CALLS["n"] = 0; w.STATE.update(ok=0, conn_fail=0, other_fail=0, deadline=False, first_done=False); w.QUICK = False
    class Slow(TimedOpener):
        def open(self, req, timeout=None):
            r = super().open(req, timeout); clock["t"] += 30; return r
    w._OPENER = Slow(lambda: next(seq)); w.DEADLINE = clock["t"] + 40
    cwd = os.getcwd(); os.chdir(tmp_a); shutil.rmtree("output", ignore_errors=True)
    try: rc = w.main()
    finally: os.chdir(cwd)
    chk(rc == 4 and not os.path.exists(os.path.join(tmp_a, "output", "weather.json")), f"A7 첫 자료는 받았지만 02시 자료(오늘 최저) 전에 시간 예산 끝 → 만들지 않고 중단(4) → rc {rc}")
src = open(os.path.join(ROOT, "weather.py"), encoding="utf-8").read()
chk("serviceKey=" + "test-not-a-key" not in "".join(open(os.path.join(ROOT, "logs", f), encoding="utf-8", errors="ignore").read() for f in os.listdir(os.path.join(ROOT, "logs")) if f.startswith("weather")) if os.path.isdir(os.path.join(ROOT, "logs")) else True, "기록 파일에 시험 키 없음")

# ---------------- B) tools/weather_run.sh 5개 구 (저장소 임시 사본, 가짜 서버) ----------------
tmp_b = tempfile.mkdtemp(prefix="wx318b_")
repo = os.path.join(tmp_b, "repo")
shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(".git", "node_modules", "test-results", "tests", "app", "docs"))
fake = os.path.join(tmp_b, "fake"); os.makedirs(fake)
open(os.path.join(fake, "sitecustomize.py"), "w").write(FAKE_SRC + r'''
import urllib.request as _ur, time as _t
_real = _ur.build_opener
def _bo(*a, **k): return FakeOpener(plan_mode)
_ur.build_opener = _bo
_real_sleep = _t.sleep
_t.sleep = lambda s: None
_FO = FakeOpener.open
def _slow_open(self, req, timeout=None):
    d = float(os.environ.get("WX_FAKE_DELAY", "0") or 0)
    if d: _real_sleep(d)
    return _FO(self, req, timeout)
FakeOpener.open = _slow_open
''')
# 326: 파이썬 실행 감싸개 — 특정 구에서 수집기 기타 오류(종료 1)·멈춤(응답 읽기 중 멈춘 것처럼), 검문 실패·반영 안 됨을 흉내
wrap = os.path.join(tmp_b, "pywrap.sh")
open(wrap, "w").write(r'''#!/usr/bin/env bash
if [ "${2:-}" = "weather.py" ] || [ "${1:-}" = "weather.py" ]; then
  [ -n "${WX_FAKE_CRASH:-}" ] && [[ " $WX_FAKE_CRASH " == *" $CITY "* ]] && { echo "가짜 기타 오류"; exit 1; }
  [ -n "${WX_FAKE_HANG:-}" ] && [[ " $WX_FAKE_HANG " == *" $CITY "* ]] && { exec sleep 100000; }
fi
if [ "${1:-}" = "tools/gate.py" ]; then
  city="$3"
  [ -n "${WX_FAKE_GATEFAIL:-}" ] && [[ " $WX_FAKE_GATEFAIL " == *" $city "* ]] && { echo "가짜 검문 실패"; exit 1; }
  if [ -n "${WX_FAKE_GATEHOLD:-}" ] && [[ " $WX_FAKE_GATEHOLD " == *" $city "* ]]; then
    mkdir -p "data/$city"; printf '{"files":{"weather.json":{"auto_check":"보류(의미 변경 과다)"}}}' > "data/$city/_status.json"; exit 0
  fi
fi
exec python3 "$@"
''')
os.chmod(wrap, 0o755)
GUS = [("대전동구", "djdonggu"), ("대전중구", "djjunggu"), ("대전서구", "djseogu"), ("유성", "yuseong"), ("대덕", "daedeok")]
def fp(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:12] if os.path.exists(p) else "-"
def snap():
    return {d: (fp(os.path.join(repo, "data", d, "weather.json")), fp(os.path.join(repo, "review", d, "weather.json"))) for _, d in GUS}
def sim(plan, budget=840, label="", delay=0, extra=None):
    env = {**os.environ, "WX_PY": wrap, **(extra or {}), "WX_FAKE_DELAY": str(delay), "PYTHONPATH": fake, "WEATHER_KEY": "test-not-a-key", "WX_FAKE_PLAN": ",".join(f"{c}={m}" for c, m in plan.items()), "WX_BUDGET": str(budget)}
    env.pop("GITHUB_ENV", None)
    before = snap()
    t0 = time.time()
    p = subprocess.run(["bash", "tools/weather_run.sh"], cwd=repo, env=env, capture_output=True, text=True, timeout=600)
    r = json.load(open(os.path.join(repo, "logs", "weather_run.json"), encoding="utf-8"))
    failed = [ln for ln in p.stdout.splitlines() if ln.startswith("FAILED=")][-1][len("FAILED="):].split()
    keys_in_log = "test-not-a-key" in open(os.path.join(repo, "logs", "weather.txt"), encoding="utf-8").read()
    return p.returncode, r, failed, before, snap(), time.time() - t0, keys_in_log
res = lambda r: {d: r["results"][d]["result"] for _, d in GUS}
# ① 전부 장애
rc, r, failed, b, a, el, kl = sim({c: "timeout" for c, _ in GUS})
chk(res(r) == {"djdonggu": "수집 실패", "djjunggu": "수집 실패", "djseogu": "수집 실패", "yuseong": "미시도", "daedeok": "미시도"},
    f"B① 전부 응답 없음: 동구·중구·서구 시도(중구·서구는 빠른 확인) → 3곳 연속 연결 장애 확인 뒤 유성·대덕 미시도 → {res(r)}")
chk("빠른 확인" in r["results"]["djjunggu"]["reason"] and "연속" in r["results"]["yuseong"]["reason"], f"B① 이유 기록: 중구 '{r['results']['djjunggu']['reason']}' · 유성 '{r['results']['yuseong']['reason']}'")
chk(a == b, "B① 5개 구 모두 data/·review/ 날씨 파일 지문 그대로(직전 공개본·review 본 보존)")
chk(sorted(failed) == sorted(c for c, _ in GUS) and rc == 0, f"B① 실패·미시도 구 5곳이 FAILED 로 넘어감(워크플로 마지막 단계가 실패 처리 → 관리자 장애 표시) · 수집 단계 자체는 끝까지 감(rc {rc}) → {failed}")
chk(r["summary"] == {"성공": 0, "수집 실패": 3, "검문 실패": 0, "미시도": 2} and not kl, f"B① 요약 {r['summary']} · 기록에 키 없음 {not kl}")
b1 = json.load(open(os.path.join(repo, "logs", "weather_run.json"), encoding="utf-8"))
# ② 일부 구만 장애
rc, r, failed, b, a, el, kl = sim({"대전중구": "timeout"})
chk(res(r)["djjunggu"] == "수집 실패" and all(res(r)[d] == "성공" for d in ("djdonggu", "djseogu", "yuseong", "daedeok")), f"B② 중구만 응답 없음 → 중구만 수집 실패, 나머지 성공(뒤 구는 빠른 확인 1번 성공 후 평소대로) → {res(r)}")
chk(a["djjunggu"] == b["djjunggu"], "B② 중구 날씨 파일 그대로(직전 본 유지)")
chk(failed == ["대전중구"], f"B② FAILED = {failed}")
# ③ 회복
rc, r, failed, b, a, el, kl = sim({})
chk(all(v == "성공" for v in res(r).values()) and failed == [], f"B③ 회복: 5곳 성공·FAILED 비어 있음(워크플로 성공 → 다음 감시에서 장애 자동 복구 기록) → {r['summary']}")
chk(all(a[d][1] != "-" for _, d in GUS), "B③ 5개 구 review 날씨 파일 있음(검문 거쳐 반영 — 날씨는 아직 공개 보류라 data/ 공개 여부는 검문 규칙 그대로)")
# ④ 시간 예산
rc, r, failed, b, a, el, kl = sim({}, budget=76, delay=1)   # 326: 시작 문턱 = 검문 몫 55초 + 20초 = 75초 → 첫 구(요청 1초 지연) 뒤 남은 시간 75초 미만
chk(res(r)["djdonggu"] == "성공" and all(res(r)[d] == "미시도" and "시간 예산" in r["results"][d]["reason"] for d in ("djjunggu", "djseogu", "yuseong", "daedeok")), f"B④ 시간 예산 76초(요청마다 1초 지연): 남은 시간이 검문·기록 몫보다 적으면 시작하지 않고 미시도 → {res(r)}")
# ⑤ 섞인 장애 — 첫 구 실패로 무조건 건너뛰지 않음
rc, r, failed, b, a, el, kl = sim({"대전동구": "timeout", "대전서구": "timeout"})
chk(res(r) == {"djdonggu": "수집 실패", "djjunggu": "성공", "djseogu": "수집 실패", "yuseong": "성공", "daedeok": "성공"}, f"B⑤ 동구 실패 뒤에도 중구는 빠른 확인으로 시도해 성공, 서구 실패 뒤 유성·대덕도 시도 → {res(r)}")
chk(r["elapsed_s"] < 840 and r["budget_s"] == 840, f"B 기록에 경과·예산: {r['elapsed_s']}초 / {r['budget_s']}초")
# ⑥ 326 P318-01: 검문 실패·반영 안 됨은 '성공'이 아님
rc, r, failed, b, a, el, kl = sim({}, extra={"WX_FAKE_GATEFAIL": "djjunggu", "WX_FAKE_GATEHOLD": "yuseong"})
chk(res(r)["djjunggu"] == "검문 실패" and "실패" in r["results"]["djjunggu"]["gate"], f"B⑥ 중구 수집은 됐지만 검문 실패 → '검문 실패'(성공 아님): {r['results']['djjunggu']}")
chk(res(r)["yuseong"] == "검문 실패" and r["results"]["yuseong"]["gate"] == "반영 안 됨", f"B⑥ 유성 검문이 '통과(새 자료)'가 아님(보류) → '검문 실패'·반영 안 됨: {r['results']['yuseong']}")
chk(sorted(failed) == ["대전중구", "유성"] and r["summary"]["검문 실패"] == 2 and r["summary"]["성공"] == 3, f"B⑥ FAILED={failed} · 요약 {r['summary']} → 워크플로 실패 처리(정상 완료 아님)")
chk(all(r["results"][d]["gate"] == "통과" for d in ("djdonggu", "djseogu", "daedeok")), "B⑥ 나머지 3곳 검문 '통과' 기록")
# ⑦ 326 P318-02: 연결 장애가 아닌 실패는 연속 횟수를 끊는다
rc, r, failed, b, a, el, kl = sim({"대전동구": "timeout", "대전서구": "timeout", "유성": "timeout", "대덕": "timeout"}, extra={"WX_FAKE_CRASH": "대전중구"})
chk(res(r)["djjunggu"] == "수집 실패" and "기타 오류" in r["results"]["djjunggu"]["reason"], f"B⑦ 중구 기타 오류(종료 1): {r['results']['djjunggu']['reason']}")
chk(res(r)["daedeok"] == "수집 실패" and "연속" not in r["results"]["daedeok"]["reason"], f"B⑦ 동구 장애 → 중구 기타 오류(연속 끊김) → 서구·유성 장애(연속 2) → 대덕은 시도함(미시도 아님): {res(r)}")
rc, r, failed, b, a, el, kl = sim({c: "timeout" for c, _ in GUS if c != "대전중구"}, extra={"WX_FAKE_CRASH": "대전중구"})
chk(res(r)["daedeok"] != "미시도", f"B⑦ 기타 오류가 끼면 '연결 장애 연속 3곳'이 아니므로 남은 구를 건너뛰지 않음: {res(r)}")
# ⑧ 326 P318-03: 응답 읽기 중 멈춰도(요청 시간 제한이 안 먹는 경우) 전체 예산 안에서 끝남
rc, r, failed, b, a, el, kl = sim({}, budget=110, extra={"WX_FAKE_HANG": "대전동구"})
chk(res(r)["djdonggu"] == "미시도" and "강제 종료" in r["results"]["djdonggu"]["reason"], f"B⑧ 동구 수집기가 멈춤 → 강제 종료 후 미시도: {r['results']['djdonggu']['reason']}")
chk(r["elapsed_s"] <= 110, f"B⑧ 전체 종료 시간(스크립트 시계) {r['elapsed_s']}초 ≤ 예산 110초 — 멈춘 수집기 강제 종료·검문 포함")
chk(a["djdonggu"] == b["djdonggu"] and os.path.exists(os.path.join(repo, "logs", "weather_run.json")), "B⑧ 멈춘 구 날씨 파일 그대로 · 결과 기록 파일 남음")
chk(all(res(r)[d] == "미시도" for d in ("djjunggu", "djseogu", "yuseong", "daedeok")), f"B⑧ 남은 시간이 검문·기록 몫보다 적어 나머지 구는 시작 안 함: {res(r)}")
rc, r, failed, b, a, el, kl = sim({}, extra={"GITHUB_RUN_ID": "777", "GITHUB_RUN_ATTEMPT": "1"})
chk(r.get("run_id") == "777" and r.get("run_attempt") == "1", f"B⑨ 결과 기록에 실행 번호: {r.get('run_id')}/{r.get('run_attempt')}")
wf = open(os.path.join(ROOT, ".github", "workflows", "weather.yml"), encoding="utf-8").read()
chk("bash tools/weather_run.sh" in wf and "timeout-minutes: 20" in wf and "git add data logs" in wf, "워크플로: 수집 단계가 weather_run.sh 사용 · 작업 제한 20분 그대로(예산 14분+올리기) · logs/ 커밋(실패해도 결과 기록)")

# ---------------- C) monitor: 실패 + 구별 결과 → 관리자 장애 표시 ----------------
sys.path.insert(0, os.path.join(ROOT, "tools"))
now = datetime.now(timezone.utc)
iso = lambda dt: dt.strftime("%Y-%m-%dT%H:%M:%SZ")
fx_dir = tempfile.mkdtemp(prefix="wx318c_")
API, RAW = "https://api.github.com", "https://raw.githubusercontent.com"
CR, SR = "leejunsik22-gif/airang-cities", "leejunsik22-gif/airang-stats"
def runs(conc_latest, extra_ok=True):
    lst = [{"name": "weather (도시별 날씨)", "created_at": iso(now - timedelta(minutes=30)), "conclusion": conc_latest, "status": "completed", "html_url": "https://github.com/x/runs/2"}]
    if extra_ok: lst.append({"name": "weather (도시별 날씨)", "created_at": iso(now - timedelta(hours=3)), "conclusion": "success", "status": "completed", "html_url": "https://github.com/x/runs/1"})
    lst.append({"name": "daily (오늘 자료)", "created_at": iso(now - timedelta(hours=2)), "conclusion": "success", "status": "completed", "html_url": ""})
    return {"workflow_runs": lst}
def monitor(conc, run_json):
    fx = {f"{API}/repos/{CR}": {"body": json.dumps({"default_branch": "main"})},
          f"{API}/repos/{CR}/actions/runs?per_page=60": {"body": json.dumps(runs(conc))},
          f"{API}/repos/{SR}/actions/runs?per_page=60": {"body": json.dumps({"workflow_runs": []})},
          f"{RAW}/{CR}/main/logs/weather_run.json": {"body": json.dumps(run_json, ensure_ascii=False)}}
    fp_ = os.path.join(fx_dir, "fx.json"); json.dump(fx, open(fp_, "w", encoding="utf-8"), ensure_ascii=False)
    out = os.path.join(fx_dir, "monitor.json"); lg = os.path.join(fx_dir, "log.json")
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "monitor.py"), "--out", out, "--log", lg, "--fixtures", fp_], capture_output=True, text=True, timeout=120)
    m = json.load(open(out, encoding="utf-8"))
    return [i for i in m["incidents"] if i["kind"] == "run_failed" and "weather" in i["title"]], m
b1["run_id"] = "2"   # 326: 마지막 실행(runs/2)의 결과
inc, m = monitor("failure", b1)
det = inc[0]["detail"] if inc else ""
chk(len(inc) == 1 and inc[0]["state"] == "장애" and inc[0]["severity"] == "P1", f"C① 날씨 마지막 실행 실패 → 감시 '장애 P1' 1건: {inc[0]['title'] if inc else '없음'}")
chk(det.startswith("구별 결과") and "성공 0곳" in det[:120] and "미시도" in det and "대전중구 수집 실패" in det and "직전 공개본 유지" in det, f"C① 장애 설명 맨 앞에 구별 결과(관리자 장애 표는 설명 앞 120자를 보여 줌): {det[:220]}")
inc2, m2 = monitor("success", b1)
chk(not inc2, "C③ 다음 실행이 성공하면 날씨 장애 없음(직전 집계에 있던 장애는 감시가 '복구 완료'로 자동 기록)")
inc3, _ = monitor("cancelled", {"bad": 1})
chk(len(inc3) == 1 and "구별 결과" not in inc3[0]["detail"], "C 구별 결과 파일이 없거나 형식이 달라도 장애는 그대로 표시(설명만 빠짐)")

# 326 P318-04: 실행 번호가 다르거나 없으면 구별 결과를 쓰지 않고 '미확인'
inc4, _ = monitor("failure", {**b1, "run_id": "1"})
chk(len(inc4) == 1 and inc4[0]["detail"].startswith("구별 결과 미확인") and "성공 0곳" not in inc4[0]["detail"], f"C④ 기록은 이전 실행(1)·마지막 실행(2) → '구별 결과 미확인': {inc4[0]['detail'][:90] if inc4 else '없음'}")
inc5, _ = monitor("failure", {k: v for k, v in b1.items() if k != "run_id"})
chk(len(inc5) == 1 and inc5[0]["detail"].startswith("구별 결과 미확인"), f"C⑤ 기록에 실행 번호 없음 → '구별 결과 미확인': {inc5[0]['detail'][:90] if inc5 else '없음'}")
for t in (tmp_a, tmp_b, fx_dir): shutil.rmtree(t, ignore_errors=True)
print("합계: 실패", len(fails)); sys.exit(1 if fails else 0)
