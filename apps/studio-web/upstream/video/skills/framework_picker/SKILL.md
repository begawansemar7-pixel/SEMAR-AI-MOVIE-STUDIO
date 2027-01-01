---
name: framework_picker
description: >
  Overlay picker framework narasi untuk semua skill video bernarasi:
  memilih satu dari 8 framework naskah (HIC, PREP, HEAR, IDEA, MAP, SIP,
  TELL, PASA) berdasarkan tujuan video sebelum naskah ditulis, dengan
  deklarasi FRAMEWORK wajib di intake, kolom beat di scene table host,
  template kalimat per beat, timing, dan QC payoff-menjawab-hook.
  Companion overlay seperti /hidup dan /render — tidak menggantikan skill
  host, hanya menambah langkah intake dan penanda beat. Dikunci kreator
  2026-12-27.
---

# Framework Picker (/framework)

Dibuat 2026-12-27 atas perintah kreator ("Pasang picker framework ini ke
skill video gwa") setelah cheat sheet framework produksi video dinilai OK.
Cheat sheet lengkapnya ada di
`examples/cheat-sheet-framework-produksi-video.pdf` di folder skill ini.

Ini **companion overlay**, pola yang sama dengan `/hidup` dan `/render`:
tidak menggantikan skill host, tidak mengubah gate/cast lock/aturan host.
Yang ditambahkannya hanya dua hal: (1) langkah memilih framework narasi di
intake, **sebelum naskah ditulis**, dan (2) penanda beat framework di scene
table host + cek payoff di QC host. Bila bentrok dengan aturan terkunci
host, aturan host yang menang.

## 8 framework (persis, jangan ditambah/diubah urutannya)

| Framework | Urutan beat |
|---|---|
| HIC | Hook → Insight → Conclusion |
| PREP | Point → Reason → Example → Point |
| HEAR | Hook → Example → Analysis → Recommendation |
| IDEA | Identify → Define → Explain → Apply |
| MAP | Mistake → Alternative → Process |
| SIP | Situation → Insight → Payoff |
| TELL | Trigger → Experience → Lesson → Learning |
| PASA | Problem → Amplify → Solution → Action |

## Picker 10 detik — pilih dari tujuan video

- Fakta / bikin penasaran → **HIC**
- Koreksi kesalahan yang sering dilakukan orang → **MAP**
- Cerita pendek / misteri hangat → **SIP**
- Bedah kasus / review → **HEAR**
- Ngajarin konsep / tutorial → **IDEA**
- Argumen / opini → **PREP**
- Pengalaman personal → **TELL**
- Jualan / CTA → **PASA**

**Peringkat kreator (default bila dua framework sama-sama masuk akal):**
SIP + MAP + HIC adalah tiga utama; HEAR/IDEA pendukung explainer; PASA
hanya saat jualan; PREP/TELL situasional.

## Aturan wajib

1. **Satu framework primer per video.** Framework sekunder hanya boleh
   sebagai ekor CTA (PASA) atau sebagai hook pembuka — jangan campur dua
   framework penuh dalam satu video.
2. **Kreator menyebut framework → pakai itu**, tanpa debat picker.
3. **Tujuan ambigu → pakai default host** (tertulis di seksi FRAMEWORK
   PICKER tiap skill host). Jangan blokir produksi dengan pertanyaan,
   kecuali tujuan itu mengubah naskah secara material.
4. **Deklarasi wajib** di output intake/storyboard host, format persis:

   ```
   FRAMEWORK: <nama> | Tujuan: <...> | Beat: <beat1 → beat2 → ...> | Alasan: <satu kalimat> | Durasi target: <...>
   ```

5. **Scene table host wajib punya kolom/penanda beat framework** per
   adegan (adegan ini beat apa). Adegan tanpa beat = adegan tanpa fungsi,
   potong atau gabung.
6. **Tiap beat punya bukti visual** (narasi = visual): klausa narasi
   berubah = minimal shot berubah; tempat/waktu berubah = scene berubah;
   jangan frame yang sama dua klausa berturut-turut. Beat yang hanya
   disebut narasi tapi tidak terlihat di layar = gagal.
7. **Hook terbaca di frame pertama / 0–3 detik** dan lolos mute test
   (penonton tanpa suara paham ada apa dan kenapa harus lanjut).
8. **Payoff menjawab hook.** Beat terakhir membayar janji beat pertama;
   thumbnail tanpa spoiler payoff; **satu kesimpulan/CTA saja** di akhir.

## Template kalimat isian + timing kasar

Timing adalah titik mulai praktis, bukan janji performa. ±30 dtk =
Shorts/Reels cepat; ±60–90 dtk = explainer/cerita penuh.

### HIC — Hook → Insight → Conclusion
- Hook: "Ternyata [fakta mengejutkan tentang subjek]."
- Insight: "Penyebabnya [mekanisme/alasan inti], makanya [bukti terlihat]."
- Conclusion: "Jadi [kesimpulan satu kalimat yang menjawab hook]."
- Timing ±30 dtk: 0–3 / 3–22 / 22–30. ±60–90 dtk: 0–5 / 5–65 / 65–90
  (insight boleh 2–3 bukti berurutan, tetap satu insight utama).

### PREP — Point → Reason → Example → Point
- Point: "[Pendapat tegas satu kalimat]."
- Reason: "Karena [alasan terkuat]."
- Example: "Contohnya [kasus nyata yang terlihat]."
- Point: "Makanya [ulangi pendapat, kata berbeda, lebih tajam]."
- Timing ±30 dtk: 0–5 / 5–13 / 13–24 / 24–30. ±60–90 dtk: 0–8 / 8–30 /
  30–70 / 70–90.

### HEAR — Hook → Example → Analysis → Recommendation
- Hook: "[Pertanyaan/keanehan yang bikin penasaran]."
- Example: "Lihat kasus ini: [contoh konkret di layar]."
- Analysis: "Yang sebenarnya terjadi: [bedah penyebab/mekanisme]."
- Recommendation: "Jadi kalau kamu [situasi penonton], [rekomendasi]."
- Timing ±30 dtk: 0–3 / 3–12 / 12–24 / 24–30. ±60–90 dtk: 0–5 / 5–25 /
  25–70 / 70–90 (analysis per bab/bagian, seperti /bedah).

### IDEA — Identify → Define → Explain → Apply
- Identify: "Masalahnya: [hal yang belum dipahami penonton]."
- Define: "[Konsep] itu [definisi satu kalimat sederhana]."
- Explain: "Cara kerjanya: [langkah/mekanisme terlihat satu-satu]."
- Apply: "Praktiknya: [penonton memakai konsep ini untuk apa]."
- Timing ±30 dtk: 0–5 / 5–11 / 11–24 / 24–30. ±60–90 dtk: 0–8 / 8–20 /
  20–70 / 70–90.

### MAP — Mistake → Alternative → Process
- Mistake: "Kebanyakan orang kira [kesalahan umum] — itu keliru."
- Alternative: "Yang benar: [cara/prinsip yang benar]."
- Process: "Prosesnya: [langkah 1 → 2 → 3, tiap langkah terlihat]."
- Timing ±30 dtk: 0–5 / 5–11 / 11–30. ±60–90 dtk: 0–8 / 8–20 / 20–90
  (process adalah daging video; contoh: raket nyamuk — bukan listrik
  220V langsung → tegangan tinggi arus kecil → baterai → osilator →
  trafo step-up → grid → pletak).

### SIP — Situation → Insight → Payoff
- Situation: "[Situasi/benda aneh muncul] — kok bisa?"
- Insight: "[Tokoh menyelidiki; petunjuk terlihat satu-satu]."
- Payoff: "Ternyata [kebenaran yang membayar keanehan] + [reaksi hangat /
  cliffhanger kecil]."
- Timing ±30 dtk: 0–5 / 5–20 / 20–30. ±60–90 dtk: 0–8 / 8–50 / 50–90
  (insight boleh eskalasi 2–3 petunjuk; payoff jangan bocor sebelum
  waktunya).

### TELL — Trigger → Experience → Lesson → Learning
- Trigger: "[Kejadian pemicu yang mengubah segalanya]."
- Experience: "Waktu itu aku [pengalaman konkret, adegan terlihat]."
- Lesson: "Dari situ aku belajar [pelajaran]."
- Learning: "Sekarang tiap [situasi], aku [penerapan/perubahan nyata]."
- Timing ±30 dtk: 0–5 / 5–18 / 18–25 / 25–30. ±60–90 dtk: 0–8 / 8–50 /
  50–70 / 70–90.

### PASA — Problem → Amplify → Solution → Action
- Problem: "[Masalah yang penonton rasakan]."
- Amplify: "Kalau dibiarkan, [akibat nyata yang makin terasa]."
- Solution: "[Solusi/produk] menyelesaikan itu dengan [cara jujur]."
- Action: "[Satu CTA jelas: klik/komentar/simpan]."
- Timing ±30 dtk: 0–5 / 5–13 / 13–24 / 24–30. ±60–90 dtk: 0–8 / 8–30 /
  30–70 / 70–90. Klaim solusi wajib jujur, tanpa berlebihan.

## Kapan jangan pakai + kesalahan umum

- **HIC** — jangan untuk tutorial langkah-demi-langkah (pakai IDEA/MAP).
  Kesalahan: insight berisi tiga fakta lepas, kesimpulan tidak menjawab hook.
- **PREP** — jangan untuk fakta netral tanpa pendapat. Kesalahan: point
  akhir mengulang kata persis sama, example tidak membuktikan reason.
- **HEAR** — jangan bila tidak ada contoh kasus nyata. Kesalahan: analysis
  lompat ke rekomendasi tanpa membedah contohnya.
- **IDEA** — jangan untuk cerita emosional. Kesalahan: define memakai
  istilah yang lebih sulit dari konsepnya; apply tidak ditunjukkan.
- **MAP** — jangan bila "kesalahan"nya karangan/tidak benar-benar umum.
  Kesalahan: process hanya disebut, tidak diperlihatkan langkahnya.
- **SIP** — jangan untuk explainer teknis murni. Kesalahan: payoff tidak
  membayar keanehan situation, atau insight bocor di hook/thumbnail.
- **TELL** — jangan bila tidak ada pengalaman nyata yang bisa ditunjukkan.
  Kesalahan: lesson berupa slogan, learning tidak berbeda dari lesson.
- **PASA** — jangan di luar jualan/CTA. Kesalahan: amplify menakut-nakuti
  berlebihan, dua CTA sekaligus, klaim solusi tidak jujur.

## Yang tidak memakai picker ini

ASMR (`/asmr`), tiny builds (`/tinybuild`), mini-cooking
(`/mini-cooking`), dan tilt-shift (`/tilt-shift`) tidak memakai picker
narasi ini — di format itu trigger suara, proses, dan visual yang
memimpin, bukan struktur naskah.

**Animatedwithme** memakai **SIP** sebagai formula dasarnya: situasi benda
aneh → penyelidikan/insight → payoff Fajar diam-diam membantu seseorang +
cliffhanger hangat. Ini rujukan saja; produksi Animatedwithme mengikuti
bible/cron-nya sendiri.

## QC picker (di dalam Final QC host)

- Deklarasi `FRAMEWORK:` ada di intake/storyboard dan beat-nya cocok
  dengan adegan final.
- Hook lolos mute test 0–3 detik; payoff terlihat dan menjawab hook.
- Tiap beat punya bukti visual; tidak ada frame sama dua klausa berturut.
- Satu kesimpulan/CTA; thumbnail tidak membocorkan payoff.
- Framework sekunder (kalau ada) hanya ekor CTA/hook, bukan framework
  kedua yang penuh.
