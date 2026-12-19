"""255 v03: app/seo.py fix_links 회귀 시험 (태그 href·src 만, 경로만, 쿼리·앵커 원문 보존, 스크립트·JSON-LD·본문·주석 보존)
사용: python3 tools/qa/fix_links_255_test.py  → 종료 0 = 전부 통과"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src = open(os.path.join(ROOT, "app", "seo.py"), encoding="utf-8").read(); ns = {"re": re}
exec(src[src.index("def fix_links"):src.index("def page(")], ns); f = ns["fix_links"]
C = [('<img src="/icon-192.png">', '<img src="/k/icon-192.png">'), ("<a href='/guide/events.html'>", "<a href='/k/guide/events'>"),
     ('<a href = "/guide/a/m/가오동.html#a">', '<a href = "/k/guide/a/m/가오동#a">'), ('<a href=/guide/x.html?y=1.html#z.html>', '<a href=/k/guide/x?y=1.html#z.html>'),
     ('<a href="/">', '<a href="/k/">'), ('<a href="/#bene">', '<a href="/k/#bene">'), ('<a href="https://hyoforest.com/x">', '<a href="https://hyoforest.com/x">'),
     ('<a href="//cdn.x/y">', '<a href="//cdn.x/y">'), ('<a href="#top">', '<a href="#top">'), ('<a href="guide/x.html">', '<a href="guide/x.html">'),
     ('<a href="/k/guide/">', '<a href="/k/guide/">'), ('<a data-href="/x">', '<a data-href="/x">'),
     ('<script type="application/ld+json">{"item":"/guide/","x":"href=\\"/a\\""}</script>', '<script type="application/ld+json">{"item":"/guide/","x":"href=\\"/a\\""}</script>'),
     ('<p>예: href="/guide/" 라고 쓰기</p>', '<p>예: href="/guide/" 라고 쓰기</p>'), ('<!-- <a href="/x"> -->', '<!-- <a href="/x"> -->'),
     ('<A HREF="/guide/q.html">', '<A HREF="/k/guide/q">'), ('<link rel="icon" href="/icon-192.png"/>', '<link rel="icon" href="/k/icon-192.png"/>'),
     ('<a href="/kx/">', '<a href="/k/kx/">'), ("<img alt=\"x\" src='/a b.png'>", "<img alt=\"x\" src='/k/a b.png'>"),
     ('<style>a[href="/x"]{}</style>', '<style>a[href="/x"]{}</style>')]
bad = 0
for c, w in C:
    g = f(c, "k"); ok = g == w; bad += not ok; print("통과" if ok else "실패", repr(c), "=>", repr(g))
print("실패 %d / %d" % (bad, len(C))); sys.exit(1 if bad else 0)
