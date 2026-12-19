"""255 v03: 검색 안내 페이지 링크 검사 — 운영 배포(cf-apps)와 같은 순서로 실제 파일을 만든 뒤 검사한다.
  1) app/build.py --out <임시>     (실제 앱·아이콘·글꼴 — 가짜 빈 파일 없음)
  2) app/seo.py --out <임시> --data <자료>
  3) 안내 페이지의 HTML 태그 href·src 를 모두 읽어
     - 사이트 안 주소는 /<구>/ 로 시작하고, 만든 파일 안에 실제로 있어야 함
     - canonical·og:url 은 https://hyoforest.com/<구>/guide/… 로 그 페이지 자신을 가리켜야 함
     - 구마다 안내 페이지 수가 최소 기준 이상이어야 함
사용: python3 tools/qa/guide_links_255.py [--data data] [--fake-events] [--seo <다른 seo.py>] [--min 20]
--fake-events: 가상 행사 자료를 넣어 행사 페이지·작은따옴표 링크까지 만든다(가상 자료, 운영 자료 안 바꿈).
--seo: 비교용(예: 수정 전 seo.py). 종료 코드 0 = 문제 0건, 1 = 문제 있음."""
import argparse, glob, json, os, re, shutil, subprocess, sys, tempfile
from html.parser import HTMLParser
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
ap = argparse.ArgumentParser(); ap.add_argument("--data", default=os.path.join(ROOT, "data")); ap.add_argument("--fake-events", action="store_true")
ap.add_argument("--seo", default=os.path.join(ROOT, "app", "seo.py")); ap.add_argument("--min", type=int, default=20); a = ap.parse_args()
cities = list(json.load(open(os.path.join(ROOT, "app", "cities.json"), encoding="utf-8"))["cities"])
tmp = tempfile.mkdtemp(); data = a.data
try:
    if a.fake_events:
        data = os.path.join(tmp, "data"); shutil.copytree(a.data, data)
        for k in cities:
            json.dump({"updated": "2026-12-19 10:00", "city": [{"title": "(가상) 겨울 체험", "place": "가상 센터", "start": "2099-12-28", "end": "2099-12-30"}],
                       "lib": [{"title": "(가상) 독서교실", "lib": "가상 도서관", "start": "2099-01-05"}]}, open(os.path.join(data, k, "events.json"), "w"), ensure_ascii=False)
    out = os.path.join(tmp, "all")
    subprocess.run([sys.executable, os.path.join(ROOT, "app", "build.py"), "--out", out], check=True, stdout=subprocess.DEVNULL, cwd=ROOT)
    subprocess.run([sys.executable, a.seo, "--out", out, "--data", data], check=True, stdout=subprocess.DEVNULL, cwd=ROOT)
    class P(HTMLParser):
        def __init__(s): super().__init__(); s.refs = []; s.canon = s.og = None
        def handle_starttag(s, t, at):
            d = dict(at)
            for k in ("href", "src"):
                if d.get(k): s.refs.append((t, k, d[k]))
            if t == "link" and (d.get("rel") or "").lower() == "canonical": s.canon = d.get("href")
            if t == "meta" and d.get("property") == "og:url": s.og = d.get("content")
    bad, per, nref = [], {}, 0
    for f in sorted(glob.glob(out + "/*/guide/**/*.html", recursive=True)):
        rel = f[len(out):]; city = rel.split("/")[1]; per[city] = per.get(city, 0) + 1
        p = P(); p.feed(open(f, encoding="utf-8").read()); nref += len(p.refs)
        me = "https://hyoforest.com" + re.sub(r"(/index)?\.html$", "", rel).rstrip("/") 
        for nm, v in (("canonical", p.canon), ("og:url", p.og)):
            if v is not None and v.rstrip("/") != me: bad.append((rel, nm, v, "자기 주소 아님 (기대 " + me + ")"))
        for t, k, v in p.refs:
            if v.startswith(("http://", "https://", "//", "#", "mailto:", "tel:", "data:")): continue
            path = re.split(r"[?#]", v)[0]
            if not path.startswith("/" + city + "/"): bad.append((rel, k, v, "구 경로 아님")); continue
            tgt = out + path
            if not (os.path.isfile(tgt) or os.path.isfile(tgt.rstrip("/") + "/index.html") or os.path.isfile(tgt + ".html")): bad.append((rel, k, v, "대상 없음"))
    few = [c for c in cities if per.get(c, 0) < a.min]
    for c in few: bad.append((c, "페이지 수", per.get(c, 0), "최소 %d 미만" % a.min))
    print("seo:", os.path.relpath(a.seo, ROOT), "· 구별 페이지", {c: per.get(c, 0) for c in cities}, "· 합계", sum(per.values()), "· href·src", nref, "· 문제", len(bad),
          "· 행사 페이지", len(glob.glob(out + "/*/guide/events.html")))
    for b in bad[:20]: print("  ", b)
    sys.exit(1 if bad else 0)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
