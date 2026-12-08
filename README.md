# Fathom

Apakah jawaban endpoint LLM konsisten dengan model yang dijanjikan? Fathom membandingkan perilaku API, fitur model, dan sidik tokenizer, lalu menampilkan bukti per pemeriksaan. Berjalan lokal sebagai **Web UI atau CLI**, tanpa paket Python tambahan.

[Panduan pemasangan dan galeri fitur](https://zwart04.github.io/Fathom/) · [Unduh ZIP](https://github.com/Zwart04/Fathom/archive/refs/heads/main.zip)

![Panel pemeriksaan Fathom: daftar model di kiri, bukti per probe di kanan](docs/screenshots/fathom.png)

*Contoh pemeriksaan dari antarmuka Fathom dengan endpoint simulasi lokal, bukan hasil pengujian vendor produksi.*

**Bukan sertifikat keaslian.** Dua model bisa memakai tokenizer yang sama. Gateway bisa mengubah respons atau meneruskannya tanpa perubahan. Hasil bersih berarti Fathom tidak menemukan kontradiksi kuat, bukan bahwa model atau versi tertentu sudah terbukti asli.

## Mulai dalam satu menit

Butuh Python 3.9+ dan endpoint kompatibel OpenAI Chat Completions atau Anthropic Messages yang boleh kamu uji.

```sh
git clone https://github.com/Zwart04/Fathom.git
cd Fathom
python3 app.py
```

Buka **<http://127.0.0.1:8765>**. Hentikan server dengan `Ctrl+C`.

**Windows:** pasang Python, buka PowerShell di folder proyek, lalu jalankan `py app.py`. **Tanpa Git:** [unduh ZIP](https://github.com/Zwart04/Fathom/archive/refs/heads/main.zip), ekstrak, lalu jalankan perintah Python dari folder yang berisi `app.py`.

1. Isi URL endpoint dan kunci API. Gunakan HTTPS untuk endpoint nonlokal. Pilih **Deteksi otomatis** kecuali kamu perlu menguji satu protokol tertentu. Tekan **Gunakan koneksi**.
2. Pilih satu model dari daftar untuk percobaan pertama. Jika daftar gagal dimuat, ketik ID model secara manual.
3. Mulai pemeriksaan. Panel hasil memperlihatkan probe yang sedang berjalan, percobaan ulang, bukti, serta ringkasan. Pemeriksaan mengirim beberapa permintaan dan **dapat memakai kuota berbayar**, termasuk token gambar, caching, atau reasoning jika didukung.
4. Baca probe yang gagal atau dilewati sebelum membandingkan endpoint. Riwayat lokal memudahkan pemeriksaan ulang.

## Galeri fitur

| Alur | Tangkapan |
| --- | --- |
| Koneksi dan pemilihan model | [Dialog koneksi](docs/screenshots/setup.png) · [Pencarian dan tambah ID manual](docs/screenshots/models.png) |
| Hasil pemeriksaan | [Tanpa kontradiksi kuat](docs/screenshots/fathom.png) · [Indikasi ketidakcocokan](docs/screenshots/mismatch.png) |
| Riwayat lokal | [Riwayat endpoint dan model](docs/screenshots/history.png) |
| Tampilan | [Tema gelap](docs/screenshots/fathom-dark.png) · [Layout ponsel dan UI Inggris](docs/screenshots/mobile.png) |

## Membaca hasil

| Hasil CLI | Arti praktis |
| --- | --- |
| `NO CONTRADICTION` | Bukti yang selesai konsisten atau tidak menunjukkan konflik kuat. Periksa juga apa yang dilewati. |
| `INCONCLUSIVE` | Bukti belum cukup. Periksa dukungan fitur, kuota, dan status endpoint. |
| `SUSPICIOUS` | Ada bukti yang bertentangan. Bandingkan dengan endpoint resmi sebelum menyimpulkan. |
| `LIKELY MISMATCH` | Beberapa sinyal kuat bertentangan. Baca detailnya: satu perubahan gateway bisa memengaruhi beberapa probe. |

Fathom memeriksa struktur respons dan error, nama model, kepatuhan `max_tokens`, function calling, selisih jumlah token, penanda header, dan input gambar. Probe cache, thinking, atau reasoning bergantung protokol dan model. **Latensi serta token/detik tidak menentukan vonis.** Skor dari aturan probe bukan probabilitas identitas yang terkalibrasi.

## CLI

Contoh Bash; `read -s` menyembunyikan kunci dan mencegah nilainya tercatat langsung di riwayat perintah:

```bash
read -rsp 'API key: ' FATHOM_API_KEY; echo
export FATHOM_API_KEY
BASE=https://relay.example.com  # ganti dengan endpoint milikmu
python3 app.py --models --base-url "$BASE"
python3 app.py --check --base-url "$BASE" --model claude-haiku-4-5
unset FATHOM_API_KEY
```

`--protocol openai` atau `--protocol anthropic` membatasi protokol. `--check` menulis JSON ke stdout: kode keluar `0` untuk `NO CONTRADICTION`, `1` untuk hasil lain, `2` untuk input yang ditolak. `--baseline` merekam pengukuran pembanding ke `baseline.json` lokal.

## Validasi di endpoint resmi

Belum ada angka akurasi produksi. Untuk mengukur perilaku pada endpoint resmi, mulai dari koneksi langsung ke vendor dan satu model yang tersedia di akunmu:

| Vendor | Base URL | Protokol |
| --- | --- | --- |
| [OpenAI](https://platform.openai.com/docs/api-reference/chat) | `https://api.openai.com/v1` | `openai` |
| [Anthropic](https://docs.anthropic.com/en/api/messages) | `https://api.anthropic.com` | `anthropic` |

1. Isi kunci vendor melalui UI lokal atau `FATHOM_API_KEY` seperti contoh CLI. Jangan taruh kunci di URL atau file hasil.
2. Jalankan `--models` (atau **Muat model**), pilih ID native vendor, lalu jalankan `--check` dengan protokol di atas. Probe dapat memakai kuota. Catat model, tanggal, vonis, dan alasan per probe; pisahkan `INCONCLUSIVE` dari hasil yang menentukan.
3. Ulangi pada model dan provider lain. Endpoint resmi mengukur seberapa sering Fathom menandai model resmi secara keliru. Untuk mengukur kemampuan menemukan ketidakcocokan, perlu kontrol pembanding dengan label dan backend yang diketahui berbeda. Satu hasil bersih tidak cukup untuk menyatakan angka akurasi.

## Database model dan batas akurasi

| Rujukan | Yang dipakai | Yang tidak bisa dibuktikan |
| --- | --- | --- |
| [models.dev](https://github.com/anomalyco/models.dev) · [katalog JSON](https://models.dev/api.json) | Metadata model, keluarga dan kapabilitas, untuk memilih probe yang relevan. | Terdaftar di katalog tidak berarti endpoint benar-benar melayani model itu. |
| [modelbehind](https://github.com/XiXian42/modelbehind) · [tabel pengukuran](https://github.com/XiXian42/modelbehind/blob/370e278012675aaab79956a6448ee3988b80442b/data/fingerprints.json) | Selisih token input beberapa teks dibandingkan dengan vektor keluarga tokenizer. | Kecocokan keluarga tidak membedakan versi model yang berbagi tokenizer. Tanpa data `usage` yang memadai, hasil dilewati. |

Snapshot awal berisi **4.033 ID model unik** dari **329 provider** dan **35 keluarga tokenizer**. Hanya kecocokan tokenizer yang cukup dekat, tidak ambigu, dan terverifikasi yang memengaruhi vonis. Sidik lemah atau keluarga yang hanya ditebak dari nama tidak dihitung.

Snapshot disertakan agar aplikasi bisa dibuka tanpa mengunduh katalog. `python3 app.py --update` menyegarkan katalog live dan mengambil tabel sidik dari revisi modelbehind yang dikunci serta diperiksa dengan SHA-256. Server memeriksa umur snapshot saat mulai; set `FATHOM_NO_UPDATE=1` untuk mematikan penyegaran otomatis. Lihat [atribusi pihak ketiga](THIRD_PARTY_NOTICES.txt). Menambah nama model saja tidak membuat deteksi lebih akurat.

## Privasi

Browser mengirim kunci ke **proses Python lokal**, yang memakainya untuk menghubungi endpoint pilihanmu. Tidak ada layanan Fathom terpusat. Server mendengarkan di loopback; jangan pasang di balik reverse proxy publik. Permintaan berkunci tidak mengikuti redirect: masukkan URL akhir endpoint.

Kunci hanya berada di memori tab dan perlu diisi lagi setelah halaman dimuat ulang. Opsi ingat koneksi menyimpan endpoint dan daftar model, bukan kunci. Gunakan **Lupakan** untuk menghapus koneksi tersimpan dan **Hapus riwayat** untuk riwayat proses lokal. Jangan sertakan kunci atau URL bertoken saat membagikan hasil.

## Pengembangan

```sh
python3 selftest.py
python3 -m unittest test_local_api
```

Self-test memakai endpoint simulasi lokal, tanpa kunci vendor. Ini menguji logika hasil, bukan mengukur akurasi pada provider produksi. Lihat [catatan desain](DESIGN.md) untuk keputusan UI. Logo provider berasal dari [models.dev](https://github.com/anomalyco/models.dev) dan [Simple Icons](https://github.com/simple-icons/simple-icons); merek tetap milik pemiliknya.

Sumber halaman panduan statis ada di [`docs/`](docs/index.html). Untuk pratinjau lokal, jalankan `python3 -m http.server 8000 --bind 127.0.0.1 --directory docs` lalu buka <http://127.0.0.1:8000>. Halaman ini tidak menjalankan probe atau menerima API key.

Untuk menerbitkan panduan, pilih **Settings → Pages → Deploy from a branch → `main` → `/docs`**. GitHub Pages pada repo privat membutuhkan paket yang mendukungnya.
