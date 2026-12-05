# Tipografi dan transisi di artwork produksi

Pakai jalur `author_motion.py` atau MCP `step1_fast_produce_scene` dengan `artwork` dan naskah RONDE untuk proyek brand atau motion custom. Jalur ini memuat helper Canvas, track dan integrasi Three.js yang sama. Bentuk, komposisi, copy, waktu jeda, dan alasan setiap transisi tetap keputusan author. [Kontrak CLI dan MCP](mcp-integration.md)

Sebelum menulis copy, buat daftar identitas, teks layar dan catatan yang diperlukan dari brief. Pada studi identitas yang meminta gambar bersih, simpan nama alat, provenance, status review dan keterangan proses di metadata. Ukur kotak tinta pada frame yang mengunci nama dan beri ruang yang cukup dari objek yang bergerak. Simpan hasil lama sebagai pembanding jika arah pemilik berubah.

## Slot tipe yang stabil

Dalam `StudioArtwork.mount`, sesudah font lokal siap, buat layout satu baris dari teks utuh. `unit` menerima `character` untuk grapheme atau `word` untuk unit kata. Spasi dihitung dalam advance. Ukur ulang ketika teks, font atau lebar berubah.

```js
const layout = StudioMotionGraphics.layoutType(ctx, 'A new direction', {
  family: 'Space Grotesk', weight: 700, minSize: 50, maxSize: 148,
  maxWidth: 920, tracking: -3, unit: 'word',
});
// Y adalah baseline alfabetik. Progress berasal dari frame atau motion.at().
StudioMotionGraphics.paintType(ctx, layout, {
  x: 112, y: 488, progress, stagger: .32, lift: 115, fill: '#f4f1e8',
});
```

Ukuran tertinggi yang muat dipilih dalam rentang bilangan bulat. Helper memperhitungkan overhang tinta dan menolak ukuran minimum yang masih terlalu lebar. `paintType` mengembalikan kotak tinta yang dituju, memakai opacity dan mask secara lokal, serta selalu menyimpan posisi akhir setiap unit. `clip: false` memberi ruang pada glyph yang keluar selama gerak. Pecah paragraf menjadi baris sebelum memanggil helper. Gunakan unit kata atau bentuk huruf berkelompok untuk tulisan yang perlu shaping kontekstual. Helper satu baris ini belum menangani paragraph breaking, bidi atau per-character Arabic shaping.

## Pindah dari posisi layar ke ruang

Atur kamera frontal terlebih dahulu. `mountThreeStage` menyediakan `worldAt(x,y,z)` untuk mengembalikan perpotongan sinar kamera dengan bidang z dalam koordinat dunia. Buat dua state terhubung dengan memetakan pusat dan tepi kartu awal. Distribusikan kamera dan crease sesudah frame handoff. `stage.project(anchor)` mengukur kembali titik tersebut pada raster. Susunan DOM/Canvas untuk caption dan logo bisa memakai layer di depan WebGL dengan alpha.

Track `motion.at()` menyediakan easing Bézier dan seek deterministik. Terapkan `motion.expose()` pada layer transparan yang tipis ketika gerak membutuhkannya. Menambah sampel ke seluruh frame dapat merusak keterbacaan dan memboroskan render. [Tracks dan exposure](authored-motion-and-action-sound.md) · [Three.js authored](authored-three-production.md)

## Untuk review privat

Bandingkan gaya dan hierarki melalui style frame. Jalankan micro-preview terutama di batas mask, titik kontak dan cut 2D–3D. Pakai draft lengkap beresolusi rendah untuk menilai ritme sebelum master. Logo yang diberikan pemilik dapat dipasang sebagai gambar lokal terpisah dengan digest serta izin yang dicatat. Motion dan exposure diterapkan pada artwork sekelilingnya. Output yang memuat logo pemilik memakai deklarasi `ASSET_ASSISTED`. [Demo gallery](../examples/showcase/README.md) · [Demo gallery](../examples/showcase/README.md)
