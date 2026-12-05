# Memilih gaya untuk footage pembicara

Mulai dengan tiga pertanyaan. Apa yang diucapkan saat perhatian penonton harus berpindah? Apa yang dilakukan mata, tangan, dan badan pembicara pada saat itu? Bagaimana referensi yang dipilih memindahkan perhatian? Catat satu jawaban konkret untuk masing-masing pertanyaan. Gunakan rekaman asli untuk memperbaiki arahan awal.

| Arah studi | Beat yang layak dicoba terlebih dahulu | Keputusan editorial pada footage |
| --- | --- | --- |
| TH-01 · Dynamic Content Creator | Kata yang mendapat tekanan diikuti reaksi tangan. | Rancang punch-in singkat, kata tebal dan respons ilustrasi. Sesuaikan arah masuk dengan ruang di sisi tangan. Tahan framing saat gestur belum jelas. |
| TH-02 · Premium Gradient & Depth | Kata besar melewati bahu lalu pembicara menyerahkan layar ke grafik. | Ukur skala huruf dan lintasan kamera. Pilih bagian dengan siluet stabil, cek oklusi sepanjang transisi, lalu buat sambungan bentuk antara kata dan grafik. |
| TH-03 · Clean Editorial | Penjelasan contoh yang terbaca dalam inset sementara wajah tetap memegang konteks. | Tentukan ukuran inset, selaraskan garis dasar dan gunakan satu garis sebagai transisi. Sisakan jeda pada komposisi yang tenang. |
| TH-04 · Cinematic Editorial | Gagasan atau emosi berubah di tengah kalimat. | Letakkan serif besar pada ruang negatif dan sans untuk informasi pendek. Sesuaikan suhu per shot dengan warna kulit, lalu atur elemen depan dan belakang agar arah baca berlanjut. |
| TH-05 · High-Energy Explainer | Angka atau demonstrasi konkret membutuhkan layar penuh. | Pindah dari wajah ke angka, tulisan tangan atau UI yang menjelaskan ucapan. Sinkronkan aksen suara dengan kontak visual lalu kembali pada kesimpulan. |

Kelima ID dapat dipilih dalam build footage dengan `--talking-head-style TH-01` hingga `TH-05`, atau `talking_head_style` di MCP. `auto` mengenali arahan gaya yang eksplisit dalam teks. Jika arahan kosong atau saling bertentangan, engine memilih TH-03. Gunakan ID eksplisit untuk naskah verbatim yang tidak menyebut arahan visual. Style bekerja pada timeline setelah cut. Engine mempertimbangkan batas ucapan, posisi wajah, kejadian tangan, dan ketersediaan matte saat menyusun komposisi. [Kontrol treatment dan cue](talking-head-edits.md#treatment-produksi-th-0105)

Buat thumbnail tiga pose untuk tiap arah. Bandingkan perubahan ukuran shot, urutan informasi dan bunyi pada peralihan. Jika dua versi mempunyai susunan sama setelah teks serta warna disembunyikan, ubah struktur salah satunya. Pilih satu momen paling sulit dan ekspor micro-preview dengan suara. Revisi word entrance yang terlalu cepat, matte yang berubah-ubah, atau aksi yang mengalahkan ucapan sebelum merender master. [Pengamatan per frame dan per beat](talking-head-reference-matching.md)
