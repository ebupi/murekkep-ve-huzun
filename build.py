#!/usr/bin/env python3
"""Mürekkep ve Hüzün — kendi küçük site motorumuz.

Kullanım:
    python3 build.py            # dist/ klasörüne siteyi üretir
    python3 build.py --serve    # üretir ve http://localhost:8000 adresinde yayınlar

Bağımlılık yok: yalnızca Python 3.8+ standart kütüphanesi.
İçerik: content/siirler/*.siir   Şablon: templates/layout.html   Ayarlar: site.json
"""
import base64
import datetime as dt
import hashlib
import html
import json
import os
import re
import shutil
import sys
from email.utils import format_datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content", "siirler")
DIST = os.path.join(ROOT, "dist")
SITE = json.load(open(os.path.join(ROOT, "site.json"), encoding="utf-8"))
# yerel önizlemede (--serve) site kökte açılır
BASE = "" if "--serve" in sys.argv else SITE.get("kök", "").rstrip("/")
LAYOUT = open(os.path.join(ROOT, "templates", "layout.html"), encoding="utf-8").read()

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
         "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
TR = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")
esc = html.escape


def url(path):
    return f"{BASE}{path}"


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.translate(TR).lower()).strip("-")


def tarih_yaz(d):
    return f"{d.day} {AYLAR[d.month - 1]} {d.year}"


# ---------------------------------------------------------------- okuma
def safe_url(u):
    """Yalnızca http(s) bağlantılarına izin ver (javascript: vb. engellenir)."""
    u = (u or "").strip()
    return u if re.match(r"https?://", u, re.I) else ""


def read_poem(path):
    raw = open(path, encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n?(.*)", raw, re.S)
    if not m:
        raise ValueError(f"{path}: başlık bölümü (---) bulunamadı")
    meta = {"müzik": []}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if k == "müzik":
            parts = [x.strip() for x in v.split("|")]
            meta["müzik"].append({"ikon": parts[0], "adres": parts[1] if len(parts) > 1 else "",
                                  "ad": parts[2] if len(parts) > 2 else ""})
        else:
            meta[k] = v
    slug = os.path.splitext(os.path.basename(path))[0]
    d = dt.date.fromisoformat(meta.get("tarih", "2000-01-01"))
    tags = [t.strip() for t in meta.get("etiketler", "").split(",") if t.strip()]
    return {
        "slug": slug,
        "başlık": meta.get("başlık", slug).rstrip(":").strip(),
        "tarih": d,
        "şair": meta.get("şair", ""),
        "kapak": meta.get("kapak", ""),
        "kapak_bağlantı": safe_url(meta.get("kapak-bağlantı", "")),
        "müzik": [dict(x, adres=safe_url(x["adres"])) for x in meta["müzik"] if safe_url(x["adres"])],
        "etiketler": tags,
        "eski": meta.get("eski-adres", ""),
        "yazı": meta.get("yazı", ""),
        "gövde": m.group(2).strip(),
    }


# ---------------------------------------------------------------- satır içi biçim
LINK = re.compile(r"\[((?:[^\[\]]|\[[^\]]*\])+)\]\((https?://[^)\s]+)\)")
ACCENT = [(r"\*\*(.+?)\*\*", "strong", ""), (r"==(.+?)==", "span", "v1"),
          (r"\+\+(.+?)\+\+", "span", "v2"), (r"\^\^(.+?)\^\^", "span", "v3"),
          (r"(?<![\w])_(.+?)_(?![\w])", "em", "")]


def marks(s):
    for pat, tag, cls in ACCENT:
        attr = f' class="{cls}"' if cls else ""
        s = re.sub(pat, lambda m: f"<{tag}{attr}>{m.group(1)}</{tag}>", s)
    return s


def inline(s):
    links = []

    def keep(m):
        links.append((m.group(1), m.group(2)))
        return f"\x00{len(links) - 1}\x00"

    s = LINK.sub(keep, s)
    s = marks(esc(s, quote=False))

    def restore(m):
        text, href = links[int(m.group(1))]
        icon = len(text.strip()) <= 3
        cls = ' class="ikon"' if icon else ""
        title = ' aria-label="Şarkıyı dinle"' if icon else ""
        return (f'<a href="{esc(href)}"{cls}{title} target="_blank" rel="noopener">'
                f"{marks(esc(text, quote=False))}</a>")

    return re.sub(r"\x00(\d+)\x00", restore, s)


def plain(s):
    s = LINK.sub(lambda m: m.group(1), s)
    return re.sub(r"\*\*|==|\+\+|\^\^|(?<![\w])_|_(?![\w])", "", s).strip()


# ---------------------------------------------------------------- gövde
def youtube_block(vid):
    vid = esc(vid)
    return (f'<figure class="yt"><button type="button" data-yt="{vid}" aria-label="Videoyu oynat">'
            f'<img src="https://i.ytimg.com/vi/{vid}/hqdefault.jpg" alt="" loading="lazy">'
            f'<span class="oynat" aria-hidden="true"></span></button></figure>')


def render_body(text):
    out = []
    for stanza in re.split(r"\n\s*\n", text.strip()):
        lines = [l.strip() for l in stanza.splitlines() if l.strip()]
        if not lines:
            continue
        buf = []

        def flush():
            if not buf:
                return
            if len(buf) == 1 and len(plain(buf[0])) > 150:
                out.append(f'<p class="nesir">{inline(buf[0])}</p>')
            else:
                out.append('<p class="kita">' + "".join(f'<span class="m">{inline(l)}</span>' for l in buf) + "</p>")
            buf.clear()

        for l in lines:
            if l.startswith("::"):
                flush()
                kind, _, arg = l[2:].partition(" ")
                arg, _, link = [x.strip() for x in arg.partition("|")]
                if kind == "görsel":
                    img = f'<img src="{url("/medya/" + esc(arg))}" alt="" loading="lazy">'
                    if safe_url(link):
                        img = f'<a href="{esc(safe_url(link))}" target="_blank" rel="noopener">{img}</a>'
                    out.append(f'<figure class="foto">{img}</figure>')
                elif kind == "video":
                    out.append(f'<figure class="video"><video controls preload="metadata" playsinline '
                               f'src="{url("/medya/" + esc(arg))}"></video></figure>')
                elif kind == "youtube":
                    out.append(youtube_block(arg))
            else:
                buf.append(l)
        flush()
    return "\n".join(out)


def excerpt(p, n=2):
    lines = [plain(l) for l in p["gövde"].splitlines() if l.strip() and not l.startswith("::")]
    lines = [l for l in lines if l and not l.startswith("http")]
    first = lines[:n]
    if first and len(first[0]) > 140:
        return first[0][:140].rsplit(" ", 1)[0] + "…"
    return " / ".join(first)


def thumb(name):
    stem, ext = os.path.splitext(name)
    k = f"{stem}-k{ext}"
    return k if os.path.exists(os.path.join(ROOT, "assets", "medya", k)) else name


# ---------------------------------------------------------------- sayfa
def surum(rel):
    """Dosya içeriğinin kısa karması: değişince adres değişir, eski önbellek kullanılmaz."""
    with open(os.path.join(ROOT, "assets", rel), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:10]


def page(title, content, path, description=None, image=None, body_class=""):
    full = title if title == SITE["başlık"] else f"{title} · {SITE['başlık']}"
    nav = [("/", "Şiirler"), ("/sairler/", "Şairler"), ("/arsiv/", "Arşiv"), ("/iletisim/", "Şiir Gönder")]
    nav_html = "".join(
        f'<a href="{url(h)}"{" aria-current=page" if (path == h or (h != "/" and path.startswith(h))) else ""}>{t}</a>'
        for h, t in nav)
    rep = {
        "title": esc(full),
        "description": esc(description or SITE["açıklama"]),
        "canonical": esc(SITE["adres"].rstrip("/") + url(path)),
        "og_image": esc(SITE["adres"].rstrip("/") + url("/medya/" + image)) if image else "",
        "base": BASE,
        "site": esc(SITE["başlık"]),
        "nav": nav_html,
        "content": content,
        "body_class": body_class,
        "year": str(dt.date.today().year),
        "author": esc(SITE["yazar"]),
        "v_css": surum("css/style.css"),
        "v_js": surum("js/site.js"),
    }
    out = LAYOUT
    if not image:
        out = re.sub(r"\s*<meta property=\"og:image\"[^>]*>", "", out)
    for k, v in rep.items():
        out = out.replace("{{" + k + "}}", v)
    return with_csp(out)


def with_csp(doc):
    """İçerik Güvenlik Politikası: sayfa yalnızca bilinen kaynaklardan kod/stil yükleyebilir.
    Satır içi tema betiği, karması (sha256) ile izinlidir."""
    hashes = []
    for code in re.findall(r"<script>(.*?)</script>", doc, re.S):
        digest = base64.b64encode(hashlib.sha256(code.encode("utf-8")).digest()).decode()
        hashes.append(f"'sha256-{digest}'")
    policy = "; ".join([
        "default-src 'self'",
        "script-src 'self' " + " ".join(hashes),
        "style-src 'self'",
        "font-src 'self'",
        "img-src 'self' https://i.ytimg.com data:",
        "media-src 'self'",
        "frame-src https://www.youtube-nocookie.com",
        "connect-src 'self' https://formspree.io",
        "form-action https://formspree.io",
        "base-uri 'self'",
        "object-src 'none'",
    ])
    meta = (f'<meta http-equiv="Content-Security-Policy" content="{policy}">\n'
            '<meta name="referrer" content="strict-origin-when-cross-origin">\n')
    return doc.replace('<meta charset="utf-8">\n', '<meta charset="utf-8">\n' + meta, 1)


def write(path, text):
    dest = os.path.join(DIST, path.lstrip("/"))
    if dest.endswith("/"):
        dest += "index.html"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, "w", encoding="utf-8").write(text)


def poem_link(p):
    return url(f"/siir/{p['slug']}/")


def card(p):
    img = ""
    if p["kapak"]:
        img = (f'<span class="kart-foto"><img src="{url("/medya/" + thumb(p["kapak"]))}" alt="" '
               f'loading="lazy"></span>')
    poet = f'<span class="kart-sair">{esc(p["şair"])}</span>' if p["şair"] else ""
    music = '<span class="kart-nota" title="Şarkısı var" aria-label="Şarkısı var">♪</span>' if p["müzik"] else ""
    return (f'<a class="kart{" fotolu" if img else ""}" href="{poem_link(p)}">{img}'
            f'<span class="kart-yazi"><span class="kart-baslik">{esc(p["başlık"])}</span>{poet}'
            f'<span class="kart-dize">{esc(excerpt(p) or "Görselde yazılı bir şiir")}</span>'
            f'<span class="kart-alt"><time datetime="{p["tarih"]}">{tarih_yaz(p["tarih"])}</time>{music}</span>'
            f"</span></a>")


HERO_ART = open(os.path.join(ROOT, "templates", "hokka.svg"), encoding="utf-8").read()


def build_index(poems):
    verses = []
    for p in poems:
        for st in re.split(r"\n\s*\n", p["gövde"]):
            ls = [plain(l) for l in st.splitlines() if l.strip() and not l.startswith("::")]
            ls = [l for l in ls if l]
            if len(ls) >= 2 and all(12 < len(l) < 70 for l in ls[:2]):
                verses.append({"d": ls[:2], "s": p["başlık"], "u": poem_link(p), "a": p["şair"]})
    first = verses[0] if verses else {"d": ["", ""], "s": "", "u": "#", "a": ""}
    hero = f"""
<section class="kapak band">
  <div class="kapak-yazi">
    <p class="ust">{esc(SITE['alt-başlık'])}</p>
    <h1>Mürekkep<span> ve </span>Hüzün</h1>
    <figure class="gunun" id="gunun">
      <figcaption>Günün mısraı</figcaption>
      <blockquote><p id="gunun-dize">{esc(first['d'][0])}<br>{esc(first['d'][1])}</p></blockquote>
      <a id="gunun-kaynak" href="{first['u']}">{esc(first['s'])}{(' — ' + esc(first['a'])) if first['a'] else ''}</a>
      <button type="button" id="gunun-yenile" class="yenile">Başka bir mısra</button>
    </figure>
  </div>
  <div class="kapak-resim" aria-hidden="true">{HERO_ART}</div>
</section>"""
    grid = "".join(card(p) for p in poems)
    poets = len({p["şair"] for p in poems if p["şair"]})
    verses_json = json.dumps(verses, ensure_ascii=False).replace("</", "<\\/")
    body = f"""{hero}
<section class="band raf">
  <div class="raf-bas">
    <h2>Defterdeki şiirler</h2>
    <p>{len(poems)} şiir · {poets} şair · {sum(1 for p in poems if p['müzik'])} şarkı eşliği</p>
  </div>
  <div class="kartlar">{grid}</div>
</section>
<script type="application/json" id="dizeler">{verses_json}</script>"""
    write("/", page(SITE["başlık"], body, "/", body_class="anasayfa"))


def build_poem(p, prev, nxt):
    cover = ""
    if p["kapak"]:
        img = f'<img src="{url("/medya/" + p["kapak"])}" alt="{esc(p["başlık"])}">'
        if p["kapak_bağlantı"]:
            img = (f'<a href="{esc(p["kapak_bağlantı"])}" target="_blank" rel="noopener" '
                   f'title="Şarkıyı dinle">{img}</a>')
        only = not [l for l in p["gövde"].splitlines() if l.strip() and not l.startswith("::")]
        cover = f'<figure class="cerceve{" duz" if only else ""}">{img}</figure>'
    music = ""
    if p["müzik"]:
        items = []
        for m in p["müzik"]:
            label = m["ad"] or ("YouTube Music" if "music.youtube" in m["adres"] else "YouTube")
            items.append(f'<li><a href="{esc(m["adres"])}" target="_blank" rel="noopener">'
                         f'<span class="ikon" aria-hidden="true">{esc(m["ikon"])}</span>'
                         f'<span>{esc(label)}</span></a></li>')
        music = f'<aside class="dinle"><h2>Eşlik eden şarkılar</h2><ul>{"".join(items)}</ul></aside>'
    poet = (f'<a class="sair" href="{url("/sairler/")}#{slugify(p["şair"])}">{esc(p["şair"])}</a>'
            if p["şair"] else "")
    tags = "".join(f"<li>{esc(t)}</li>" for t in p["etiketler"])
    nav = '<nav class="komsu" aria-label="Diğer şiirler">'
    nav += (f'<a class="onceki" href="{poem_link(prev)}"><small>Daha yeni</small>{esc(prev["başlık"])}</a>'
            if prev else "<span></span>")
    nav += (f'<a class="sonraki" href="{poem_link(nxt)}"><small>Daha eski</small>{esc(nxt["başlık"])}</a>'
            if nxt else "<span></span>")
    nav += "</nav>"
    body = f"""
<article class="siir band">
  <header>
    <p class="tarih"><time datetime="{p['tarih']}">{tarih_yaz(p['tarih'])}</time></p>
    <h1 class="murekkep">{esc(p['başlık'])}</h1>
    {poet}
  </header>
  {cover}
  <div class="metin{' el' if p['yazı'] == 'el' else ''}">{render_body(p['gövde'])}</div>
  {music}
  {f'<ul class="etiketler" aria-label="Etiketler">{tags}</ul>' if tags else ''}
  <p class="muhur" aria-hidden="true">❦</p>
  {nav}
</article>"""
    desc = excerpt(p, 2) + (f" — {p['şair']}" if p["şair"] else "")
    write(f"/siir/{p['slug']}/", page(p["başlık"], body, f"/siir/{p['slug']}/", desc, p["kapak"], "siir-sayfa"))


def build_poets(poems):
    groups = {}
    for p in poems:
        groups.setdefault(p["şair"] or "", []).append(p)
    named = sorted((k for k in groups if k), key=lambda s: s.translate(TR).lower())
    sections = []
    for name in named + ([""] if "" in groups else []):
        items = "".join(f'<li><a href="{poem_link(p)}">{esc(p["başlık"])}</a></li>' for p in groups[name])
        title = esc(name) if name else "Adı not edilmemiş"
        sections.append(f'<section class="sair-kutu" id="{slugify(name) or "bilinmeyen"}">'
                        f'<h2>{title}</h2><p>{len(groups[name])} şiir</p><ul>{items}</ul></section>')
    body = (f'<section class="band liste"><h1>Şairler</h1>'
            f'<p class="giris">Defterde adı geçen şairler ve onlardan saklanan dizeler.</p>'
            f'<div class="sairler">{"".join(sections)}</div></section>')
    write("/sairler/", page("Şairler", body, "/sairler/"))


def build_archive(poems):
    years = {}
    for p in poems:
        years.setdefault(p["tarih"].year, []).append(p)
    parts = []
    for y in sorted(years, reverse=True):
        rows = "".join(
            f'<li><time datetime="{p["tarih"]}">{p["tarih"].day} {AYLAR[p["tarih"].month - 1]}</time>'
            f'<a href="{poem_link(p)}">{esc(p["başlık"])}</a>'
            f'<span>{esc(p["şair"])}</span></li>' for p in years[y])
        parts.append(f'<section class="yil"><h2>{y}</h2><ol>{rows}</ol></section>')
    body = f'<section class="band liste"><h1>Arşiv</h1><div class="arsiv">{"".join(parts)}</div></section>'
    write("/arsiv/", page("Arşiv", body, "/arsiv/"))


def build_contact():
    fid = SITE.get("formspree", "").strip()
    if fid:
        form = f"""
<form class="mektup" action="https://formspree.io/f/{esc(fid)}" method="POST">
  <label for="f-ad">Adın</label><input id="f-ad" name="ad" required autocomplete="name">
  <label for="f-eposta">E-posta adresin</label><input id="f-eposta" name="email" type="email" required autocomplete="email">
  <label for="f-mesaj">Mektubun ya da şiirin</label><textarea id="f-mesaj" name="mesaj" rows="9" required></textarea>
  <input type="hidden" name="_subject" value="Mürekkep ve Hüzün · yeni şiir">
  <input type="text" name="_gotcha" class="gizli" tabindex="-1" autocomplete="off">
  <button type="submit">Gönder</button>
  <p class="durum" id="f-durum" role="status"></p>
</form>"""
    else:
        form = '<p class="not">Form henüz bağlanmadı. <code>site.json</code> içindeki <code>formspree</code> alanına form kimliği yazılınca burada görünecek.</p>'
    body = f"""
<section class="band liste iletisim">
  <h1>Şiir Gönder</h1>
  <p class="giris">Bir şiir önermek, bir dizeyi hatırlatmak ya da yalnızca bir satır yazmak istersen
  bu mektup kâğıdı senin için.</p>
  {form}
</section>"""
    write("/iletisim/", page("Şiir Gönder", body, "/iletisim/"))


def build_feeds(poems):
    base = SITE["adres"].rstrip("/") + BASE
    items = []
    for p in poems[:30]:
        link = f"{base}/siir/{p['slug']}/"
        when = dt.datetime.combine(p["tarih"], dt.time(12), dt.timezone.utc)
        items.append(f"<item><title>{esc(p['başlık'])}</title><link>{link}</link><guid>{link}</guid>"
                     f"<pubDate>{format_datetime(when)}</pubDate>"
                     f"<description>{esc(render_body(p['gövde']))}</description></item>")
    rss = (f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
           f"<title>{esc(SITE['başlık'])}</title><link>{base}/</link>"
           f"<description>{esc(SITE['açıklama'])}</description><language>tr</language>"
           f"{''.join(items)}</channel></rss>")
    write("/feed.xml", rss)
    urls = ["/", "/sairler/", "/arsiv/", "/iletisim/"] + [f"/siir/{p['slug']}/" for p in poems]
    sm = ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + "".join(f"<url><loc>{base}{u}</loc></url>" for u in urls) + "</urlset>")
    write("/sitemap.xml", sm)
    write("/robots.txt", f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
    index = [{"t": p["başlık"], "a": p["şair"], "u": poem_link(p), "d": p["tarih"].year,
              "x": " ".join(plain(l) for l in p["gövde"].splitlines() if not l.startswith("::"))[:4000]}
             for p in poems]
    write("/ara.json", json.dumps(index, ensure_ascii=False))


def build_legacy(poems):
    """Eski Blogger adresleri (/2024/09/eyluldu.html) yeni sayfaya yönlenir."""
    for p in poems:
        if p["eski"]:
            target = poem_link(p)
            write(p["eski"], f'<!doctype html><meta charset="utf-8"><title>{esc(p["başlık"])}</title>'
                             f'<link rel="canonical" href="{target}"><meta http-equiv="refresh" content="0; url={target}">'
                             f'<a href="{target}">{esc(p["başlık"])}</a>')


def build_404():
    body = ('<section class="band liste kayip"><h1>Bu sayfa kaybolmuş</h1>'
            '<p class="giris">Belki rüzgâr almış götürmüştür, belki hiç yazılmamıştır.</p>'
            f'<p><a class="dugme" href="{url("/")}">Deftere dön</a></p></section>')
    write("/404.html", page("Sayfa bulunamadı", body, "/404.html"))


def main():
    if os.path.exists(DIST):
        shutil.rmtree(DIST)
    poems = [read_poem(os.path.join(CONTENT, f)) for f in os.listdir(CONTENT) if f.endswith(".siir")]
    poems.sort(key=lambda p: (p["tarih"], p["slug"]), reverse=True)
    shutil.copytree(os.path.join(ROOT, "assets"), DIST)
    build_index(poems)
    for i, p in enumerate(poems):
        build_poem(p, poems[i - 1] if i > 0 else None, poems[i + 1] if i + 1 < len(poems) else None)
    build_poets(poems)
    build_archive(poems)
    build_contact()
    build_feeds(poems)
    build_legacy(poems)
    build_404()
    open(os.path.join(DIST, ".nojekyll"), "w").close()
    print(f"✓ {len(poems)} şiir → dist/")

    if "--serve" in sys.argv:
        import functools
        import http.server
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=DIST)
        port = int(os.environ.get("PORT", 8000))
        print(f"→ http://localhost:{port}")
        http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()


if __name__ == "__main__":
    main()
