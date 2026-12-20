# Audit skalabilitas algoritma

## Representasi dan aturan pencarian

Kromosom GA memiliki N indeks unik. Inisialisasi memakai tujuh urutan deterministik dan permutasi acak. Tournament memilih induk, order crossover mempertahankan isi permutasi, mutasi swap mempertukarkan dua posisi, dan elitism mempertahankan dua individu. Pilot menguji 300 crossover dan 600 mutasi pada panjang 100, 500, dan 1.000. Setiap hasil tetap memuat semua indeks tepat satu kali.

Peluang mutasi utama 0,1 berlaku per anak yang dibuat. Satu swap menyentuh 2 dari 1.000 posisi ketika operator terpicu. Eksperimen terkontrol menambah kekuatan menjadi lima swap dengan probabilitas dan budget tetap. Pengulangan posisi dapat membuat jumlah posisi yang benar-benar berubah kurang dari sepuluh. Rasio permutasi unik dan jarak Hamming rata-rata terhadap solusi terbaik dicatat setiap generasi.

Append menempatkan order setelah trip terakhir pada kendaraan terpilih. Insertion dapat menyisipkan order sebelum atau di sela trip lama dan menghitung ulang timing pada kendaraan itu. Keduanya baru membuka kendaraan saat tak ada penempatan pada truk aktif. Keputusan greedy tidak menukar order antartruk secara retrospektif. Untuk tiap penempatan, loading dapat ditunda agar jadwal mengurangi waktu tunggu pelanggan tanpa melanggar window atau shift. Kebijakan insertion meminimalkan rentang aktif kandidat pada satu truk menurut aturan kode lama. Penilaian GA memakai rentang aktif total.

## Kompleksitas

| Bagian | Waktu | Memori utama |
| --- | --- | --- |
| Satu urutan greedy | O(N log N) untuk membuat urutan, lalu biaya satu decode | O(N) untuk urutan |
| Append | O(NK) dengan pemeriksaan kendaraan pada setiap order | O(N + K) untuk hasil dan status |
| Insertion | O(NK(m+1)²) sebagai batas atas jika tiap kendaraan punya paling banyak m trip | O(N + K) pada Python. Buffer native O(NK). |
| GA | P(G+1) permintaan fitness. Jika E permutasi unik, biaya decode sebesar E kali biaya decoder, ditambah crossover O(N) per anak, pengurutan populasi, dan pencatatan keragaman. Tie fitness dapat memicu perbandingan kromosom hingga O(N). | O((E+P)N) untuk cache permutasi dan populasi, ditambah buffer decoder. |

## Profil dan percepatan aktual

Pada decode EDD 1.000 order, profiler Python mencatat 647.915 evaluasi urutan kandidat. Fungsi evaluasi urutan memakai sekitar 4,15 dari 5,43 detik waktu yang diprofilkan. Pembuatan DataFrame hasil akhir sekitar 0,004 detik. Decoder menjadi titik biaya utama untuk konfigurasi tersebut.

Benchmark menjalankan kedua mode lewat backend C opsional yang memakai buffer ulang dan memangkas kandidat insertion jika workload produktif saja melebihi shift. Rumus timing dan urutan tie dipertahankan. Pengujian 30 permutasi pada 100, 500, dan 1.000 order menghasilkan baris jadwal, fitness, dan daftar order tak terlayani yang identik dengan decoder Python. Waktu komputasi dalam benchmark utama sesuai backend native yang dipakai semua metode. CLI scheduler lama menggunakan decoder Python.

| Pengukuran median, 1.000 order | Python | Native |
| --- | ---: | ---: |
| Satu decode append | 0,481 detik | 0,0041 detik |
| Satu decode insertion | 3,571 detik | 0,0073 detik |

Median diukur pada lima permutasi pilot per decoder. Pengukuran memori terpisah dari timing pilot menemukan puncak alokasi yang tercatat oleh `tracemalloc` sekitar 1,92 MiB untuk GA append dan 1,88 MiB untuk GA insertion, sesudah buffer dibuat. Buffer native sekitar 0,75 MiB pada tiap mode. Angka ini memakai satu instance 1.000 order, satu seed algoritma, dan 208 permintaan fitness. RSS seluruh proses mencakup komponen tambahan dan tidak diukur.

[Profil Python](../validation/decoder_profile_1000.txt) · [Validasi kesetaraan decoder](../validation/decoder_parity.csv) · [Pilot](../validation/pilot_results.csv)
