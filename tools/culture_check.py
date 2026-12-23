"""공연(KOPIS)·축제(관광공사) 접속 확인 — 시험 가지 전용. data/ 에 쓰지 않고 check/ 에만 결과를 남긴다.
인증키 값은 어떤 출력에도 넣지 않는다(예외 글까지 가림). KOPIS 는 https 로만 부른다."""
import json, os, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
KST = timezone(timedelta(hours=9)); TODAY = datetime.now(KST).date()
KEYS = [k for k in (os.environ.get("KOPIS_KEY", "").strip(), os.environ.get("TOUR_KEY", "").strip()) if k]
BASE = os.environ.get("KOPIS_BASE", "https://www.kopis.or.kr/openApi/restful/pblprfr")
TOUR = os.environ.get("TOUR_BASE", "https://apis.data.go.kr/B551011/KorService2/searchFestival2")
WAIT = float(os.environ.get("CHECK_WAIT", "4")); LOG = []

def hide(s):
    s = str(s)
    for k in KEYS:
        for v in {k, urllib.parse.quote(k, safe=""), urllib.parse.quote_plus(k), urllib.parse.unquote(k)}:
            s = s.replace(v, "***")
    return re.sub(r"(?i)(service(?:Key)?=)[^&\s'\"<]+", r"\1***", s)
def say(*a):
    t = hide(" ".join(map(str, a))); LOG.append(t); print(t, flush=True)
def get(url):
    err = ""
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            err = hide(e); time.sleep(WAIT)
    raise RuntimeError("접속 실패: " + err)
sp = lambda s: " ".join((s or "").split())
iso = lambda s: re.sub(r"\D", "", s or "")[:8]
iso2 = lambda s: (lambda d: f"{d[:4]}-{d[4:6]}-{d[6:]}" if len(d) == 8 else "")(iso(s))

def kopis():
    """유성구(3020)에서 60일 안에 열리는 공연. 한 번에 31일씩 나눠 묻는다. kid = 아동공연 표시(kidstate=Y) 목록에 있는지"""
    key = KEYS and os.environ.get("KOPIS_KEY", "").strip()
    if not key:
        return {"state": "인증키 없음", "items": []}
    found, kids = {}, set()
    for kid in ("", "Y"):
        a = TODAY
        while a <= TODAY + timedelta(days=60):
            b = min(a + timedelta(days=30), TODAY + timedelta(days=60))
            for page in range(1, 11):
                q = {"service": key, "stdate": f"{a:%Y%m%d}", "eddate": f"{b:%Y%m%d}", "cpage": page, "rows": 100, "signgucode": "30", "signgucodesub": "3020"}
                if kid: q["kidstate"] = kid
                raw = get(BASE + "?" + urllib.parse.urlencode(q))
                try: root = ET.fromstring(raw.encode())
                except ET.ParseError: raise RuntimeError("응답이 XML 이 아님: " + hide(raw[:200]))
                rows = [{c.tag: sp(c.text) for c in e} for e in root.iter("db")]
                bad = [r for r in rows if not r.get("mt20id")]   # 오류도 <db><returncode> 로 온다
                if bad: raise RuntimeError("KOPIS 오류 응답: " + hide(json.dumps(bad[0], ensure_ascii=False)[:200]))
                for r in rows:
                    found[r["mt20id"]] = r
                    if kid: kids.add(r["mt20id"])
                if len(rows) < 100: break
                time.sleep(.3)
            a = b + timedelta(days=1)
    say(f"KOPIS 유성구 60일: 전체 {len(found)}건, 그중 아동공연 {len(kids)}건")
    out, miss = [], 0
    for pid, r in found.items():
        d = {}
        try:
            root = ET.fromstring(get(f"{BASE}/{pid}?" + urllib.parse.urlencode({"service": key})).encode())
            el = next(root.iter("db"), None); d = {c.tag: sp(c.text) for c in el} if el is not None else {}
        except Exception as e:
            miss += 1; say("상세 실패", pid, e)
        time.sleep(.2)
        out.append({"id": pid, "title": r.get("prfnm", ""), "start": iso2(r.get("prfpdfrom")), "end": iso2(r.get("prfpdto")), "place": r.get("fcltynm", ""),
                    "genre": r.get("genrenm", ""), "kid": pid in kids, "state": r.get("prfstate", ""), "age": d.get("prfage", ""), "price": d.get("pcseguidance", ""), "time": d.get("dtguidance", ""), "run": d.get("prfruntime", ""),
                    "link": "https://www.kopis.or.kr/por/db/pblprfr/pblprfrView.do?menuId=MNU_00020&mt20Id=" + pid})
    out.sort(key=lambda e: (max(e["start"], TODAY.isoformat()), e["title"]))
    return {"state": "정상", "detail_fail": miss, "items": out}

def tour():
    """축제 0건 원인: 옛 지역 번호(areaCode=3)와 새 번호(lDongRegnCd=30)를 같은 조건으로 비교"""
    k = os.environ.get("TOUR_KEY", "").strip()
    if not k: return {"state": "인증키 없음"}
    k = k if "%" in k else urllib.parse.quote(k, safe=""); res = {}
    for name, q in (("옛 번호 areaCode=3", "areaCode=3"), ("새 번호 lDongRegnCd=30", "lDongRegnCd=30"), ("전국", "")):
        try:
            raw = get(f"{TOUR}?serviceKey={k}&MobileOS=ETC&MobileApp=Airang&_type=json&arrange=A&eventStartDate={TODAY - timedelta(days=90):%Y%m%d}&numOfRows=100&pageNo=1" + ("&" + q if q else ""))
            j = json.loads(raw); b = (j.get("response") or {}).get("body")
            if b is None: res[name] = {"error": hide(json.dumps(j, ensure_ascii=False)[:250])}
            else:
                it = b.get("items") or {}; it = it.get("item", []) if isinstance(it, dict) else []; it = [it] if isinstance(it, dict) else it
                res[name] = {"total": b.get("totalCount"), "items": [] if name == "전국" else [{"title": sp(x.get("title")), "start": iso2(str(x.get("eventstartdate"))), "end": iso2(str(x.get("eventenddate"))), "addr": sp(x.get("addr1"))} for x in it]}
        except Exception as e: res[name] = {"error": hide(e)}
        say("관광공사", name, "→", res[name].get("total", res[name].get("error")))
    return {"state": "확인함", "result": res}

def main():
    out = {"checked_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "source": "공연예술통합전산망(KOPIS), 한국관광공사"}
    for n, f in (("kopis", kopis), ("tour", tour)):
        try: out[n] = f()
        except Exception as e: out[n] = {"state": "실패", "error": hide(e), "items": []}; say(n, "실패:", e)
        say(n, "→", out[n]["state"])
    out["log"] = LOG
    os.makedirs("check", exist_ok=True); s = hide(json.dumps(out, ensure_ascii=False, indent=1))
    assert not any(k in s for k in KEYS), "인증키가 결과에 남음 — 저장하지 않음"
    open("check/culture_result.json", "w", encoding="utf-8").write(s)
main()
