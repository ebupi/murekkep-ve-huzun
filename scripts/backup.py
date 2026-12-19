#!/usr/bin/env python3
"""Blogger blogunun tam yedeğini alır.

Çıktı (backup/):
  feed.json            Blogger JSON feed'i (ham)
  posts/<slug>.html    her yazının orijinal HTML gövdesi
  images/<slug>-N.ext  yazılardaki görsellerin tam çözünürlüklü kopyaları
  videos/<slug>-N.mp4  Blogger'a yüklenmiş videolar
  manifest.json        yazı başına başlık, tarih, etiket, görsel, link ve iframe listesi
"""
import json
import os
import re
import sys
import urllib.request
from html.parser import HTMLParser

BLOG = "https://ebupix.blogspot.com"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backup")
UA = {"User-Agent": "Mozilla/5.0 (blog-backup)"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(), r.headers.get("Content-Type", "")


def full_res(url):
    """Blogger görsel adresini en yüksek çözünürlüğe çevirir."""
    url = re.sub(r"/(s\d+|w\d+-h\d+(-[a-z]+)?)(-rw)?/", "/s0/", url)
    url = re.sub(r"=(s|w)\d+[^/]*$", "=s0", url)
    return url


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.imgs, self.links, self.iframes = [], [], []
        self._a = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "img" and a.get("src"):
            self.imgs.append(a["src"])
        elif tag == "iframe" and a.get("src"):
            self.iframes.append(a["src"])
        elif tag == "a" and a.get("href"):
            self._a = {"href": a["href"], "text": ""}

    def handle_data(self, data):
        if self._a is not None:
            self._a["text"] += data

    def handle_endtag(self, tag):
        if tag == "a" and self._a is not None:
            self._a["text"] = self._a["text"].strip()
            self.links.append(self._a)
            self._a = None


def ext_for(ctype, url):
    for k, v in {"jpeg": ".jpg", "png": ".png", "gif": ".gif", "webp": ".webp"}.items():
        if k in ctype:
            return v
    m = re.search(r"\.(jpe?g|png|gif|webp)$", url, re.I)
    return "." + m.group(1).lower() if m else ".jpg"


def main():
    os.makedirs(os.path.join(ROOT, "posts"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "images"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "videos"), exist_ok=True)
    feed_path = os.path.join(ROOT, "feed.json")
    if "--refresh" in sys.argv or not os.path.exists(feed_path):
        data, _ = get(BLOG + "/feeds/posts/default?alt=json&max-results=500")
        open(feed_path, "wb").write(data)
    feed = json.load(open(feed_path, encoding="utf-8"))["feed"]

    manifest, errors = [], []
    for e in feed["entry"]:
        url = next(l["href"] for l in e["link"] if l["rel"] == "alternate")
        slug = os.path.splitext(url.rstrip("/").split("/")[-1])[0]
        html = e["content"]["$t"]
        open(os.path.join(ROOT, "posts", slug + ".html"), "w", encoding="utf-8").write(html)

        c = Collector()
        c.feed(html)
        images = []
        for i, src in enumerate(dict.fromkeys(c.imgs), 1):
            item = {"original": src, "file": None}
            for candidate in (full_res(src), src):
                try:
                    data, ctype = get(candidate)
                    name = f"{slug}-{i}{ext_for(ctype, candidate)}"
                    open(os.path.join(ROOT, "images", name), "wb").write(data)
                    item.update(file=name, downloaded_from=candidate, bytes=len(data))
                    break
                except Exception as ex:  # noqa: BLE001
                    item["error"] = str(ex)
            if not item["file"]:
                errors.append(f"{slug}: {src}")
            images.append(item)

        videos = []
        for j, src in enumerate(c.iframes, 1):
            v = {"embed": src, "file": None}
            if "blogger.com/video.g" in src:
                try:
                    page = get(src)[0].decode("utf-8", "replace")
                    m = re.search(r'&quot;(https://[^&]+?googlevideo\.com/videoplayback\?[^&]+?)&quot;', page)
                    if m:
                        vurl = m.group(1).encode().decode("unicode_escape")
                        data, _ = get(vurl)
                        name = f"{slug}-{j}.mp4"
                        open(os.path.join(ROOT, "videos", name), "wb").write(data)
                        v.update(file=name, bytes=len(data))
                except Exception as ex:  # noqa: BLE001
                    v["error"] = str(ex)
                if not v["file"]:
                    errors.append(f"{slug}: video {src[:60]}")
            videos.append(v)

        manifest.append({
            "slug": slug,
            "title": e["title"]["$t"],
            "published": e["published"]["$t"],
            "updated": e["updated"]["$t"],
            "url": url,
            "labels": [c_["term"] for c_ in e.get("category", [])],
            "images": images,
            "links": c.links,
            "iframes": c.iframes,
            "videos": videos,
        })
        print(f"✓ {slug}  ({len(images)} görsel, {len(c.links)} link, {len(c.iframes)} iframe)")

    json.dump(manifest, open(os.path.join(ROOT, "manifest.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(f"\n{len(manifest)} yazı yedeklendi. Hatalı görsel: {len(errors)}")
    for err in errors:
        print("  ✗", err)


if __name__ == "__main__":
    main()
