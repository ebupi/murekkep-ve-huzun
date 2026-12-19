/* Mürekkep ve Hüzün — tema, günün mısraı, arama, YouTube, form */
{
  const kok = document.body.dataset.base || "";
  const html = document.documentElement;
  const kacir = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const kucuk = (s) => s.toLocaleLowerCase("tr").normalize("NFD").replace(/[\u0300-\u036f]/g, "");

  /* --- tema */
  const temaDugme = document.getElementById("tema");
  const temaYaz = () => {
    const gece = html.dataset.theme === "dark";
    temaDugme.setAttribute("aria-label", gece ? "Kâğıt moduna geç" : "Gece moduna geç");
    document.querySelector('meta[name="theme-color"]').content = gece ? "#a3121e" : "#f08a2c";
    document.getElementById("ikon").href = kok + "/img/favicon-" + (gece ? "ay" : "gunes") + ".svg";
  };
  temaDugme.addEventListener("click", () => {
    html.dataset.theme = html.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("tema", html.dataset.theme); } catch (e) {}
    temaYaz();
  });
  temaYaz();

  /* --- günün mısraı */
  const veri = document.getElementById("dizeler");
  if (veri) {
    const dizeler = JSON.parse(veri.textContent);
    const dize = document.getElementById("gunun-dize");
    const kaynak = document.getElementById("gunun-kaynak");
    const goster = (i) => {
      const d = dizeler[i];
      dize.textContent = "";
      dize.append(d.d[0], document.createElement("br"), d.d[1]);
      kaynak.textContent = d.s + (d.a ? " — " + d.a : "");
      kaynak.href = d.u;
    };
    if (dizeler.length) {
      const bugun = new Date();
      const gun = Math.floor(new Date(bugun.getFullYear(), bugun.getMonth(), bugun.getDate()) / 864e5);
      let simdiki = gun % dizeler.length;
      goster(simdiki);
      document.getElementById("gunun-yenile").addEventListener("click", () => {
        let yeni = simdiki;
        while (dizeler.length > 1 && yeni === simdiki) yeni = Math.floor(Math.random() * dizeler.length);
        simdiki = yeni;
        goster(simdiki);
      });
    }
  }

  /* --- YouTube: tıklanınca yüklenir */
  document.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-yt]");
    if (!b) return;
    const f = document.createElement("iframe");
    f.src = "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(b.dataset.yt) + "?autoplay=1";
    f.allow = "autoplay; encrypted-media; picture-in-picture";
    f.allowFullscreen = true;
    f.title = "YouTube videosu";
    b.replaceWith(f);
  });

  /* --- arama */
  const kutu = document.getElementById("ara-kutu");
  const girdi = document.getElementById("ara-girdi");
  const sonuc = document.getElementById("ara-sonuc");
  let dizin = null;
  const yukle = async () => {
    if (dizin) return dizin;
    const r = await fetch(kok + "/ara.json");
    dizin = (await r.json()).map((p) => ({ ...p, k: kucuk(p.t + " " + p.a + " " + p.x) }));
    return dizin;
  };
  const isaretle = (metin, q) => {
    const i = kucuk(metin).indexOf(q);
    if (i < 0) return kacir(metin);
    return kacir(metin.slice(0, i)) + "<mark>" + kacir(metin.slice(i, i + q.length)) + "</mark>" + kacir(metin.slice(i + q.length));
  };
  const ara = async () => {
    const q = kucuk(girdi.value.trim());
    if (!q) { sonuc.innerHTML = ""; return; }
    const liste = (await yukle()).filter((p) => p.k.includes(q)).slice(0, 30);
    if (!liste.length) { sonuc.innerHTML = '<li class="bos">Bu kelime henüz hiçbir dizede yok.</li>'; return; }
    sonuc.innerHTML = liste.map((p) => {
      const i = kucuk(p.x).indexOf(q);
      const parca = i >= 0 ? "…" + p.x.slice(Math.max(0, i - 40), i + 70) + "…" : p.a;
      return `<li><a href="${kacir(p.u)}"><strong>${isaretle(p.t, q)}</strong><span>${isaretle(parca, q)}</span></a></li>`;
    }).join("");
  };
  document.getElementById("ara-ac").addEventListener("click", () => { kutu.showModal(); girdi.focus(); yukle(); });
  girdi.addEventListener("input", ara);
  kutu.addEventListener("click", (e) => { if (e.target === kutu) kutu.close(); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && !kutu.open && !/input|textarea/i.test(document.activeElement.tagName)) {
      e.preventDefault(); kutu.showModal(); girdi.focus(); yukle();
    }
  });

  /* --- Formspree mektubu (sayfadan ayrılmadan gönderir) */
  const form = document.querySelector("form.mektup");
  if (form) {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const durum = document.getElementById("f-durum");
      durum.textContent = "Mektup yola çıkıyor…";
      try {
        const r = await fetch(form.action, { method: "POST", body: new FormData(form), headers: { Accept: "application/json" } });
        if (!r.ok) throw new Error();
        form.reset();
        durum.textContent = "Mektubun ulaştı. Teşekkürler.";
      } catch (err) {
        durum.textContent = "Gönderilemedi; biraz sonra yeniden dener misin?";
      }
    });
  }
}
