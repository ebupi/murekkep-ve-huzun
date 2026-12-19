# Mürekkep ve Hüzün

Beğenilip saklanmış şiirlerin sitesi. Eski adı *X Meselesi* (ebupix.blogspot.com).
Hazır bir framework kullanılmıyor: `build.py` adlı küçük, bağımlılıksız bir Python motoru siteyi üretiyor.

## Klasörler

| Yol | Ne var |
|---|---|
| `content/siirler/*.siir` | Şiirler: her dosya bir şiir |
| `assets/medya/` | Görseller (web boyutu + `-k` kart küçüğü) ve videolar |
| `assets/css`, `assets/js`, `assets/img` | Tasarım ve davranış |
| `templates/layout.html` | Tüm sayfaların iskeleti |
| `templates/hokka.svg` | Ana sayfadaki hokka, tüy kalem ve mum çizimi |
| `site.json` | Site adı, adres, Formspree kimliği |
| `backup/` | Blogger'ın tam yedeği (orijinal HTML, tam boy görseller, videolar, `manifest.json`). Git'e girmez |
| `scripts/backup.py` | Blogger'dan yedek alır |
| `scripts/convert.py` | Yedeği `.siir` dosyalarına çevirir (yalnızca ilk geçişte kullanıldı) |

## Yeni şiir eklemek

`content/siirler/` içine `kucuk-harf-ad.siir` adında bir dosya aç:

```
---
başlık: Eylüldü
tarih: 2024-09-25
şair: Cemal Süreya
kapak: eyluldu-1.jpg
müzik: 🧿 | https://music.youtube.com/watch?v=... | Şarkının adı
etiketler: sonbahar, ayrılık
---
Dalından kopan yaprakların
Sararan yanlarına yazdım adını

Eylüldü.
```

* Boş satır yeni kıta demektir.
* Satır içi: `**kalın**`, `_eğik_`, `==1. renk==`, `++2. renk++`, `^^3. renk^^`, `[metin](adres)`.
  Tek bir emoji ile bağlantı (`[🧿](adres)`) mısranın sonunda küçük bir ikon olarak görünür.
* Bloklar (kendi satırında): `::görsel dosya.jpg | isteğe-bağlı-bağlantı`, `::video dosya.mp4`, `::youtube VIDEO_KİMLİĞİ`.
* `müzik:` satırı birden çok kez yazılabilir; şiirin altında "Eşlik eden şarkılar" olarak listelenir.
* `yazı: el` satırı eklenirse şiir el yazısıyla (Alex Brush) gösterilir.
* `kapak` görselini `assets/medya/` klasörüne koy.

## Çalıştırmak

```bash
python3 build.py --serve
```

Ardından http://localhost:8000 adresini aç. Yalnızca üretmek için `python3 build.py`; çıktı `dist/` klasörüne gider.

## Yayın (GitHub Pages)

`main` dalına her gönderimde `.github/workflows/deploy.yml` siteyi üretip yayınlar.
Depo ayarlarında **Settings → Pages → Source: GitHub Actions** seçili olmalı.

* Depo adı `<kullanıcı>.github.io` ise `site.json` içinde `"kök": ""` kalır.
* Başka bir ad ise (ör. `murekkep-ve-huzun`) `"kök": "/murekkep-ve-huzun"` ve
  `"adres": "https://<kullanıcı>.github.io"` yaz.

## Şiir gönder formu

[formspree.io](https://formspree.io) üzerinde ücretsiz bir form aç, formun kimliğini
(`https://formspree.io/f/` sonrasındaki kısım) `site.json` içindeki `"formspree"` alanına yaz.

## Eski adresler

Her şiirin `eski-adres:` alanı, eski Blogger yolunda (ör. `/2024/09/eyluldu.html`) yeni sayfaya
yönlendiren küçük bir sayfa üretir.
