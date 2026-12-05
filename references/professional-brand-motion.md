# Motion design untuk identitas merek

Mulai dari bentuk yang membedakan identitasnya. Pada Sela, dua bidang berhadapan menjadi metafora percakapan. Pada Isobar, kontur bertingkat menyampaikan relief. Pilih satu aturan gerak yang bisa dijelaskan melalui bentuk tersebut, kemudian tentukan bagaimana benda, huruf dan ruang kosong saling meneruskan arah pandang.

## Brief yang dapat diedit

Mulai dari salah satu brief di bawah. Ubah kontur, tata letak optis, urutan adegan dan score sesuai identitas yang baru.

| Bagian JSON | Yang dirancang |
| --- | --- |
| `parts[]` | `path` menyatakan kontur akhir, `from` kontur awal, dan `travel` lintasan assembly untuk masing-masing komponen. Gunakan path tertutup dengan perintah absolut eksplisit `M/L/C/Q/Z`. Morph memerlukan urutan perintah dan jumlah koordinat yang sama. |
| `opticalCenter`, `palette` | Koreksi pusat berdasarkan berat visual dan tentukan kontras pada latar terang/gelap. |
| `name`, `wordmarkFont`, `wordmarkWeight`, `tagline` | Jarak simbol terhadap huruf, ukuran kata terpanjang dan alignment pada lockup. Uji kembali ketika nama atau keluarga huruf berubah. |
| `scenes[]` | `at` dalam detik. Tentukan pose awal, perubahan pokok, antisipasi, kontak dan hold akhir. Pilih `sculpture`, `impression`, `assembly`, `relief` atau `lockup`. Mulai pada detik nol dan akhiri dengan lockup. |
| `score` | `bpm` dan `notes` berbentuk `[beat, nada MIDI, timbre, intensitas]`. Pilih timbre `felt`, `pluck`, `glass` atau `hit`. Tentukan aksen masuk dan ruang hening pada akhir. Waktu bunyi dalam detik adalah `beat * 60 / bpm`. |

Periksa pose awal, kontak, pemindahan dari objek bervolume ke bidang datar dan hold lockup. Lihat apakah gerak serta huruf tetap terbaca setelah motion blur. Ukur kejernihan pada ukuran kecil dan periksa suara pada kecepatan normal. Cocokkan input dengan batas izin penggunaan logo sebelum memasukkannya ke renderer. [Aset dan izin](logo-asset-handling.md)

```sh
node scripts/brand_motion.js --brief examples/showcase/brand/relay.json --frame 540 --out work/lockup.png
node scripts/brand_motion.js --brief examples/showcase/brand/relay-prism.json --width 640 --fps 30 --out work/relay-check.mp4
node scripts/brand_motion.js --brief examples/showcase/brand/relay.json --width 1920 --fps 60 --out work/relay-master.mp4
```

Indeks `--frame` dimulai dari nol pada fps yang dipilih. Lebar kelipatan 32 menghasilkan frame 16:9 dengan kedua dimensi genap. Di MCP gunakan `render_brand_motion` dengan `brief`, `out` dan opsional `width`, `fps`, `frame`. Pilih nama output khusus untuk setiap versi.

**Otomatis.** Renderer membaca brief, menghitung pose dan musik dari waktu yang sama, mencari frame individual, dan mengekspor PNG atau MP4. **Authored.** Desainer menggambar parts, menyiapkan topology morph, memilih pose, memberi koreksi optis dan mengarang score. **Review manual.** Pemilik menilai karakter gerak, kesesuaian ekspresi merek, keterbacaan dan bunyi. Transfer baru perlu bukti berupa pose dan preview dengan identitas kedua. [Brief Sela](../examples/showcase/brand/relay.json) · [Brief Isobar](../examples/showcase/brand/relay-prism.json)
