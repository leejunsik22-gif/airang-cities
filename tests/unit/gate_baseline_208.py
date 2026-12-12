#!/usr/bin/env python3
"""208(HYO-024·026 B안) 작은 지역 기준선 규칙 시험 — 가상 자료만 사용. 실행: python3 tests/unit/gate_baseline_208.py"""
import json, os, sys, tempfile
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import gate  # noqa: E402

T = date(2026, 12, 12)
ACA = {"list": "academies", "required": ["updated_at", "academies"], "updated_key": "updated_at", "min_count": 50}
MEAL = {"list": "schools", "required": ["updated_at", "schools"], "updated_key": "updated_at", "min_count": 5}
HOSP = {"list": "clinics", "required": ["updated", "clinics"], "updated_key": "updated", "min_count": 20}
OK_BL = {"cross_checked": True, "approved_by": "대표(가상)", "confirmed_at": "2026-12-12"}
fails = []


def w(d, name, obj):
    p = os.path.join(d, name); json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False); return p


def aca(names):
    return {"updated_at": "2026-12-12", "academies": [{"n": x} for x in names]}


def case(title, want_ok, fn, rule, obj, prev=None, bl=None, extra=None):
    with tempfile.TemporaryDirectory() as d:
        src = w(d, fn, obj)
        pd = os.path.join(d, "prev"); os.makedirs(pd)
        pp = w(pd, fn, prev) if prev is not None else None
        for k, v in (extra or {}).items(): w(d, k, v)
        gate.BASELINES = {"gunwi": {fn: bl}} if bl is not None else {}
        ok, rs, n = gate.check(src, rule, pp, T, "gunwi", fn)
        mark = "통과" if ok == want_ok else "실패"
        print(f"[{mark}] {title}: ok={ok} {rs} {getattr(gate.check, 'notes', [])}")
        if ok != want_ok: fails.append(title)


A14 = [f"가상학원{i}" for i in range(14)]
OFF14 = {"academies": [f"ID{i}" for i in range(14)]}
def aca2(ids): return {"updated_at": "2026-12-12", "academies": [{"id": f"ID{i}", "n": f"가상학원{i}"} for i in ids]}
R = range
case("기준선 없음 → 기존 최소 50건 규칙(14곳 보류)", False, "academies.json", ACA, aca2(R(14)))
case("기준선 미승인(대조 기록 없음) → 첫 공개 보류", False, "academies.json", ACA, aca2(R(14)), bl={"baseline": 14})
case("첫 공개: 승인 기준선 있으나 공식 목록(official_ids) 없음 → 보류", False, "academies.json", ACA, aca2(R(14)), bl=dict(OK_BL, baseline=14))
case("첫 공개: 공식 목록 14곳과 양방향 일치 → 공개", True, "academies.json", ACA, aca2(R(14)), bl=dict(OK_BL, baseline=14, official_ids=OFF14))
case("첫 공개: 공식 목록 중 1곳 수집 안 됨 → 보류", False, "academies.json", ACA, aca2(R(13)), bl=dict(OK_BL, baseline=14, official_ids=OFF14))
case("첫 공개: 공식 목록에 없는 1곳 섞임 → 보류", False, "academies.json", ACA, aca2(R(15)), bl=dict(OK_BL, baseline=14, official_ids=OFF14))
case("갱신: 기준선 14 · 6곳(50% 미만) → 경보 보류", False, "academies.json", ACA, aca2(R(6)), prev=aca2(R(6)), bl=dict(OK_BL, baseline=14))
case("갱신: 13곳(경보선 위)이지만 직전본 대비 ID 1곳 누락 → 보류", False, "academies.json", ACA, aca2(R(13)), prev=aca2(R(14)), bl=dict(OK_BL, baseline=14))
case("갱신: 같은 누락이 폐원 확인(explained_missing) → 공개", True, "academies.json", ACA, aca2(R(13)), prev=aca2(R(14)), bl=dict(OK_BL, baseline=14, explained_missing=["ID13"]))
case("갱신: 이름만 바뀌고 ID 같음 → 누락 아님, 공개", True, "academies.json", ACA, {"updated_at": "2026-12-12", "academies": [{"id": f"ID{i}", "n": f"새이름{i}"} for i in R(14)]}, prev=aca2(R(14)), bl=dict(OK_BL, baseline=14))
case("기준선 6 · 3곳(기준선−2 미만) → 경보 보류", False, "academies.json", ACA, aca2(R(3)), prev=aca2(R(3)), bl=dict(OK_BL, baseline=6))
case("기준선 6 · 4곳(−2까지), 직전본과 같음 → 공개", True, "academies.json", ACA, aca2(R(4)), prev=aca2(R(4)), bl=dict(OK_BL, baseline=6))
case("기준선 0 · zero_ok 없음 → 보류", False, "academies.json", ACA, aca([]), prev=aca([]), bl=dict(OK_BL, baseline=0))
case("기준선 0 · 공식 0곳 확인(zero_ok) → 공개", True, "academies.json", ACA, aca([]), prev=aca([]), bl=dict(OK_BL, baseline=0, zero_ok=True))
meal0 = {"updated_at": "2026-12-12", "from": "2026-12-28", "to": "2027-01-08", "schools": {}}
lat_vac = {"schools": [{"n": "가상초"}, {"n": "가상중"}], "highlights": [{"school": "가상초", "date": "2026-12-24", "name": "겨울방학식"}]}
case("급식 0곳 — 방학 일정이 있어도 예외 없음(피트 HYO-027) → 보류", False, "meals.json", MEAL, meal0, prev={"updated_at": "2026-12-05", "schools": {"S1": []}}, bl=dict(OK_BL, baseline=8), extra={"latest.json": lat_vac})
def hosp(cl, ph, er=()):
    return {"updated": "2026-12-12", "clinics": [{"id": f"C{i}", "n": f"가상의원{i}"} for i in cl], "pharm": [{"id": f"P{i}", "n": f"가상약국{i}"} for i in ph], "er": [{"id": f"E{i}", "n": f"가상응급{i}"} for i in er]}
case("갱신: 의원은 그대로인데 약국 1곳 누락 → 목록별 비교로 보류", False, "hospitals.json", HOSP, dict(hosp(R(29), R(6)), hospitals=[]), prev=dict(hosp(R(29), R(7)), hospitals=[]), bl=dict(OK_BL, baseline=29))
case("갱신: 응급실 1곳 → 0곳(설명 없음) → 보류", False, "hospitals.json", HOSP, dict(hosp(R(29), R(7)), hospitals=[]), prev=dict(hosp(R(29), R(7), R(1)), hospitals=[]), bl=dict(OK_BL, baseline=29))
case("갱신: 응급실 0곳 그대로·나머지 같음 → 공개", True, "hospitals.json", HOSP, dict(hosp(R(29), R(7)), hospitals=[]), prev=dict(hosp(R(29), R(7)), hospitals=[]), bl=dict(OK_BL, baseline=29, zero_lists={"er": {"confirmed_at": "2026-12-12"}}))
OFF_H = {"clinics": [f"C{i}" for i in range(29)], "pharm": [f"P{i}" for i in range(7)]}
case("첫 공개(병원): 의원·약국만 공식 대조, 병원·응급실 기록 없음 → 보류", False, "hospitals.json", HOSP, hosp(R(29), R(7)), bl=dict(OK_BL, baseline=29, official_ids=OFF_H))
case("첫 공개(병원): 4개 목록 모두 공식 대조 일치 → 공개", True, "hospitals.json", HOSP, dict(hosp(R(29), R(7)), hospitals=[]), bl=dict(OK_BL, baseline=29, official_ids=dict(OFF_H, hospitals=[], er=[])))
dupH = dict(hosp(R(29), R(7)), hospitals=[]); dupH["clinics"].append({"id": "C3", "n": "가상의원3(중복)"})
case("같은 기관 ID 중복 → 보류", False, "hospitals.json", HOSP, dupH, prev=dict(hosp(R(29), R(7)), hospitals=[]), bl=dict(OK_BL, baseline=29))

noER = hosp(R(29), R(7)); noER.pop("er"); noER["hospitals"] = []
case("응급실 목록 키 자체가 없음(공식은 0곳) → '0곳'과 구분해 보류", False, "hospitals.json", HOSP, noER, bl=dict(OK_BL, baseline=29, official_ids=dict(OFF_H, hospitals=[], er=[])))
badH = dict(hosp(R(29), R(7)), hospitals=[]); badH["pharm"].append({"n": "", "a": ""})
case("식별값 없는 행 섞임 → 보류", False, "hospitals.json", HOSP, badH, prev=dict(hosp(R(29), R(7)), hospitals=[]), bl=dict(OK_BL, baseline=29))
badT = dict(hosp(R(29), R(7)), hospitals={"x": 1})
case("병원 목록 형식 깨짐(객체) → 보류", False, "hospitals.json", HOSP, badT, prev=dict(hosp(R(29), R(7)), hospitals=[]), bl=dict(OK_BL, baseline=29))

# 실제 검문(gate.py main)이 만드는 상태 파일 — '공식 0곳' 표식 붙는 경우/안 붙는 경우
import subprocess
def run_gate(bl_entry):
    with tempfile.TemporaryDirectory() as d:
        inp, out = os.path.join(d, "in"), os.path.join(d, "out"); os.makedirs(inp); os.makedirs(out)
        h = dict(hosp(R(29), R(7)), hospitals=[])
        w(inp, "hospitals.json", h)
        blp = w(d, "bl.json", {"cities": {"gunwi": {"hospitals.json": bl_entry}}})
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "gate.py"), "--city", "gunwi", "--in", inp, "--out", out, "--only", "hospitals.json", "--no-guard", "--changes", "", "--today", "2026-12-12", "--baselines", blp], capture_output=True, text=True)
        st = json.load(open(os.path.join(out, "_status.json"), encoding="utf-8"))["files"]["hospitals.json"]
        return st, r.stdout + r.stderr
FULL = dict(OK_BL, baseline=29, official_ids=dict(OFF_H, hospitals=[], er=[]), zero_lists={"er": {"confirmed_at": "2026-12-12", "source": "가상"}})
st, log = run_gate(FULL)
ok1 = st.get("published") is True and st.get("zero_confirmed", {}).get("er", {}).get("confirmed_at") == "2026-12-12"
print(f"[{'통과' if ok1 else '실패'}] 실제 검문: 승인·통과한 판 → 상태 파일에 응급실 '공식 0곳' 표식: {st.get('published')} {st.get('zero_confirmed')}")
if not ok1: fails.append("gate 표식 붙음"); print(log[-800:])
st2, log2 = run_gate(dict(FULL, approved_by=""))
ok2 = "zero_confirmed" not in st2 and st2.get("published") is False   # 피트 HYO-029: 미공개도 직접 확인
print(f"[{'통과' if ok2 else '실패'}] 실제 검문: 승인 기록 없음 → 표식 없음(앱은 '확인 중'): published={st2.get('published')} {st2.get('reason','')[:60]}")
if not ok2: fails.append("gate 표식 없음")
FULL3 = {k: v for k, v in FULL.items() if k != "zero_lists"}
st3, _ = run_gate(FULL3)
ok3 = st3.get("published") is True and "zero_confirmed" not in st3
print(f"[{'통과' if ok3 else '실패'}] 실제 검문: 공개는 됐지만 '공식 0곳' 확인 기록 없음 → 표식 없음: published={st3.get('published')}")
if not ok3: fails.append("gate 공개·표식 없음")
if os.environ.get("GATE208_DUMP"):
    json.dump({"confirmed": st, "unconfirmed": st3}, open(os.environ["GATE208_DUMP"], "w", encoding="utf-8"), ensure_ascii=False)
print("결과:", "모두 통과" if not fails else f"실패 {len(fails)}건 {fails}")
sys.exit(1 if fails else 0)
