# Fathom, catatan desain

Ruang kerja untuk membandingkan perilaku endpoint dengan klaim modelnya. Utamakan bukti per uji, bukan satu angka yang terlihat pasti.

## Bentuk halaman

Bilah atas memuat riwayat, pengaturan koneksi, bahasa, dan tema. Di bawahnya, ringkasan endpoint aktif dan tombol Muat model. Endpoint, kunci API, dan protokol diubah dalam satu dialog agar pemeriksaan tidak memakai nilai berbeda dari yang ditampilkan. Pada desktop daftar model dan hasil memiliki area gulir sendiri. Di bawah 60rem panel menumpuk dan halaman dapat digulir.

Alasan: halaman yang menggulir membuat orang kehilangan tempat saat proses berjalan. Dengan dua panel tetap, daftar model dan log bisa dilihat bersamaan.

## Logo

`logo.svg` kotak biru bersudut bulat dengan tiga garis putih bergelombang, dipakai sebagai favicon dan di bilah atas. Di panel log yang masih kosong, logo muncul pudar sebagai penanda.

## Logo provider

Tiap model membawa logo provider dari `logos/`, fallback ke inisial provider bila SVG tidak tersedia. Kotak logo berlatar putih dengan garis rambut tipis supaya logo gelap tetap terlihat di tema gelap.

## Nada

Bahasa Indonesia sebagai bahasa utama, Inggris sebagai pilihan. Label, petunjuk, dan nama uji mengikuti bahasa halaman. Detail teknis dan catatan dari server dipertahankan dalam bahasa aslinya.

## Warna

Tiga tingkat permukaan: `--page` untuk latar, `--surface` untuk panel dan kartu, `--surface-2` untuk kepala kartu dan kaki panel. Garis tipis memisahkan panel; dialog modal memakai bayangan dan latar redup.

Aksen biru menandai tindakan dan pilihan. Hijau, merah, dan amber membedakan hasil uji, disertai ikon dan teks.

Tema gelap memakai `#1c1c1e` pada latar `#000`, tanpa abu-abu keras. Garis rambut memakai putih transparan, bukan abu-abu, supaya tidak terlihat kotor.

## Radius

Panel 18px, kartu 11px, kotak centang 8px, tombol dan pil 980px.

## Tipografi

`-apple-system` dan kerabatnya, 15px, garis 1.5, letter-spacing -0.01em. Selaras dengan latar Apple; huruf kecil tetap terbaca.

## Proses yang terlihat

Ini bagian yang paling penting. Pemeriksaan tidak boleh tampil sebagai satu kata "Memeriksa" yang menggantung.

- Tiap model dapat kartu sendiri di panel kanan, dengan waktu berjalan di kepala kartu.
- Tiap probe menjadi satu langkah: ikon, nama probe, dan detail hasilnya. Langkah yang sedang jalan berdenyut pelan; hormati `prefers-reduced-motion`.
- Percobaan ulang muncul sebagai langkah berwarna amber dengan alasan gagalnya. Perpindahan protokol muncul sebagai langkah beraksen.
- Ringkasan menampilkan kesimpulan heuristik, hitungan uji lolos/gagal/dilewati, dan protokol yang digunakan. Tidak ada persentase akurasi: tanpa kontradiksi kuat bukan berarti identitas model terbukti. Beberapa panggilan per model dapat memakai kuota penyedia.

Mekanismenya: `POST /api/check` membuat job dan langsung membalas id, worker menulis event, halaman mempolling `POST /api/job` tiap 300 ms dengan penanda `after` supaya tidak ada event yang terkirim dua kali. Polling dipilih daripada SSE karena tidak butuh koneksi yang bertahan dan tidak menambah dependency.

## Pencarian dan riwayat

Kolom pencarian menyaring ID model dan nama penyedia. Riwayat dibuka dari tombol jam di bilah atas. Server lokal menyimpan alamat dan ringkasan hasil di memori sampai riwayat dihapus atau server berhenti. Memilih entri membuka dialog untuk meninjau tujuan; tidak ada permintaan otomatis dengan kunci lama ke endpoint baru.

## Batas penyimpanan

Browser mengirim kunci ke server lokal Fathom untuk memanggil endpoint pilihan. Kunci disimpan hanya dalam memori halaman. Opsi ingat (mati secara bawaan) menyimpan endpoint, protokol, dan daftar model di `localStorage`, bukan kunci. Kunci tersimpan dari versi lama dibuang saat halaman dibuka. **Lupakan koneksi** menghapus koneksi, daftar model, dan hasil di halaman; riwayat server dihapus terpisah lewat **Hapus riwayat**. Tema dan bahasa adalah preferensi terpisah.

## Metrik

Latensi diambil dari median waktu panggilan selama pemeriksaan, bukan rata-rata, supaya satu panggilan lambat tidak menggeser angka. Token per detik dihitung dari `usage` pada probe kecepatan. Keduanya tampil di kaki kartu, bukan di vonis, karena kecepatan tidak membuktikan identitas: model asli bisa lambat saat ramai.

## Keadaan kosong dan galat

Panel hasil kosong menjelaskan tiga langkah penggunaan dan batas interpretasi. Kesalahan pengaturan tampil di dekat isian. Bila penemuan model gagal, pengguna tetap dapat memasukkan ID model secara manual.

## Aksesibilitas

Dialog native membatasi fokus dan mendukung Escape. Tiap baris model memakai satu kotak centang native, sehingga Space mengubah pilihan tanpa memindahkan fokus. Status hasil disertai teks atau ikon, dan animasi menghormati `prefers-reduced-motion`.

## Yang sengaja tidak dipakai

Tidak ada framework, tahap build, grafik probabilitas, atau meter keyakinan. Bukti per uji tetap bisa dibaca sebelum menarik kesimpulan.
