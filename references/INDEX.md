# Referensi produksi

Untuk setiap proyek, mulai dari [Creative Design Constitution](creative-design-constitution.md). Gunakan STOP-SLOP saat merancang dan UNSLOP setelah memeriksa hasil render.

Mulai dengan [contoh yang dapat diedit](../examples/showcase/README.md).

| Tujuan | Jalur yang tersedia | Referensi |
| --- | --- | --- |
| Foley, transisi dan sound design | Profil SFX rekaman, cache berlisensi, cue berbasis frame, stem dan A/B tanpa render gambar ulang. | [Professional sound design](professional-sound-design.md) |
| Produk 3D dengan detail yang bisa diperiksa | D2 untuk model bawaan atau GLB lokal. Authored Three.js untuk komponen, aliran, framing dan gerak kamera yang dirancang per brief. | [Three.js authored lokal](authored-three-production.md) · [Isometri dan Three.js](threejs-isometric-engine.md) |
| Lingkungan low-poly dan pergantian cahaya | SIM-09 menggambar ilustrasi Canvas 2.5D dari naskah. Authored Three.js mendukung geometri dunia dan sumber cahaya yang dirancang per brief. | [Dunia low-poly](lowpoly-world-sim-engine.md) · [Demo gallery](../examples/showcase/README.md) |
| Peluncuran, diagram, dan demonstrasi produk 2D | D1 membuka bagian produk SVG. D5 menandai langkah dan rumus. NODE-08 menggerakkan diagram aliran. | [Production presets](style-presets.md) |
| Video dari naskah dan data | VS-01 memakai angka sumber. ISO-02, RAD-03, PAN-04, DOC-06, dan BENTO-07 menyusun ilustrasi dan layout sesuai topik. | [Preset dan layout](style-presets.md) · [Objek dari konteks](context-visual-intelligence.md) |
| Partikel, shader, dan fisika | D3 memakai prisma GLSL. D4 dan SHADER-10 memakai sinyal audio. D6 menghitung tumbukan Matter.js. | [Production presets](style-presets.md) |
| Karakter dan cerita | D7/D8 membaca kata gerak dan ekspresi dalam bahasa Indonesia atau Inggris. Gunakan rig karakter untuk mengarahkan pose dan kontak. | [Installation](../docs/INSTALLATION.md) |
| Talking-head | TH-05 untuk audio asli dan caption. Shot plan menambahkan zoom, B-roll, dan SFX. MediaPipe menyediakan landmark wajah dan tangan. Mask dapat dibuat dengan MediaPipe atau opsi MODNet lokal. | [Edit shots](talking-head-edits.md) · [Mode talking-head](talking-head-engine.md) |
| Mencocokkan edit ke video referensi | Pilih fungsi shot, tulis score, lalu periksa waktu dan treatment pada build privat. | [Pemilihan gaya](creative-style-selection.md) · [Perbandingan frame dan beat](talking-head-reference-matching.md) |
| Animasi identitas merek | Brief lokal untuk kontur, assembly, lockup dan musik. Pekerjaan pihak ketiga memerlukan keputusan hak penggunaan. | [Brand motion](professional-brand-motion.md) · [Aset logo](logo-asset-handling.md) |

## Saat merakit adegan

| Kebutuhan | Referensi |
| --- | --- |
| Pilih ukuran, bobot, dan font lokal yang terbaca | [Tipografi](typography-and-font-system.md) · [Caption display](display-captions.md) |
| Rancang percepatan, pergantian objek, atau respons antarelement | [Kurva animasi dan pemeriksaan visual](smooth-animation-and-anti-slop.md) |
| Ikat tipografi, morph SVG, kamera 3D dan efek ke keyframe yang sama | [Motion authored dan sound design berbasis aksi](authored-motion-and-action-sound.md) |
| Potong naskah menjadi ronde dan pasangkan kata dengan frame | [Normalisasi naskah](prompt-normalizer-and-autocorrect.md) |
| Sinkronkan timeline, HTML, dan audio sampai ekspor MP4 | [Kontrak render](automation-pipeline.md) · [Panduan CLI](cli-scripts-and-mcp-bundle.md) |
| Siapkan brief klien, tinjau hak aset, dan rekam jalur build | [Brief dan pengiriman produksi](client-production-brief.md) |
| Jalankan toolkit dari klien MCP lokal | [Alur MCP](mcp-integration.md) |
| Buat varian dengan proyek Remotion tersendiri | [Editable HTML production](cli-scripts-and-mcp-bundle.md) |

Untuk teknik seperti shader khusus, model cutaway bertingkat, atau montage
naratif, mulai dari scene yang dapat diedit dan sesuaikan aset serta pose.
Lihat keluaran pada frame yang dipilih sebelum memakai teknik itu di film
klien. [Demo gallery](../examples/showcase/README.md)

For stylized characters with planted soles, editable facial acting and prop
contacts in authored scenes, use the [Canvas rig guide](authored-character-rig.md).

For original character work, start with [native art direction, style-specific construction, strict native builds and contact QA](native-character-production.md).

- [Authored motion graphics](authored-motion-graphics.md) — fitted Canvas type, masked motion and spatial anchors in CLI/MCP artwork.
