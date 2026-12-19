#!/usr/bin/env python3
"""backup/ içindeki Blogger yazılarını sitenin kendi şiir biçimine çevirir.

Çıktı: content/siirler/<slug>.siir   ve görseller/videolar assets/medya/ altına kopyalanır.

Şiir dosyası biçimi (bkz. README):
    ---
    başlık: Eylüldü
    tarih: 2024-09-25
    şair: Cemal Süreya
    kapak: eyluldu-1.jpg
    müzik: 🧿 | https://... | Şarkı adı
    ---
    mısra
    mısra

    (boş satır = yeni kıta)
Satır içi: **kalın**, _eğik_, ==vurgulu==, [metin](adres)
Blok: ::görsel dosya.jpg | adres   ::video dosya.mp4   ::youtube KİMLİK
"""
import json
import os
import re
import shutil
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BACKUP = os.path.join(BASE, "backup")
OUT = os.path.join(BASE, "content", "siirler")
MEDIA = os.path.join(BASE, "assets", "medya")

BLOCK = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "tr", "table", "ul", "ol", "center"}
NEUTRAL = {"#f0f0f0", "#ffffff", "white", "#e2e8f0", "#050505", "black", "#000000",
           "#aaaaaa", "#888888", "#888", "rgb(255, 255, 255)", "rgb(0, 0, 0)", "inherit"}

ACCENTS = ("==", "++", "^^")   # 1., 2., 3. vurgu rengi

TR = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")


def slugify(text):
    s = text.translate(TR).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "siir"


def optimize(src, dest_dir, stem):
    """Görseli web için küçültür (macOS `sips`). Ana görsel 1400px, kart küçüğü 560px (bkz. scripts/gorseller.py).
    sips yoksa dosya olduğu gibi kopyalanır. Dönüş: ana dosyanın adı."""
    import subprocess
    ext = os.path.splitext(src)[1].lower()
    if not shutil.which("sips"):
        name = stem + ext
        shutil.copy2(src, os.path.join(dest_dir, name))
        return name
    alpha = "hasAlpha: yes" in subprocess.run(["sips", "-g", "hasAlpha", src],
                                               capture_output=True, text=True).stdout
    fmt, out_ext = ("png", ".png") if alpha else ("jpeg", ".jpg")
    for suffix, size, q in (("", 1400, "70"), ("-k", 560, "62")):
        dest = os.path.join(dest_dir, stem + suffix + out_ext)
        subprocess.run(["sips", "-Z", str(size), "-s", "format", fmt,
                        *(["-s", "formatOptions", q] if fmt == "jpeg" else []),
                        src, "--out", dest], capture_output=True, check=True)
    return stem + out_ext


def yt_id(url):
    u = urlparse(url)
    if "youtu.be" in u.netloc:
        return u.path.strip("/")
    if "/shorts/" in u.path or "/embed/" in u.path:
        return u.path.rstrip("/").split("/")[-1]
    return parse_qs(u.query).get("v", [None])[0]


class PoemParser(HTMLParser):
    """HTML'i satır/kıta yapısına ve basit satır içi işaretlere indirger.

    Her satır, (metin, işaretler) parçalarından oluşur; işaretler satır sonunda
    kapanır, böylece bir vurgu hiçbir zaman birden çok satıra taşmaz.
    """

    def __init__(self, images, videos):
        super().__init__(convert_charrefs=True)
        self.images = images      # original src -> yerel dosya adı
        self.videos = videos      # iframe src  -> yerel dosya adı
        self.lines = [[]]         # her satır: [(metin, frozenset(işaret))]
        self.stack = []           # (tag, işaretler, blok_başlangıç_satırı)
        self.link = None
        self.skip = 0
        self.palette = []         # yazıda görülen vurgu renkleri, sırayla

    # --- yardımcılar
    def marks(self):
        out = set()
        for _, m, _ in self.stack:
            out |= m
        return frozenset(out)

    def cur_text(self):
        return "".join(t for t, _ in self.lines[-1]).strip()

    def br(self):
        self.lines.append([])

    def soft_break(self):
        if self.cur_text():
            self.lines.append([])

    def stanza_break(self):
        self.soft_break()
        if len(self.lines) >= 2 and "".join(t for t, _ in self.lines[-2]).strip():
            self.lines.append([])

    def write(self, s, marks=None):
        if self.link is not None:
            self.link["text"] += s
        else:
            self.lines[-1].append((s, self.marks() if marks is None else marks))

    def emit_block(self, text):
        self.soft_break()
        self.lines[-1] = [(text, frozenset())]
        self.lines.append([])

    # --- olaylar
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("style", "script"):
            self.skip += 1
            return
        if tag == "br":
            if self.link is None:
                self.br()
            return
        if tag == "img":
            local = self.images.get(a.get("src"))
            if local:
                target = self.link["href"] if self.link and "googleusercontent" not in self.link["href"] else ""
                if self.link:
                    self.link["has_img"] = True
                self.emit_block(f"::görsel {local}" + (f" | {target}" if target else ""))
            return
        if tag == "iframe":
            src = a.get("src", "")
            if self.videos.get(src):
                self.emit_block(f"::video {self.videos[src]}")
            elif "youtube" in src:
                self.emit_block(f"::youtube {yt_id(src)}")
            return
        marks = set()
        style = (a.get("style") or "").lower()
        if tag in ("b", "strong") or re.search(r"font-weight:\s*(bold|[6-9]00)", style):
            marks.add("**")
        if tag in ("i", "em") or "font-style: italic" in style:
            marks.add("_")
        m = re.search(r"(?<![-\w])color:\s*([^;]+)", style)
        if m and m.group(1).strip() not in NEUTRAL:
            color = m.group(1).strip()
            if color not in self.palette:
                self.palette.append(color)
            marks.add(ACCENTS[min(self.palette.index(color), len(ACCENTS) - 1)])
        elif m and set(ACCENTS) & self.marks():
            marks.add("!=")  # nötr renk: dıştaki vurguyu iptal et
        if tag == "a" and a.get("href"):
            self.link = {"href": a["href"], "text": "", "has_img": False}
        if tag in BLOCK:
            self.soft_break()
        self.stack.append((tag, frozenset(marks), len(self.lines)))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self.skip = max(0, self.skip - 1)
            return
        if tag == "a" and self.link is not None:
            link, self.link = self.link, None
            text = re.sub(r"\s+", " ", link["text"]).strip()
            if text and not link["has_img"]:
                self.write(f"[{text}]({link['href']})")
            elif text:
                self.write(text)
        if not any(t == tag for t, _, _ in self.stack):
            return
        while self.stack:
            t, _, began = self.stack.pop()
            if t == tag:
                break
        if tag in BLOCK:
            multi = len(self.lines) - began >= 1 and self.cur_text()
            if tag == "p" and (multi or len(self.cur_text()) > 90):
                self.stanza_break()
            else:
                self.soft_break()

    def handle_data(self, data):
        if self.skip:
            return
        text = re.sub(r"\s+", " ", data.replace("\xa0", " "))
        self.write(text)

    @staticmethod
    def render_line(parts):
        # aynı işaretli parçaları birleştir
        runs = []
        for text, marks in parts:
            if "!=" in marks:
                marks = frozenset(m for m in marks if m not in ACCENTS and m != "!=")
            else:
                # iç içe renklerde en içteki (en son eklenen) kazanır: tek vurgu bırak
                acc = [m for m in ACCENTS if m in marks]
                marks = frozenset(m for m in marks if m not in ACCENTS) | frozenset(acc[-1:])
            if runs and runs[-1][1] == marks:
                runs[-1][0] += text
            else:
                runs.append([text, marks])
        out = ""
        for text, marks in runs:
            core = text.strip()
            if not core:
                out += text
                continue
            lead = text[:len(text) - len(text.lstrip())]
            trail = text[len(text.rstrip()):]
            for mk in (*ACCENTS, "**", "_"):
                if mk in marks:
                    core = f"{mk}{core}{mk}"
            out += lead + core + trail
        return re.sub(r"\s+", " ", out).strip()

    def result(self):
        lines = [self.render_line(p) for p in self.lines]
        # tamamen vurgulu satır vurgusunu koru; boş satırları sadeleştir
        text = "\n".join(lines)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        return text


KNOWN_POETS = {
    "necip fazıl kısakürek": "Necip Fazıl Kısakürek",
    "erdem beyazıt": "Erdem Beyazıt",
    "cemal süreya": "Cemal Süreya",
    "ahmet telli": "Ahmet Telli",
    "hüseyin nihal atsız": "Hüseyin Nihal Atsız",
    "nihal atsız": "Hüseyin Nihal Atsız",
    "yavuz bülent bakiler": "Yavuz Bülent Bakiler",
    "ümit yaşar oğuzcan": "Ümit Yaşar Oğuzcan",
}


def guess_poet(labels, body):
    for lb in labels:
        if lb in KNOWN_POETS:
            return KNOWN_POETS[lb]
    # "Başlık | Şair" biçimindeki imza satırı (son birkaç satırda)
    tail = [l for l in body.splitlines() if l.strip() and not l.startswith("::")][-3:]
    for l in reversed(tail):
        plain = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", l)
        plain = re.sub(r"[\*_=+^]", "", plain)
        if "|" in plain and "](" not in l.split("|")[-1]:
            cand = plain.split("|")[-1].strip()
            if 1 < len(cand.split()) <= 4:
                return cand
    # son satır kısa ve büyük harfle başlayan bir isimse şair olabilir
    last = [l for l in body.splitlines() if l.strip() and not l.startswith("::")
            and not re.fullmatch(r"[\W_]*\[[^\]]{1,3}\]\([^)]*\)[\W_]*", l)]
    if last and "](" in last[-1] and "|" not in last[-1]:
        return ""  # bağlantılı satır genelde şarkıcı/beste bilgisidir
    if last:
        cand = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", last[-1])
        cand = re.sub(r"[\*_=+^]", "", cand).strip(" -—–")
        if "|" in cand:
            cand = cand.split("|")[-1].strip()
        if ":" in cand:
            return ""
        words = cand.split()
        if 1 < len(words) <= 4 and all(w[:1].isupper() for w in words) and not cand.endswith((".", ",", "?", "!")):
            return cand
    return ""


def main():
    manifest = json.load(open(os.path.join(BACKUP, "manifest.json"), encoding="utf-8"))
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(MEDIA, exist_ok=True)
    report = []
    used = set()
    for p in manifest:
        title = p["title"].strip()
        slug = slugify(title)
        while slug in used:
            slug += "-2"
        used.add(slug)

        images, videos = {}, {}
        for i, img in enumerate(p["images"], 1):
            if img["file"]:
                images[img["original"]] = optimize(
                    os.path.join(BACKUP, "images", img["file"]), MEDIA, f"{slug}-{i}")
        for v in p.get("videos", []):
            if v["file"]:
                name = f"{slug}-{os.path.splitext(v['file'])[0].rsplit('-', 1)[-1]}.mp4"
                shutil.copy2(os.path.join(BACKUP, "videos", v["file"]), os.path.join(MEDIA, name))
                videos[v["embed"]] = name

        html = open(os.path.join(BACKUP, "posts", p["slug"] + ".html"), encoding="utf-8").read()
        parser = PoemParser(images, videos)
        parser.feed(html)
        body = parser.result()

        # ilk görsel kapak olur, gövdeden çıkarılır
        cover, cover_link = "", ""
        m = re.search(r"^::görsel (\S+)(?: \| (\S+))?$", body, re.M)
        if m:
            cover, cover_link = m.group(1), m.group(2) or ""
            body = (body[:m.start()] + body[m.end():]).strip()
            body = re.sub(r"\n{3,}", "\n\n", body)

        music = []
        for ln in p["links"]:
            href = ln["href"]
            if "youtube.com" in href or "youtu.be" in href:
                icon = ln["text"] if ln["text"] and len(ln["text"]) <= 3 else "♪"
                label = ln["text"] if ln["text"] and len(ln["text"]) > 3 else ""
                if href not in [x[1] for x in music]:
                    music.append((icon, href, label))

        poet = guess_poet(p["labels"], body)
        tags = [l for l in p["labels"] if l not in KNOWN_POETS and l != title.lower()]

        legacy = urlparse(p["url"]).path
        fm = ["---", f"başlık: {title}", f"tarih: {p['published'][:10]}", f"şair: {poet}"]
        if cover:
            fm.append(f"kapak: {cover}")
        if cover_link:
            fm.append(f"kapak-bağlantı: {cover_link}")
        for icon, href, label in music:
            fm.append(f"müzik: {icon} | {href}" + (f" | {label}" if label else ""))
        if tags:
            fm.append(f"etiketler: {', '.join(tags)}")
        fm.append(f"eski-adres: {legacy}")
        fm.append("---")

        open(os.path.join(OUT, slug + ".siir"), "w", encoding="utf-8").write("\n".join(fm) + "\n" + body + "\n")
        report.append((slug, poet, len(body.splitlines())))
        print(f"✓ {slug:45} şair: {poet or '—'}")

    missing = [s for s, poet, _ in report if not poet]
    print(f"\n{len(report)} şiir yazıldı; şairi bulunamayan: {len(missing)}")
    with open(os.path.join(BASE, "SAIR-KONTROL.md"), "w", encoding="utf-8") as f:
        f.write("# Şair kontrol listesi\n\nOtomatik tahmin edilen şair adları. Yanlış ya da boş olanları\n"
                "`content/siirler/<dosya>.siir` içindeki `şair:` satırından düzelt.\n\n"
                "| Dosya | Tahmin |\n|---|---|\n")
        for s_, poet, _ in report:
            f.write(f"| {s_} | {poet or '**boş**'} |\n")


if __name__ == "__main__":
    main()
