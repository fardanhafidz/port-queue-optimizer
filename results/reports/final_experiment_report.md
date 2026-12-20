# Hasil benchmark penjadwalan container drayage

Seluruh **1.130 run unik** selesai dengan anggaran penuh. Jumlah ini mencakup 600 run skalabilitas, 480 run tambahan untuk D1, D2, D4, dan D5, serta 50 run ablation mutasi. Tabel difficulty juga menampilkan 120 run D3 yang diambil dari eksperimen utama. Seluruh 45 dataset unik memiliki jadwal acuan yang lolos validasi. Pada benchmark, setiap hasil lengkap diperiksa dengan validator yang sama. [Status run](../validation/run_status.csv) · [Validasi dataset](../validation/validation_report.csv)

## Skalabilitas pada window 60 menit dan coverage 75%

| Order | Greedy append feasible | GA append feasible | Greedy insertion feasible | GA insertion feasible | Median runtime greedy insertion (detik) | Median runtime GA insertion (detik) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 3/5 | 18/25 | 5/5 | 25/25 | 0,0141 | 0,0321 |
| 250 | 1/5 | 6/25 | 3/5 | 19/25 | 0,0187 | 0,0818 |
| 500 | 0/5 | 0/25 | 5/5 | 25/25 | 0,0256 | 0,2163 |
| 750 | 0/5 | 0/25 | 3/5 | 19/25 | 0,0372 | 0,4171 |
| 1.000 | 0/5 | 0/25 | 3/5 | 17/25 | 0,0525 | 0,7050 |

Portofolio greedy menghitung tujuh urutan dan memilih jadwal feasible terbaik untuk decoder yang sama. Runtime portofolio menjumlahkan decode ketujuh urutan. Persentase greedy dihitung dari lima seed dataset. Persentase GA berasal dari lima algorithm seed untuk tiap dataset. [Ringkasan metode](../scalability/method_comparison.csv) · [Statistik tiap urutan](../scalability/summary_results.csv)

1. **Perbedaan membesar dengan volume order.** Pada 100 order GA insertion selalu berhasil dan GA append berhasil 18 dari 25 kali. Mulai 500 order append belum berhasil pada skenario normal, sedangkan insertion masih menghasilkan jadwal feasible. Pada 1.000 order GA append menyisakan median 20 order dan greedy append 23.
2. **GA insertion kadang menghemat armada.** Dari 125 pasangan dengan greedy terbaik lintas decoder pada skala yang sama, GA insertion memakai lebih sedikit truk pada 21 pasangan. Pada 1.000 order terjadi tiga kali. Pada dua run lain di ukuran itu, GA insertion melayani semua order ketika seluruh urutan greedy gagal pada instance terkait.
3. **GA insertion juga menekan active time pada armada setara.** Pada seluruh ukuran, 45 dari 74 pasangan feasible dengan armada sama menunjukkan active time lebih rendah dan 29 seri dalam toleransi. Pada 1.000 order, tujuh dari 12 pasangan setara membaik dan lima seri. Median selisih dua belas pasangan itu sekitar −90,0 menit. [Pasangan per instance](../scalability/paired_results.csv)
4. **Scalability waktu dan kelayakan memilih metode berbeda.** Greedy append paling cepat di antara portofolio pada 1.000 order normal, sekitar 0,028 detik, dengan 0 dari 5 instance feasible. Greedy insertion menyelesaikan tiga instance sekitar 0,053 detik. GA insertion berhasil pada empat dari lima instance setidaknya sekali, dengan median sekitar 0,705 detik per run.
5. **Trade-off praktis bergantung pada target.** Untuk percobaan awal, greedy insertion memberi hasil cepat dengan kelayakan 3/5 pada 1.000 order normal. GA insertion menambah peluang penjadwalan dan perbaikan kualitas dengan biaya sekitar 13,4 kali median runtime per run dalam pengukuran decode portofolio ini. D1 memberi kualitas armada dan waktu aktif yang sama pada kedua keluarga algoritma, sehingga biaya pencarian tambahan tidak memberi manfaat pada data ini. [Grafik kualitas dan runtime](../scalability/figures/quality_runtime_tradeoff.png)

## Pengaruh lebar dan cakupan time window pada 1.000 order

| Skenario | Width dan coverage | Greedy append | GA append | Greedy insertion | GA insertion |
| --- | --- | ---: | ---: | ---: | ---: |
| D1 | Seluruh shift, 0% restricted | 5/5 | 25/25 | 5/5 | 25/25 |
| D2 | 120 menit, 50% | 0/5 | 0/25 | 5/5 | 25/25 |
| D3 | 60 menit, 75% | 0/5 | 0/25 | 3/5 | 17/25 |
| D4 | 30 menit, 75% | 0/5 | 1/25 | 5/5 | 25/25 |
| D5 | 30 menit, 100% | 5/5 | 25/25 | 5/5 | 25/25 |

6. **Kelayakan heuristic tidak turun secara monoton.** Dengan restricted ID yang sama, mempersempit window dari D3 ke D4 menaikkan keberhasilan GA insertion dari 68% ke 100% pada grid ini. Mean waktu nonproduktif pada run feasible juga naik dari 257,8 ke 413,4 menit. D5 lebih mudah ditemukan oleh kedua decoder walaupun window berlaku pada semua order. Median korelasi rank antara akhir window dan awal pelayanan referensi naik dari 0,553 pada D3 menjadi 0,983 pada D5. Ini menunjukkan bahwa semua window sempit membawa informasi kuat tentang timing acuan. Korelasi tersebut dan keberhasilan urutan LPT pada D5 konsisten dengan pengaruh struktur generator. [Hasil difficulty](../time_window_difficulty/method_comparison.csv) · [Korelasi referensi](../validation/window_reference_alignment.csv)

## Konvergensi, batas bawah, dan biaya

7. **Stagnasi terjadi tanpa bukti populasi kolaps.** Pada 1.000 order normal, 7 dari 25 run GA append dan 9 dari 25 run GA insertion sudah mencapai fitness akhir di generasi 0. Median rasio kromosom unik di generasi terakhir 93,75% pada kedua mode. Median jarak Hamming terhadap terbaik sekitar 0,68. Empat run insertion masih membaik hingga generasi terakhir. Dengan budget 12 generasi, bukti ini menunjukkan plateau pada sebagian run. Eksperimen ini belum menetapkan premature convergence sebagai penyebab. [Grafik konvergensi](../scalability/figures/ga_convergence.png)
8. **Decoder menjadi bottleneck komputasi dan membatasi pencarian.** Evaluasi urutan kandidat pada satu decode Python 1.000 order memakan mayoritas waktu profil. Pada budget dan pool urutan yang sama, mengganti append dengan insertion mengubah kelayakan secara nyata. Append kehilangan pilihan penempatan di idle gap. Insertion masih menggunakan penempatan greedy dan dapat gagal pada instance yang terbukti feasible oleh LPT. [Audit algoritma](algorithm_scalability_audit.md)
9. **Gap armada pada 1.000 order normal sekitar 4%.** Rata-rata run feasible GA insertion berada 4,05% di atas batas bawah matematis. Portofolio greedy insertion berada 4,16% di atasnya. Batas bawah lima seed berada pada 167–170 truk. Pada 100 order seed 42, kelima run GA insertion mencapai batas bawah 17 truk. Itu membuktikan optimalitas jumlah kendaraan pada satu instance tersebut. Report ini tidak mengestimasi optimality gap eksak bagi hasil yang masih di atas batas. [Grafik gap](../scalability/figures/fleet_gap.png)
10. **Peningkatan kekuatan swap belum memberi manfaat konsisten.** Pada 1.000 order normal, lima swap menghasilkan 16/25 run insertion feasible dari 17/25 dengan satu swap. Pada 16 pasangan yang keduanya feasible, tiga run menghemat satu truk, satu memakai satu truk tambahan, dan dua belas memiliki armada sama. Median runtime insertion naik dari 0,705 ke 0,733 detik. Append tetap 0/25 pada kedua kekuatan. [Pasangan ablation](../validation/mutation_ablation/paired_results.csv)

## Batas interpretasi dan rekomendasi

Eksperimen ini memakai satu jaringan, satu depot, 110 pelanggan, durasi perjalanan statis, dan window sintetis yang berpusat pada jadwal LPT. Lima seed dataset memberi variasi demand pada kasus yang sama. Lima run GA pada satu seed berbagi instance. Runtime merupakan pengukuran lokal pada backend native, dengan waktu pembentukan urutan greedy di luar interval. Tabel kualitas hanya merangkum jadwal feasible, sehingga nilai rata-rata lintas metode tidak selalu berasal dari seed yang sama. Hasil berpasangan membantu mengendalikan perbedaan itu.

Untuk beban 1.000 order dengan time window normal, portofolio greedy insertion layak menjadi langkah pertama dan GA insertion menjadi pencarian tambahan jika perlu. Eksperimen berikutnya dapat menguji pemindahan order antarkendaraan atau retiming jadwal dalam decoder dengan budget tetap. Uji window yang berasal dari proses selain LPT dapat mengukur apakah peringkat metode bertahan ketika keterkaitan pada jadwal acuan berkurang.

[Notebook eksperimen](../../experiments/benchmark.ipynb) · [Metodologi](experimental_methodology.md) · [Tabel mentah skalabilitas](../scalability/raw_results.csv) · [Tabel mentah difficulty](../time_window_difficulty/raw_results.csv)
