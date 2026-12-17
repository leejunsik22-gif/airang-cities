#!/usr/bin/env python3
"""249 (2026-12-17 대표 지시): IndexNow — 바뀐 검색용 페이지만 검색엔진(빙 등)에 바로 알림.

쓰는 곳: airang-stats cf-apps 가 운영에 새로 올린 직후(배포가 실제로 일어난 때만).
- 사이트맵(<도시>/sitemap.xml)에 있는 주소만 다룬다 → 공개 검문을 통과해 나간 페이지만.
- 페이지 파일 지문(sha256)을 기록 파일과 비교해 '바뀐 것'만 보낸다(안 바뀐 주소를 매번 보내지 않음 — IndexNow 권고).
- 보내는 값: 주소 목록·호스트·확인 열쇠(공개용 — 사이트에 그대로 걸려 있는 값). 개인정보 없음.
- 한 번에 최대 10,000개(IndexNow 한도). 실패해도 배포는 그대로(경고만).

사용: python3 tools/indexnow.py --out all --state deployed/indexnow.json [--dry-run]
"""
import argparse, hashlib, json, os, re, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "..", "app", "cities.json"), encoding="utf-8"))
KEY = open(os.path.join(HERE, "..", "app", "indexnow_key.txt"), encoding="utf-8").read().strip()
ENDPOINT = "https://api.indexnow.org/indexnow"
MAX = 10000
PROD_HOSTS = {"hyoforest.com"}   # 249(피트 보완): 운영 도메인만
# 249(피트 재검수 보완): '갱신 시각 표시'만 지문에서 뺀다(마지막 갱신·확인일·기준일 뒤 날짜). 본문 날짜(방학·졸업식 등)는 그대로 → 일정이 바뀌면 알림
_D = r"\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?|\d{4}\.\s?\d{1,2}\.\s?\d{1,2}\.?|\d{4}년\s?\d{1,2}월\s?\d{1,2}일"
DATE_RE = re.compile(r"(마지막 갱신|확인일|기준일|갱신일|업데이트)\s*[:·]?\s*(?:" + _D + ")")


def fingerprint(path):
    t = open(path, "rb").read().decode("utf-8", "replace")
    return hashlib.sha256(DATE_RE.sub(r"\1", t).encode()).hexdigest()[:16]


def site_base():
    return CFG.get("base", "https://hyoforest.com").rstrip("/")


def url_to_file(out, base, url):
    if not url.startswith(base + "/"):
        return None
    p = urllib.parse.unquote(url[len(base) + 1:])
    if ".." in p.split("/"):
        return None
    cands = [p + "index.html"] if p.endswith("/") or p == "" else [p + ".html", p + "/index.html", p]
    for c in cands:
        f = os.path.join(out, c)
        if os.path.isfile(f):
            return f
    return None


def collect(out):
    base = site_base(); urls = {}
    for k in list(CFG["cities"]) + ["entry"]:
        sm = os.path.join(out, k, "sitemap.xml")
        if not os.path.isfile(sm):
            continue
        for u in re.findall(r"<loc>([^<]+)</loc>", open(sm, encoding="utf-8").read()):
            f = url_to_file(out, base, u)
            if f:
                urls[u] = fingerprint(f)
    return urls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--state", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9-]{8,128}", KEY):
        print("::warning::IndexNow 열쇠 형식이 이상함 — 건너뜀"); return 0
    keyfile = os.path.join(a.out, KEY + ".txt")
    if not os.path.isfile(keyfile) or open(keyfile, encoding="utf-8").read().strip() != KEY:
        print("::warning::IndexNow 확인 파일이 빌드에 없음 — 건너뜀"); return 0
    now = collect(a.out)
    try:
        old = json.load(open(a.state, encoding="utf-8"))
    except Exception:
        old = {}
    changed = [u for u, h in sorted(now.items()) if old.get(u) != h]
    gone = sorted(u for u in old if u not in now)   # 249(피트 보완): 사이트맵에서 빠진(삭제·공개 중단) 주소도 알림 → 검색엔진이 다시 와서 없어진 것을 확인
    host = urllib.parse.urlparse(site_base()).hostname
    if host not in PROD_HOSTS:
        print(f"IndexNow: 운영 도메인이 아님({host}) — 건너뜀"); return 0
    send = [u for u in (changed + gone) if urllib.parse.urlparse(u).hostname == host][:MAX]
    print(f"IndexNow: 사이트맵 주소 {len(now)}개 · 바뀐 것 {len(changed)}개 · 빠진 것 {len(gone)}개 → 보낼 것 {len(send)}개")
    if not send:
        if gone or old != now: json.dump(now, open(a.state, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
        return 0
    changed = send
    body = {"host": host, "key": KEY, "keyLocation": f"{site_base()}/{KEY}.txt", "urlList": changed}
    if a.dry_run:
        print(json.dumps({**body, "urlList": changed[:5] + (["…"] if len(changed) > 5 else [])}, ensure_ascii=False, indent=1)); return 0
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(), headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    code = None
    for attempt in range(2):   # 249(피트 보완): 429(요청 과다)면 60초 쉬고 한 번 더
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                code = r.status
        except urllib.error.HTTPError as e:
            code = e.code
        except Exception as e:
            print(f"::warning::IndexNow 보내기 실패(배포는 그대로, 다음 배포 때 다시 보냄): {e}"); return 0
        if code == 429 and attempt == 0:
            print("IndexNow 429 — 60초 뒤 다시 시도"); time.sleep(60); continue
        break
    if code in (200, 202):
        os.makedirs(os.path.dirname(os.path.abspath(a.state)), exist_ok=True)
        json.dump(now, open(a.state, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
        print(f"IndexNow 알림 완료 (응답 {code}) — 기록 저장")
    else:
        print(f"::warning::IndexNow 응답 {code} — 기록은 저장하지 않음(다음 배포 때 다시 보냄)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
