# Metodologi benchmark

## Kontrol percobaan

Setiap metode menerima instance TL1, order, armada, shift, dan window yang sama. Pembanding deterministik menjalankan ketujuh urutan greedy yang tersedia di inisialisasi GA. Setiap urutan diuji dengan append dan insertion. Hasil per urutan ada di CSV mentah. Pada grafik, portofolio greedy memilih hasil terbaik dari tujuh urutan untuk decoder yang sama dan runtime menjumlahkan biaya ketujuh percobaan. LPT menjadi acuan kelayakan dan referensi pada grafik armada. Metode pencarian hanya membaca order dan armada.

GA append dan insertion memakai seed algoritma 7, 21, 42, 123, dan 2026 pada setiap instance. Seed dataset dan seed algoritma disimpan di kolom terpisah. Pembanding deterministik dijalankan satu kali per kombinasi dataset dan decoder. Lima variasi difficulty memakai demand, jadwal acuan, dan armada tetap dalam setiap seed 1.000 order. D3 memakai hasil eksperimen utama yang identik. Uji tambahan membandingkan satu swap dengan lima swap pada seed dan instance yang dipasangkan.

## Budget dan timing

Pilot resmi memakai seed dataset 42, seed algoritma 7, ukuran 100, 500, dan 1.000, serta budget 80 dan 208 permintaan fitness. Pada 1.000 order, GA insertion mengurangi jumlah order tersisa dari dua ke satu ketika budget naik. Dengan 208 permintaan, waktu pilot 1.000 order sekitar 0,139 detik untuk append dan 0,648 detik untuk insertion. Budget ini dipilih sebagai anggaran yang bisa dijalankan untuk seluruh grid. Konfigurasi yang sama dipakai pada kedua decoder dan uji mutasi.

Konfigurasi utama memakai populasi 16, 12 generasi setelah inisialisasi, tournament 3, crossover 0,9, peluang mutasi 0,1, dua elite, dan patience dinonaktifkan. Anggaran 208 menghitung permintaan fitness termasuk duplikat dan elite. Jumlah decode fitness unik dicatat terpisah. Satu decode akhir menghasilkan jadwal untuk validator. Guard wall-clock 30 detik dicek antar-generasi. Run yang mencapai guard dicatat sebagai `budget_limit` dan dikeluarkan dari ringkasan dengan anggaran penuh.

Runtime utama diukur serial pada Windows dengan Python 3.13.3 dan backend native GCC 15.1.0 yang sama. Pengukuran GA mencakup inisialisasi, pencarian, trace, dan materialisasi jadwal. Ketujuh urutan greedy disiapkan sekali di luar interval runtime per instance. Runtime greedy mencatat decode dan materialisasi. Pembacaan dataset, kompilasi, validasi independen, dan ekspor berada di luar interval runtime keduanya. Waktu ke solusi terbaik dicatat saat generasi yang pertama mencapai fitness akhir dites. File status dan SQLite menyimpan hasil setelah setiap run.

## Kriteria dan metrik

Prioritas leksikografis adalah kelayakan dan seluruh order terlayani, kemudian armada, lalu total rentang aktif. Validator independen mengecek semua jadwal yang dikembalikan. Skrip juga menghitung order hilang atau duplikat, waktu layanan di luar window, pelanggaran shift, serta overlap. Statistik kualitas jadwal menggunakan run feasible. Total aktif adalah jumlah waktu selesai terakhir dikurangi awal loading pertama untuk tiap kendaraan yang dipakai. Waktu nonproduktif adalah total aktif dikurangi workload, yang dapat diuraikan menjadi customer waiting dan idle internal.

Utilisasi armada adalah truk dipakai dibagi truk tersedia. CSV mencatat reduksi armada terhadap portofolio greedy feasible terbaik dan terhadap LPT. Selisih terhadap batas bawah memakai (K − K_LB) / K_LB. Jika K mencapai K_LB dan jadwal lengkap serta feasible, jumlah truk optimal untuk instance tersebut. Objektif waktu aktif membutuhkan bukti tersendiri.

Ringkasan memuat minimum, mean, median, maksimum, dan standar deviasi sampel. Grafik mean menampilkan simpangan baku antarseed dataset dari rata-rata dalam tiap seed. Error bar untuk tingkat kelayakan dipotong di batas 0–100%. Pairing memakai instance yang sama dan melaporkan hasil terhadap greedy dengan decoder sama serta greedy terbaik dari kedua decoder. Perbandingan waktu aktif berlaku jika jumlah kendaraan sama pada dua jadwal feasible. Analisis bersifat deskriptif. Lima algorithm seed pada satu instance berbagi demand dan window.

[Konfigurasi aktual](../validation/benchmark_config.json) · [Pilot](../validation/pilot_results.csv) · [Status per run](../validation/run_status.csv)
