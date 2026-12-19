#!/usr/bin/env python3
"""assets/medya içindeki görselleri web için yeniden sıkıştırır (macOS `sips`).

    python3 scripts/gorseller.py

- Ana görsel: en uzun kenar 1400px, JPEG kalite 70
- Kart küçüğü (-k): en uzun kenar 560px, JPEG kalite 62
- Saydamlığı gerçekte kullanılmayan PNG'ler JPEG'e çevrilir, .siir dosyalarındaki
  adları da güncellenir.
Aynı dosyayı tekrar tekrar sıkıştırmamak için yalnızca sınırdan büyük olanlara dokunur.
"""
import glob
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEDYA = os.path.join(ROOT, "assets", "medya")
SIIRLER = os.path.join(ROOT, "content", "siirler")
ANA, KUCUK = (1400, 70), (560, 62)


def boyut(path):
    out = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", path],
                         capture_output=True, text=True).stdout
    return max(int(x) for x in re.findall(r"pixel(?:Width|Height): (\d+)", out))


def jpeg(src, dest, size, quality):
    subprocess.run(["sips", "-Z", str(size), "-s", "format", "jpeg", "-s", "formatOptions",
                    str(quality), src, "--out", dest], capture_output=True, check=True)


def main():
    once = sum(os.path.getsize(f) for f in glob.glob(os.path.join(MEDYA, "*")) if not f.endswith(".mp4"))
    adlar = {}
    for src in sorted(glob.glob(os.path.join(MEDYA, "*"))):
        stem, ext = os.path.splitext(os.path.basename(src))
        if ext.lower() not in (".jpg", ".jpeg", ".png") or stem.endswith("-k"):
            continue
        hedef = os.path.join(MEDYA, stem + ".jpg")
        if ext.lower() == ".png" or boyut(src) > ANA[0]:
            jpeg(src, hedef, *ANA)
        jpeg(hedef, os.path.join(MEDYA, stem + "-k.jpg"), *KUCUK)
        if ext.lower() == ".png":
            os.remove(src)
            eski_k = os.path.join(MEDYA, stem + "-k.png")
            if os.path.exists(eski_k):
                os.remove(eski_k)
            adlar[stem + ext] = stem + ".jpg"
    for siir in glob.glob(os.path.join(SIIRLER, "*.siir")):
        metin = open(siir, encoding="utf-8").read()
        yeni = metin
        for eski, ad in adlar.items():
            yeni = yeni.replace(eski, ad)
        if yeni != metin:
            open(siir, "w", encoding="utf-8").write(yeni)
    sonra = sum(os.path.getsize(f) for f in glob.glob(os.path.join(MEDYA, "*")) if not f.endswith(".mp4"))
    print(f"görseller: {once / 1e6:.1f} MB → {sonra / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
