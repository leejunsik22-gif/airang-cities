"""[클로드] 303 대전 5교 홈페이지 주소가 실제 그 학교 누리집인지 — 응답 코드·최종 주소(호스트)·제목만 출력"""
import re, urllib.request, urllib.parse
L = [("대전과학고", "http://djshs.djsch.kr"), ("대전동신과학고", "http://ddsciencehs.djsch.kr"), ("대전외고", "http://djflhs.djsch.kr"),
     ("대전대성고", "http://daeseong.hs.kr/"), ("대전대신고", "http://dshs.kr")]
for n, u in L:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=25)
        b = r.read(200000).decode("utf-8", "ignore")
        t = re.search(r"<title[^>]*>(.*?)</title>", b, re.S | re.I)
        title = re.sub(r"\s+", " ", t.group(1)).strip()[:80] if t else "-"
        has = n.replace("대전", "") in b or n in b
        print(f"{n} | {u} | HTTP {r.status} | 최종 {urllib.parse.urlsplit(r.geturl()).netloc} | 제목 {title} | 학교이름 본문 포함 {has}", flush=True)
    except Exception as e:
        print(f"{n} | {u} | 오류 {type(e).__name__} {str(e)[:60]}", flush=True)
