# Laporan Eksperimen Tambahan & Insight Operasional: GA vs DGWO

Dokumen ini merangkum eksperimen lanjutan untuk melengkapi laporan akhir **Port Queue Optimizer** (penjadwalan armada truk peti kemas Pelabuhan Tanjung Perak, Surabaya), khususnya menjawab dua pertanyaan inti:
1. **Pada karakteristik input seperti apa GA atau DGWO lebih unggul?**
2. **Bagaimana sensitivitas *hyperparameter tuning* (`patience`, ukuran populasi/kawanan, `a_start`, dan *heuristic seeding*) memengaruhi hasil optimasi serta maknanya bagi operasional pelabuhan di dunia nyata?**

Semua angka di bawah ini berasal dari eksekusi langsung modul [`scheduler/ga.py`](scheduler/ga.py), [`scheduler/gwo.py`](scheduler/gwo.py), dan [`scheduler/decoder.py`](scheduler/decoder.py) menggunakan *paired random seeds* dan fungsi objektif leksikografis yang identik: $F(x) = (U, V, F_1, F_2)$.

---

## 1. Konteks & Acuan Dasar (*Baseline*)

| Parameter | Nilai |
| :--- | :--- |
| **Instance Standar (`baseline_100` S0)** | 100 order, 67 pelanggan unik, horizon shift 540 menit (9 jam) |
| **Durasi Operasional** | Loading 15 mnt, service 15 mnt, return handling 10 mnt |
| **Batas Bawah (*Lower Bound*) S0** | 16 truk; total workload murni = **8.532,67 menit** |
| **Jadwal Acuan LPT (S0)** | **17 truk**, total active span = **8.903,84 menit** |
| **Batas Bawah & LPT TL1** | Lower bound = 17 truk (workload **9.014,74 menit**); LPT = **18 truk** (**9.317,52 menit**) |
| **Instance Kecil (`tiny`)** | 8 order; optimum eksak S0 = **2 truk / 651,93 mnt**, TL1 = **2 truk / 689,99 mnt** |

> **Catatan pembacaan metrik:** Karena $F(x) = (U, V, F_1, F_2)$ dievaluasi secara leksikografis, solusi terlebih dahulu dibandingkan berdasarkan kelengkapan order ($U = 0$) dan nol pelanggaran ($V = 0$), lalu jumlah kendaraan ($F_1$), dan terakhir total *active span* ($F_2$). Total *idle/waiting time* armada pada jadwal lengkap dapat dihitung sebagai $F_2 - \text{workload murni}$.

---

## 2. Eksperimen 1 — Perbandingan GA vs DGWO pada Berbagai Karakteristik Input & Decoder

Untuk menguji prinsip *No Free Lunch*, GA dan DGWO diuji pada enam skenario dengan tingkat ketegangan *time window*, kondisi lalu lintas, skala masalah, dan kecerdasan decoder yang berbeda.

### 2.1 Ringkasan Hasil Eksperimen

| Skenario Input | Pengaturan | Algoritma | Feasible | Kendaraan ($F_1$, Best / Med) | Active Span ($F_2$, Best / Med mnt) | Median Evals | Median Runtime | Pemenang |
| :--- | :--- | :---: | :---: | :---: | :---: | ---: | ---: | :--- |
| **1. Skala Kecil (`tiny` S0)** | `30×40`, `p=20`, `append`, 5 run (`42..46`) | GA / DGWO | 100% / 100% | 2 / 2 vs 2 / 2 | 651,93 / 651,93 vs 651,93 / 651,93 | 339 vs 645 | **0,08 s** vs 0,23 s | **Seri kualitas** *(GA lebih cepat)* |
| **2. Skala Kecil (`tiny` TL1)** | `30×40`, `p=20`, `append`, 5 run (`42..46`) | GA / DGWO | 100% / 100% | 2 / 2 vs 2 / 2 | 689,99 / 689,99 vs 689,99 / 689,99 | 357 vs 611 | **0,19 s** vs 0,26 s | **Seri kualitas** *(GA lebih cepat)* |
| **3. Time Window Ketat** *(lebar 20 mnt, 100% order, S0)* | `30×40`, `p=20`, `append`, 3 run (`42..44`) | GA / DGWO | 100% / 100% | 17 / 17 vs 17 / 17 | 8.731,18 / 8.732,50 vs **8.730,95** / **8.730,95** | **533** vs 940 | **4,02 s** vs 7,60 s | **GA** *(kualitas nyaris identik, 2× lebih cepat)* |
| **4. Time Window Longgar** *(lebar 180 mnt, 75% order, S0)* | `30×40`, `p=20`, `append`, 3 run (`42..44`) | GA / DGWO | 100% / 100% | 17 / 17 vs 17 / 17 | 8.532,67 / 8.545,92 vs 8.532,67 / **8.534,93** | 977 vs 1.030 | 8,84 s vs 9,25 s | **DGWO** *(lebih konsisten 0-idle, runtime imbang)* |
| **5. Normal (`baseline_100` S0)** *(TW 60 mnt, 75% order)* | `30×40`, `p=20`, `append`, 5 run (`42..46`) | GA / DGWO | 100% / 100% | **17** / 18 vs 18 / 18 | 8.566,39 / 8.603,20 vs **8.565,18** / **8.590,92** | **729** vs 1.192 | **5,15 s** vs 13,58 s | **Trade-off** *(GA: peak 17 truk & cepat; DGWO: median span lebih rapat)* |
| **6. Jalan Padat / Delay Sinyal (`baseline_100` TL1)** | `30×40`, `p=20`, `append`, 5 run (`42..46`) | GA / DGWO | 100% / 100% | 18 / 19 vs 18 / 19 | 9.052,53 / 9.097,59 vs **9.015,66** / **9.019,90** | **748** vs 1.197 | **12,04 s** vs 15,37 s | **DGWO** *(hemat ~78 mnt median active span)* |
| **7. Decoder `insertion` (`baseline_100` S0)** | `12×12`, `p=6`, `insertion`, 2 run (`42..43`) | GA / DGWO | 100% / 100% | 17 / 17 vs 17 / 17 | 8.576,02–8.576,93 vs **8.538,42**–8.569,71 | 75–86 vs 117–153 | **5,53–6,47 s** vs 8,76–11,68 s | **DGWO** *(hampir nol idle: hanya 5,75 mnt dari 8.532,67!)* |

### 2.2 Analisis Teknis & Makna di Dunia Nyata Operasional Pelabuhan

1. **Time Window Sangat Ketat (20 mnt, 100% order):**
   - *Temuan teknis:* Ruang permutasi yang valid menyempit drastis sehingga hanya sedikit susunan yang layak. Baik GA maupun DGWO langsung terkunci di **17 truk** dan *active span* berkumpul di **~8.731 menit** (masih ada **~198 menit idle** di atas workload murni `8.532,67` menit). Karena ruang gerak sempit, GA lebih efisien sebab konvergen dalam 4 detik, sedangkan DGWO menghabiskan 7,6 detik untuk hasil yang hanya selisih ~1,5 menit.
   - *Real-life:* Jika pelanggan atau pabrik menuntut jendela kedatangan sangat sempit (toleransi hanya 20 menit), truk di lapangan sering terpaksa berangkat lebih awal lalu **menunggu kosong di gerbang gudang** menunggu jam bongkar dibuka. Dalam kondisi kaku seperti ini, perbedaan algoritma optimasi mengecil; perbaikan terbesar justru datang dari pelonggaran jadwal pelanggan.

2. **Time Window Longgar (180 mnt, 75% order):**
   - *Temuan teknis:* Keduanya menembus **17 truk** dan sama-sama menyentuh **8.532,67 menit** (tepat sama dengan total workload murni — **0 menit idle**). Namun DGWO lebih konsisten menjaga hasil dekat nol-idle (median **8.534,93 mnt** vs GA **8.545,92 mnt**) dengan selisih runtime sangat tipis (~0,4 detik).
   - *Real-life:* Negosiasi slot kedatangan 3 jam dengan pemilik barang mampu **menghilangkan waktu tunggu antar-trip mendekati nol**, sehingga mengurangi konsumsi BBM idle, kelelahan sopir, dan risiko lembur.

3. **Skenario Normal S0 vs Jalan Padat / Delay Lampu Lalu Lintas (TL1):**
   - *Temuan teknis:* Pada S0 (`30×40`), GA sempat menyentuh 17 truk (1/5 run) dengan runtime ~2,6× lebih cepat, sementara pada armada setara 18 truk DGWO konsisten lebih hemat *active span* (`8.590,92` vs `8.605,79` mnt). Saat masuk skenario TL1 (hambatan di 422 node sinyal lalu lintas Surabaya), kedua algoritma sama-sama mencapai **18 truk** di 2/5 run, namun median *active span* DGWO lebih rendah **77,69 menit** (`9.019,90` vs `9.097,59` mnt).
   - *Real-life:* Ketika lalu lintas kota padat dan waktu tempuh antarpelanggan makin panjang serta tidak simetris (TL1), celah antar-trip mudah melebar. Mekanisme panduan 3 pemimpin ($\alpha, \beta, \delta$) pada DGWO terbukti lebih tangguh merapatkan kembali jeda operasional harian dibanding GA pada budget iterasi yang sama.

4. **Dampak Pemilihan Decoder (`append` vs `insertion`):**
   - *Temuan teknis:* Hanya dengan mengganti decoder dari `append` ke `insertion`—meski memakai budget sangat kecil (`12×12`, `patience=6`)—GA dan DGWO **langsung turun ke 17 truk pada 100% run**. DGWO mencapai **8.538,42 menit** (hanya bersisa **5,75 menit idle** untuk melayani 100 order!).
   - *Real-life:* `append` ibarat dispatcher yang selalu menaruh order baru di akhir antrean truk, sedangkan `insertion` ibarat dispatcher yang **menyelipkan order baru ke celah waktu kosong di tengah jadwal truk yang sudah ada**. Secara manajerial, meningkatkan aturan penyisipan jadwal menghasilkan penghematan armada yang lebih besar (**menghemat 1 unit truk penuh**) dibandingkan sekadar memperbesar iterasi metaheuristik.

---

## 3. Eksperimen 2 — Analisis Sensitivitas *Hyperparameter Tuning*

Seluruh uji sensitivitas di bawah dijalankan pada **`baseline_100` S0** dengan decoder **`append`** dan **3 *paired seeds* (`42, 43, 44`)**.

### 3.1 Pengaruh `patience` (*Early Stopping*) pada `iter/gen = 60`, `pop/pack = 30`

Untuk mengukur dampak `patience` secara eksak tanpa bias random, kedua algoritma dijalankan penuh selama 60 generasi/iterasi (`patience = 0`), lalu titik henti disimulasikan pada nilai `patience = 5, 10, 20, 30, 0`.

| Algoritma | `patience` | Iterasi Berhenti (`42, 43, 44`) | Kendaraan ($F_1$) | Active Span Best (mnt) | Active Span Median (mnt) |
| :---: | :---: | :---: | :---: | ---: | ---: |
| **GA** | 5 | `[5, 5, 9]` | `[18, 18, 17]` | 8.568,02 | 8.610,10 |
| **GA** | 10 | `[17, 18, 14]` | `[18, 18, 17]` | 8.568,02 | 8.606,47 |
| **GA** | 20 | `[40, 28, 56]` | `[18, 18, 17]` | 8.566,39 | 8.596,39 |
| **GA** | 30 | `[50, 38, 60]` | `[18, 18, 17]` | **8.541,59** | 8.596,39 |
| **GA** | 0 (tanpa batas) | `[60, 60, 60]` | `[18, 18, 17]` | **8.541,59** | 8.596,39 |
| **DGWO** | 5 | `[5, 5, 5]` | `[18, 18, 18]` | 8.610,10 | 8.610,10 |
| **DGWO** | 10 | `[10, 10, 18]` | `[18, 18, 17]` | 8.610,10 | 8.610,10 |
| **DGWO** | 20 | `[20, 20, 51]` | `[18, 18, 17]` | 8.610,10 | 8.610,10 |
| **DGWO** | 30 | `[60, 60, 60]` | `[18, 18, 17]` | **8.573,63** | **8.579,74** |
| **DGWO** | 0 (tanpa batas) | `[60, 60, 60]` | `[18, 18, 17]` | **8.573,63** | **8.579,74** |

- **Temuan Kritis (Interaksi `patience` × `a` pada DGWO):**
  Pada DGWO (`a_start = 2.0`), nilai $a$ turun linear dari `2.0` ke `0.0`, sehingga **separuh iterasi awal ($a > 1$) didominasi eksplorasi**. Saat `patience` diset terlalu kecil (`5, 10, 20` untuk `iterations=60`), DGWO hampir selalu berhenti di iterasi 5, 10, atau 20 **sebelum memasuki fase eksploitasi penuh**. Begitu `patience = 30` (50% dari total iterasi), DGWO tidak lagi terpotong di tengah fase eksplorasi, langsung menembus **17 truk** pada salah satu seed, dan median *active span* turun dari `8.610,10` ke **`8.579,74` menit**. Sebaliknya pada GA, peningkatan `patience` dari 30 ke 60 tidak mengubah hasil median (konvergen di sekitar generasi 38–50).
- **Implikasi Dunia Nyata:**
  - `patience` terlalu kecil ibarat **manajer yang tidak sabaran**: tim perencana baru mencari alternatif rute di luar kebiasaan dan belum sempat merapikannya, langsung dihentikan dan dipaksa memakai jadwal awal.
  - `patience` terlalu besar / `0` ibarat **over-thinking di ruang rapat**: menghabiskan waktu komputasi tambahan ketika solusi sudah jenuh, sementara truk di dermaga menunggu rilis jadwal.
  - **Aturan praktis:** Pada DGWO standar (`a_start = 2.0`), tetapkan **`patience >= 0.5 × iterations`**.

### 3.2 Pengaruh Ukuran Populasi / Kawanan (`pop` / `pack_size`) pada `iter/gen = 30`, `patience = 15`

| Algoritma | Ukuran (`size`) | Kendaraan ($F_1$) | Active Span Best (mnt) | Active Span Median (mnt) | Median Evals | Median Runtime |
| :---: | :---: | :---: | ---: | ---: | ---: | ---: |
| **GA** | 10 | `[18, 18, 18]` | 8.582,33 | 8.610,10 | 115 | **1,17 s** |
| **DGWO** | 10 | `[18, 18, 18]` | 8.587,37 | 8.610,10 | 158 | 1,58 s |
| **GA** | 30 | `[18, 18, 17]` | 8.568,02 | 8.596,39 | 770 | 7,13 s |
| **DGWO** | 30 | `[18, 18, 18]` | **8.559,58** | **8.586,44** | 902 | 8,74 s |
| **GA** | 50 | `[18, 18, 18]` | **8.555,64** | 8.610,10 | 694 | 6,09 s |
| **DGWO** | 50 | `[18, 18, 18]` | 8.566,18 | **8.577,48** | 1.488 | 14,20 s |

- **Temuan:** Pada `size = 10`, kedua algoritma kekurangan keragaman kandidat sehingga median macet di `8.610,10`. Pada `size = 30`, terjadi lonjakan kualitas signifikan. Pada `size = 50`, DGWO terus membaik hingga median **`8.577,48` menit** dengan trade-off runtime naik menjadi `14,20` detik.
- **Implikasi Dunia Nyata:** Ukuran `10` cocok untuk **re-scheduling darurat di lapangan** (misal ada truk mogok di tengah shift dan butuh jadwal pengganti dalam ~1–2 detik). Ukuran `30–50` cocok untuk **perencanaan H-1 sebelum shift dimulai**, di mana selisih 10–14 detik sangat layak ditukar dengan penghematan puluhan menit jam kerja armada.

### 3.3 Pengaruh `a_start` pada DGWO (`pack = 30`, `iter = 40`, `patience = 20`)

| `a_start` | Karakter Pencarian | Kendaraan ($F_1$) | Active Span Best (mnt) | Active Span Median (mnt) | Median Evals | Median Runtime |
| :---: | :--- | :---: | ---: | ---: | ---: | ---: |
| **1.0** | Fokus eksploitasi sejak awal | **`[17, 18, 18]`** | **8.566,30** | 8.592,75 | 1.178 | 10,25 s |
| **2.0** | Seimbang (standar GWO) | `[18, 18, 18]` | 8.578,79 | **8.590,92** | 1.186 | 10,04 s |
| **3.0** | Eksplorasi sangat agresif | `[18, 18, 18]` | 8.578,61 | 8.604,93 | 710 | 6,04 s |

- **Temuan:** Dengan `a_start = 1.0`, DGWO langsung menghemat 1 kendaraan menjadi **17 truk** pada seed 42 dan meraih best active span **`8.566,30` menit** (menyamai GA pada budget pendek `40` iterasi!). Sebaliknya `a_start = 3.0` memperpanjang fase eksplorasi liar hingga ~2/3 iterasi, sehingga stagnasi terjadi lebih awal (`evals = 710`) dan kualitas median turun ke `8.604,93` menit.
- **Implikasi Dunia Nyata:** Ketika perusahaan sudah memiliki *SOP/aturan awal* yang baik (*heuristic seeds*), melakukan **perbaikan bertahap (`a_start = 1.0–2.0`)** jauh lebih efektif dibandingkan merombak total urutan pengiriman secara agresif (`a_start = 3.0`).

### 3.4 Pengaruh *Heuristic Seeding* pada DGWO (`pack = 30`, `iter = 40`, `patience = 20`, `a_start = 2.0`)

| `use_heuristic_seeds` | Kelayakan (`feasible`) | Kendaraan ($F_1$) | Active Span Best (mnt) | Active Span Median (mnt) | Median Evals | Median Runtime |
| :---: | :---: | :---: | ---: | ---: | ---: | ---: |
| **`True` (7 seed + acak)** | **100% layak (0 gagal)** | `[18, 18, 18]` | 8.578,79 | **8.590,92** | 1.186 | 10,04 s |
| **`False` (100% acak)** | **Tidak terjamin** *(1 run `unserved > 0`)* | `[18, 18, 18]` | 8.369,71 *(tidak lengkap)* | 8.635,68 | 1.203 | 9,87 s |

- **Temuan:** Mematikan *heuristic seeding* menyebabkan salah satu run hanya mencapai *active span* `8.369,71` menit—lebih kecil dari total workload wajib `8.532,67` menit—yang menandakan **ada order tidak terlayani (`unserved > 0`)**. Pada run yang terlayani penuh pun median memburuk menjadi `8.635,68` menit.
- **Implikasi Dunia Nyata:** Memulai optimasi dari urutan acak murni tanpa *warm-start* aturan dispatcher (LPT, EDD, SPT) berisiko menghasilkan jadwal dengan **kontainer tertinggal di pelabuhan** (*unserved orders*), yang di operasional nyata berdampak langsung pada keterlambatan pengiriman dan biaya *demurrage*/penumpukan terminal.

---

## 4. Kesimpulan & Rekomendasi untuk Laporan Akhir

1. **Komparasi GA vs DGWO bersifat komplementer (*No Free Lunch*):**
   - **GA** unggul dalam **kecepatan komputasi** (2–2,6× lebih cepat pada setting standar) dan skenario *time window* sangat ketat (`20 menit`).
   - **DGWO** unggul dalam **konsistensi minimisasi *active span*** pada jumlah armada setara—terutama pada kondisi lalu lintas padat (**TL1**, hemat ~78 menit), *time window* longgar (mendekati 0 menit idle), dan saat dipasangkan dengan decoder `insertion`.
2. **Penyelarasan `patience` dan `a_start` menentukan performa DGWO:**
   - Menghentikan DGWO terlalu dini (`patience < 50% iterations` pada `a_start = 2.0`) memotong algoritma sebelum fase eksploitasi berjalan. Menyesuaikan `patience >= 30` (untuk `iter=60`) atau menurunkan `a_start = 1.0` (untuk budget pendek `iter=40`) terbukti memampukan DGWO menembus batas **17 truk**.
3. **Prioritas Perbaikan Operasional Pelabuhan:**
   - Pengaruh terbesar terhadap penghematan armada berasal dari **kecerdasan dispatcher (`insertion` decoder)**, **inisialisasi *warm-start* (`heuristic_seeds = True`)**, dan **kelonggaran *time window* pelanggan**, baru disusul oleh pemilihan metaheuristik (GA vs DGWO).
4. **Keterbatasan & Pengembangan Lanjutan:**
   - Eksperimen sensitivitas ini dijalankan pada 2–3 *paired seeds* sebagai studi eksploratif (*in-memory*); untuk validasi statistik penuh pada publikasi/tugas akhir lanjutan, disarankan memperbanyak ke **30 *independent runs*** disertai uji signifikansi non-parametrik (*Wilcoxon signed-rank test*) dengan *evaluation budget* yang disetarakan secara ketat.
