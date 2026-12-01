#!/usr/bin/env python3
"""SEO 점검 0단계: 사이트를 한 번만 수집해 raw/ 에 저장한다 (조회만, 표준 라이브러리만).

사용: python3 collect.py https://example.com <출력폴더> [--max-pages 60] [--max-depth 3]
결과:
  raw/robots.txt, raw/llms.txt, raw/homepage.html
  raw/sitemap.json   — 사이트맵 URL 수·샘플
  raw/crawl.json     — 페이지별 상태·제목·설명·canonical·robots·h1·구조화 데이터 유형·본문 길이·내부 링크 수
  raw/summary.json   — 에이전트가 먼저 읽을 요약(문제 후보 개수 포함)
"""
import gzip, json, re, sys, time, urllib.parse, urllib.request
from collections import deque
from html.parser import HTMLParser
from pathlib import Path

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 seo-audit"
AI_BOTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "PerplexityBot",
           "Google-Extended", "Googlebot", "Yeti", "Bingbot", "CCBot", "Applebot-Extended"]


def fetch(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            if r.headers.get("Content-Encoding") == "gzip" or url.endswith(".gz"):
                try:
                    body = gzip.decompress(body)
                except OSError:
                    pass
            return {"status": r.status, "final": r.geturl(), "ctype": r.headers.get("Content-Type", ""),
                    "xrobots": r.headers.get("X-Robots-Tag", ""), "ms": int((time.time() - t) * 1000),
                    "body": body.decode("utf-8", "replace")}
    except urllib.error.HTTPError as e:
        return {"status": e.code, "final": url, "ctype": "", "xrobots": "", "ms": int((time.time() - t) * 1000), "body": ""}
    except Exception as e:  # noqa: BLE001
        return {"status": 0, "final": url, "ctype": "", "xrobots": "", "ms": 0, "body": "", "error": str(e)[:200]}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""; self.meta = {}; self.canonical = ""; self.h1 = []; self.links = []
        self.ld = []; self.hreflang = []; self.text = []; self.imgs = 0; self.imgs_noalt = 0
        self._in = None; self._skip = 0; self._buf = ""

    def handle_starttag(self, tag, a):
        a = {k: (v or "") for k, v in a}
        if tag in ("script", "style", "noscript"):
            self._skip += 1
            if tag == "script" and a.get("type") == "application/ld+json":
                self._in = "ld"; self._buf = ""
        elif tag == "title":
            self._in = "title"
        elif tag == "h1":
            self._in = "h1"; self._buf = ""
        elif tag == "meta":
            k = (a.get("name") or a.get("property") or "").lower()
            if k:
                self.meta[k] = a.get("content", "")
        elif tag == "link":
            rel = a.get("rel", "").lower()
            if rel == "canonical":
                self.canonical = a.get("href", "")
            if rel == "alternate" and a.get("hreflang"):
                self.hreflang.append(a["hreflang"])
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "img":
            self.imgs += 1
            if not a.get("alt", "").strip():
                self.imgs_noalt += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self._skip = max(0, self._skip - 1)
            if self._in == "ld":
                self.ld.append(self._buf); self._in = None
        elif tag == "title" and self._in == "title":
            self._in = None
        elif tag == "h1" and self._in == "h1":
            self.h1.append(self._buf.strip()); self._in = None

    def handle_data(self, d):
        if self._in == "ld":
            self._buf += d
        elif self._in == "title":
            self.title += d
        elif self._in == "h1":
            self._buf += d
        if not self._skip:
            self.text.append(d)


def ld_types(blocks):
    out = []
    def walk(x):
        if isinstance(x, dict):
            t = x.get("@type")
            if t:
                out.extend(t if isinstance(t, list) else [t])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for b in blocks:
        try:
            walk(json.loads(b))
        except Exception:  # noqa: BLE001
            out.append("INVALID_JSON")
    return out


def parse(url, r):
    p = Page()
    try:
        p.feed(r["body"])
    except Exception:  # noqa: BLE001
        pass
    text = re.sub(r"\s+", " ", " ".join(p.text)).strip()
    host = urllib.parse.urlparse(url).netloc
    internal = set()
    for h in p.links:
        u = urllib.parse.urljoin(r["final"], h).split("#")[0]
        pu = urllib.parse.urlparse(u)
        if pu.scheme in ("http", "https") and pu.netloc == host:
            internal.add(u)
    return {
        "url": url, "status": r["status"], "final": r["final"], "ms": r["ms"], "xrobots": r["xrobots"],
        "title": p.title.strip(), "title_len": len(p.title.strip()),
        "description": p.meta.get("description", ""), "desc_len": len(p.meta.get("description", "")),
        "robots": p.meta.get("robots", ""), "canonical": p.canonical,
        "og_title": p.meta.get("og:title", ""), "og_image": p.meta.get("og:image", ""),
        "naver_verify": bool(p.meta.get("naver-site-verification")),
        "google_verify": bool(p.meta.get("google-site-verification")),
        "h1": p.h1[:3], "h1_count": len(p.h1), "ld_types": ld_types(p.ld), "hreflang": p.hreflang,
        "text_len": len(text), "text_head": text[:400], "imgs": p.imgs, "imgs_noalt": p.imgs_noalt,
        "internal_links": len(internal), "_internal": sorted(internal),
    }


def robots_bots(txt):
    """봇별 Disallow: / 여부. 연속 User-agent 줄을 한 그룹으로 묶는다."""
    groups, cur, last_ua = {}, [], False
    for line in txt.splitlines():
        line = line.split("#")[0].strip()
        if ":" not in line:
            continue
        k, v = [s.strip() for s in line.split(":", 1)]
        k = k.lower()
        if k == "user-agent":
            if not last_ua:
                cur = []
            cur.append(v.lower()); groups.setdefault(v.lower(), []); last_ua = True
        elif k in ("disallow", "allow"):
            for ua in cur:
                groups[ua].append((k, v))
            last_ua = False
    def blocked(ua):
        rules = groups.get(ua.lower(), groups.get("*", []))
        return any(k == "disallow" and v == "/" for k, v in rules) and not any(k == "allow" and v == "/" for k, v in rules)
    return {b: {"named": b.lower() in groups, "blocked_root": blocked(b)} for b in AI_BOTS}


def sitemap_urls(base, robots_txt):
    cands = re.findall(r"(?im)^sitemap:\s*(\S+)", robots_txt) or [urllib.parse.urljoin(base, "/sitemap.xml")]
    seen, urls, files = set(), [], []
    q = deque(cands)
    while q and len(files) < 30:
        sm = q.popleft()
        if sm in seen:
            continue
        seen.add(sm)
        r = fetch(sm)
        files.append({"url": sm, "status": r["status"]})
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", r["body"])
        if "<sitemapindex" in r["body"]:
            q.extend(locs)
        else:
            urls.extend(locs)
    return {"files": files, "count": len(urls), "sample": urls[:50]}


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__); sys.exit(1)
    start, out = a[0].rstrip("/"), Path(a[1])
    max_pages = int(a[a.index("--max-pages") + 1]) if "--max-pages" in a else 60
    max_depth = int(a[a.index("--max-depth") + 1]) if "--max-depth" in a else 3
    raw = out / "raw"; raw.mkdir(parents=True, exist_ok=True)
    base = urllib.parse.urlparse(start)._replace(path="/", query="").geturl()

    rb = fetch(urllib.parse.urljoin(base, "/robots.txt"))
    (raw / "robots.txt").write_text(rb["body"])
    llms = fetch(urllib.parse.urljoin(base, "/llms.txt"))
    (raw / "llms.txt").write_text(llms["body"] if llms["status"] == 200 else "")
    sm = sitemap_urls(base, rb["body"] if rb["status"] == 200 else "")
    (raw / "sitemap.json").write_text(json.dumps(sm, ensure_ascii=False, indent=1))

    home = fetch(start)
    (raw / "homepage.html").write_text(home["body"])

    pages, seen, q = [], {start}, deque([(start, 0)])
    # 사이트맵 샘플도 크롤 대상에 섞어 깊은 페이지를 본다
    for u in sm["sample"][:15]:
        if u not in seen:
            seen.add(u); q.append((u, 1))
    while q and len(pages) < max_pages:
        u, d = q.popleft()
        r = home if u == start else fetch(u)
        if "html" not in r["ctype"] and u != start and r["status"] == 200:
            continue
        pg = parse(u, r); pages.append(pg)
        if d < max_depth:
            for v in pg["_internal"]:
                if v not in seen and not re.search(r"\.(png|jpe?g|gif|svg|webp|pdf|zip|mp4)$", v, re.I):
                    seen.add(v); q.append((v, d + 1))
        time.sleep(0.3)
    for pg in pages:
        pg.pop("_internal", None)
    (raw / "crawl.json").write_text(json.dumps(pages, ensure_ascii=False, indent=1))

    ok = [p for p in pages if p["status"] == 200]
    titles = {}
    for p in ok:
        titles.setdefault(p["title"], []).append(p["url"])
    summary = {
        "site": base, "collected_at": time.strftime("%Y-%m-%d %H:%M"),
        "robots_status": rb["status"], "ai_bots": robots_bots(rb["body"]) if rb["status"] == 200 else "robots 없음",
        "llms_txt": {"status": llms["status"], "bytes": len(llms["body"])},
        "sitemap": {"files": sm["files"][:10], "url_count": sm["count"]},
        "pages_crawled": len(pages), "status_non200": [(p["url"], p["status"]) for p in pages if p["status"] != 200][:30],
        "home": {k: next((p for p in pages if p["url"] == start), {}).get(k) for k in
                 ("title", "description", "canonical", "robots", "ld_types", "text_len", "naver_verify", "google_verify", "ms")},
        "issues": {
            "no_title": [p["url"] for p in ok if not p["title"]][:20],
            "dup_title": {t: u[:5] for t, u in titles.items() if len(u) > 1 and t},
            "title_too_long(>60)": [p["url"] for p in ok if p["title_len"] > 60][:20],
            "no_description": [p["url"] for p in ok if not p["description"]][:20],
            "no_canonical": [p["url"] for p in ok if not p["canonical"]][:20],
            "noindex": [p["url"] for p in ok if "noindex" in (p["robots"] + p["xrobots"]).lower()][:20],
            "h1_not_one": [(p["url"], p["h1_count"]) for p in ok if p["h1_count"] != 1][:20],
            "thin_text(<300자)": [(p["url"], p["text_len"]) for p in ok if p["text_len"] < 300][:20],
            "no_structured_data": [p["url"] for p in ok if not p["ld_types"]][:20],
            "img_no_alt": [(p["url"], p["imgs_noalt"]) for p in ok if p["imgs_noalt"]][:20],
            "slow(>2500ms)": [(p["url"], p["ms"]) for p in ok if p["ms"] > 2500][:20],
        },
    }
    summary["issue_counts"] = {k: len(v) for k, v in summary["issues"].items()}
    (raw / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps({"pages": len(pages), "sitemap_urls": sm["count"], "issue_counts": summary["issue_counts"],
                      "out": str(raw)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
