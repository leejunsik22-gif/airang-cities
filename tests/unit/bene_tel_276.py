#!/usr/bin/env python3
"""276 혜택 단위 시험 — 가짜 응답(공공 API 호출 0회)으로 확인한다.

  python3 tests/unit/bene_tel_276.py      (저장소 맨 위에서)

1) 목록 XML 의 servDtlLink '&amp;' 가 한 번만 풀려 '&' 로 저장되는지
2) 지자체 상세조회 가짜 응답(inqplCtadrList)에서 문의 전화가 채워지는지 (예시 번호는 대표가 복지로 화면에서 본 번호)
3) 상세 실패·문의처 없음이면 빈칸 그대로(지어내지 않음), 3번 연속 실패면 멈추는지
4) 나라 사업(scope=nat)은 상세조회를 하지 않는지
276 v2(피트 보완): 실제 HTTP 호출 수 상한 60·실패 재시도 없음(3번 연속 실패 멈춤)·시행 종료일 지난 사업 빼기
276 v3(피트 재검수 보완): 목록 조회는 시간 초과·연결 끊김일 때만 최대 2번 더(전체 3번), 그 뒤 실패
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
os.environ.setdefault("CITY", "대전중구")
import benefits as B  # noqa: E402

B.time.sleep = lambda s: None   # 시험에서는 기다리지 않음

LIST_XML = """<?xml version="1.0" encoding="UTF-8"?><wantedList><totalCount>2</totalCount>
<servList><servId>WLF00001230</servId><servNm>다자녀 &amp; 출산 가정 지원</servNm><servDgst>출산 가정 &lt;지원&gt;</servDgst>
<bizChrDeptNm>대전광역시 대덕구 여성가족과</bizChrDeptNm><lifeNmArray>임신 · 출산,영유아</lifeNmArray><inqNum>532</inqNum>
<servDtlLink>https://www.bokjiro.go.kr/ssis-tbu/twataa/wlfareInfo/moveTWAT52011M.do?wlfareInfoId=WLF00001230&amp;wlfareInfoReldBztpCd=02</servDtlLink></servList>
<servList><servId>WLF00000881</servId><servNm>아동 급식 지원</servNm><servDgst>아동 급식</servDgst>
<bizChrDeptNm>대전광역시 교육청소년과</bizChrDeptNm><lifeNmArray>아동</lifeNmArray><inqNum>9</inqNum>
<servDtlLink><![CDATA[https://www.bokjiro.go.kr/x.do?wlfareInfoId=WLF00000881&wlfareInfoReldBztpCd=02]]></servDtlLink></servList>
</wantedList>"""

DTL = {
    # 문의처 이름 + 연락처(일반 모양)
    "WLF00001230": "<wantedDtl><servId>WLF00001230</servId><inqplCtadrList><wlfareInfoDtlCd>010</wlfareInfoDtlCd>"
                   "<wlfareInfoReldNm>대덕구청 여성가족과</wlfareInfoReldNm><wlfareInfoReldCn>042-611-2437</wlfareInfoReldCn></inqplCtadrList>"
                   "<inqplCtadrList><wlfareInfoReldNm>보건복지상담센터</wlfareInfoReldNm><wlfareInfoReldCn>129</wlfareInfoReldCn></inqplCtadrList></wantedDtl>",
    # 칸 이름이 바뀌어 온 경우(번호가 Nm 쪽) + 괄호 모양
    "WLF00000881": "<wantedDtl><inqplCtadrList><wlfareInfoReldNm>042)270-4784</wlfareInfoReldNm><wlfareInfoReldCn>대전광역시 교육청소년과</wlfareInfoReldCn></inqplCtadrList></wantedDtl>",
    "WLF_NOCONTACT": "<wantedDtl><servId>WLF_NOCONTACT</servId></wantedDtl>",
}

ok = fail = 0


def check(cond, msg):
    global ok, fail
    if cond:
        ok += 1; print("  통과", msg)
    else:
        fail += 1; print("  실패", msg)


# 1) 링크 이중 표기
its = B.items(LIST_XML, "servList")
rows = [B.row(it, "local") for it in its]
check(rows[0]["link"].endswith("WLF00001230&wlfareInfoReldBztpCd=02") and "&amp;" not in rows[0]["link"], "링크 '&amp;' → '&' 한 번만 풀림")
check(rows[1]["link"].endswith("WLF00000881&wlfareInfoReldBztpCd=02"), "CDATA 링크도 그대로")
check(rows[0]["n"] == "다자녀 & 출산 가정 지원" and rows[0]["sum"] == "출산 가정 <지원>", "이름·요약 글자 표기 풀림(화면은 esc 로 다시 막음)")
check(rows[0]["tel"] == "" and rows[1]["tel"] == "", "지자체 목록만으로는 전화 빈칸(inqNum 조회수는 안 씀)")

# 2) 상세조회로 전화 채우기
calls = []
def fake(sid):
    calls.append(sid)
    return DTL[sid]
rows[1]["scope"] = "sido"
nat = {"id": "WLF_NAT", "scope": "nat", "tel": "", "n": "나라"}
n, done = B.fill_local_tel(rows + [nat], fetch=fake)
check(rows[0]["tel"] == "042-611-2437" and rows[0]["telTxt"] == "대덕구청 여성가족과 042-611-2437", "구 사업 전화 채움 042-611-2437")
check(rows[1]["tel"] == "042-270-4784", "시 사업 전화 채움 042-270-4784 (칸 바뀜·괄호 모양)")
check("WLF_NAT" not in calls and (n, done) == (2, 2), f"나라 사업은 상세조회 안 함 (호출 {n}, 채움 {done})")

# 3) 문의처 없음·실패
r3 = [{"id": "WLF_NOCONTACT", "scope": "local", "tel": "", "telTxt": ""}]
B.fill_local_tel(r3, fetch=fake)
check(r3[0]["tel"] == "" and r3[0]["telTxt"] == "", "문의처 없으면 빈칸 그대로")
cnt = []
def boom(sid):
    cnt.append(sid); raise RuntimeError("timeout")
r4 = [{"id": f"W{i}", "scope": "local", "tel": ""} for i in range(6)]
n, done = B.fill_local_tel(r4, fetch=boom)
check(len(cnt) == 3 and done == 0 and all(r["tel"] == "" for r in r4), f"3번 연속 실패면 멈춤 (호출 {len(cnt)}회)")

# 4) 전화 모양
check(B.find_tel("문의 042 611 2437") == "042-611-2437" and B.find_tel("1577-1234") == "1577-1234" and B.find_tel("129") == "129"
      and B.find_tel("제120호") == "", "전화 모양 고르기(띄어쓰기·15XX·세 자리·문장 속 숫자 제외)")

# 5) main() 전체 흐름(가짜 서버): 목록 → 아이 사업 고르기 → 상세 전화 → output/benefits.json
import json, tempfile  # noqa: E402
NAT_XML = "<r><totalCount>1</totalCount><servList><servId>WLF_N1</servId><servNm>첫만남이용권 아동 지원</servNm><servDgst>출생 아동</servDgst>" \
          "<jurMnofNm>보건복지부</jurMnofNm><lifeArray>영유아</lifeArray><rprsCtadr>129</rprsCtadr>" \
          "<servDtlLink>https://www.bokjiro.go.kr/a.do?wlfareInfoId=WLF_N1&amp;wlfareInfoReldBztpCd=01</servDtlLink></servList></r>"
LOC1 = LIST_XML.replace("<totalCount>2</totalCount>", "<totalCount>1</totalCount>").split("<servList><servId>WLF00000881")[0] + "</wantedList>"
def fake_get(url, params, tries=3):
    if url == B.NAT: return NAT_XML
    if url == B.LOC_DTL: return DTL[params["servId"]]
    if url == B.LOC: return LOC1 if params.get("sggNm") else "<r><totalCount>0</totalCount></r>"
    raise AssertionError(url)
B.get = fake_get; B.KEY = "가짜"
cwd = os.getcwd(); tmp = tempfile.mkdtemp(prefix="bene276_")
try:
    os.chdir(tmp); B.main()
    out = json.load(open("output/benefits.json", encoding="utf-8"))
finally:
    os.chdir(cwd)
loc = [x for x in out["items"] if x["scope"] == "local"]
check(len(loc) == 1 and loc[0]["tel"] == "042-611-2437", "main(): 구 사업 전화가 저장 파일에 들어감")
check(not any("&amp;" in x["link"] for x in out["items"]), "main(): 저장 파일 링크에 '&amp;' 없음")
check(any(x["scope"] == "nat" and x["tel"] == "129" for x in out["items"]), "main(): 나라 사업 전화(rprsCtadr)는 그대로")

# ── 276 v2 (피트 보완) ──────────────────────────────────────────────
# 6) 실제 HTTP 호출 수 상한: 진짜 get() 을 쓰고 urllib 의 urlopen 만 가짜로 바꿔 '서버로 나간 요청 수'를 센다
import importlib, urllib.request as _ur  # noqa: E402
B2 = importlib.reload(B); B2.time.sleep = lambda s: None; B2.KEY = "가짜"
B2._NO_REDIRECT = type("UrlopenProxy", (), {"open": staticmethod(lambda req, timeout=None: _ur.urlopen(req, timeout=timeout))})()   # 292: get() 이 옮기기 차단 열기(_NO_REDIRECT)로 바뀌어, 아래 가짜 urlopen 이 그대로 쓰이도록 연결
http = []
class _R:
    def __init__(self, b): self.b = b
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return self.b
def ok_open(req, timeout=None):
    http.append(req.full_url)
    return _R(b"<wantedDtl><inqplCtadrList><wlfareInfoReldNm>\xea\xb0\x80\xec\xa7\x9c\xea\xb3\xbc</wlfareInfoReldNm><wlfareInfoReldCn>042-000-0001</wlfareInfoReldCn></inqplCtadrList>"
              b"<enfcBgngYmd>20260101</enfcBgngYmd><enfcEndYmd>20261231</enfcEndYmd></wantedDtl>")
_orig_open = _ur.urlopen
_ur.urlopen = ok_open
try:
    many = [{"id": f"WLF{i:08d}", "scope": "local" if i % 2 else "sido", "tel": ""} for i in range(100)]
    n, done = B2.fill_local_tel(many)
finally:
    _ur.urlopen = _orig_open
check(len(http) == 60 and n == 60 and done == 60, f"100건이어도 실제 HTTP 호출 60회에서 멈춤 (요청 {len(http)}회, 셈 {n})")
check(all("LcgvWelfaredetailed" in u for u in http) and all(r["tel"] == "" for r in many[60:]), "한도 넘은 40건은 호출 안 하고 전화 빈칸")
check(many[0].get("start") == "2026-01-01" and many[0].get("end") == "2026-12-31", "상세의 시행시작·종료일자 → start·end")

http.clear()
def bad_open(req, timeout=None):
    http.append(req.full_url); raise ConnectionResetError("연결 끊김(가짜)")
_ur.urlopen = bad_open
try:
    fails = [{"id": f"WLF{i:08d}", "scope": "local", "tel": "", "telTxt": ""} for i in range(10)]
    n, done = B2.fill_local_tel(fails)
finally:
    _ur.urlopen = _orig_open
check(len(http) == 6 and done == 0 and all(r["tel"] == "" and r["telTxt"] == "" for r in fails), f"v4: 연결 끊김은 1건당 1번 더 → 3건 연속 실패에서 멈춤(요청 6회), 전화칸 빈칸 (요청 {len(http)}회)")

# 276 v4: 연결 끊김 1번 뒤 성공하면 채움, 다시 시도도 상한 60 안에서 셈
http.clear(); _flip = {"n": 0}; B2.GUARD = B2.netguard.Guard(budget_s=240, streak=6)   # 319: 시나리오마다 새 실행처럼(연결 지킴이의 연속 장애 수를 0부터)
def flaky_open(req, timeout=None):
    http.append(req.full_url); _flip["n"] += 1
    if _flip["n"] % 2 == 1:
        raise ConnectionResetError("연결 끊김(가짜)")
    return ok_open.__wrapped__(req) if hasattr(ok_open, "__wrapped__") else _R(b"<wantedDtl><inqplCtadrList><wlfareInfoReldNm>x</wlfareInfoReldNm><wlfareInfoReldCn>042-000-0002</wlfareInfoReldCn></inqplCtadrList></wantedDtl>")
_ur.urlopen = flaky_open
try:
    fl = [{"id": f"WLF{i:08d}", "scope": "local", "tel": ""} for i in range(100)]
    n, done = B2.fill_local_tel(fl)
finally:
    _ur.urlopen = _orig_open
check(len(http) <= 60 and n == len(http) and done == 30 and fl[29]["tel"] == "042-000-0002" and fl[30]["tel"] == "" and fl[0]["tel"] == "042-000-0002", f"v4: 끊김 뒤 다시 시도로 채움, 다시 시도 포함 실제 호출 {len(http)}회 ≤ 60 (채움 {done})")

http.clear(); B2.GUARD = B2.netguard.Guard(budget_s=240, streak=6)   # 319: 위와 같음
def deny_open(req, timeout=None):
    http.append(req.full_url); raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)
import urllib.error  # noqa: E402
_ur.urlopen = deny_open
try:
    n, done = B2.fill_local_tel([{"id": f"W{i}", "scope": "local", "tel": ""} for i in range(10)])
finally:
    _ur.urlopen = _orig_open
check(len(http) == 3, f"403(활용신청 전)은 다시 시도 없이 3회에서 멈춤 (요청 {len(http)}회)")
check(B2.DTL_MAX == 60 and B2.DTL_TRIES == 1, "상한 값: DTL_MAX=60, 상세 1건당 요청 1번")

# 7) 기간 읽기·종료 판정
check(B2.ymd("20261231") == "2026-12-31" and B2.ymd("99991231") == "" and B2.ymd("") == "" and B2.ymd("2026.03.01") == "2026-03-01", "날짜 모양 읽기(9999·빈칸은 기한 없음)")
check(B2.dtl_period("<x><enfcEndYmd><![CDATA[20251231]]></enfcEndYmd></x>") == ("", "2025-12-31"), "CDATA 종료일도 읽음")
check(B2.ended({"end": "2026-12-23"}, "2026-12-24") and not B2.ended({"end": "2026-12-24"}, "2026-12-24") and not B2.ended({}, "2026-12-24"), "종료일 지난 날만 종료(당일·모름은 그대로)")
r5 = [{"id": "WLF_HAS", "scope": "local", "tel": "042-111-2222", "telTxt": "원래"}]
B2.fill_local_tel(r5, fetch=lambda sid: "<d><enfcEndYmd>20271231</enfcEndYmd><inqplCtadrList><wlfareInfoReldCn>042-999-9999</wlfareInfoReldCn></inqplCtadrList></d>")
check(r5[0]["tel"] == "042-111-2222" and r5[0]["end"] == "2027-12-31", "이미 있는 전화는 그대로 두고 기간만 채움")

# 8) main(): 종료 사업은 저장 파일에서 빠짐
DTL2 = dict(DTL); DTL2["WLF00001230"] = DTL["WLF00001230"].replace("</wantedDtl>", "<enfcBgngYmd>20200101</enfcBgngYmd><enfcEndYmd>20201231</enfcEndYmd></wantedDtl>")
def fake_get2(url, params, tries=3):
    if url == B2.LOC_DTL: return DTL2[params["servId"]]
    return fake_get(url, params, tries)
B2.get = fake_get2
tmp2 = tempfile.mkdtemp(prefix="bene276v2_")
try:
    os.chdir(tmp2); B2.main()
    out2 = json.load(open("output/benefits.json", encoding="utf-8"))
finally:
    os.chdir(cwd)
check(not any(x["id"] == "WLF00001230" for x in out2["items"]) and any(x["scope"] == "nat" for x in out2["items"]), "main(): 2020-12-31 종료 사업은 저장 안 함, 나라 사업은 그대로")


# ── 276 v3 (피트 재검수 보완 1): 목록 조회 일시 오류 다시 시도 ────────────────
# 유성 진단(run 51516260990)에서 중앙부처 목록 '<urlopen error timed out>' 로 수집 전체가 실패했다.
# 목록 조회는 시간 초과·연결 끊김일 때만 최대 2번 더(전체 3번) 하고, 그래도 안 되면 지금처럼 실패한다.
import socket, http.client as _hc  # noqa: E402
B3 = importlib.reload(B); B3.KEY = "가짜"
B3._NO_REDIRECT = type("UrlopenProxy", (), {"open": staticmethod(lambda req, timeout=None: _ur.urlopen(req, timeout=timeout))})()   # 292: 위와 같음
waits = []; B3.time.sleep = lambda s: waits.append(s)
def seq_open(errs, body=b"<r><totalCount>0</totalCount></r>"):
    """errs 를 차례로 던지고, 다 쓰면 body 를 돌려주는 가짜 urlopen. 요청 수는 http 에 쌓는다."""
    errs = list(errs)
    def f(req, timeout=None):
        http.append(req.full_url)
        if errs: raise errs.pop(0)
        return _R(body)
    return f
def run_get(errs, url=None, tries=None, body=b"<r><totalCount>0</totalCount></r>"):
    http.clear(); waits.clear(); _ur.urlopen = seq_open(errs, body); B3.GUARD = B3.netguard.Guard(budget_s=240, streak=6)   # 319: 시나리오마다 새 실행처럼
    try:
        return ("ok", B3.get(url or B3.NAT, {"pageNo": 1}) if tries is None else B3.get(url or B3.NAT, {"pageNo": 1}, tries=tries))
    except Exception as e:
        return ("err", e)
    finally:
        _ur.urlopen = _orig_open
TO = urllib.error.URLError(socket.timeout("timed out"))
r = run_get([TO, TO])
check(r[0] == "ok" and len(http) == 3 and waits == [3, 6], f"시간 초과 2번 뒤 3번째 성공 (요청 {len(http)}회, 쉼 {waits})")
r = run_get([TO, TO, TO, TO, TO])
check(r[0] == "err" and "timed out" in str(r[1]) and len(http) == 3 and waits == [3, 6], f"시간 초과 계속이면 3번에서 멈추고 실패 올림 (요청 {len(http)}회, 마지막 뒤 안 기다림)")
r = run_get([_hc.RemoteDisconnected("Remote end closed connection without response")])
check(r[0] == "ok" and len(http) == 2, f"연결 끊김(RemoteDisconnected) 1번 뒤 성공 (요청 {len(http)}회)")
r = run_get([ConnectionResetError(104, "reset"), TimeoutError("read timed out")])
check(r[0] == "ok" and len(http) == 3, f"연결 재설정·읽기 시간 초과도 다시 시도 (요청 {len(http)}회)")
r = run_get([urllib.error.URLError("_ssl.c:994: The handshake operation timed out")])
check(r[0] == "ok" and len(http) == 2, "SSL 악수 시간 초과(글자로 온 URLError)도 다시 시도")
r = run_get([urllib.error.HTTPError("u", 503, "Service Unavailable", {}, None)])
check(r[0] == "ok" and len(http) == 2, "서버 일시 오류 503 도 다시 시도")
r = run_get([urllib.error.HTTPError("u", 403, "Forbidden", {}, None)])
check(r[0] == "err" and len(http) == 1 and waits == [], "403(활용신청 전)은 다시 시도 없이 바로 실패")
r = run_get([urllib.error.HTTPError("u", 400, "Bad Request", {}, None)])
check(r[0] == "err" and len(http) == 1, "400 등 다시 해도 같은 오류는 바로 실패")
r = run_get([ValueError("해석 오류")])
check(r[0] == "err" and len(http) == 1, "일시 오류가 아닌 예외는 다시 시도 안 함")
r = run_get([TO], url=B3.LOC_DTL, tries=B3.DTL_TRIES)
check(r[0] == "err" and len(http) == 1, "상세조회(tries=DTL_TRIES=1)는 시간 초과여도 다시 시도 안 함(호출 상한 60 유지)")
check(B3.LIST_TRIES == 3 and B3.get.__defaults__ == (3,), "목록 조회 기본 시도 수 3(처음 + 2번 더)")

# main(): 목록이 끝까지 시간 초과면 '혜택 정보를 못 받음'으로 실패(저장 안 함 → 운영은 직전본 유지), 요청 수는 목록 2종 × 3번 = 6
http.clear(); waits.clear(); _ur.urlopen = seq_open([TO] * 50)
tmp3 = tempfile.mkdtemp(prefix="bene276v3_")
try:
    os.chdir(tmp3)
    try:
        B3.main(); res3 = "저장함"
    except SystemExit as e:
        res3 = str(e)
    saved = os.path.exists("output/benefits.json")
finally:
    os.chdir(cwd); _ur.urlopen = _orig_open
# 319: 이제 종료 코드 3(서버 연결 장애)으로 끝남 — '못 받음' 문구는 기록(print)에 남음
check(("못 받음" in res3 or res3 == "3") and not saved and len(http) == 6, f"main(): 끝까지 시간 초과면 실패·저장 안 함, 요청 {len(http)}회(무한 반복 없음)")

# main(): 중앙부처 목록이 처음 1번 시간 초과, 다시 시도에서 성공하면 수집이 이어짐
http.clear(); _ur.urlopen = seq_open([TO], NAT_XML.encode("utf-8"))
tmp4 = tempfile.mkdtemp(prefix="bene276v3b_")
try:
    os.chdir(tmp4); B3.main()
    out4 = json.load(open("output/benefits.json", encoding="utf-8"))
finally:
    os.chdir(cwd); _ur.urlopen = _orig_open
check(out4["src"]["nat"] is True and any(x["id"] == "WLF_N1" for x in out4["items"]), "main(): 첫 시간 초과 뒤 다시 시도로 나라 혜택 받음")

print(f"bene_tel_276: 통과 {ok} / 실패 {fail}")
sys.exit(1 if fail else 0)
