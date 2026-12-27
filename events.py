"""아이와 함께 갈 만한 성남 행사 수집기

1) 공연예술통합전산망(KOPIS) 경기도 아동공연 중 성남 공연장 (성남아트센터·성남아트리움·성남시민회관 등)  → city
2) 한국관광공사 국문 관광정보: 성남에서 열리는 축제·행사                                             → city
3) (보조) 문화체육관광부 문화예술공연(통합) API 의 성남 가족 행사 (CULTURE_KEY)                         → city
결과는 output/events.json 으로 저장한다.

성남시도서관(snlib.go.kr)은 robots.txt로 전체 수집을 막아 두었고, 성남문화재단(snart.or.kr)은
웹 방화벽이 서버 접속을 막아 읽지 않는다. (2026-10-15 확인) → 체험·교육(lib)은 아직 비어 있음.
"""

import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone

from htmltree import Tree

KST = timezone(timedelta(hours=9))
SWCF = "https://www.swcf.or.kr/"
UA = {"User-Agent": "Mozilla/5.0 (seongnam-edu-collector; +https://seongnam.daejeon.example.invalid)"}
CULTURE_API = "https://api.kcisa.kr/openapi/CNV_060/request"  # 문화체육관광부_문화예술공연(통합)
CULTURE_KEY = os.environ.get("CULTURE_KEY", "").strip()
HORIZON = 60  # 앞으로 며칠 안에 시작하는 행사까지

from city import C, AREA, PLACES as SUWON, NOT_PLACES as NOT_SUWON, SIDO as _SIDO
CN = AREA[:-1]   # 예: 성남
KID_WORDS = re.compile(r"가족|어린이|아이|키즈|kids|유아|아동|동화|인형|마술|매직|체험|그림책|놀이|과학|축제|페스티벌|야시장|버블|뮤지컬|"
                       r"캐릭터|만들기|숲|생태|방학|꼬마|공주|동물|공룡|로봇|야간개장|야행|미디어아트|자전거|마켓|놀이터", re.I)
NOT_KID = re.compile(r"19세|청소년\s*관람\s*불가|성인\s*대상|성인만|어르신|시니어|트로트|스탠드업|stand-up|웰니스|미식|와인|술\s*(?:축제|파티|시음|한\s*잔|자리)|음주|주류|맥주|막걸리|양조|맨몸|소주|"
                     r"취업|창업|직장인|강사\s*양성|자격증", re.I)
KID_TARGET = re.compile(r"유아|어린이|아동|초등|가족|부모|자녀|아이|키즈|[1-9]\s*세|\d{4}년생|1\s*학년|전\s*연령|누구나|전체")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """292(키 보호): 키를 붙인 호출은 다른 주소로 옮기라는 응답을 따라가지 않음"""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect blocked", headers, fp)
_NO_REDIRECT = urllib.request.build_opener(_NoRedirect)


def _safe_err(e):
    """292(피트 지적): 오류 기록에는 오류 종류·상태 번호만 — 주소·키(원문·인코딩)가 섞이지 않게"""
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    return type(e).__name__


def _safe_code(data):
    """292: 응답 결과 코드는 숫자 4자리 이하만, 그 밖은 고정 문구(응답 본문은 기록 안 함)"""
    try:
        c = str(((data.get("response") or {}).get("header") or {}).get("resultCode", ""))
    except Exception:
        c = ""
    return c if c.isascii() and c.isdigit() and len(c) <= 4 else "알 수 없음"


def get(url, params=None, tries=3, timeout=40, follow=True):
    full = url + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(full, headers=UA)
    for i in range(tries):
        try:
            with (urllib.request.urlopen(req, timeout=timeout) if follow else _NO_REDIRECT.open(req, timeout=timeout)) as res:
                return res.read().decode("utf-8", errors="replace")
        except Exception as e:
            print(f"  다시 시도 {i + 1}/{tries}: {_safe_err(e)}")   # 292: 오류 문구 그대로 출력하지 않음
            time.sleep(4)
    raise RuntimeError("접속 실패: " + full.split("?")[0])  # 주소 뒤 키는 기록에 남기지 않음


def sp(s):
    return " ".join((s or "").replace("\xa0", " ").split())


def dates(s):
    return [f"{y}-{m}-{d}" for y, m, d in re.findall(r"(\d{4})[.\-](\d{2})[.\-](\d{2})", s or "")]


def months(today):
    """이번 달과 다음 두 달 (60일 안에 시작하는 행사를 다 보기 위해)"""
    out, y, m = [], today.year, today.month
    for _ in range(3):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def swcf_list(page_id, today):
    """수원문화재단 목록(행사 29, 교육 30)을 달별로 읽어 행 목록을 돌려준다."""
    rows, seen = [], set()
    for y, m in months(today):
        try:
            t = Tree(); t.feed(get(SWCF, {"p": page_id, "curYear": y, "curMonth": m}))
        except Exception as e:
            print(f"  {page_id} {y}-{m} 목록 실패:", _safe_err(e))
            continue
        tables = [x for x in t.root.find_all("table") if "b_list" in x.cls()]
        # 열 이름은 표 머리(th)에서 읽는다 (data-cell-header1 은 브라우저 스크립트가 나중에 붙여서 원본 HTML에는 없음)
        heads = [sp(th.all_text()) for th in (tables[0].find_all("th") if tables else [])]
        for tr in (tables[0].find_all("tr") if tables else []):
            tds = tr.find_all("td")
            a = tr.find("a")
            href = (a.attrs.get("href") or "") if a else ""
            mm = re.search(r"idx=(\d+)", href)
            if not tds or not mm or mm.group(1) in seen:
                continue
            seen.add(mm.group(1))
            cell = {(sp(td.attrs.get("data-cell-header1")) or (heads[i] if i < len(heads) else str(i))): sp(td.all_text())
                    for i, td in enumerate(tds)}
            title = sp(a.all_text())
            title = re.sub(r"\s*(재단행사|재단 교육)\s*$", "", title).strip()
            link = re.sub(r"[?&]page=\d+", "", SWCF.rstrip("/") + "/" + href.lstrip("/"))
            rows.append({"idx": mm.group(1), "title": title, "cell": cell, "link": link})
        time.sleep(0.4)
    return rows


def swcf_detail(link):
    """상세 표(분류·기간·시간·장소·관람료·대상 등)와 본문 글"""
    t = Tree(); t.feed(get(link, tries=2))
    info = {}
    for tb in t.root.find_all("table"):
        if "list2" not in tb.cls():
            continue
        for tr in tb.find_all("tr"):
            th, td = tr.find("th"), tr.find("td")
            if th and td:
                info[sp(th.all_text())] = sp(td.all_text())
        break
    body = sp(t.root.all_text())
    book = ""
    for a in t.root.find_all("a"):
        h = a.attrs.get("href") or ""
        if re.search(r"신청|예약|예매", a.all_text()) and h.startswith("http") and "swcf.or.kr" not in h:
            book = h
            break
    return info, body, book


def grade_of(body):
    m = re.search(r"(관람\s*등급|관람\s*연령|참여\s*대상|교육\s*대상|대상)\s*[:：]\s*([^.。\n]{1,90})", body)
    if not m:
        return ""
    g = re.split(r"\s+\S{1,6}\s*[:：]", sp(m.group(2)))[0]  # 다음 항목('관람료 :' 등) 앞에서 자르기
    return g.strip(" ,")


def min_age(text):
    """'8세 이상', '초등학교 1학년', '2019년생' 같은 표현에서 최소 나이(만) 추정. 모르면 None"""
    m = re.search(r"(\d{1,2})\s*세\s*이상", text)
    if m:
        return int(m.group(1))
    if re.search(r"유아|미취학|\d+\s*개월", text):
        return 3
    if re.search(r"초등|어린이|아동", text):
        return 7
    if re.search(r"중학|청소년|13세", text):
        return 13
    if re.search(r"고등|성인|대학생", text):
        return 17
    return None


def foundation_events(today):
    t0, t1 = today.isoformat(), (today + timedelta(days=HORIZON)).isoformat()
    out = []
    for r in swcf_list(29, today):
        ds = dates(r["cell"].get("행사기간", ""))
        if not ds:
            continue
        start, end = ds[0], ds[-1]
        if end < t0 or start > t1 or NOT_KID.search(r["title"]):
            continue
        kind = r["cell"].get("분류", "")
        try:
            info, body, book = swcf_detail(r["link"])
        except Exception as e:
            print("  상세 실패:", r["idx"], _safe_err(e))
            info, body, book = {}, "", ""
        grade = grade_of(body)
        age = min_age(grade)
        if age is not None and age >= 13:
            continue
        kid = bool(KID_WORDS.search(r["title"])) or (age is not None and age <= 10) or kind in ("축제",)
        if not kid:
            continue
        price = info.get("관람료") or info.get("이용료") or ""
        out.append({"id": "S" + r["idx"], "title": r["title"], "start": start, "end": end,
                    "place": r["cell"].get("장소", "") or info.get("장소", ""), "time": info.get("시간", "")[:40],
                    "grade": grade[:30], "price": price[:40], "free": bool(re.search(r"무료", price)) or (not price and kind == "축제"),
                    "kind": kind, "src": "swcf", "link": r["link"], "book": book})
        time.sleep(0.3)
    print(f"  수원문화재단 행사: 아이와 갈 만한 것 {len(out)}건")
    return out


def foundation_programs(today):
    t0 = today.isoformat()
    out = []
    for r in swcf_list(30, today):
        state = r["cell"].get("상태", "")
        if re.search(r"마감|종료", state):
            continue
        ds = dates(r["cell"].get("교육기간", ""))
        if ds and ds[-1] < t0:
            continue
        if NOT_KID.search(r["title"]) or re.search(r"성인|청소년", r["cell"].get("분류", "")):
            continue
        try:
            info, body, book = swcf_detail(r["link"])
        except Exception as e:
            print("  상세 실패:", r["idx"], _safe_err(e))
            continue
        target = grade_of(body)
        if not KID_TARGET.search(target + " " + r["title"] + " " + r["cell"].get("분류", "")):
            continue
        age = min_age(target)
        if age is not None and age >= 13 and not re.search(r"가족|부모|초등", target):
            continue
        ads = dates(info.get("접수기간", ""))
        status = "접수중" if "접수중" in state else "접수전" if re.search(r"예정|대기|접수전", state) else "접수중"
        if ads and ads[-1] < t0:
            continue
        out.append({"id": "E" + r["idx"], "title": r["title"], "lib": r["cell"].get("장소", "") or info.get("교육장소", ""),
                    "target": target[:40], "place": info.get("교육장소", ""),
                    "start": ds[0] if ds else "", "end": ds[-1] if ds else "", "period": r["cell"].get("교육기간", ""),
                    "applyStart": ads[0] if ads else "", "applyEnd": ads[-1] if ads else "", "apply": info.get("접수기간", ""),
                    "count": "", "status": status, "price": (info.get("이용료") or "")[:30],
                    "free": bool(re.search(r"무료", info.get("이용료") or "")), "src": "swcf",
                    "link": book or r["link"]})
        time.sleep(0.3)
    print(f"  수원문화재단 교육: 어린이·가족 대상 {len(out)}건")
    return out


GGAC = "https://www.ggac.or.kr"
GGAC_LIST = GGAC + "/ajax/ggac/schedule/template.do"
GGAC_VIEW = GGAC + "/ggac/M0000155/show/view.do"
# 경기아트센터(수원 인계동) 안의 공연장 이름. '국악당(용인)'처럼 다른 지역 공연장은 뺀다.
GGAC_HALL = re.compile(r"^(대극장|소극장|야외극장|야외공연장|전시실|갤러리|경기아트센터|.*수원)")


def post(url, form, tries=3, timeout=40):
    body = urllib.parse.urlencode(form).encode()
    req = urllib.request.Request(url, data=body, headers=dict(UA, **{"Content-Type": "application/x-www-form-urlencoded"}))
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return res.read().decode("utf-8", errors="replace")
        except Exception as e:
            print(f"  다시 시도 {i + 1}/{tries}: {_safe_err(e)}")
            time.sleep(4)
    raise RuntimeError("접속 실패: " + url)


def ggac_events(today):
    """경기아트센터 공연·전시 일정 중 수원 공연장에서 열리는 가족·어린이 공연"""
    import calendar
    t0, t1 = today.isoformat(), (today + timedelta(days=HORIZON)).isoformat()
    found, seen = [], set()
    for y, m in months(today):
        last = calendar.monthrange(y, m)[1]
        for page in range(1, 11):
            form = {"searchType": "", "searchLocPerform": "CD001044", "cBtn": "", "year": y, "month": m,
                    "searchSdate": f"{y}-{m:02d}-01", "searchEdate": f"{y}-{m:02d}-{last}", "pageIndex": page,
                    "searchTicker": "", "searchKeyword": ""}
            try:
                t = Tree(); t.feed(post(GGAC_LIST, form))
            except Exception as e:
                print(f"  경기아트센터 {y}-{m} {page}쪽 실패:", _safe_err(e)); break
            items = [x for x in t.root.find_all("div") if "item" in x.cls()]
            new = 0
            for it in items:
                txt = next((p for p in it.find_all("p") if "txt" in p.cls()), None)
                a = txt.find("a") if txt else None
                mm = re.search(r"idx=(\w+)", (a.attrs.get("href") or "") if a else "")
                if not mm or mm.group(1) in seen:
                    continue
                seen.add(mm.group(1)); new += 1
                st, dt, pl = a.find("strong"), a.find("span", "date"), a.find("span", "place")
                kind = it.find("i")
                found.append({"idx": mm.group(1), "title": sp(st.all_text() if st else ""), "dates": dates(dt.all_text() if dt else ""),
                              "place": sp(pl.all_text() if pl else ""), "kind": sp(kind.all_text() if kind else "")})
            if not items or not new:
                break
            time.sleep(0.4)
    out = []
    for f in found:
        if not f["dates"]:
            continue
        start, end = f["dates"][0], f["dates"][-1]
        if end < t0 or start > t1 or not GGAC_HALL.search(f["place"]) or NOT_SUWON.search(f["place"]) or NOT_KID.search(f["title"]):
            continue
        link = GGAC_VIEW + "?idx=" + f["idx"]
        info = {}
        try:
            t = Tree(); t.feed(get(link, tries=2))
            for dl in t.root.find_all("dl"):
                dt_, dd = dl.find("dt"), dl.find("dd")
                if dt_ and dd:
                    info[sp(dt_.all_text())] = sp(dd.all_text())
        except Exception as e:
            print("  경기아트센터 상세 실패:", f["idx"], _safe_err(e))
        grade = info.get("관람연령", "")
        age = min_age(grade)
        # 일반 음악회(만 7세 이상 등)는 빼고, 제목이 가족·어린이용이거나 영유아도 볼 수 있는 공연만
        if not (KID_WORDS.search(f["title"]) or (age is not None and age <= 4)):
            continue
        if age is not None and age >= 13:
            continue
        price = info.get("티켓가격", "")
        out.append({"id": "G" + f["idx"], "title": f["title"], "start": start, "end": end,
                    "place": "경기아트센터 " + f["place"] if not f["place"].startswith("경기아트센터") else f["place"],
                    "time": "", "grade": grade[:30], "price": price[:40], "free": bool(re.search(r"무료", price)),
                    "kind": f["kind"], "src": "ggac", "link": link})
        time.sleep(0.3)
    print(f"  경기아트센터: 수원 가족·어린이 공연 {len(out)}건")
    return out


KOPIS_KEY = os.environ.get("KOPIS_KEY", "").strip()
KOPIS_API = "https://kopis.or.kr/openApi/restful/pblprfr"  # 300: www 주소는 이 주소로 넘김(301) — 293 이후 넘김을 안 따라가 실패했으므로 바로 이 주소로 부름(https 만)
KOPIS_VIEW = "https://www.kopis.or.kr/por/db/pblprfr/pblprfrView.do?menuId=MNU_00020&mt20Id="
TOUR_KEY = os.environ.get("TOUR_KEY", "").strip()
TOUR_API = "https://apis.data.go.kr/B551011/KorService2/searchFestival2"
TOUR_AREA = _SIDO.get("tour", 31)   # 관광공사 지역코드: city.py SIDOS["tour"] (없으면 경기 31)
# 300: KorService2 는 areaCode 대신 법정동 코드(lDongRegnCd 시도 2자리·lDongSignguCd 시군구 3자리)를 쓴다(areaCode=3 은 0건).
#      지역 설정에 sido.ldong 이 있으면 법정동 방식, 구 코드는 KOPIS 4자리(행정표준코드 앞4자리) 뒤 2자리+"0" — 대전 30110·30140·30170·30200·30230.
ADDR_CHECK = bool(_SIDO.get("ldong"))   # 300 v03: 법정동 코드를 쓰는 지역(대전)은 공연장·행사 주소가 "대전광역시 <구>" 로 시작해야 함
KOPIS_DETAIL = "https://kopis.or.kr/openApi/restful/pblprfr/"   # 공연 상세(공연장 번호 mt10id)
KOPIS_PLACE = "https://kopis.or.kr/openApi/restful/prfplc/"     # 공연장 상세(주소 adres)
_PLACE_ADDR = {}
SRC_STATUS = {}   # 300 보완: 출처별 이번 수집 결과(정상 n건 / 실패) — 실패와 정상 0건을 구분해 저장
TOUR_LDONG = str(_SIDO.get("ldong") or "")
TOUR_SGG = (str(C.get("kopis") or "")[2:] + "0") if TOUR_LDONG and len(str(C.get("kopis") or "")) == 4 else ""


def xml_items(raw, tag):
    root = ET.fromstring(raw.encode("utf-8"))
    return root, [{c.tag: sp(c.text) for c in el} for el in root.iter(tag)]


def kopis_events(today):
    """KOPIS 공연예술통합전산망: 경기도 아동공연(kidstate=Y) 중 성남 공연장"""
    if not KOPIS_KEY:
        print("  KOPIS_KEY 없음: 공연예술통합전산망 건너뜀")
        SRC_STATUS["kopis"] = "실패"   # 303 v03(피트): 키가 없어 못 받은 것도 '실패'(정상 0건 아님, 갱신 시각 새로 안 씀)
        return []
    t0, t1 = today.strftime("%Y%m%d"), (today + timedelta(days=HORIZON)).strftime("%Y%m%d")
    rows, out, seen, by_code = [], [], set(), False
    # 성남시 코드(4113)로 먼저 받고, 비어 있으면 경기도 전체에서 공연장 이름으로 거른다
    for sub in (C["kopis"], ""):
        got = []
        for page in range(1, 11):
            q = {"service": KOPIS_KEY, "stdate": t0, "eddate": t1, "cpage": page, "rows": 100,
                 "signgucode": _SIDO["kopis"], "kidstate": "Y"}
            if sub:
                q["signgucodesub"] = sub
            try:
                raw = get(KOPIS_API, q, tries=2, timeout=40, follow=False)   # 293: https 만(실패해도 http 로 다시 시도하지 않음 — 키 평문 전송 방지), 옮기기 안 따라감
                root, items = xml_items(raw, "db")
            except Exception as e:
                print("  KOPIS 실패:", _safe_err(e)); SRC_STATUS["kopis"] = "실패"; return []
            if root.tag != "dbs":   # v05(피트 v04): HTML 오류 화면 등 KOPIS 목록 형식(<dbs>)이 아니면 '실패'
                print("  KOPIS 응답 형식이 예상과 다름"); SRC_STATUS["kopis"] = "실패"; return []
            rc = sp(root.findtext(".//returncode") or "")
            if not items and (rc or root.findtext(".//errmsg")):
                print("  KOPIS 응답 결과 코드:", rc if rc.isascii() and rc.isdigit() and len(rc) <= 4 else "알 수 없음")   # 293: 오류 문구(errmsg)는 기록 안 함
            if (rc and rc != "00") or root.findtext(".//errmsg"):   # 300 v03·v04(피트 ③): 어느 쪽(2쪽 이후 포함)이든 오류 응답이면 '실패'
                SRC_STATUS["kopis"] = "실패"; return []
            got += items
            if len(items) < 100:
                break
            time.sleep(0.3)
        print(f"  KOPIS {AREA if sub else '시도 전체'} 아동공연 {len(got)}건")
        rows, by_code = got, bool(sub)   # 300: 구 코드(signgucodesub)로 받은 공연은 이미 그 구 공연장 — 이름 거르기 생략
        if got:
            break
    for d in rows:
        pid = d.get("mt20id", "")
        place = d.get("fcltynm", "")
        if not pid or pid in seen:
            continue
        if _SIDO["full"] not in d.get("area", ""):   # 300 보완(피트): 다른 시·도 공연(예: 부산 동구) 차단 — 응답의 지역 이름이 이 시·도가 아니면 버림
            continue
        if not (by_code or SUWON.search(place + " " + d.get("area", ""))) or NOT_SUWON.search(place):
            continue
        if ADDR_CHECK:   # 300 v03(피트 ①): 구 코드로 받았어도 공연장 주소로 구를 한 번 더 확인(동구 자료에 서구 공연이 섞이면 버림)
            try:
                adr = kopis_place_addr(pid)
            except Exception as e:
                print("  KOPIS 공연장 주소 확인 실패:", _safe_err(e)); SRC_STATUS["kopis"] = "실패"; return []
            if not adr.startswith(f"{_SIDO['full']} {AREA} "):   # v04(피트 ②): 구 이름 끝 경계까지(띄어쓰기) 확인
                continue
        seen.add(pid)
        ds = [x.replace(".", "-") for x in (d.get("prfpdfrom", ""), d.get("prfpdto", "")) if x]
        if not ds:
            continue
        poster = d.get("poster", "")
        out.append({"id": "K" + pid, "title": d.get("prfnm", ""), "start": ds[0], "end": ds[-1], "place": place,
                    "time": "", "grade": "아동공연", "price": "", "free": False, "kind": d.get("genrenm", ""),
                    "src": "kopis", "link": KOPIS_VIEW + pid,
                    "img": poster.replace("http://", "https://") if poster else ""})
    print(f"  KOPIS {AREA} 아동공연 {len(out)}건")
    SRC_STATUS["kopis"] = f"정상 {len(out)}건"
    return out


def kopis_place_addr(pid):
    """300 v03: 공연 번호 → 공연장 주소(공연 상세 mt10id → 공연장 상세 adres). 공연장별로 한 번만 부름"""
    _, det = xml_items(get(KOPIS_DETAIL + urllib.parse.quote(pid), {"service": KOPIS_KEY}, tries=2, timeout=40, follow=False), "db")
    fid = (det[0].get("mt10id") if det else "") or ""
    if not fid:
        raise RuntimeError("공연장 번호 없음")
    if fid not in _PLACE_ADDR:
        _, pl = xml_items(get(KOPIS_PLACE + urllib.parse.quote(fid), {"service": KOPIS_KEY}, tries=2, timeout=40, follow=False), "db")
        adr = sp((pl[0].get("adres") if pl else "") or "")
        if not adr:   # v04(피트 ①): 공연장 상세가 오류·빈 응답이면 '주소 없음'으로 버리지 않고 실패로 올림(지난 자료 유지)
            raise RuntimeError("공연장 주소 없음")
        _PLACE_ADDR[fid] = adr
        time.sleep(0.2)
    return _PLACE_ADDR[fid]


def tour_festivals(today):
    """한국관광공사 국문 관광정보: 성남에서 열리는 축제·행사"""
    if not TOUR_KEY:
        print("  TOUR_KEY 없음: 관광공사 축제 건너뜀")
        SRC_STATUS["tour"] = "실패"   # 303 v03
        return []
    t0, t1 = today.strftime("%Y%m%d"), (today + timedelta(days=HORIZON)).strftime("%Y%m%d")
    key = TOUR_KEY if "%" in TOUR_KEY else urllib.parse.quote(TOUR_KEY, safe="")
    out, items = [], []
    for page in range(1, 6):
        url = (f"{TOUR_API}?serviceKey={key}&MobileOS=ETC&MobileApp=Airang&_type=json&arrange=A"
               f"&eventStartDate={(today - timedelta(days=90)).strftime('%Y%m%d')}"
               + (f"&lDongRegnCd={TOUR_LDONG}" + (f"&lDongSignguCd={TOUR_SGG}" if TOUR_SGG else "") if TOUR_LDONG else f"&areaCode={TOUR_AREA}")
               + f"&numOfRows=100&pageNo={page}")
        try:
            data = json.loads(get(url, tries=3, timeout=40, follow=False))   # 292: 키 붙인 호출은 옮기기 안 따라감 · 300 v03: 대덕 연결 끊김(RemoteDisconnected) 2회 관찰 → 3번까지
        except Exception as e:
            print("  관광공사 실패:", _safe_err(e)); SRC_STATUS["tour"] = "실패"; return []
        body = (data.get("response") or {}).get("body") if isinstance(data, dict) and isinstance(data.get("response"), dict) else None
        items_box = body.get("items") if isinstance(body, dict) else None
        got = items_box.get("item") if isinstance(items_box, dict) else ([] if items_box in ("", None) and isinstance(body, dict) and "items" in body else None)
        if isinstance(got, dict):
            got = [got]
        if not isinstance(got, list) or not all(isinstance(x, dict) for x in got):   # v04(피트 ③): 응답 구조가 다르면 '실패'
            print("  관광공사 응답 구조가 예상과 다름"); SRC_STATUS["tour"] = "실패"; return []
        if page == 1 and not got:
            print("  관광공사 응답 결과 코드:", _safe_code(data))   # 292: 응답 본문은 기록 안 함
        if _safe_code(data) not in ("0000", "00"):   # 300 v03(피트 ③): 결과 코드가 정상이 아니면(오류·키 문제·형식 다름) '실패'
            SRC_STATUS["tour"] = "실패"; return []
        items += got
        try:   # v05 뒤 피트 권고: 전체 건수 값이 없거나 비어 있으면 '실패'(정상 응답은 0건이어도 totalCount 0 을 줌)
            total = int(str(body.get("totalCount")).strip())
        except (ValueError, TypeError):
            total = -1
        if total < 0 or (len(got) < 100 and len(items) < min(total, 500)):   # v05(피트 v04): 전체 건수보다 받은 자료가 적으면(빈 자료 등) '실패'
            print("  관광공사 전체 건수와 받은 자료 수가 다름"); SRC_STATUS["tour"] = "실패"; return []
        if len(got) < 100:
            break
    for it in items:
        addr = sp(it.get("addr1"))
        if (AREA not in addr) if TOUR_SGG else (CN not in addr):   # 300: 구 이름 전체로 확인('동구'의 '동' 한 글자는 거의 모든 주소에 들어감)
            continue
        if TOUR_LDONG and (not addr.startswith(f"{_SIDO['full']} {AREA} ") or str(it.get("lDongRegnCd") or "") != TOUR_LDONG
                           or (TOUR_SGG and str(it.get("lDongSignguCd") or "") != TOUR_SGG)):
            continue   # 300 v03(피트 ②): 주소가 "대전광역시 <구>" 로 시작하고, 응답 법정동 코드가 있고 이 지역일 때만(코드 빠지면 버림)
        s, e = str(it.get("eventstartdate") or ""), str(it.get("eventenddate") or "")
        if not s or (e or s) < t0 or s > t1:
            continue
        title = sp(it.get("title"))
        if NOT_KID.search(title):   # 303: 관광공사 축제도 아이·가족에 맞지 않는 행사(예: 맨몸마라톤)는 뺌 — KOPIS·문화포털과 같은 기준
            continue
        out.append({"id": "T" + str(it.get("contentid")), "title": title,
                    "start": f"{s[:4]}-{s[4:6]}-{s[6:8]}", "end": f"{(e or s)[:4]}-{(e or s)[4:6]}-{(e or s)[6:8]}",
                    "place": addr.replace(_SIDO["full"] + " ", ""), "time": "", "grade": "", "price": "", "free": False,
                    "kind": "축제", "src": "tour", "img": (it.get("firstimage") or "").replace("http://", "https://"),
                    "link": "https://search.naver.com/search.naver?query=" + urllib.parse.quote(title)})
    print(f"  관광공사 {AREA} 축제·행사 {len(out)}건")
    SRC_STATUS["tour"] = f"정상 {len(out)}건"
    return out


def strip_html(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = s.replace("&nbsp;", " ").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").replace("&quot;", '"')
    return " ".join(s.split())


def is_suwon(title, site, contact, desc):
    where = " ".join([site, contact])
    if SUWON.search(where) and not (NOT_SUWON.search(where) and CN not in where):
        return True
    if not site and (CN in title or CN in desc[:300]):
        return True
    return bool(re.search(CN, title)) and not NOT_SUWON.search(site)


def culture_events(today):
    """보조: 문화포털 공연 API (해외 서버 접속을 막는 경우가 있어 실패하면 바로 건너뜀)"""
    if not CULTURE_KEY:
        return []
    horizon, t0 = (today + timedelta(days=HORIZON)).strftime("%Y%m%d"), today.strftime("%Y%m%d")
    key = CULTURE_KEY if "%" in CULTURE_KEY else urllib.parse.quote(CULTURE_KEY, safe="")
    out, seen, rows = [], set(), 1000
    for page in range(1, 41):
        url = f"{CULTURE_API}?serviceKey={key}&numOfRows={rows}&pageNo={page}&dtype=&title="
        try:
            raw = get(url, tries=1 if page == 1 else 2, timeout=60)
            root = ET.fromstring(raw.encode("utf-8"))
        except Exception as e:
            print("  문화포털 건너뜀:", _safe_err(e)); break
        items = root.findall(".//item")
        if not items:
            break
        for it in items:
            g = lambda k: " ".join((it.findtext(k) or "").split())
            ds = re.findall(r"(\d{8})", g("period") or g("eventPeriod"))   # 기간이 eventPeriod 에만 오는 경우가 많음
            if not ds:
                continue
            start, end = ds[0], ds[-1]
            if end < t0 or start > horizon:
                continue
            title, site, desc, contact = g("title"), g("eventSite"), strip_html(it.findtext("description")), g("contactPoint")
            if not is_suwon(title, site, contact, desc):
                continue
            hay = title + " " + desc[:600] + " " + g("charge")
            kid = bool(KID_WORDS.search(title)) or bool(re.search(r"전체\s*관람|어린이|가족|아동|유아|\d+\s*개월|초등", hay))
            if not kid or NOT_KID.search(title) or re.search(r"19세 이상|청소년\s*관람\s*불가", hay) or (title, start) in seen:
                continue
            seen.add((title, start))
            charge = g("charge")
            out.append({"id": "C" + hashlib.md5((title + start).encode()).hexdigest()[:10], "title": title,
                        "start": f"{start[:4]}-{start[4:6]}-{start[6:]}", "end": f"{end[:4]}-{end[4:6]}-{end[6:]}",
                        "place": site, "time": g("eventPeriod")[:60], "grade": "", "price": charge[:40],
                        "free": bool(re.search(r"무료", charge)), "src": "culture",
                        "link": g("url") or "https://search.naver.com/search.naver?query=" + urllib.parse.quote(title)})
        if len(items) < rows:
            break
    print(f"  문화포털 {CN} 가족 행사 {len(out)}건")
    return out



# ---------- 도시 도서관 프로그램 (도서관 통합 홈페이지 강좌 목록, 로그인 없이 공개) ----------
LIBCMS = {
    "고양": {"base": "https://www.goyanglib.or.kr", "path": "/center/menu/10045/program/30013/", "name": "고양시도서관센터",
             "targets": ["CHL", "KID", "CHD1", "CHD2", "CHD3", "CHD4", "CHD5", "CHD6"]},
}


def libcms_events(today):
    cfg = LIBCMS.get(CN)
    if not cfg:
        return []
    lst, view = cfg["base"] + cfg["path"] + "lectureList.do", cfg["base"] + cfg["path"] + "lectureDetail.do"
    clean = lambda h: " ".join(re.sub(r"</?[a-zA-Z!][^>]*>", " ", h or "").replace("&nbsp;", " ").split())
    out, seen = [], set()
    for status, label in (("apply", "접수중"), ("ready", "접수전")):
        for page in range(1, 6):
            q = [("lectureStatusCd", status), ("currentPageNo", page)] + [("targetCd", t) for t in cfg["targets"]]
            try:
                html_ = get(lst + "?" + urllib.parse.urlencode(q), tries=2)
            except Exception as e:
                print("  도서관 목록 실패:", _safe_err(e)); break
            items = html_.split('<div class="program-item">')[1:]
            for it in items:
                m = re.search(r"fnDetail\('(\d+)'\)", it)
                if not m or m.group(1) in seen:
                    continue
                seen.add(m.group(1))
                g = lambda cls: clean((re.search(r'<span class="' + cls + r'">(.*?)</span>', it, re.S) or [None, ""])[1])
                title = clean((re.search(r'<div class="title">(.*?)</div>', it, re.S) or [None, ""])[1])
                info = {}
                for k, v in re.findall(r'<span class="tit">([^<]+)</span>\s*:\s*([^<]*)', it):
                    info[k.strip()] = v.strip()
                period, apply_p = info.get("강의기간", ""), info.get("접수기간", "")
                ds, ads = re.findall(r"(\d{4})\.(\d{2})\.(\d{2})", period), re.findall(r"(\d{4})\.(\d{2})\.(\d{2})", apply_p)
                d2 = lambda t: f"{t[0]}-{t[1]}-{t[2]}"
                end = d2(ds[-1]) if ds else ""
                if end and end < today.isoformat():
                    continue
                lib = g("lib")
                if g("target") in ("성인", "어르신"):
                    continue
                out.append({"id": "L" + m.group(1), "title": re.sub(r"^\[[^\]]*\]\s*", "", title),
                            "lib": lib + ("도서관" if lib and not lib.endswith("도서관") else ""),
                            "target": g("target") or info.get("참여대상", ""), "place": info.get("장소", ""),
                            "start": d2(ds[0]) if ds else "", "end": end, "period": period,
                            "applyStart": d2(ads[0]) if ads else "", "applyEnd": d2(ads[-1]) if ads else "", "apply": apply_p,
                            "count": clean((re.search(r'<span class="count">(.*?)<span class="wait">', it, re.S) or [None, ""])[1]).replace("신청 :", "").strip(),
                            "status": label, "btn": "", "free": "paymentN" in it, "src": "lib",
                            "link": view + "?" + urllib.parse.urlencode({"lectureIdx": m.group(1)})})
            if len(items) < 15 or f"fnList({page + 1})" not in html_:
                break
            time.sleep(1)
    print(f"  {cfg['name']} 아이 프로그램 {len(out)}건")
    return out


# ---------- 시 문화재단 공연·전시 (공개 목록) ----------
def ayac_events(today):
    """안양문화예술재단 공연·전시 달력 목록 (이번 달·다음 달)"""
    if CN != "안양":
        return []
    out, seen = [], set()
    clean = lambda h: " ".join(re.sub(r"</?[a-zA-Z!][^>]*>", " ", h or "").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").split())
    first = today.replace(day=1)
    for ym in (first, (first + timedelta(days=32)).replace(day=1)):
        url = (f"https://ayac.or.kr/base/ayac/performance/calendarList?menuLevel=2&menuNo=1&museumType=&performanceType="
               f"&year={ym.year}&month={ym.month}&currentDate=1")
        try:   # 이 사이트는 오래된 암호 방식을 써서 파이썬 기본 설정으로는 접속이 안 됨 → 호환 설정으로 읽기만
            import ssl
            ctx = ssl.create_default_context(); ctx.set_ciphers("DEFAULT:@SECLEVEL=1")
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40, context=ctx) as res:
                page = res.read().decode("utf-8", errors="replace")
        except Exception as e:
            print("  안양문화예술재단 실패:", _safe_err(e)); break
        for it in page.split('class="ticketing-list-item"')[1:]:
            m = re.search(r'performanceNo=(\d+)', it)
            if not m or m.group(1) in seen:
                continue
            seen.add(m.group(1))
            title = clean((re.search(r"<figcaption>(.*?)</figcaption>", it, re.S) or [None, ""])[1])
            place = clean((re.search(r"</figure>\s*<p>(.*?)</p>", it, re.S) or [None, ""])[1])
            ds = re.findall(r"(\d{4})\.(\d{2})\.(\d{2})", (re.search(r'<dd class="date">(.*?)</dd>', it, re.S) or [None, ""])[1])
            if not ds or not title:
                continue
            start, end = "-".join(ds[0]), "-".join(ds[-1])
            if end < today.isoformat() or re.search(r"19세|성인 대상", title):
                continue
            img = (re.search(r'<img src="([^"]+)"', it) or [None, ""])[1]
            kind = clean((re.search(r'<dd class="category">(.*?)</dd>', it, re.S) or [None, ""])[1])
            out.append({"id": "Y" + m.group(1), "title": title, "start": start, "end": end, "place": place, "time": "",
                        "grade": "", "price": "", "free": False, "kind": kind, "src": "ayac",
                        "link": f"https://ayac.or.kr/base/ayac/performance/read?performanceNo={m.group(1)}&menuLevel=2&menuNo=1", "img": img})
        time.sleep(1)
    print(f"  안양문화예술재단 공연·전시 {len(out)}건")
    return out


# ───── 서울: 서울 열린데이터광장 (SEOUL_KEY) ─────
SEOUL_KEY = os.environ.get("SEOUL_KEY", "").strip()
SEOUL_API = "http://openapi.seoul.go.kr:8088/"   # 이 API는 http 8088만 있음 (키는 기록에 안 찍음)
NOT_KID_TARGET = re.compile(r"중학생\s*\)?\s*이상|만\s*1[3-9]\s*세|1[3-9]\s*세\s*이상|청소년\s*이상|^\s*성인\s*$|성인,\s*청소년|청년|[2-9]\d\s*세|대학생|어르신|시니어|노인|동반\s*불가")
KID_ONLY = re.compile(r"유아|영유아|어린이|아동|초등|가족|부모|자녀|키즈|[1-9]\s*세|\d{4}년생|1\s*학년")   # '누구나'·'제한없음'은 빼고 아이가 분명한 대상만
NOT_KID_TITLE = re.compile(r"아카데미|정비사업|재테크|부동산|은퇴|1인\s*기업|창업|취업|청년|작곡발표|원데이\s*클래스|지혜학교|트레킹|산행|강연|북토크|힙톡|전통혼례|안무가")
KID_CAT = {"서울형키즈카페", "교육체험", "문화행사", "전시/관람", "공원탐방", "농장체험", "자연/과학", "역사", "미술제작", "공예/취미", "도시농업"}


def seoul_get(svc, a, b):
    u = f"{SEOUL_API}{SEOUL_KEY}/json/{svc}/{a}/{b}/"
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
                d = json.loads(r.read().decode("utf-8", "replace"))
            return (d.get(svc) or {}).get("row") or []
        except Exception as e:
            print(f"  서울 {svc} 다시 시도 {i + 1}/3: {type(e).__name__} {str(getattr(e, 'reason', '') or getattr(e, 'code', ''))[:60].replace(SEOUL_KEY, '***')}")
            time.sleep(10 * (i + 1))
    return []


ADULT = []   # 서울: 아이 목록에서 뺀 어른 대상 (엄마·아빠 탭)
ADULT_SKIP = re.compile(r"19세|청소년\s*관람\s*불가|트로트|술|와인|막걸리")   # 엄마·아빠 탭에도 안 넣는 것


def seoul_culture(today):
    """서울시 문화행사 정보: 우리 구에서 두 달 안에 열리는 행사 → 아이·가족은 out, 어른 대상은 ADULT (최근 등록 4000건 안에서)"""
    if not SEOUL_KEY or C.get("sido") != "서울":
        return []
    t0, t1 = today.isoformat(), (today + timedelta(days=HORIZON)).isoformat()
    gu = C.get("sgg", AREA)
    out, seen = [], set()
    for a in range(1, 4001, 1000):
        for r in seoul_get("culturalEventInfo", a, a + 999):
            if r.get("GUNAME") != gu:
                continue
            st, en = str(r.get("STRTDATE", ""))[:10], str(r.get("END_DATE", ""))[:10]
            if not st or en < t0 or st > t1:
                continue
            title, trg = html_unescape(r.get("TITLE", "")), r.get("USE_TRGT", "") or ""
            text = title + " " + (r.get("CODENAME") or "")
            key = (title, st)
            if key in seen:
                continue
            seen.add(key)
            free = r.get("IS_FREE") == "무료"
            link = r.get("HMPG_ADDR") or r.get("ORG_LINK") or ""
            e = {"id": "S" + hashlib.md5((title + st).encode()).hexdigest()[:10], "title": title, "start": st, "end": en or st,
                 "place": r.get("PLACE", ""), "time": r.get("PRO_TIME", "") or "", "grade": trg.strip()[:30], "price": "" if free else (r.get("USE_FEE") or "")[:40],
                 "free": free, "kind": r.get("CODENAME", ""), "src": "seoul", "link": link.replace("http://", "https://"),
                 "img": (r.get("MAIN_IMG") or "").replace("http://", "https://")}
            adult = NOT_KID.search(title + " " + trg) or NOT_KID_TITLE.search(title) or (NOT_KID_TARGET.search(trg) and not KID_ONLY.search(trg)) \
                or not (KID_ONLY.search(trg) or KID_WORDS.search(text))   # '누구나'만으로는 아이 목록에 넣지 않음
            if adult:
                if not ADULT_SKIP.search(title + " " + trg):
                    ADULT.append(e)
                continue
            out.append(e)
    print(f"  서울시 문화행사 {gu} 아이·가족 {len(out)}건, 엄마·아빠 {len(ADULT)}건")
    return out


def seoul_yeyak(today):
    """서울시 공공서비스예약: 우리 구 체험·교육 (접수 중 / 안내 중) → 아이·가족은 out, 어른 대상은 ADULT"""
    if not SEOUL_KEY or C.get("sido") != "서울":
        return []
    gu = C.get("sgg", AREA)
    out, cafes, n0 = [], set(), len(ADULT)
    for svc in ("ListPublicReservationCulture", "ListPublicReservationEducation"):
        for r in seoul_get(svc, 1, 1000):
            if r.get("AREANM") != gu or r.get("SVCSTATNM") not in ("접수중", "안내중"):
                continue
            cat, trg = r.get("MINCLASSNM", ""), (r.get("USETGTINFO") or "").strip()
            title = html_unescape(r.get("SVCNM", ""))
            d10 = lambda k: str(r.get(k) or "")[:10]
            e = {"id": "R" + str(r.get("SVCID", "")), "title": title, "lib": r.get("PLACENM", ""), "target": trg[:40],
                 "place": r.get("PLACENM", ""), "start": d10("SVCOPNBGNDT"), "end": d10("SVCOPNENDDT"), "period": "",
                 "applyStart": d10("RCPTBGNDT"), "applyEnd": d10("RCPTENDDT"), "apply": "", "count": "",
                 "status": "접수중" if r.get("SVCSTATNM") == "접수중" else "접수전", "btn": "",
                 "free": r.get("PAYATNM") == "무료", "src": "yeyak", "kind": cat, "link": r.get("SVCURL", "")}
            adult = NOT_KID.search(title) or NOT_KID_TITLE.search(title) or (NOT_KID_TARGET.search(trg) and not KID_ONLY.search(trg)) \
                or (re.match(r"\s*성인", trg) and "불가" in trg) \
                or not (KID_ONLY.search(trg) or (cat in KID_CAT and re.search(r"제한없음|누구나", trg) and KID_WORDS.search(title)))
            if adult:
                if cat not in ("산림여가",) and not ADULT_SKIP.search(title + " " + trg):
                    ADULT.append(e)
                continue
            if cat == "서울형키즈카페":   # 날짜별로 여러 줄 → 곳마다 하나
                if r.get("PLACENM") in cafes:
                    continue
                cafes.add(r.get("PLACENM"))
            out.append(e)
    out.sort(key=lambda e: (e["status"] != "접수중", e["applyEnd"] or "9"))
    print(f"  서울시 공공서비스예약 {gu} 아이·가족 {len(out)}건 (키즈카페 {len(cafes)}곳), 엄마·아빠 {len(ADULT) - n0}건")
    return out[:40]


def html_unescape(s):
    import html
    return html.unescape(s or "").strip()

def main():
    today = datetime.now(KST).date()
    city, lib = [], []
    def norm(s):  # 같은 공연이 출처마다 조금 다르게 적혀도 하나로 보기
        s = re.sub(r"\[[^\]]*\]|\([^)]*\)|-\s*" + CN + "$|" + CN + "|가족|뮤지컬|어린이|연극|공연", "", s)
        return re.sub(r"\W", "", s)[:10]
    srcs = [("서울시 문화행사", seoul_culture), ("KOPIS", kopis_events), ("관광공사", tour_festivals), ("시 문화재단", ayac_events)]
    if _SIDO.get("events_tour") is False:   # 303(피트 c570ec): 관광공사 축제는 따로 검증할 때까지 이 지역에서는 수집 안 함(KOPIS 공연 먼저 공개)
        srcs = [x for x in srcs if x[0] != "관광공사"]
        print("  관광공사 축제: 이 지역 설정(events_tour=false)으로 건너뜀")
    SKEY = {"KOPIS": "kopis", "관광공사": "tour"}
    for name, fn in srcs:
        try:
            city += [e for e in fn(today) if all(norm(e["title"]) != norm(c["title"]) for c in city)]
            if name in SKEY and SKEY[name] not in SRC_STATUS:   # 303 v04(피트): 상태를 남기지 않고 끝나면 '실패'로 봄(정상 0건으로 공개 안 함)
                SRC_STATUS[SKEY[name]] = "실패"
        except Exception as e:
            print(f"{name} 실패:", _safe_err(e))
            if name in SKEY:   # 303 v04(피트): 예기치 않은 오류도 '실패'로 기록
                SRC_STATUS[SKEY[name]] = "실패"
    try:
        city += [e for e in culture_events(today) if all(norm(e["title"]) != norm(c["title"]) for c in city)]
    except Exception as e:
        print("문화포털 실패:", _safe_err(e))
    try:
        lib += libcms_events(today)
    except Exception as e:
        print("도서관 프로그램 실패:", _safe_err(e))
    try:
        lib += seoul_yeyak(today)
    except Exception as e:
        print("서울시 공공서비스예약 실패:", _safe_err(e))
    old = {}
    if os.path.exists("output/events.json"):
        try:
            old = json.load(open("output/events.json", encoding="utf-8"))
        except Exception:
            old = {}
    # 한 출처가 이번에 실패해서 0건이면, 그 출처의 지난 자료(아직 안 끝난 것)를 그대로 둔다
    # 300 v03(피트 ④): 상태를 기록하는 출처(KOPIS·관광공사)는 '실패'일 때만 지난 자료 유지 — '정상 0건'이면 지난 자료도 비움
    got = {e.get("src") for e in city}
    for e in old.get("city") or []:
        src = e.get("src")
        if src == "tour" and _SIDO.get("events_tour") is False:   # 303 v03(피트): 관광공사를 끈 지역은 지난 관광공사 자료도 다시 싣지 않음
            continue
        keep = (SRC_STATUS.get(src) == "실패") if src in SRC_STATUS else (src not in got)
        if keep and e.get("end", "") >= today.isoformat() and all(norm(e["title"]) != norm(c["title"]) for c in city):
            city.append(e)
    now_s = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
    src_updated = dict(old.get("src_updated") or {})   # 출처별 마지막 정상 수집 시각 — 실패한 출처는 지난 시각 그대로
    for k, v in SRC_STATUS.items():
        if v != "실패":
            src_updated[k] = now_s
    if not lib and old.get("lib"):
        lib = [e for e in old["lib"] if (e.get("end") or "9") >= today.isoformat()]
    city.sort(key=lambda e: (max(e["start"], today.isoformat()), e["title"]))
    lib.sort(key=lambda e: (e["status"] != "접수중", e.get("applyEnd") or "9", e["start"]))
    os.makedirs("output", exist_ok=True)
    # 303(피트 c570ec): 상태를 기록하는 출처가 모두 '실패'면 갱신 시각을 새로 쓰지 않음(지난 시각 그대로) — 오래된 자료가 최신처럼 공개되지 않게, gate 의 max_age_days 가 걸러냄
    all_failed = bool(SRC_STATUS) and all(v == "실패" for v in SRC_STATUS.values())
    upd = (old.get("updated_at") or "") if all_failed else datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")
    if all_failed:
        print("  모든 출처 실패 — 갱신 시각 유지:", upd or "(없음)")
    result = {"updated_at": upd,
              "source": ("서울시 문화행사·공공서비스예약·" if C.get("sido") == "서울" else "") + "공연예술통합전산망·한국관광공사·문화포털", "city": city, "lib": lib,
              "src_status": dict(SRC_STATUS), "src_updated": src_updated}   # 300 보완: 실패한 출처는 '실패'(지난 자료 유지), 정상 0건은 '정상 0건'
    for k, v in SRC_STATUS.items():
        print(f"  출처 상태 {k}: {v}")
    if not ADULT and old.get("adult"):   # 서울 API가 이번에 안 되면 지난 자료(안 끝난 것) 유지
        ADULT.extend(e for e in old["adult"] if (e.get("end") or "9") >= today.isoformat())
    if ADULT:   # 서울: 엄마·아빠 탭 (접수 중·가까운 날 먼저, 40개까지)
        t = today.isoformat()
        adult = [e for e in ADULT if (e.get("end") or "9") >= t]
        adult.sort(key=lambda e: (e.get("status", "접수중") != "접수중", max(e.get("start") or t, t), e["title"]))
        result["adult"] = adult[:40]
    with open("output/events.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print(f"공연·축제 {len(city)}건, 체험·교육 {len(lib)}건 저장")
    for e in city[:8]:
        print("  [행사]", e["start"], e["title"], "|", e["place"], "|", e["grade"], e["price"])
    for e in lib[:8]:
        print("  [교육]", e["status"], e["title"], "|", e["target"], e["applyEnd"])


if __name__ == "__main__":
    main()
