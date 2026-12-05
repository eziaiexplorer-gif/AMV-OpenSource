# Edit talking-head

Gunakan `--cut-style natural` untuk mempertahankan jeda di bawah 0,8 detik dan memberi bantalan 0,16 detik di sekitar jeda panjang. Periksa batas cut pada rekaman, termasuk posisi tangan di kedua sisi cut. Tentukan framing kepala dan dada pada sumber yang akan diedit, terutama ketika bahan asli memuat bagian tubuh di luar framing yang diminta.

Untuk transkripsi lokal, jalankan `--transcribe auto --transcription-python /path/to/asr/bin/python` dengan faster-whisper dan cache bobot multilingual. Arahkan `AMV_ASR_MODEL` ke direktori model lokal dan `AMV_ASR_CACHE` ke lokasi cache privat. Worker membaca sumber sebelum cut, menyimpan draf beserta kata dan timestamp di `src/asr.json`, lalu meremap waktunya melalui EDL. Timestamp yang diberikan dengan `--captions` dipakai lebih dulu. Bila draf ASR dan naskah berbeda, review selisihnya. Waktu kata hasil ASR tetap memerlukan pemeriksaan terhadap ucapan.

Untuk memakai executable CPU whisper.cpp yang tersedia lokal, tambahkan `--asr-backend whisper.cpp` ke `--transcribe auto`. Atur `AMV_WHISPER_CPP_CLI`, `AMV_WHISPER_CPP_MODEL` dan, saat memakai artefak yang diverifikasi, `AMV_WHISPER_CPP_SHA256`. Gunakan model multilingual. Faster Whisper tetap pilihan default dan menerima konfigurasi interpreter serta model yang sudah ada. [Demo gallery](../examples/showcase/README.md)

Pakai audio dan transkrip dari footage. JSON untuk `--captions` berisi kata
beserta `start` dan `end` dalam detik pada sumber. Pemotongan jeda bisa
mengubah durasi. Untuk mengetahui batas yang sudah diedit, build sekali
dengan output baru dan baca `src/edit_decisions.json`. Gunakan waktunya
untuk membuat file opsional `--shot-plan`, lalu pilih direktori baru untuk
build final.

## Treatment produksi TH-01–05

Pilih `--talking-head-style TH-01` sampai `TH-05`, atau `auto`. Untuk TH-01 sampai TH-04, `--style TH-01` hingga `--style TH-04` juga dapat memilih treatment. `--style TH-05` tetap menjadi route footage untuk build lama dan shot plan lengkap. Kombinasikan treatment dengan `--talking-head-cues cues.json` untuk B-roll, drawing, gestur, SFX, kamera atau override treatment pada interval tertentu. Cue menggunakan kontrak shot plan v2 dan path aset relatif terhadap file JSON. Biarkan `treatments` kosong untuk menerima treatment dari engine. Engine mengisi sela di luar override. Gunakan `--shot-plan` saat mengganti seluruh rencana produksi.

```sh
python scripts/fast_produce.py --input-video /private/speaker.mp4 --script-file /private/transcript.txt --captions /private/words.json --talking-head-style TH-02 --talking-head-cues /private/cues.json --rotoscope --matte-profile modnet-stable --tone-map soft --cut-style natural --offline --out-dir /private/th02-build
node scripts/verify_and_render.js --html /private/th02-build/index.html --preview --start-frame 90 --frames 180 --out /private/th02-preview.mp4
node scripts/verify_and_render.js --html /private/th02-build/index.html --out /private/th02-master.mp4
```

MCP `step1_fast_produce_scene` menerima `talking_head_style` dan `talking_head_cues`. `src/edit_decisions.json` memuat mode yang dipilih dan fallback. `src/director.json` mencatat kandidat beat dan data pengamatan. Untuk TH-02 atau TH-04, periksa sinkronisasi matte dan batas rambut atau jari pada preview. Tanpa matte yang mencakup beat, engine mempertahankan speaker dan caption di depan. `--matte-window` membatasi inferensi MODNet ke detik edit. Gunakan override treatment bila batas depth berbeda dari batas kalimat.

Pada gaya yang memakai `word`, draf memilih reveal kata bila timestamp diberikan editor dan token cocok dengan ucapan. Timing ASR dan estimasi menggunakan frasa. Gunakan `timestampOrigin` per kata di file caption untuk menyimpan jejak sumber timing. Editor dapat memberikan `caption_reveal: word` pada treatment untuk memeriksa timestamp editorial yang telah diimpor. Putar preview singkat dan periksa ulang letak kata, garis mata, tangan, siluet, transisi, dan bunyi terhadap sumber. [Pemilihan gaya](creative-style-selection.md)

## Kamera, B-roll, dan SFX

```json
{
  "title": "ALUR EDIT",
  "camera": [{"start": 0.5, "end": 2.6, "scale": 1.16}],
  "broll": [{"start": 2.8, "end": 4.7, "file": "diagram.mp4", "offset": 0.2}],
  "sfx": [{"start": 2.9, "end": 3.4, "file": "typing.wav", "gain": 0.16}]
}
```

- Semua waktu shot memakai detik pada versi yang sudah dipotong. Urutkan
  interval dan pastikan interval dalam masing-masing jenis terpisah.
- `camera` melakukan zoom masuk, menahan pose, lalu kembali. Scale dapat
  dipilih dalam rentang 1–1,28.
- `broll` mengambil gambar dari MP4 lokal. Suara pembicara tetap berjalan;
  audio bawaan B-roll dibisukan. Gunakan `offset` untuk menentukan posisi
  mulai dalam berkas sisipan.
- `sfx` mencampur WAV, MP3, atau M4A. Atur `gain` rendah agar ucapan tetap
  jelas. File relatif berpatokan pada folder JSON. Berkas dari pustaka lain
  dapat ditunjuk melalui path absolut. Aset yang dipilih disalin ke proyek.

```powershell
python scripts/fast_produce.py --input-video pembicara.mp4 --script-file transkrip.txt --captions kata.json --shot-plan shots.json --style TH-05 --ratio 9:16 --offline --out-dir out/pembicara-final
node scripts/verify_and_render.js --html out/pembicara-final/index.html --out out/pembicara-final/final.mp4
```

Mode auto memberi peringatan dan menghilangkan mask saat MediaPipe tidak tersedia. Untuk mewajibkan komposit foreground, tambahkan `--tracking mediapipe --rotoscope`
dan pilih interpreter MediaPipe bila terpisah. Pastikan ada ruang di atas
kepala. Shot plan menempatkan judul di atas garis rambut dan melewatkan
garis aksen di belakang subjek. Caption tetap menjadi overlay di atas gambar.
Periksa judul pada posisi kepala tertinggi dan terendah. Untuk footage
HDR, bandingkan detail wajah dan warna kulit pada hasil BT.709 dengan sumber.
[Dukungan FFmpeg untuk HDR dan Dolby Vision](../docs/INSTALLATION.md)

## Shot plan versi 2

Gunakan `--shot-plan` atau parameter MCP `shot_plan`. Interval memakai detik setelah cut dengan awal inklusif dan akhir eksklusif. Kamera, B-roll dan treatment memiliki urutan masing-masing. Cue dapat berjalan bersama pada layer berbeda.

```json
{
  "version": 2,
  "treatments": [{
    "id": "intro", "start": 0, "end": 2.2, "mode": "clean",
    "title": "Dari sensor ke layar", "accent": "layar", "text_style_id": "lilac",
    "sourceQuote": "Dari sensor ke layar", "reason": "Kenalkan dua tahap yang diucapkan."
  }],
  "camera": [{
    "start": 0, "end": 2.2,
    "keyframes": [
      {"at": 0, "scale": 1, "anchor": [0.5, 0.35]},
      {"at": 0.6, "scale": 1.08, "anchor": [0.5, 0.35], "easing": "out"},
      {"at": 1.15, "scale": 1.08, "anchor": [0.5, 0.35], "easing": "linear"},
      {"at": 2.2, "scale": 1, "anchor": [0.5, 0.35]}
    ]
  }],
  "assets": [{
    "id": "transfer", "kind": "native", "template_id": "process",
    "params": {"steps": ["Sensor", "Layar"]},
    "provenance": "Ilustrasi lokal dari dua tahap yang diucapkan.", "rights": "Original"
  }],
  "cues": [{
    "id": "flow", "asset_id": "transfer", "start": 0.72, "end": 2.15,
    "layer": "front", "placement": "lower", "motion": "build",
    "sourceQuote": "Dari sensor ke layar", "reason": "Tunjukkan arah aliran data."
  }]
}
```

- Mode tambahan `smart-roto-hook`, `paper-kinetic-whip`, `editorial-split`, `notebook-pip`, dan `contextual-3d` memilih komposisi. Tipografi punya pilihan independen `lime`, `orchid`, `lilac`, `newsprint`, dan `red-pencil`. `gradient` menerima dua warna heksadesimal yang mengisi glyph pada `accent`. Opsional `emphasis` membatasi aksen pada interval editorial atau kata.
- Berikan `topic`, `sourceQuote`, `reason` dan `rights` pada B-roll versi 2. `cutaway` menggantikan gambar pembicara, `background` tampil di belakang matte dan `pip` memakai kartu kecil. Sisipan memakai file MP4 lokal yang relevan atau diagram native dengan `template_id: process`. `edit-layers` memakai Three.js lokal dengan 1–4 label dari plan.
- Pilih event dari `gestureEvents` di `src/tracking.json`, lalu tautkan ID itu ke cue ber-`placement: hand` melalui `gesture_bindings`. Setiap binding memakai `event_id`, `cue_id`, `sourceQuote` dan `reason`. Lakukan preview sekitar cut dan saat tangan hilang.
- Gunakan `caption_phrases` dengan entri `start`, `end` dan `text` untuk merapikan preview dari naskah yang waktunya masih estimasi. Gabungan teks harus sama dengan naskah. Timing kata sumber tetap mendapat prioritas. Cue yang menuntut timing kata dinonaktifkan bila rentangnya belum selaras.
- Periksa `requestedMode`, `effectiveMode` dan `unmetPrerequisites` dalam EDL. Jalankan preview dengan `node scripts/verify_and_render.js --html out/project/index.html --preview --out out/preview.mp4`. Opsi ini memakai separuh ukuran stage dan separuh fps. Untuk cuplikan, pilih jumlah frame sumber yang genap. Pakai ukuran asli untuk master setelah review.

### Cutaway artwork authored

Bangun child dengan `author_motion.py` dari artwork lokal tepercaya. Di `broll` pada shot plan v2, isi `project` dengan direktori build child relatif terhadap shot plan. Pakai satu sumber per entri, `project` atau `file`. Aktifkan `--offline` di CLI atau `offline: true` di MCP pada proyek induk.

```json
{"project":"out/character","layout":"cutaway","start":6,"end":7.4,"offset":0,
 "topic":"Kerja edit manual","sourceQuote":"harus potong satu per satu",
 "reason":"Perlihatkan satu tindakan potong dalam ilustrasi bergerak.","rights":"Artwork orisinal"}
```

`start` dan `end` memakai jam hasil edit induk. `offset` menggeser posisi di child. Durasi yang tersedia harus menutup seluruh cue. Sepanjang cutaway, sisakan layer caption dan master audio induk serta tempatkan cue visual lain di luar rentangnya. Periksa frame sebelum, pada awal, dan setelah cutaway. Bila child gagal, renderer melaporkan cue yang gagal agar masalah terlihat saat review.

Cutaway dengan action sound dapat menambahkan `"sound_gain": 0.3`. Induk memverifikasi stem child, memotongnya pada `offset` yang sama dengan gambar, dan menempatkan efek di bawah suara asli dengan sidechain. Nilai default `0` menjaga cutaway visual saja. Untuk A/B tambahkan `--sfx-off-out review-dry.mp4` pada render utama. Dry mix mempertahankan voice dan bed dengan gain bersama, sedangkan track video disalin dari MP4 utama. [Kontrak action sound](authored-motion-and-action-sound.md)

## Aset demo

Tiga klip menggunakan potongan dari footage yang diberikan pemilik rekaman,
dengan suara asli dan timestamp hasil transkripsi lokal. Demo Waktu Edit
memakai [Demo gallery](../examples/showcase/README.md) sebagai B-roll dan mencampur efek
ketik pendek di bawah suara pembicara. Contoh Alur Edit menunjukkan diagram D5.
[Sumber Mixkit](https://mixkit.co/free-sound-effects/keyboard/) ·
[Lisensi efek suara](https://mixkit.co/license/modal/sfxFree/)

[Demo gallery](../examples/showcase/README.md)


## Mengarahkan edit otomatis

Gunakan rekaman yang diizinkan dan transkrip verbatim. Caption JSON memakai detik pada sumber asli. Jeda yang terdeteksi dipotong dengan padding napas; interval kata yang diberikan ikut dilindungi. EDL menyimpan timeMap, rentang frame edit, frasa sumber, status timing, alasan, batas keyakinan, gestur yang benar-benar teramati dan fallback. Kata yang ditetapkan pengguna berstatus supplied. Tanpa alignment, estimasi dari teks tidak membuktikan akurasi terhadap suara.

TH-05 menahan kamera pada kalimat biasa dan negasi. Pertanyaan singkat, ordinal atau penekanan eksplisit dapat memperoleh judul singkat. Penekanan diikuti jeda pada timestamp kata dapat menggerakkan kamera hingga 1,04× dengan ease masuk/keluar. Frasa arah literal singkat seperti “Dari sensor ke layar” dapat membentuk diagram dua simpul di luar video. Hook mengikuti kepala hanya jika aman; saat tracking hilang, judul kembali ke area header. Pemetaan tangan memakai palm atau index tip dari worker. Shot plan pengguna mengendalikan kamera dan sisipan. Tambahkan reason dan rights pada entry B-roll/SFX untuk mencatat tujuan dan izin.

Jalur default audio original menahan musik latar dan SFX otomatis. Cue opsional di shot plan dapat diberi gain dan disimpan di manifest; bus efek di-duck menggunakan rekaman asli. SFX sintetis pada fixture bukan bukti kejernihan ucapan. Review transkrip, headroom, hand loss, ukuran caption dan mix di perangkat target sebelum approval.

[Demo gallery](../examples/showcase/README.md)

## Mengarahkan satu edit sebelum membuat variasi

Kunci frasa, dua jam waktu (sumber dan edited), cut, ruang untuk kepala/tangan dan hak aset setelah intake. Pilih satu referensi bertimestamp, satu struktur visual dan satu contoh yang menjelaskan ucapan. Lihat frame di ponsel dan burst kedua sisi cut. Serahkan satu benchmark dengan audio asli untuk review.

Shot plan v2 menerima treatment `speaker` dan `caption_accent` berupa satu kata literal dalam caption. Aksen berlaku selama frasa tampil. Kamera menerima `openness` 0–1 per keyframe untuk membuka crop cover menuju contain dan mempertahankan gestur. Pada cue front, `placement: insert` menampilkan gambar native pada seluruh panggung selama suara dan caption tetap berjalan. Aset `template_id: drawing` menerima viewport, layer SVG dengan rect, line, circle, path atau text, serta translasi dan fade bernilai waktu 0–1. Semua gerak mengikuti seek frame. Untuk binding `reveal`, pilih point atau palm nyata, tangan, anchor, ambang confidence handedness, interval sumber, serta digest edited media dan timeMap. Referensi jam yang berubah menonaktifkan cue hingga editor mengikat ulang. Contoh plan memuat diagram yang dapat diedit dan kutipan contoh. [Demo gallery](../examples/showcase/README.md)

Gunakan `--preview --preview-detail` pada verifier untuk review resolusi panggung. Range dengan jumlah frame ganjil mempertahankan fps asal. Pada mesin tanpa bobot ASR resmi, labeli waktu frasa sebagai estimasi. Periksa ulang matte di atas latar kontras pada rambut, jari, benda studio dan perpindahan shot. Publikasikan hanya komposit yang telah diizinkan.

For shot plans with a `depth_review` list, declare edited-time intervals with start, end, status (reviewed, partial or blocked) and a reason. Depth shots require complete coverage by a reviewed interval and a decoded matte. A treatment can request `depth_plate: retain` to keep the original studio behind the graphic; a background replacement explicitly replaces the plate. Legacy plans retain their original behavior.

### Caption and gesture performance in a speaker shot

Use the same edited clock through CLI and MCP. An optional treatment-level `caption_motion` takes `enter_ms`, `exit_ms`, `lift_em` and `accent` (fill or underline). The runtime measures italic ink, keeps punctuation and drives movement from the active phrase. Long editorial phrases divide into consecutive pages. For cameras use `glide` easing for a zero-velocity, zero-acceleration settle. Check whether a taller crop of the actual recording can retain both hands while preserving the approved lower crop boundary.

A hand cue can bind `action: motion` with `phase: onset|apex`, `target: follow|pin`, `offset: [x,y]` in plate fractions and `hold_ms` for pinned artwork. Provide the same source interval, digest, hand, gesture type and threshold as a measured reveal. Include the observed onset in the editorial window and keep it inside one speaker treatment and EDL segment. The engine measures maximum reach (height for point-up/lift, horizontal excursion for a side point), chooses one placement for the entire action and suppresses unsafe paths. Playback is driven by the observed trigger. Use the original motion to judge intent and validate onset independently. Full-stage drawing inserts can request a short `rise` transition. [Demo gallery](../examples/showcase/README.md)

Set a camera interval’s optional max_scale after checking effective source resolution. Keyframes default to a maximum scale of 1.28 and accept an explicit crop budget up to 1.6 when a taller original plate supplies headroom.

### Directing a comparison or transfer

Use shot-plan v2 with the existing CLI or MCP production tool. Give each cue a source quotation and editorial reason. An explicit asset remains valid. Alternatively supply `visual_intent` with `subject` (literal words within the quotation), `relation` and a shortlist of locally authored `candidates`. For structure the director prefers exploded 3D layers, for sequence it prefers an editable drawing then process steps, and for comparison and transfer it requires an editable drawing. A full-stage insert requires a drawing. The editor decides what the speech means and which artwork can explain it. The compiler rejects an ungrounded subject or incompatible shortlist.

For hand graphics, match `SWIPE_LEFT` or `SWIPE_RIGHT` to one palm, `TWO_HAND_SPREAD` to Both palms, or `PAIRED_POINT` to Both index tips. The last requires two overlapping measured up-points. A paired follow uses their midpoint and stops if either hand disappears. Set `drive: travel` with `phase: onset` to scrub native drawing layers or the edit-layer 3D view from directional reach or hand separation. At least 2.5% normalized travel is required. A pin can hold the final art after release. Rebind media/time-map digests after edits. Treat open fingers on a resting forearm as a possible false presentational cue. Inspect the actual movement at 1×. [Demo gallery](../examples/showcase/README.md)

Speaker shots can set `caption_band: upper` on a beat that needs the chest clear. Check the face and titles at the selected framing. `caption_motion.stagger_ms` (0–90) staggers entrances within the first half of the entrance budget. `caption_motion.gradient` accepts two hex colors for accented ink. Word timing provenance is independent of these editorial choices.

The optional `--rotoscope --matte-profile pose-flow` runs the existing pose consensus and guides uncertain alpha with backward optical flow. The edited-time map resets history at each cut. Missing pose also resets it. Inspect hair, fingertips, contact and graphic occlusion on the original plate and a contrast background before accepting any replacement.


### Speech window dan matte MODNet

Opsi whisper.cpp `--asr-profile high-pass` menerapkan high-pass 80 Hz pada salinan audio untuk ASR. Profil `speech-band` juga menambahkan low-pass 7,3 kHz. Pilihan `--asr-window START END` mendekode rentang sumber yang dipilih dan mengembalikan timestamp ke clock sumber sebelum EDL dibentuk. Asalnya tetap draf ASR. Gunakan rentang untuk membatasi preroll atau postroll yang sudah diperiksa. Perintah ini tidak menentukan batas ekspor atau filter audio final. Cache berbeda bila profil atau rentang berubah.

`--rotoscope --matte-profile modnet` menggunakan ONNX Runtime CPU. Set `AMV_MODNET_MODEL` ke file lokal dan `AMV_MODNET_SHA256` ke hash yang diharapkan. Jika runtime memakai interpreter lain, set `AMV_MODNET_PYTHON`. Worker memvalidasi raster, jumlah frame dan clock dari plate edited yang sama. Pilih `pose-flow` atau clean plate apabila file/model lokal tidak siap atau hasil matte belum melewati review. Profil dan model selfie default tetap tersedia.

Dalam shot plan v2, `hand_width` untuk cue drawing tangan memakai fraksi lebar safe zone 0,10–0,45. Posisi tetap mengikuti lintasan yang lolos uji collision. `caption_scale` untuk treatment speaker dapat diatur 0,85–1,18 sebelum penyesuaian lebar teks. `pip_corner` menerima upper-left, upper-right, lower-left, lower-right untuk B-roll PiP. Slot atas menyesuaikan posisi caption atas. Gunakan pengaturan pada beat yang memerlukan lebih banyak ruang bagi tangan.


Jika whisper.cpp memberi kata dengan onset dan offset yang sama, AMV menyimpan teksnya bersama frasa yang berdekatan dan menandai timing frasa sebagai estimasi. Highlight per kata dimatikan pada frasa tersebut. Pilih Base atau Small lewat `AMV_WHISPER_CPP_MODEL` dan hash pasangannya. Cache bergantung pada hash model, profil audio dan rentang sumber.

### Penyuntingan berdasarkan aksi dan frasa

- Petakan referensi ke fungsi setiap beat. Gunakan push untuk mendekatkan pertanyaan, beri ruang ketika tangan menjelaskan tindakan, lalu ilustrasikan akibatnya dengan insert. Pertahankan arah pandang, ruang kepala, dan batas crop yang disetujui sepanjang transisi.
- Gunakan `caption_design: editorial` pada treatment speaker untuk Barlow sebagai teks utama dan Instrument Serif sebagai aksen frasa. Aksen cocok dengan kata yang disertai tanda baca. Uji dwell dan dua baris pada ukuran ponsel. Gunakan `--caption-highlight phrase` di CLI atau `caption_highlight: phrase` di MCP untuk menonaktifkan highlight per kata. `caption_phrases` yang dipilih secara editorial mengikuti naskah pemilik dan menyimpan asal timing `estimated`. Simpan hasil ASR sebagai draf terpisah.
- Tambahkan `hand_connector: contact` pada cue dengan ikatan motion terukur untuk memberi jalur dari anchor tangan yang sedang terlacak ke grafis. Jalurnya hilang jika melewati wajah. Gunakan `drive: travel` untuk menggerakkan isi grafis dari aksi yang ditunjukkan.
- Gunakan `insert_layout: chapter` pada cue drawing insert untuk animasi penjelas di ruang atas pembicara. Engine menghitung ruang berdasarkan safe zone, caption, dan posisi kepala. Beri viewport drawing yang lebar dan sisakan ruang kepala melalui framing agar insert muat.
- Gunakan `depth_holdouts` pada cue behind-subject yang sepenuhnya berada dalam `depth_review` berstatus reviewed. Isikan maksimal empat persegi panjang `[x,y,width,height]` dalam koordinat sumber ternormalisasi, masing-masing paling luas 2% raster. Kompositor menurunkan alpha lemah terisolasi dengan tepi halus, mempertahankan alpha kuat dan detail yang terhubung, serta menangguhkan wilayah saat tangan atau bagian atas kepala mendekat. Hasil berlaku pada cue dan footage yang ditinjau. Inspeksi gerak di area koreksi sebelum menggunakannya pada subjek atau shot lain.
- Gunakan `--preview --preview-detail --pad-preview` untuk review dengan raster penuh dan fps setengah saat jumlah frame ganjil. Ekspor 705 frame sumber pada 60 fps menjadi 353 frame pada 30 fps. Ekspor mencakup frame sumber terakhir dan menambah keheningan satu tick sumber setelah audio rentang tersebut. Hilangkan `--pad-preview` saat durasi eksak diperlukan.

### Draf untuk footage baru

Jalankan CLI dengan `--director-draft` atau MCP dengan `director_draft: true`. Untuk putaran ASR pertama, pilih `--transcribe auto --asr-backend whisper.cpp --offline` tanpa naskah. Engine membuat draf speaker v2 dengan tipografi editorial, framing contain dan caption per frasa. Plan yang diberikan lewat `--shot-plan` tetap menentukan hasil render. `src/director.json` mencatat asal treatment, identitas sumber dan edit, frame cut, kenaikan energi RMS, kandidat pergantian topik berbasis kata, pergeseran pusat kepala dan kandidat gestur MediaPipe di dalam satu beat dan segmen edit. Simpan laporan itu secara privat bersama draf ASR.

Jika draf kata muncul saat preroll atau jeda, bandingkan `--asr-profile pause-segmented` dengan dekode utuh. Profil whisper.cpp ini memakai high-pass 80 Hz dan mengukur RMS dalam bin 20 ms. Jeda minimal 0,70 detik di bawah −47 dBFS memisahkan window dekode dengan padding 160 ms pada batas ucapan. Offset setiap window dikembalikan ke clock sumber, termasuk saat memakai `--asr-window`. `speech_spans` dalam draf berisi rentang audio untuk review. Timing di dalam rentang tetap hasil estimasi ASR. Periksa ucapan lembut dan kebisingan lokal sebelum memilih profil.

Gunakan kandidat untuk menentukan apakah wajah, tipografi, ilustrasi gestur, diagram, B-roll atau 3D membantu beat. Dengarkan ucapan untuk menilai penekanan. Kenaikan energi juga dapat berasal dari suara latar. Periksa ekspresi melalui gambar dan arahkan kehendak gestur melalui konteks. Untuk B-roll pilih aset lokal yang sudah ditinjau haknya. Buat cue depth hanya jika ada kebutuhan yang jelas dan interval matte sudah ditinjau. Gunakan digest dan koordinat dari plate baru saat mengikat gerakan. Catat cabang yang dipilih director serta koreksi teks atau framing manual secara terpisah dari pengukuran engine.

### Warna, perlindungan kepala, dan caption kinetik

- `--tone-map soft` memilih kurva Mobius untuk HLG ke SDR BT.709. `--color-grade neutral` menerapkan finishing setelah konversi. Keduanya tersedia sebagai `tone_map` dan `color_grade` di MCP. Gunakan frame sumber identik saat membandingkan pilihan. Default tetap `legacy` dan `none`.
- Untuk chapter foreground, sediakan ruang pada framing sepanjang cue. Engine memakai amplop kepala setelah transformasi kamera dan memberi ruang untuk translasi, bayangan dan connector. Chapter dan lintasan gestur yang tidak memperoleh ruang aman memakai fallback presenter. Depth yang disengaja tetap menggunakan layer dan matte yang dinyatakan pada plan.
- `--caption-reveal word` atau `caption_reveal: word` di MCP memakai token pada clock hasil edit. Treatment v2 dapat mengatur `caption_reveal` ke `word` atau `phrase` dan memilih `word_entrance` `fade`, `slide` atau `pop`. Ruang kata mendatang tetap dicadangkan untuk wrapping yang stabil. Untuk ASR, satu onset energi yang cocok dapat memperbaiki estimasi awal. Timing berbasis ASR tetap dicatat sebagai estimasi. Cue dengan timing estimasi gabungan tidak mendapat waktu per kata yang baru.

## Planning a creative pass

Run the standard CLI with `--director-draft` or call MCP `step1_fast_produce_scene` with `director_draft: true`. The private edited-clock report includes each beat's source quote, decision reason, supporting context frame, audio attacks, observed gestures and framing clearance. Read a question together with its answer. The director can suggest an explanatory insert for an example and a return to the speaker after the illustration. A coincident point and spoken referent creates a candidate for inspection. Check which object the speaker actually means.

The automatic speaker treatment uses `caption_band: "tracked"`. The renderer tests chest, lower and upper lanes for the entire treatment, including camera transforms, the head envelope, fingertips, wrist and palm. It reserves two lines plus entrance travel and holds one position across seeks. An incomplete head track, a competing enabled cue or B-roll, or insufficient room uses the normal caption dock. Review crowded frames and oversized pages there. Explicit `upper` and `lower` remain available. A single supplied timed token containing the measured attack can carry the accent in an emphasis phrase. Estimated timing retains phrase-level editorial emphasis.

A topic change with an audio attack can receive a 4% push in the automatic draft. The move needs a steady head, continuous interior observations, room to settle, and one uncut interval. Framing remains open to retain hands. The report records the apex of the applied move. A supplied shot plan takes precedence.

For the creative plan, record one visual purpose per beat, what enters and leaves the frame, the return to the speaker, and any sound contact. Full-screen B-roll should show an example the viewer could not see on the face. Use the native 3D route when rotation or parallax explains a spatial relation. Behind-subject lettering needs a locally reviewed matte through hair and moving fingers. Keep original voice prominent, audition the same difficult passage with action sound on and off, and retain silence where another cue fights the next syllable. Check the new source's transfer metadata and compare SDR finishing on identical frames before committing to a grade.

A speaker shot can set `caption_layout: "headline"` with a short literal `caption_accent`. Give an opening word its own timed caption page when the pause and delivery support it. The renderer reserves the accent's line and returns to inline composition when a page exceeds the readable height. Keep grouped ASR substitutions together until independent evidence can split their onsets.

To end a keyed portrait on a cut or drawn line, put `subject_exit_ms` on the background B-roll shot. Optionally set `subject_exit_y` between 0 and 1 in the keyed layer’s local coordinates (default 0.5). The mask contracts smoothly to that horizontal line on the final frame while the child keeps moving. Allow at least one unobstructed portrait frame and at most 700 ms for the exit. A declared PiP fallback bypasses the mask transition. Review the last foreground frame and the first full child frame together. For speech-led type, see the [display caption contract](display-captions.md).

For shot-plan v2 full-screen B-roll, set `aperture_ms` to open a horizontal slit onto the child, then close it back onto the moving speaker. The duration is per edge, capped at 700 ms, and both edges must fit inside the cutaway. This works with local video or an authored project. For a project, the parent seeks the speaker during the two exposed intervals and skips its decode behind the opaque child. Original voice and edited-clock captions continue throughout. Review the motion at normal speed, including the first and last frame.

A native drawing cue with `placement: "insert"` and `insert_layout: "stage"` fills the render canvas. Use a viewport that matches the output aspect ratio to keep its full drawing in frame. The cue retains the live caption overlay and parent audio.

For authored effects under dialogue, use `dialogue_mix: {"sfx_trim_db": 6, "duck_mix": 0.5}` in a v2 shot plan to audition a stronger effects bus. Trim accepts −18 to +18 dB. Duck mix blends dry effects (0) with the voice-controlled compressor (1). Existing plans use 0 dB and full compression. Review on/off against the same voice gain and listen for both effects and swallowed consonants. [Demo gallery](../examples/showcase/README.md)

Offline v2 B-roll accepts local authored projects in cutaway, pip and background layouts. Set pip_corner to reserve an inset lane. The inset preserves the child aspect ratio; the parent keeps decoding underneath. Background requires a synchronized foreground mask and, when depth_review is supplied, a reviewed interval. A disabled background drops its authored action stem. Overlapping authored projects and graphic cues still fail preflight. Keep estimated timestampOrigin on imported ASR words, including corrected groups.


Pilih `modnet-stable` untuk membandingkan tepi yang hampir diam pada footage yang sama. Worker menggunakan satu frame sebelumnya, memutus riwayat di sambungan EDL dan mengurangi pengaruh riwayat ketika RGB atau alpha berubah. Rambut dan jari yang blur tetap perlu inspeksi artistik. Untuk background dengan matte hilang atau di luar interval review, `"depth_fallback":"pip"` menghasilkan inset dan mencatat alasan di shot plan hasil kompilasi. Tanpa opsi itu, shot depth dinonaktifkan.

For one bounded depth passage, add `--matte-window START END` in edited seconds to a MODNet v2 shot-plan build. The MCP step1 field is `matte_window: [START, END]`. Group adjacent depth typography and native 3D into the same interval when the edit calls for it. The worker infers only intersecting plate frames, records the first source frame, and verifies the rebased mask timestamps against that portion of the real plate. A cue must fit entirely within coverage. Partial coverage takes the existing declared fallback or disables that cue. Inspect the first active frame, the last and a backward seek. Omitting the interval retains full-plate processing.

## Review batas kata dengan audio asli dan satu dekode pembanding

Simpan audio, transkrip, hasil Whisper dan timeline di ruang kerja privat. Gunakan audio mikrofon asli untuk keputusan timing. Saat membandingkan dua timeline dengan EDL yang sama, dekode pembanding harus mendengar audio dialog pada clock edit, sebelum penambahan musik atau SFX. Contoh ini memakai executable dan dua model multilingual yang sudah tersedia lokal. Isi variabel berikut dengan path lokal sesuai proyek.

```sh
ffmpeg -v error -i "$ORIGINAL_TAKE" -map 0:a:0 -ac 1 -ar 16000 -c:a pcm_s16le "$REVIEW_DIR/source.wav"
ffmpeg -v error -i "$EDITED_DIALOGUE" -map 0:a:0 -ac 1 -ar 16000 -c:a pcm_s16le "$REVIEW_DIR/edit.wav"

"$WHISPER_CLI" -m "$SMALL_MODEL" -l id -nfa -dtw small -bs 1 -bo 1 -ojf \
  -of "$REVIEW_DIR/source-attention" "$REVIEW_DIR/source.wav"
"$WHISPER_CLI" -m "$SMALL_MODEL" -l id -bs 3 -bo 3 -ojf \
  -of "$REVIEW_DIR/source-beam" "$REVIEW_DIR/source.wav"
"$WHISPER_CLI" -m "$BASE_MODEL" -l id -nfa -dtw base -bs 1 -bo 1 -ojf \
  -of "$REVIEW_DIR/heldout" "$REVIEW_DIR/edit.wav"

python scripts/caption_alignment.py --baseline "$PREVIOUS_TIMELINE" \
  --candidate "$CANDIDATE_TIMELINE" --heldout-whisper "$REVIEW_DIR/heldout.json"
```

Gunakan nama model DTW sesuai bobotnya. Opsi `-nfa` diperlukan pada build whisper.cpp yang mematikan DTW ketika flash attention aktif. Simpan hasil pembanding sampai tabel usulan timing dibekukan. Untuk rekaman panjang, potong audio asli di antara frasa, catat offset awal tiap jendela dan tambahkan kembali offset itu sebelum menerapkan `talkingHead.ffmpegProcessing.timeMap`.

1. Cari awal dan akhir setiap rentang ucapan pada gelombang mikrofon. Dengarkan serangan konsonan, rangkaian suku kata lemah, napas dan dengung ruangan. Satu rentang berenergi bisa memuat beberapa kata. Bandingkan urutan kata pada dua dekode sumber tanpa memberikan prompt berisi transkrip lama.
2. Di antara kata yang menyambung, titik perhatian subtoken pertama sering jatuh setelah awal ucapan. Ukur selisih ini pada awal frasa yang terpisah oleh jeda jelas untuk rekaman tersebut. Periksa calon batas terhadap konteks lokal. Dua kata yang digabung decoder, titik perhatian berimpit, dan nama yang dieja berbeda memerlukan keputusan editor. Pertahankan label waktu estimasi. Gunakan reveal frasa ketika perubahan highlight per kata akan menyiratkan kepastian yang melebihi bukti.
3. Map tiap interval ke segmen sumber yang benar, potong di batas cut, bulatkan sambungan sekali ke frame komposisi dan ukur ulang cakupan halaman. CLI mencocokkan urutan bentuk leksikal yang sama pada slot kandidat dan dekode pembanding, mengabaikan kapitalisasi dan tanda baca. Slot berisi beberapa kata harus cocok penuh. Hasil publik berisi hitungan agregat. Periksa penyebut `comparableSlots` bersama `attentionWithinSlot`, `overlapFrames` dan `slotsAtMostTwoFrames`. Titik perhatian adalah estimasi model dan belum mengukur akurasi fonem atau ejaan nama.

### Reframing footage captured from farther away

Choose a head-to-waist base shot, then use a closer chest-up shot for an occasional editorial emphasis. Open to a medium shot before a meaningful gesture and hold until the hands have finished the action. In an explicit version 2 camera block, `max_scale` can permit keyframes up to 2.1. The default authoring limit stays 1.28. A greater limit creates room for a deliberate crop of distant footage, and the editor must judge the original resolution and detail before using it. Evaluate the zoom relative to the chosen base shot. Recheck representative face, waist and hand positions at both endpoints and the midpoint of each move.

Let the measured index ray lead to the effect. A pin can hold a compact diagram through the apex, while a separate short animation shows the action the speaker is describing. Inspect the graphic bounds, hand silhouettes and head exclusion in the actual composited crop. Keep any direction lines used for review in a separate diagnostic. Turn off depth treatments when finger gaps, fast edges or leakage spoil the composite.

Use the visual references for decisions about hierarchy, timing and point of view. For a cutaway, show a recognizable subject doing the action heard in the original voice. Fit the cut to the speech and carry one common visual element across it. Preserve speech and let stronger visual moments alternate with plain dialogue. Test the hardest interaction at full size at normal speed, then review a reduced full draft before the master. Label ASR-supported word motion as estimated unless the words have been independently aligned to the original audio.

### Transfer treatment with the production director

Use `--input-video` with `--talking-head-style TH-03` for clean editorial or `TH-05` for a more emphatic explainer. Without an explicit style, ordinary footage with reliable head tracking selects the adaptive route. Automatic intake with insufficient head coverage preserves the standard footage overlay path. The styled compositor fits a stable medium composition to the recorded head and, when MediaPipe is available, samples shoulders, hips and the seated pose. It opens the shot briefly for a supported point and evaluates a push around selected vocal attacks. The report labels crops based on face proportions and contain fallback. Review headroom, hands and waist in rendered frames. The editor can replace camera or treatment intervals through the existing cue file. `--style TH-05` still selects the older footage route for existing projects.

The director can illustrate a spoken clip-cutting sequence on the whole stage or show an instruction and its result along one observed index point. It qualifies the point's duration and direction, then projects the cue across the whole interval with the same geometry used by the renderer. A failed projection keeps the focus on the speaker. Use `"cues": []` to turn off automatic artwork. To select from local approved B-roll in an explicit example, pass a version 2 cue file with `broll_library` entries. Each entry has `file` (local MP4), `topic`, `match` (one or more literal spoken phrases), `rights`, `duration` (0.9–3 available seconds), and optional `offset`. A unique match on a concrete example may become a cutaway. An explicit `broll` list takes precedence. A manual shot plan can still use external authorized cutaways and editable Canvas/Three.js projects.

With an approved local SFX library, pass `--audio-profile dialogue-first --sound-library work/sfx-library.json`. The director uses the approved local asset selection to score enabled cuts and pinned actions. The input dialogue remains in the edit. Behind-subject treatments require a manually reviewed `depth_review` span with matching decoded matte coverage on a styled build. For uncertain hair or finger edges, keep a front composition and review it at normal playback.

For local transcript refinement add `--caption-alignment consensus` after supplying `--captions`, or with `--transcribe auto`. Use the verified multilingual Base and Small whisper.cpp models locally. Set `AMV_WHISPER_CPP_CLI`, `AMV_WHISPER_CPP_MODEL` and `AMV_WHISPER_CPP_SHA256` for Small, and `AMV_WHISPER_CPP_BASE_MODEL` and `AMV_WHISPER_CPP_BASE_SHA256` for Base. An optional private `AMV_ASR_CACHE` reuses hypotheses by source, window and model digest. Use the same names for MCP, with `talking_head_style`, `talking_head_cues`, and `caption_alignment` arguments. Review the edit-clock decisions in `src/director.json` and the timing audit in `src/edit_decisions.json`.
