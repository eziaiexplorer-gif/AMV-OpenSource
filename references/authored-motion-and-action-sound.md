# Motion authored dan sound design berbasis aksi

Mulai dari satu perubahan visual yang perlu dipahami penonton. Tentukan objek pembawa perhatian, keadaan awal dan akhir, percepatan, kontak, serta reaksi. Gunakan mask untuk mengungkapkan bagian yang relevan. Gunakan parallax atau fokus kamera untuk menjelaskan kedalaman. Jaga hubungan bentuk dan arah saat berpindah dari grafik ke ilustrasi, produk, atau Three.js. Siapkan micro-preview yang mencakup awal, kontak, dan pelepasan.

## Frame untuk visual dan suara

Simpan `motion-plan.json` di samping `artwork.js`. Plan bersifat opsional. Builder menyalinnya, memeriksa batas frame produksi setelah retiming, dan menyertakan track pada timeline authored. Masukkan file ke inventaris provenance untuk `--strict-native`.

```json
{
  "version": 1,
  "tracks": {
    "slider": [
      {"frame": 8, "value": [0.1]},
      {"frame": 36, "value": [0.85], "ease": "smoother"}
    ]
  },
  "sound": {"bedDb": null, "actions": [
    {"id":"glide","track":"slider","segment":0,"action":"travel","material":"air",
     "intensity":0.7,"reason":"Ikuti perpindahan slider."},
    {"id":"dock","track":"slider","segment":0,"action":"impact","material":"metal",
     "intensity":0.6,"reason":"Slider mencapai rel pengunci."}
  ]}
}
```

Panggil `motion.at('slider')` dari `StudioArtwork.paint({motion, frame, ...})`. Hasilnya berupa vektor pada frame yang sedang dipaint. Setiap track memakai ukuran vektor tetap, frame absolut yang terurut, dan easing pada keyframe tujuan. Pilihan easing adalah `linear`, `smooth` (default), `smoother`, `in`, `out` dan cubic Bézier `[x1,y1,x2,y2]`. Kontrol `x` berada di 0–1. Kontrol `y` berada di −2 hingga 3 agar overshoot terarah dapat dipakai. Nilai sebelum dan sesudah track mengikuti endpoint terdekat. Gunakan komponen vektor untuk posisi, skala, opacity, parameter mask, titik dengan topologi yang sama dalam morph SVG, atau kamera dan objek 3D.

### Motion blur pada layer Canvas

Untuk perpindahan cepat, siapkan sebuah Canvas transparan untuk objek yang perlu blur. `motion.expose()` membersihkan layer dan meratakan raster objek dari sampel subframe dengan bobot sama. Painter harus sinkron dan mempaint bentuk yang lengkap untuk setiap sampel.

```js
motion.expose(ribbonContext, (surface, sample) => {
  const [x] = sample.at('slider');
  surface.fillStyle = '#f45d43';
  surface.fillRect(x * 800, 180, 90, 34);
}, {angle: 220, samples: 6});
```

Pilih `angle` 0–360 derajat dan `samples` 1–16. Frame sampel berpusat pada frame output dan dibatasi pada frame pertama serta frame terakhir scene aktif. Gunakan `angle: 0` untuk state diam atau pembanding tajam. Layer lain memakai `motion.at()` biasa. Blur ini berlaku pada layer Canvas yang dipilih. Glyph DOM, WebGL dan frame ekspor tetap punya jalur tersendiri. Untuk handoff 2D/3D, pertahankan topologi atau siluet, cocokkan titik proyeksi pada kamera frontal, lalu berikan depth dan rotasi setelah transisi.

`segment: 0` merujuk pasangan keyframe pertama dan kedua. Indeks berikutnya memilih pasangan berikutnya. Perpindahan, gesekan, riser, transisi, dan ambience mengikuti durasi segmen. Impact, klik, tick, pop, dan konfirmasi dimulai pada keyframe tujuan. Engine memakai intensitas editorial `0.05–1`, perpindahan per detik untuk travel/impact, dan fade pendek yang muat dalam rentang. Pakai koordinat gerak yang dinormalisasi untuk perbandingan energi. Gerak yang dipaint, material, kontak, dan keputusan untuk membiarkan sebuah beat hening berasal dari authoring.

| Aksi | Material yang didukung |
|---|---|
| `travel` | `air`, `paper`, `metal` |
| `transition` | `air`, `paper` |
| `scrape` | `paper`, `wood`, `metal` |
| `riser` | `air` |
| `ambience` | `air`, `motor`, `water` |
| `impact` | `soft`, `glass`, `metal`, `wood` |
| `press` | `button`, `glass` |
| `reveal` | `type`, `ui`, `soft` |
| `confirm` | `tone`, `soft` |

Satu segmen dapat memuat dua aksen bila keduanya menjelaskan perubahan yang berbeda. Sisakan jeda antarbeat dan biarkan efek kontak lebih singkat daripada geraknya. `bedDb` menerima `null` atau level `-60` hingga `-12` untuk pad lokal. Gunakan track tanpa blok `sound` untuk menggabungkan gerak dengan WAV lokal berlisensi, sound plan v1 manual, atau proyek cerita yang memakai world contract. [Demo gallery](../examples/showcase/README.md)

## Build dan review

```sh
python scripts/author_motion.py --script-file brief/script.txt --artwork brief/artwork \
  --round-seconds 5 --strict-native --out-dir work/film
node scripts/verify_and_render.js --html work/film/index.html --render \
  --start-frame 24 --frames 36 --out work/on.mp4 --sfx-off-out work/off.mp4
```

Pakailah `--three` ketika artwork memanggil runtime Three.js lokal. Jalur MCP `step1_fast_produce_scene` menerima `artwork`, `prompt_or_script` berisi ronde eksplisit, `round_seconds`, `aspect_ratio`, `strict_native`, `three` dan `out_dir`. [Kontrak MCP](mcp-integration.md)

Pada shot plan v2 talking-head, `broll[].project` dapat menyertakan `sound_gain` dengan rentang 0 hingga .5. Stem efek dibuat lokal pada 48 kHz dan mengikuti offset serta durasi cutaway pada clock induk. Campurannya memakai ducking dari suara pembicara dan gain output bersama untuk SFX-on/off. `--sfx-off-out` memakai WAV pembanding produksi, menyalin stream video dari render utama dan menargetkan AAC 320 kbps untuk kedua versi. Periksa kedua versi pada volume playback yang sama serta `assets/audio/mix_manifest.json` untuk onset, lisensi dan level. [Kontrak cutaway](talking-head-edits.md#cutaway-artwork-authored)

An authored motion-plan.json may specify beatTimes as an increasing list of seconds from the project audio origin. Use {"beat":1,"value":[1]} to land on the second marker. Markers can follow performed tempo changes. The compiler resolves them once on the production frame grid for the painter and the action score. Include the licensed backing or narration via its existing audio route; the marker list neither generates music nor detects tempo.

## Motion events untuk cue sheet

Tambahkan `events` pada `artwork/motion-plan.json` untuk mencatat kejadian visual. Builder CLI dan MCP memvalidasi cue pada clock hasil retiming. Cue diteruskan ke `src/timeline.json` pada `authoredMotion.events`, diurutkan menurut `frame`, dengan `round`, `timestampSeconds` dan `contactSeconds` yang berasal dari timeline. `events` tidak menyalakan suara. Opsi `sound` dan `--sound-plan` tetap mengatur mix.

```json
{
  "id": "seat-plate",
  "scene": "assembly",
  "frame": 396,
  "action": "The ceramic plate lands in the rail",
  "material": "ceramic and titanium",
  "intensity": 0.62,
  "sfx": "foley contact",
  "durationFrames": 20,
  "contactFrame": 404,
  "layers": ["dry ceramic tap", "short metallic resonance"]
}
```

Gunakan ID unik berformat slug dan `intensity` pada rentang 0–1. `frame` adalah awal cue, sedangkan `contactFrame` harus berada dalam rentangnya atau `null`. Cek cue bersama sumber visual pada kecepatan normal. Jika proyek perlu pengiriman stereo, jalankan `node scripts/verify_and_render.js` dengan `--audio-channels 2`. Audio AAC memakai clock 48 kHz dan pilihan ini mengatur kanal keluaran.
