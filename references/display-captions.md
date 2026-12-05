# Tipografi display pada talking head

Pada treatment `speaker` versi 2, gunakan `caption_design: "display"` ketika satu kata yang diucapkan membawa makna utama. Kata pendamping memakai Instrument Serif italic. Kata fokus memakai Archivo Black dengan warna gradient dari `caption_motion.gradient`. Skala mengikuti dimensi composition dan `caption_scale`. Gunakan satu beat tenang untuk transisi kembali ke wajah. [Rute shot plan](talking-head-edits.md)

```json
{
  "id": "ruang",
  "start": 0,
  "end": 2.4,
  "mode": "speaker",
  "sourceQuote": "Sisakan ruang.",
  "reason": "Jadikan kata terakhir jawaban visual untuk permintaan pembicara.",
  "caption_design": "display",
  "caption_accent": "ruang",
  "caption_layout": "headline",
  "caption_band": "tracked",
  "caption_motion": {"enter_ms": 165, "exit_ms": 100, "lift_em": 0.12,
                     "stagger_ms": 18, "gradient": ["#fff5dd", "#ffba8d"]}
}
```

- Tulis kata fokus sesuai ujaran pada scene yang tercakup treatment. Perbedaan kapitalisasi dan tanda baca di kedua ujung kata diterima. Batas selector 24 karakter. Jika kata muncul dua kali dalam satu halaman, kemunculan pertama diberi aksen. `accent` dari `caption_phrases` yang aktif memiliki prioritas atas `caption_accent`.
- `caption_layout: "headline"` meminta satu baris tersendiri. Renderer mengukur halaman dengan semua kata termasuk kata yang belum muncul. Jika ruangnya pendek, ia mencoba baris bersama dan beberapa ukuran lebih kecil, lalu memakai huruf kompak bila diperlukan. Kontainer menyimpan tinggi 4,35 em bagi halaman pendek. `caption_band` memilih penempatan dan `tracked` memakai pemeriksaan lane yang sama dengan treatment speaker lain.
- `caption_reveal` dan asal timestamp mengikuti kontrak caption produksi. Untuk kalimat dengan timing estimasi, gerak tipografi beroperasi pada frase. Reveal per kata mengikuti frame dan provenance yang disediakan jalur timing. Tipografi sendiri tidak menghasilkan timestamp.
- `--director-draft` memasukkan `captionRecommendation` pada beat bukti yang memenuhi kandidat tipografi. `basis: "editorial-phrase"` menunjukkan penekanan berdasarkan isi ujaran. `basis: "supplied-word-energy"` memerlukan satu kata bertiming supplied yang memuat onset energi terukur. Kata negasi dan beat yang lebih sesuai untuk menunjukkan objek atau diagram mempertahankan rekomendasi visual menurut konteks. Rekomendasi diterapkan pada draf saat kandidat sesuai. Shot plan yang diberikan pemilik tetap menentukan treatment aktual.

Periksa judul pendek, kata bersama tanda baca dan halaman panjang pada resolusi target. Pada pemutaran normal pastikan teks tidak bersaing dengan telapak atau detail penting pada insert. Perlakukan frekuensi onset dan kecocokan area sebagai bukti terukur. Keputusan mengenai kata yang layak ditonjolkan tetap editorial.

For timestamped video captions passed through the CLI or MCP, an optional positive integer `captionPage` on each word marks an editorial page. Assign the same value to the words that should share a page. A change in value forces a break, including across a source cut. The usual length and punctuation rules can still break a page where needed. Use this when a project transitions between phrase display and word reveal. Keep the timing provenance on the word itself.

With `caption_alignment=consensus` a page reveals individual words when both local Whisper attention passes match its wording and nearby acoustic attacks support the proposed starts. The output keeps `timestampOrigin: estimated` with `timingEvidence: cross-model-acoustic-estimate`. Ambiguous spelling, timing disagreement and compressed slots retain phrase presentation. The option protects the input cut intervals and can use caller-supplied spellings for technical terms. Use `caption_reveal: phrase` on any treatment that needs an editorial override. [Local caption setup](talking-head-edits.md#transfer-treatment-with-the-production-director)
