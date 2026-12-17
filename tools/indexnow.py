#!/usr/bin/env python3
"""249 (2026-12-17 대표 지시): IndexNow — 바뀐 검색용 페이지만 검색엔진(빙 등)에 바로 알림.

쓰는 곳: airang-stats cf-apps 가 운영에 새로 올린 직후(배포가 실제로 일어난 때만).
- 사이트맵(<도시>/sitemap.xml)에 있는 주소만 다룬다 → 공개 검문을 통과해 나간 페이지만.
- 페이지 파일 지문(sha256)을 기록 파일과 비교해 '바뀐 것'만 보낸다(안 바뀐 주소를 매번 보내지 않음 — IndexNow 권고).
- 보내는 값: 주소 목록·호스트·확인 열쇠(공개용 — 사이트에 그대로 걸려 있는 값). 개인정보 없음.
- 한 번에 최대 10,000개(IndexNow 한도). 실패해도 배포는 그대로(경고만).

사용: python3 tools/indexnow.py --out all --state deployed/indexnow.json [--dry-run]
"""
import argparse, hashlib, json, os, re, sys, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "..", "app", "cities.json"), encoding="utf-8"))
KEY = open(os.path.join(HERE, "..", "app", "indexnow_key.txt"), encoding="utf-8").read().strip()
ENDPOINT = "https://api.indexnow.org/indexnow"
MAX = 10000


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
                urls[u] = hashlib.sha256(open(f, "rb").read()).hexdigest()[:16]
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
    changed = [u for u, h in sorted(now.items()) if old.get(u) != h][:MAX]
    print(f"IndexNow: 사이트맵 주소 {len(now)}개 중 바뀐 것 {len(changed)}개")
    if not changed:
        return 0
    host = urllib.parse.urlparse(site_base()).hostname
    body = {"host": host, "key": KEY, "keyLocation": f"{site_base()}/{KEY}.txt", "urlList": changed}
    if a.dry_run:
        print(json.dumps({**body, "urlList": changed[:5] + (["…"] if len(changed) > 5 else [])}, ensure_ascii=False, indent=1)); return 0
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(), headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:
        print(f"::warning::IndexNow 보내기 실패(배포는 그대로): {e}"); return 0
    if code in (200, 202):
        os.makedirs(os.path.dirname(os.path.abspath(a.state)), exist_ok=True)
        json.dump(now, open(a.state, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
        print(f"IndexNow 알림 완료 (응답 {code}) — 기록 저장")
    else:
        print(f"::warning::IndexNow 응답 {code} — 기록은 저장하지 않음(다음 배포 때 다시 보냄)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
