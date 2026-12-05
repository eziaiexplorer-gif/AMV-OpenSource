# Mencocokkan edit pembicara dengan referensi

Putar referensi asli dengan audio. Pilih satu peristiwa yang mengubah perhatian penonton, misalnya kata yang mendarat saat kamera berhenti, ilustrasi yang mengikuti telunjuk, atau pergantian dari wajah ke contoh. Temukan peristiwa yang bermakna sama dalam ucapan di footage. Kedua video mempunyai jam sendiri. Gerakan dengan fungsi yang sama bisa muncul pada detik yang berbeda.

## Catatan pengamatan

Catat gambar sebelum gerak, puncak gerak, dan saat elemen meninggalkan panggung. Periksa bagian di antaranya pada kecepatan normal. Simpan komentar per beat pada dimensi yang benar-benar diperiksa.

| Kunci laporan | Apa yang dicatat dari referensi dan diperiksa kembali pada kandidat |
| --- | --- |
| `typography` | Lebar kata terhadap frame, tinggi huruf, garis dasar, posisi terhadap mata atau bahu. |
| `word_timing` | Kata sasaran, awal masuk, saat terbaca, awal keluar, akhir terlihat. Dengarkan konsonan atau suku kata bertekanan. Catat sumber timestamp dan ketidakpastian. |
| `motion_curve` | Jarak, durasi serangan, overshoot, lama settle atau hold. Ukur posisi di beberapa frame. |
| `camera` | Besar crop awal/akhir, anchor, perubahan arah, kontinuitas di dua sisi cut. |
| `gesture` | Tangan yang diamati, onset, apex, pelepasan dan hubungan dengan benda yang sedang dibicarakan. |
| `rotoscope` | Urutan layer dan batas oklusi. Periksa rambut, jari dan properti selama gerak. |
| `broll` | Pertanyaan yang dijawab insert, framing sebelum/sesudah, arah masuk dan jalan kembali ke pembicara. |
| `grade` | Warna kulit, highlight, noise dan warna aksen saat pencahayaan berubah. |
| `sound` | Posisi transient terhadap aksi, ekor bunyi, ruang untuk ucapan dan titik hening. |
| `hierarchy` | Sasaran baca pertama dan kedua, ruang kosong, keterbacaan pada ukuran telepon. |
| `rhythm` | Panjang shot, susunan ketukan cepat/lambat, jeda di sekitar kesimpulan. |

Untuk teknik yang sengaja absen, tulis bukti pengamatannya. Untuk hal yang belum diperiksa, kosongkan dimensi tersebut. Catat selisih yang terlihat atau terdengar saat playback kandidat beserta perubahan yang perlu dilakukan. Pemilik menilai kelayakan artistik setelah melihat hasilnya.

## Menautkan pengamatan ke build

Gunakan draf edit untuk menemukan batas ucapan setelah pemotongan. Buat `shots.json` versi 2 dengan `treatments[].id` yang stabil. Setiap baris score menunjuk satu waktu di referensi asli, satu waktu pada kandidat setelah cut, dan satu ID treatment yang meliputi waktu kandidat. Nama gaya bebas mengikuti referensi yang dipilih. Path video relatif terhadap lokasi score. Contoh berikut memakai satu beat ilustratif.

```json
{
  "version": 1,
  "style": "Clean Editorial",
  "reference_video": "owner-ref.mp4",
  "beats": [{
    "label": "Garis selesai di kata utama",
    "reference": 2.4,
    "candidate": 1.85,
    "treatment": "answer",
    "observations": {
      "typography": "Kata utama selebar sepertiga frame di kiri wajah.",
      "motion_curve": "Garis melaju cepat lalu berhenti tanpa pantulan.",
      "sound": "Ujung garis jatuh pada ketukan pendek di sela ucapan."
    },
    "adaptation": "Tarik garis di bawah kata jawaban pada frame edit 111. Sisakan mata dan tangan tetap terlihat."
  }]
}
```

Jalankan dari root toolkit. Contoh memakai folder kerja privat `/private/edit` dengan footage, score, shot plan, dan caption sumber yang telah diperiksa. Caption `--captions` tetap menggunakan detik pada footage asli.

```sh
python scripts/fast_produce.py --input-video /private/edit/speaker.mp4 --captions /private/edit/words.json --shot-plan /private/edit/shots.json --reference-match /private/edit/score.json --offline --out-dir /private/edit/build
node scripts/verify_and_render.js --html /private/edit/build/index.html --preview --out /private/edit/candidate.mp4
python tools/reference_frame_pairs.py --reference /private/edit/owner-ref.mp4 --candidate /private/edit/candidate.mp4 --beats /private/edit/build/src/reference-pairs.json --out /private/edit/pairs.jpg
```

Gunakan label satu baris dan pilih hingga 12 anchor per contact sheet. Jika laporan lebih panjang, bagi salinan `reference-pairs.json` menjadi kelompok berisi 1–12 baris sebelum menjalankan perkakas tersebut.

Untuk memeriksa frame tepat pada jam 60 fps, gunakan ekspor master dengan `--render` dan cocokkan durasi serta awal timeline. Preview yang memakai separuh fps dapat melewati puncak gerak satu frame. Saat memakai ekspor potongan, kurangi waktu awal potongan dari setiap timestamp kandidat atau gunakan preview sejak detik nol.

CLI dan `step1_fast_produce_scene` memakai jalur yang sama. Di MCP, kirim `reference_match`, `input_video`, `captions`, dan `out_dir`, dengan `shot_plan` versi 2 atau `talking_head_style` serta `talking_head_cues` bila perlu. Untuk treatment dari engine, ambil ID yang berlaku dari `src/edit_decisions.json` sebelum merujuknya pada score. Engine memeriksa stream referensi, rentang detik, serta treatment yang benar-benar berlaku. Frame kandidat mencakup interval dari waktu mulai frame hingga sebelum frame berikutnya. Referensi dapat memiliki frame rate variabel, sehingga waktu referensi tetap disimpan dalam detik. `src/reference-match.json` mencatat hash referensi, mode yang diminta dan mode efektif, kendala matte, observasi yang ditulis editor, serta dimensi yang masih kosong. `src/reference-pairs.json` dapat dipakai ulang untuk contact sheet.

Simpan score, footage, tracking, caption, dan frame pembanding di ruang privat. Saat mengganti sumber atau durasi cut, cocokkan ulang semua anchor. Engine menguji keterikatan waktu ke shot. Editor menilai kemiripan gerak, makna ilustrasi, serta kualitas mix setelah mendengarkan kedua video. [Kontrol shot plan dan preview](talking-head-edits.md) · [Pemilihan gaya](creative-style-selection.md)
