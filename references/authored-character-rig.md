# Rig karakter Canvas untuk artwork authored

Pilih siluet, ekspresi, lokasi dan beat interaksi dari brief. Gunakan
`world.json` v1 untuk identitas dan urutan shot. Gunakan
`StudioCharacterRig` bila brief cocok untuk karakter stylized 2D atau 2.5D.
Builder menyertakan helper lokal sebelum memuat `artwork.js`. Dalam
`StudioArtwork.mount`, panggil `create(world.characters[id])` untuk setiap
tokoh yang memakai kontrak ini.

| Field identitas v1 | Nilai dan efek |
| --- | --- |
| `version` | `1` |
| `style` | `cutout` untuk warna datar dan kontur tegas, `painted` untuk gradasi material dan kontur lembut |
| `build` | `lithe`, `broad`, atau `round` mengubah proporsi kepala, lebar badan dan panjang tulang |
| `hair` | `knot`, `crop`, `bob`, atau `curls` |
| `outfit` | `satchel`, `uniform`, `coat`, `apron`, `vest` berkacamata, atau `cardigan` |
| `palette` | Wajib berisi warna hex enam digit `skin`, `shade`, `hair`, `cloth`, `trim`, `leg`, `ink` |

Koordinat panggung memakai x ke kanan dan y ke bawah. Skalakan Canvas
ke koordinat desain agar pose dan perhitungan pijakan dapat dipakai ulang.

- `stand(rig, x, ground, scale)` menghasilkan pose dengan root di pelvis
  dan dua titik sol di lantai. `walk(rig, {from,to,ground,scale}, progress)`
  menghasilkan `{pose, planted}`. Fase ayun memindahkan kaki. Pada fase
  tumpu sol berada pada anchor sebelumnya. Rancang jarak dan durasi tiap
  perpindahan dari storyboard. Ganti pose diam dan tatapan pada saat berhenti.
- `solve(rig, pose)` membutuhkan `root:[x,y]` dan
  `feet:[[x,y],[x,y]]`. Field opsional adalah `scale` (0,1–10),
  `turn` (−1 kiri, 0 depan, 1 kanan), `lean` (±1,6 radian dari pelvis),
  `tilt` (±1,2 radian), `footAngles` (dua radian ±1,2),
  `hands`, `face`, `gaze` (titik dunia) dan `blink` (0–1).
  Indeks anggota badan 0 dan 1 mengacu pada sisi kiri dan kanan panggung.
  Untuk tangan pakai `[null, {at:[x,y],angle,gesture:"grip"}]`. `angle`
  adalah arah telapak dalam radian. Pilihan gestur adalah `relaxed`,
  `pinch`, `palm`, dan `grip`.
- Buat kurva terpisah dengan `track([[frame,value], [frame,value,"linear"]])`.
  Value berupa angka atau array angka berukuran sama. Kurva masuk ke
  keyframe memakai `smooth`, `linear`, atau `out`. Gunakan
  `sceneTime(sceneFrame, scene, authoredFrames)` untuk memetakan waktu
  scene hasil retiming ke ruang track authoring. Cue frame tetap pada
  sound plan perlu disesuaikan ke scene hasil retiming. Jika ada narasi
  bertimestamp, cue dapat menggunakan token kata.
- `expression(from,to,progress)` mencampur mata, alis, dan mulut dari
  `neutral`, `sleepy`, `surprised`, `worried`, `focused`, `happy`
  atau `relieved`. `blink(frame,center,span=9)` memberi satu kedip
  saat fase akting mengizinkan. Gunakan `tilt`, `gaze` dan `lean` untuk
  mengarahkan perhatian dengan timing tersendiri.
- `draw(context,rig,bones)` memakai hasil `solve`. Letakkan prop, bayangan
  dan elemen foreground di layer yang sesuai. `drawHand(context,rig,bones,i)`
  dapat menggambar kembali genggam di atas prop. Gerakkan anchor tangan dan
  prop dari transform yang sama selama genggam. Setelah release, gunakan
  lintasan prop yang baru. `bones.arms[i]` menyediakan `palm`, `desired`,
  dan `gap`. Kaki menyediakan `sole`, `desired`, dan `gap`. `origin`,
  `joint`, dan `end` menunjukkan segmen terselesaikan. Target luar
  jangkauan menyisakan gap terukur dan kedua segmen tetap sepanjang desain.

Setiap field identitas dan pose di atas dipakai saat perhitungan atau paint.
Helper menolak field asing dan nilai di luar format. Registry world v1
tetap bisa menyimpan atribut artwork lain pada proyek yang memilih jalur
lain. D7/D8 dan talking-head menggunakan renderer masing-masing.

Sebelum export, ambil model sheet, lembar ekspresi, pose kontak dan klip
2–4 detik dari rig yang masuk runtime. Periksa jangkauan telapak dan sol
di koordinat dunia sebelum zoom. Gunakan set, sudut kamera dan urutan layer
yang memperjelas alasan setiap aksi. Canvas memiliki urutan layer yang
dikendalikan artwork. Collision umum, depth 3D dan sinkron bibir memerlukan
workflow terpisah. Caption produksi tetap dikomposisi di luar layer dunia.

[Demo gallery](../examples/showcase/README.md)

Use StudioCharacterRig.run(rig, {x,ground,direction,scale}, cycles) for a repeating running stride. One cycle spans two contacts. Animate cycles continuously from the scene clock. planted selects the support feet; use actual solved soles to place dust and contact sound. StudioCharacterRig.sit(rig, {x,ground,seat,scale,direction}, progress) lowers the pelvis to a world-space upholstery contact as progress goes from zero to one. Reverse progress to rise. Place the seat within leg reach and inspect the solved sole gap.
