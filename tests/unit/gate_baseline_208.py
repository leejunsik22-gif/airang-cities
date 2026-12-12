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
case("기준선 없음 → 기존 최소 50건 규칙(14곳 보류)", False, "academies.json", ACA, aca(A14))
case("기준선 미승인(대조 기록 없음) → 첫 공개 보류", False, "academies.json", ACA, aca(A14), bl={"baseline": 14})
case("승인된 기준선 14 · 14곳 → 공개", True, "academies.json", ACA, aca(A14), bl=dict(OK_BL, baseline=14))
case("기준선 14 · 6곳(50% 미만) → 경보 보류", False, "academies.json", ACA, aca(A14[:6]), bl=dict(OK_BL, baseline=14))
case("기준선 14 · 13곳이지만 직전본 대비 설명 안 된 누락 1곳 → 보류", False, "academies.json", ACA, aca(A14[:13]), prev=aca(A14), bl=dict(OK_BL, baseline=14))
case("같은 누락이 폐원 확인(explained_missing) → 공개", True, "academies.json", ACA, aca(A14[:13]), prev=aca(A14), bl=dict(OK_BL, baseline=14, explained_missing=["가상학원13"]))
case("기준선 6 · 3곳(기준선−2 미만) → 경보 보류", False, "academies.json", ACA, aca(A14[:3]), bl=dict(OK_BL, baseline=6))
case("기준선 6 · 4곳(−2까지) 직전본 없음 → 공개", True, "academies.json", ACA, aca(A14[:4]), bl=dict(OK_BL, baseline=6))
case("기준선 0 · zero_ok 없음 → 보류", False, "academies.json", ACA, aca([]), bl=dict(OK_BL, baseline=0))
case("기준선 0 · 공식 0곳 확인(zero_ok) → 공개", True, "academies.json", ACA, aca([]), bl=dict(OK_BL, baseline=0, zero_ok=True))
meal0 = {"updated_at": "2026-12-12", "from": "2026-12-28", "to": "2027-01-08", "schools": {}}
lat_vac = {"schools": [{"n": "가상초"}, {"n": "가상중"}], "highlights": [{"school": "가상초", "date": "2026-12-24", "name": "겨울방학식"}, {"school": "가상중", "date": "2026-12-26", "name": "겨울 방학"}]}
lat_none = {"schools": [{"n": "가상초"}, {"n": "가상중"}], "highlights": [{"school": "가상초", "date": "2026-12-16", "name": "진로체험의 날"}]}
case("급식 0곳 + 학교 절반 이상 방학 일정 → 방학으로 공개", True, "meals.json", MEAL, meal0, bl=dict(OK_BL, baseline=8), extra={"latest.json": lat_vac})
case("급식 0곳 + 방학 일정 없음 → 수집 실패로 보류", False, "meals.json", MEAL, meal0, bl=dict(OK_BL, baseline=8), extra={"latest.json": lat_none})
H = {"updated": "2026-12-12", "clinics": [{"n": f"가상의원{i}"} for i in range(29)], "er": []}
case("병원 기준선 29 · 응급실 0곳 공식 확인 → 공개", True, "hospitals.json", HOSP, H, bl=dict(OK_BL, baseline=29, zero_lists={"er": {"confirmed_at": "2026-12-12"}}))
print("결과:", "모두 통과" if not fails else f"실패 {len(fails)}건 {fails}")
sys.exit(1 if fails else 0)
