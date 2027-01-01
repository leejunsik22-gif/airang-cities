"""놓치기 쉬운 혜택 (아이랑 7개 도시 같은 파일, CITY 로 도시를 고른다).

쓰는 서비스 (공공데이터포털 활용신청, 인증키는 WEATHER_KEY 와 같은 것):
  1) 한국사회보장정보원_중앙부처복지서비스  → 나라 혜택 (아이·가족 관련만 골라 씀)
  2) 한국사회보장정보원_지자체복지서비스    → 우리 시 혜택 (신청 전이면 403 → 건너뜀, 신청되면 자동으로 붙음)
목록 정보(이름·요약·담당·대상·문의·상세 링크)만 쓰고, 자세한 조건은 복지로 원문으로 보낸다.
  3) (276) 지자체 목록(LcgvWelfarelist)에는 문의 전화 칸이 없다(rprsCtadr 는 중앙부처 목록에만 있고, 지자체 inqNum 은 조회수).
     → 아이·가족으로 고른 구·시 사업만 지자체 상세조회(LcgvWelfaredetailed, servId)로 한 번씩 더 받아
       문의처 목록(inqplCtadrList 의 wlfareInfoReldNm·wlfareInfoReldCn)에서 전화번호를 채운다. 상세가 실패하면 빈칸 그대로(지어내지 않음).
  (276) XML 값의 &amp; 같은 글자 표기는 html.unescape 로 한 번만 풀어 저장한다(링크에 '&amp;' 가 그대로 남던 문제).
개인정보는 모으지 않는다. 일주일에 한 번 돌린다(hospitals.yml 에서 함께 실행).
"""
import html
import http.client
import json
import os
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import netguard   # 319: 연결 지킴이(요청 제한 시간·전체 시간 예산·연속 연결 장애 시 미시도·결과 기록)

KST = timezone(timedelta(hours=9))
CITY = os.environ.get("CITY", "용인").strip()
GUARD = netguard.Guard(budget_s=240, req_timeout=20, streak=6)   # 319: 연속 6번 = 목록 2개(3번씩) 또는 상세 3건(2번씩) — 276 v4 "3건 연속 실패면 멈춤"과 같은 크기. 워크플로가 COLLECT_BUDGET_S 등으로 바꿀 수 있음
FOLDER = os.environ.get("COLLECT_FOLDER", "").strip()
KEY = os.environ.get("WEATHER_KEY", "").strip()
NAT = "https://apis.data.go.kr/B554287/NationalWelfareInformationsV001/NationalWelfarelistV001"
LOC = "https://apis.data.go.kr/B554287/LocalGovernmentWelfareInformations/LcgvWelfarelist"
LOC_DTL = "https://apis.data.go.kr/B554287/LocalGovernmentWelfareInformations/LcgvWelfaredetailed"
DTL_MAX = 60   # 상세조회 한 번 실행(구 하나)당 최대 '실제 HTTP 호출' 수(예산표 api_budget.json — 구 사업 2~5 + 시 사업 약 12)
DTL_RETRY_WAIT = 2   # 276 v4: 상세조회 일시 오류 때 1번 더 하기 전 쉬는 초
DTL_TRIES = 1  # 276 v2: 상세조회는 1건당 요청 1번(다시 시도 없음) → 실제 호출 수 = 상세 횟수 ≤ DTL_MAX. 실패는 전화·기간 빈칸.
KIDS_LIFE = ("임신", "출산", "영유아", "아동", "청소년")
KIDS_TGT = ("다자녀", "한부모")
SKIP = re.compile(r"농업인|어업|어선|군인|보훈|장애인자립|노인|연금보험료|폐업|소상공인")


def kq():
    return KEY if "%" in KEY else urllib.parse.quote(KEY, safe="")


LIST_TRIES = 3        # 276 v3: 목록 조회는 처음 1번 + 시간 초과·연결 끊김일 때만 최대 2번 더(무한 반복 없음)
LIST_WAIT = (3, 6)    # 다시 시도 전 기다리는 초(1번째·2번째 다시 시도). 마지막 실패 뒤에는 기다리지 않는다.


def transient(e):
    """다시 해 볼 만한 일시 오류인가: 시간 초과·연결 끊김·연결 거절·SSL 악수 시간 초과·서버 일시 오류(5xx).
    401·403(활용신청 전)과 그 밖의 4xx, 응답 해석 오류는 다시 해도 같으므로 False."""
    if isinstance(e, _SafeErr):   # 292: get() 이 올린 안전 오류는 들고 온 표시로 판단
        return e.retry
    if isinstance(e, urllib.error.HTTPError):
        return 500 <= e.code < 600
    if isinstance(e, urllib.error.URLError):
        r = e.reason
        return isinstance(r, (TimeoutError, socket.timeout, ConnectionError, OSError)) or "timed out" in str(r).lower()
    return isinstance(e, (TimeoutError, socket.timeout, ConnectionError, http.client.RemoteDisconnected,
                          http.client.IncompleteRead, ssl.SSLError))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """292(키 보호): 키를 붙인 공공데이터포털 호출은 다른 주소로 옮기라는 응답을 따라가지 않음"""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect blocked", headers, fp)
_NO_REDIRECT = urllib.request.build_opener(_NoRedirect)


def _safe_err(e):
    """292(피트 지적): 오류 기록에는 오류 종류·상태 번호만 — 주소·키·응답 본문이 섞이지 않게"""
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    if isinstance(e, (_SafeErr, _Fixed, netguard.Skip)):   # 319: 미시도(고정 문구)   # 292 v12(피트 v08): 이 파일이 직접 만든 안전 오류만 글을 그대로 씀('[안전]' 글자만으로 믿지 않음)
        return str(e)
    if "timed out" in str(getattr(e, "reason", e)).lower() or isinstance(e, TimeoutError):
        return f"{type(e).__name__} 연결 시간 초과(timed out)"   # 고정 문구만 — 원래 오류 글은 옮기지 않음
    return type(e).__name__


class _Fixed(RuntimeError):
    """292 v12: 고정 문구만 담는 오류(응답 본문·키를 싣지 않음)"""


class _SafeErr(RuntimeError):
    """292(피트 v07): 밖으로 올리는 오류는 종류·상태 번호만 담음. 다시 시도 판단용 표시(retry)만 함께 들고 감"""
    def __init__(self, e, retry=False):
        super().__init__("[안전] " + _safe_err(e)); self.retry = retry; self.conn = netguard.conn_error(e)


def get(url, params, tries=LIST_TRIES):
    """요청 1번. tries 는 '전체 시도 수'(목록 3 = 처음 + 2번 더, 상세조회는 DTL_TRIES=1 로 다시 시도 없음).
    일시 오류(transient)일 때만 LIST_WAIT 만큼 쉬고 다시 하고, 끝까지 안 되면 마지막 오류를 그대로 올린다(→ 그 목록은 실패, 운영은 직전본 유지)."""
    q = "serviceKey=" + kq() + "&" + urllib.parse.urlencode(params)
    for i in range(tries):
        t = GUARD.begin()   # 319: 시간 예산·연속 연결 장애면 netguard.Skip('미시도') — 요청 제한 시간은 60초 → 20초(COLLECT_REQ_TIMEOUT)
        try:
            with _NO_REDIRECT.open(urllib.request.Request(url + "?" + q, headers={"User-Agent": "airang/1.0"}), timeout=t) as r:   # 292: 옮기기 안 따라감
                body = r.read().decode("utf-8", "replace")
            GUARD.done()
            return body
        except Exception as e:
            GUARD.done(e)
            if not transient(e) or i + 1 >= tries:
                raise _SafeErr(e, transient(e)) from None   # 401·403 등은 바로, 일시 오류도 tries 번째면 그만 — 292(피트 v07): 예외 문구는 종류·상태 번호만
            wait = LIST_WAIT[min(i, len(LIST_WAIT) - 1)]
            print(f"    목록 조회 다시 시도 {i + 1}/{tries - 1} ({_safe_err(e)}) — {wait}초 뒤")
            time.sleep(wait)


def items(txt, tag):
    """<tag>…</tag> 묶음마다 안쪽 칸을 사전으로. 값의 &amp; &lt; 등은 한 번만 풀어 둔다(276: 링크 '&amp;' 이중 표기 방지).
    CDATA 로 온 값도 벗겨 낸다."""
    out = []
    for m in re.findall(rf"<{tag}>(.*?)</{tag}>", txt, re.S):
        d = {}
        for k, v in re.findall(r"<(\w+)>(<!\[CDATA\[.*?\]\]>|[^<]*)</\1>", m, re.S):
            v = v[9:-3] if v.startswith("<![CDATA[") else html.unescape(v)
            d.setdefault(k, v)
        out.append(d)
    return out


def all_pages(url, params, tag="servList", rows=100):
    out, page = [], 1
    while True:
        txt = get(url, dict(params, pageNo=page, numOfRows=rows))
        if "SERVICE_KEY_IS_NOT_REGISTERED" in txt or "<resultCode>3" in txt:
            raise _Fixed("[안전] 활용신청 안 됨(응답이 목록이 아님)")   # 292: 응답 본문은 기록 안 함
        its = items(txt, tag)
        out += its
        m = re.search(r"<totalCount>(\d+)</totalCount>", txt)
        if page == 1:
            print(f"    (서버 전체 {m.group(1) if m else '?'}건, 한 번에 {len(its)}건)")
        if len(its) < rows and m and len(out) < int(m.group(1)) and page == 1:
            rows = len(its)          # 서버가 한 번에 주는 수가 더 적으면 그 크기로 다시 넘긴다
        if not its or not m or len(out) >= int(m.group(1)):
            return out
        page += 1
        time.sleep(0.4)


def split(v):
    return [x.strip() for x in re.split(r"[,|]", v or "") if x.strip()]


def clean_tel(t):
    t = (t or "").strip()
    return t if re.search(r"\d{2,4}-?\d{3,4}-?\d{4}|\d{4}-\d{4}|^1\d{2,3}$", t) else ""


TEL_RE = re.compile(r"(?<!\d)(0\d{1,2})[-. )]*(\d{3,4})[-. ]*(\d{4})(?!\d)|(?<!\d)(1[5-9]\d{2})[-. ]*(\d{4})(?!\d)")


def find_tel(t):
    """글에서 전화번호 하나를 찾아 0XX-XXXX-XXXX / 15XX-XXXX 모양으로. 129·120 같은 세 자리는 글 전체가 그 번호일 때만."""
    t = (t or "").strip()
    m = TEL_RE.search(t)
    if m:
        return "-".join(g for g in m.groups() if g)
    return t if re.fullmatch(r"1\d{2}", t) else ""


def dtl_contact(txt):
    """지자체 상세조회 응답에서 문의 전화 하나 고르기 → (번호, 보여 줄 글). 없으면 ("", "").
    inqplCtadrList 마다 wlfareInfoReldNm(문의처 이름)·wlfareInfoReldCn(연락처). 칸 이름이 서로 바뀌어 와도 번호 모양으로 고른다.
    중앙부처 상세의 servSeDetailNm·servSeDetailLink 모양도 같이 받는다."""
    for it in items(txt, "inqplCtadrList"):
        nm = (it.get("wlfareInfoReldNm") or it.get("servSeDetailNm") or "").strip()
        cn = (it.get("wlfareInfoReldCn") or it.get("servSeDetailLink") or "").strip()
        for a, b in ((cn, nm), (nm, cn)):
            tel = find_tel(a)
            if tel:
                label = b if b and not find_tel(b) else ""
                return tel, (label + " " + tel).strip()[:40]
    return "", ""


def ymd(v):
    """'20261231' · '2026-12-31' · '2026.12.31' → '2026-12-31'. 날짜 모양이 아니거나 99991231(기한 없음)이면 ''."""
    d = re.sub(r"\D", "", str(v or ""))[:8]
    if len(d) != 8 or d.startswith("9999") or not ("19000101" <= d <= "21001231"):
        return ""
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


def dtl_period(txt):
    """276 v2: 지자체 상세조회의 시행시작일자(enfcBgngYmd)·시행종료일자(enfcEndYmd) → ('YYYY-MM-DD' 또는 '', ...).
    칸 이름은 공개 명세 한글 항목(시행시작일자·시행종료일자)과 공개 코드로 정함 — 실제 응답으로는 아직 확인 못 함(미확인)."""
    def one(*tags):
        for t in tags:
            m = re.search(rf"<{t}>\s*(?:<!\[CDATA\[)?([^<\]]*)", txt or "")
            if m and ymd(m.group(1)):
                return ymd(m.group(1))
        return ""
    return one("enfcBgngYmd", "bgngYmd"), one("enfcEndYmd", "endYmd")


def ended(r, today=None):
    """종료 사업: 시행 종료일(end)이 오늘보다 앞이면 True. 종료일을 모르면 False(지어내지 않음)."""
    today = today or datetime.now(KST).strftime("%Y-%m-%d")
    return bool(r.get("end")) and r["end"] < today


def fill_local_tel(rows, fetch=None):
    """구·시 사업(scope local·sido)을 상세조회해 빈 전화와 시행 기간(start·end)을 채운다. 실패는 빈칸 유지.
    실제 HTTP 호출은 상세 1건당 1번(일시 오류면 1번 더 — 276 v4), 다시 시도까지 세어 1회 실행 최대 DTL_MAX(60)번, 3건 연속 실패면 그 자리에서 멈춘다.
    (호출 수, 전화 채운 수)를 돌려준다."""
    fetch = fetch or (lambda sid: get(LOC_DTL, {"servId": sid}, tries=DTL_TRIES))
    n = done = fail = 0
    for r in rows:
        if r.get("scope") not in ("local", "sido") or not r.get("id"):
            continue
        if n >= DTL_MAX:
            print(f"  상세조회 {DTL_MAX}회 한도 — 나머지는 전화 빈칸")
            break
        n += 1
        try:
            try:
                body = fetch(r["id"])
            except Exception as e1:
                # 276 v4(피트 권고 12-24): 일시적인 연결 끊김·시간 초과에만 1번 더 — 다시 시도도 실제 호출로 세어 상한 60 을 넘지 않는다
                if not transient(e1) or n >= DTL_MAX:
                    raise
                print("  상세조회 일시 오류 — 1번 더", r["id"], str(e1)[:40])
                time.sleep(DTL_RETRY_WAIT)
                n += 1
                body = fetch(r["id"])
            tel, txt = dtl_contact(body)
            st, en = dtl_period(body)
        except Exception as e:
            print("  상세조회 실패", r["id"], _safe_err(e))
            fail += 1
            if fail >= 3:   # 같은 실패 3번이면 멈춤(공통 지침 — 무한 재시도 금지)
                print("  상세조회 3번 연속 실패 — 이번 실행은 그만")
                break
            continue
        fail = 0
        if st:
            r["start"] = st
        if en:
            r["end"] = en
        if r.get("tel"):
            tel = ""          # 이미 있는 전화는 그대로
        if tel:
            r["tel"], r["telTxt"] = clean_tel(tel), txt
            done += 1
        time.sleep(0.3)
    return n, done


def row(it, scope):
    life = split(it.get("lifeArray") or it.get("lifeNmArray"))
    tgt = split(it.get("trgterIndvdlArray") or it.get("trgterIndvdlNmArray"))
    theme = split(it.get("intrsThemaArray") or it.get("intrsThemaNmArray"))
    tel = it.get("rprsCtadr") or ""   # 시 혜택의 inqNum 은 조회수라 쓰지 않음
    link = it.get("servDtlLink") or ""
    if not link.startswith("http") and it.get("servId"):
        link = "https://www.bokjiro.go.kr/ssis-tbu/twataa/wlfareInfo/moveTWAT52011M.do?wlfareInfoId=" + it["servId"]
    return {"id": it.get("servId", ""), "n": (it.get("servNm") or "").strip(), "sum": re.sub(r"\s+", " ", it.get("servDgst") or "").strip()[:220],
            "org": (it.get("jurMnofNm") or it.get("bizChrDeptNm") or it.get("jurOrgNm") or "").strip(),
            "life": [x.replace(" · ", "·") for x in life], "tgt": tgt, "theme": theme,
            "cyc": (it.get("sprtCycNm") or "").strip(), "kind": (it.get("srvPvsnNm") or "").strip(),
            "tel": clean_tel(tel), "telTxt": tel.strip()[:40],
            "online": (it.get("onapPsbltYn") or "") == "Y" or "온라인" in (it.get("aplyMtdNm") or ""),
            "apply": (it.get("aplyMtdNm") or "").strip()[:40], "link": link, "scope": scope}


KID_WORDS = re.compile(r"출산|출생|임산|임신|난임|산모|신생아|영유아|아이|아동|어린이|자녀|육아|보육|돌봄|다자녀|청소년|입학|학생|교복|급식|방과후")


def for_kids(r):
    """아이·가족 대상인 것만: 임신·출산·영유아·아동이 대상이거나, 다자녀·한부모, 또는 대상이 아동·청소년뿐인 것.
    이름·요약에 아이 관련 말이 있어야 함(장애인활동지원·청년 일자리처럼 대상에 아동이 끼어 있는 일반 사업은 뺌)."""
    life = set(r["life"])
    kid_life = life & {"임신·출산", "영유아", "아동"} or (life and life <= {"임신·출산", "영유아", "아동", "청소년"})
    fam = any(k in "".join(r["tgt"]) for k in KIDS_TGT)
    return bool((kid_life or fam) and KID_WORDS.search(r["n"] + " " + r["sum"]) and not SKIP.search(r["n"]))


def main():
    global GUARD
    GUARD = netguard.Guard(budget_s=240, req_timeout=20, streak=6, clock=GUARD.clock)   # 319: 실행마다 새 지킴이(시간 예산·연속 장애 수를 0부터)
    if not KEY:
        raise SystemExit("WEATHER_KEY 없음")
    res = {"city": CITY, "updated": datetime.now(KST).strftime("%Y-%m-%d %H:%M"), "src": {"nat": False, "local": False}, "items": []}
    try:
        nat = [row(it, "nat") for it in all_pages(NAT, {"callTp": "L", "srchKeyCode": "001"})]
        kid = [r for r in nat if r["n"] and for_kids(r)]
        res["items"] += kid
        res["src"]["nat"] = True
        print(f"  나라 혜택 {len(nat)}건 중 아이·가족 {len(kid)}건")
    except Exception as e:
        print("  중앙부처 복지 실패:", _safe_err(e))
    try:
        import city as _cc
        raw = all_pages(LOC, {"ctpvNm": _cc.SIDO["full"], "sggNm": _cc.SGG})
        if not raw:   # 2026-11-03: 동구·대덕 0건(021 누락) — 서버가 간헐적으로 빈 목록을 주므로 한 번 더, 그다음 시 단위(대전광역시 사업)도 따로 받는다
            time.sleep(3); raw = all_pages(LOC, {"ctpvNm": _cc.SIDO["full"], "sggNm": _cc.SGG})
            print(f"  구 혜택 재시도: {len(raw)}건")
        if raw:
            print("  시 혜택 칸:", sorted(raw[0]))
        loc = [row(it, "local") for it in raw]
        try:   # 시·도 단위 사업(구 이름 없이) — 구 사업과 구분해 scope=sido 로 표시
            sido_raw = all_pages(LOC, {"ctpvNm": _cc.SIDO["full"]})
            sido_only = [it for it in sido_raw if not (it.get("sggNm") or "").strip() or (it.get("sggNm") or "").strip() == _cc.SIDO["full"]]
            loc += [row(it, "sido") for it in sido_only]
            print(f"  {_cc.SIDO['full']} 단위 혜택 {len(sido_only)}건(전체 {len(sido_raw)}건 중)")
        except Exception as e:
            print("  시·도 단위 혜택 건너뜀:", _safe_err(e))
        kid = [r for r in loc if r["n"] and (for_kids(r) or (KID_WORDS.search(r["n"]) and not SKIP.search(r["n"])))]
        try:   # 276: 목록엔 문의 전화가 없음 → 상세조회로 채움
            n, done = fill_local_tel(kid)
            print(f"  구·시 혜택 문의 전화: 상세조회 {n}회, 채움 {done}건")
        except Exception as e:
            print("  상세조회(전화) 건너뜀:", _safe_err(e))
        res["items"] = kid + res["items"]
        res["src"]["local"] = len(kid)
        print(f"  {CITY}시 혜택 {len(loc)}건 중 아이·가족 {len(kid)}건")
    except Exception as e:
        print("  지자체 복지(시 혜택) 건너뜀:", _safe_err(e))
    # 서버가 가끔 빈 목록·시간 초과를 돌려줌 → 이번에 못 받은 쪽은 지난번 것을 그대로 둔다
    try:
        prev = json.load(open("output/benefits.json", encoding="utf-8"))
        old = prev.get("items", [])
        if not res["src"]["local"] and any(x.get("scope") == "local" for x in old):
            res["items"] = [x for x in old if x.get("scope") == "local"] + res["items"]
            res["src"]["local"] = "prev"
            print("  시 혜택: 이번엔 0건이라 지난번 목록 유지")
        if not res["src"]["nat"] and any(x.get("scope") == "nat" for x in old):
            res["items"] += [x for x in old if x.get("scope") == "nat"]
            res["src"]["nat"] = "prev"
            print("  나라 혜택: 지난번 목록 유지")
    except (OSError, ValueError):
        pass
    if not res["src"]["nat"]:   # 나라 혜택은 모든 도시가 같음 → 다른 도시가 받아 둔 것을 빌려 씀 (가장 최근 것)
        import glob
        best = None
        for f in glob.glob("data/*/benefits.json"):
            try:
                d = json.load(open(f, encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if d.get("src", {}).get("nat") is True and (best is None or d.get("updated", "") > best.get("updated", "")):
                best = d
        if best:
            res["items"] += [x for x in best["items"] if x.get("scope") == "nat"]
            res["src"]["nat"] = "borrow"
            print("  나라 혜택: 다른 도시 것을 빌려 씀", best.get("city"), best.get("updated"))
    # 319: 이번 실행에서 이 구 자료를 하나도 새로 못 받았으면(구 혜택 '지난번 유지'·나라 혜택 '지난번 유지/빌림') 저장하지 않는다.
    # 예전에는 옛 목록에 오늘 날짜(updated)를 찍어 저장해, 실제로는 못 받았는데 '오늘 갱신'으로 검문을 통과했다(유성 01-01·01-02).
    fresh = res["src"]["nat"] is True or (type(res["src"]["local"]) is int and res["src"]["local"] > 0)
    if not fresh:
        r_, why, code = GUARD.verdict(False)
        netguard.record("benefits", FOLDER, CITY, r_, why, GUARD.stats())
        print(f"  결과: {r_}({why}) — 호출 {GUARD.calls}번 · 연결 장애 {GUARD.conn_fail} · 미시도 {GUARD.skipped}")
        print("혜택 정보를 못 받음 — 저장하지 않음 (직전 공개본 유지)")
        raise SystemExit(code if code else 2)
    if not res["src"]["nat"] and not res["src"]["local"]:
        raise SystemExit("혜택 정보를 못 받음 — 저장하지 않음")
    # 276 v2: 시행 종료일이 지난 사업은 저장하지 않는다(앱도 한 번 더 거른다). 종료일을 모르는 사업은 그대로 둔다.
    gone = [x for x in res["items"] if ended(x)]
    if gone:
        res["items"] = [x for x in res["items"] if not ended(x)]
        print(f"  종료 사업 {len(gone)}건 뺌: " + ", ".join(f"{x.get('n','')}(~{x.get('end')})" for x in gone)[:300])
    os.makedirs("output", exist_ok=True)
    with open("output/benefits.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, separators=(",", ":"))
    print("  저장:", os.path.getsize("output/benefits.json") // 1024, "KB,", len(res["items"]), "건")
    part = ", ".join(f"{k}={v}" for k, v in res["src"].items() if not (v is True or (type(v) is int and v > 0)))
    r_, why, code = GUARD.verdict(True, f"일부 지난번 것 유지: {part}" if part else "")
    netguard.record("benefits", FOLDER, CITY, r_, why, GUARD.stats())
    print(f"  결과: {r_}{'(' + why + ')' if why else ''} — 호출 {GUARD.calls}번 · 연결 장애 {GUARD.conn_fail} · 미시도 {GUARD.skipped}")


if __name__ == "__main__":
    main()
