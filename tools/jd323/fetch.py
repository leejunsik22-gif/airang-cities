"""323 시험 수집기 초안 — 키·활용신청 없이 공공데이터포털 '파일 데이터'를 내려받아 대전 5개 구로 나눔(비공개 staging).
대상: 15178228 꿈나무사랑카드 참여업체(대전시, 월간) · 15178402 온통대전 가맹점(대전시, 분기) · 15172358 착한가격업소(행안부, 분기) · 15171938 대전교육청 고시공고(채용 글만)
개인 이름·개인 연락처는 저장하지 않음(업체 대표번호만, 있으면). 키 사용 0.
"""
import json, os, re, sys, time, urllib.request, urllib.parse, http.cookiejar, io, csv
BASE = "https://www.data.go.kr"
OUT = "staging/323"
DS = {"15178228": "kkum", "15178402": "ontong", "15172358": "goodprice", "15171938": "dje_notice"}
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
UA = {"User-Agent": "Mozilla/5.0 (hyoforest-323-test)"}
def get(url, data=None, ref=None, t=40):
    h = dict(UA); 
    if ref: h["Referer"] = ref
    if data is not None: data = urllib.parse.urlencode(data).encode(); h["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"; h["X-Requested-With"] = "XMLHttpRequest"
    r = op.open(urllib.request.Request(url, data=data, headers=h), timeout=t)
    return r.read(), r.headers
def log(*a): print(*a, flush=True)
os.makedirs(OUT + "/raw", exist_ok=True)
res = {}
for pk, name in DS.items():
    page = f"{BASE}/data/{pk}/fileData.do"
    try:
        html, _ = get(page)
        s = html.decode("utf-8", "replace")
        uddi = sorted(set(re.findall(r"uddi:[0-9a-f\-_]+", s)))
        calls = re.findall(r"fn_fileDataDown\(([^)]*)\)", s) + re.findall(r"fileDetailSn['\"]?\s*[:=]\s*['\"]?(\d+)", s)
        log(pk, name, "page", len(s), "uddi", uddi[:3], "calls", calls[:3])
        got = None
        for u in uddi[:3]:
            for sn in ("1", "2"):
                try:
                    b, h = get(BASE + "/tcs/dss/selectFileDataDownload.do", {"publicDataPk": pk, "publicDataDetailPk": u, "fileDetailSn": sn}, ref=page)
                    j = json.loads(b.decode("utf-8", "replace"))
                    log("  meta", u, sn, {k: j.get(k) for k in list(j)[:8]})
                    af = j.get("atchFileId") or (j.get("fileDataRegistVO") or {}).get("atchFileId")
                    fs = j.get("fileDetailSn") or sn
                    if af:
                        b2, h2 = get(f"{BASE}/cmm/cmm/fileDownload.do?atchFileId={af}&fileDetailSn={fs}", ref=page, t=90)
                        cd = h2.get("Content-Disposition", "")
                        log("  file", len(b2), cd[:120])
                        if len(b2) > 200: got = (b2, cd); break
                except Exception as e:
                    log("  try fail", u, sn, type(e).__name__, str(e)[:120])
            if got: break
        if got:
            ext = ".xlsx" if got[0][:2] == b"PK" else ".csv"
            open(f"{OUT}/raw/{name}{ext}", "wb").write(got[0]); res[name] = {"ok": True, "bytes": len(got[0]), "ext": ext}
        else:
            res[name] = {"ok": False}
    except Exception as e:
        log(pk, name, "FAIL", type(e).__name__, str(e)[:160]); res[name] = {"ok": False, "err": type(e).__name__}
json.dump(res, open(f"{OUT}/fetch_result.json", "w"), ensure_ascii=False, indent=1)
log("RESULT", json.dumps(res, ensure_ascii=False))
