# Auto Motion Video Editor 5.1

AMV mengubah naskah, ilustrasi asli, atau rekaman berizin menjadi proyek video yang dapat diedit. Proyek mendukung motion graphics, animasi identitas, Three.js, talking head, tipografi kinetik, animasi karakter, dokumenter, dan desain suara.

[English](README.md) · [Instalasi](docs/INSTALLATION.md) · [Galeri contoh](examples/showcase/README.md) · [Integrasi agen dan MCP](docs/MCP.md)

Gunakan Python 3.12, Node.js 20 atau lebih baru, FFmpeg, FFprobe, dan Chromium. Di Windows, jalankan `INSTALL-AMV.cmd` lalu `TEST-AMV.cmd`. Di Linux, jalankan `bash scripts/setup.sh` dan aktifkan `.venv`.

```sh
. .venv/bin/activate
mkdir -p work
python scripts/fast_produce.py --script-file examples/showcase/type.txt --style D5 --ratio 9:16 --round-seconds 2 --offline --out-dir work/video-pertama
node scripts/verify_and_render.js --html work/video-pertama/index.html --render --out work/video-pertama.mp4
```

Simpan HTML, kode adegan, linimasa, dan aset dari `work/video-pertama/` untuk revisi. Gunakan audio lokal milik Anda atau audio berizin lewat `--audio-manifest`. Model transkripsi dan pelacakan opsional dipasang terpisah. Tinjau komposisi, keterbacaan teks, sinkronisasi suara, dan hasil ekspor. [Pedoman desain](references/creative-design-constitution.md)
