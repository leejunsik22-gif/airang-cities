"""255: 검색 안내 페이지(app/seo.py 생성물)의 href·src 를 HTML 파서로 모두 읽어
사이트 안 주소가 /<구>/ 로 시작하고 생성물 안에 실제로 있는지 검사한다.
  python3 tools/qa/guide_links_255.py [--data data] [--fake-events]
--fake-events: 가상 행사 자료를 넣어 행사 페이지·작은따옴표 링크까지 만든다(가상 자료, 운영 자료 안 바꿈).
종료 코드 0 = 문제 0건, 1 = 문제 있음."""
import argparse, glob, json, os, shutil, subprocess, sys, tempfile
from html.parser import HTMLParser
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
ap = argparse.ArgumentParser(); ap.add_argument("--data", default=os.path.join(ROOT, "data")); ap.add_argument("--fake-events", action="store_true"); a = ap.parse_args()
cities = list(json.load(open(os.path.join(ROOT, "app", "cities.json"), encoding="utf-8"))["cities"])
tmp = tempfile.mkdtemp(); data = a.data
if a.fake_events:
    data = os.path.join(tmp, "data"); shutil.copytree(a.data, data)
    for k in cities:
        json.dump({"updated": "2026-12-19 10:00", "city": [{"title": "(가상) 겨울 체험", "place": "가상 센터", "start": "2099-12-28", "end": "2099-12-30"}],
                   "lib": [{"title": "(가상) 독서교실", "lib": "가상 도서관", "start": "2099-01-05"}]}, open(os.path.join(data, k, "events.json"), "w"), ensure_ascii=False)
out = os.path.join(tmp, "out")
for k in cities + ["entry"]:
    os.makedirs(os.path.join(out, k)); open(os.path.join(out, k, "index.html"), "w").close(); open(os.path.join(out, k, "icon-192.png"), "w").close()   # cf-apps 가 구마다 앱·아이콘을 둠
subprocess.run([sys.executable, os.path.join(ROOT, "app", "seo.py"), "--out", out, "--data", data], check=True, stdout=subprocess.DEVNULL)
refs = []
class P(HTMLParser):
    def handle_starttag(s, t, at):
        for k, v in at:
            if k in ("href", "src") and v: refs.append((s.f, k, v))
pages = glob.glob(out + "/*/guide/**/*.html", recursive=True)
for f in pages:
    p = P(); p.f = f; p.feed(open(f, encoding="utf-8").read())
bad = []
for f, k, v in refs:
    city = f[len(out) + 1:].split("/")[0]
    if v.startswith(("http://", "https://", "//", "#", "mailto:", "tel:")): continue
    path = v.split("#")[0].split("?")[0]
    if not path.startswith("/" + city + "/"): bad.append((f[len(out):], v, "구 경로 아님")); continue
    t = out + path
    if not (os.path.isfile(t) or os.path.isfile(t.rstrip("/") + "/index.html") or os.path.isfile(t + ".html")): bad.append((f[len(out):], v, "대상 없음"))
print(f"페이지 {len(pages)} · href·src {len(refs)} · 문제 {len(bad)} · 행사 링크 {sum(1 for _, _, v in refs if 'guide/events' in v)}")
for b in bad[:20]: print(" ", b)
shutil.rmtree(tmp); sys.exit(1 if bad else 0)
