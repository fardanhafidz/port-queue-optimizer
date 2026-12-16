# PRD Komparasi GA vs DGWO (1 Case Study untuk Presentasi)

Dokumen ini menjadi acuan penyusunan materi presentasi (PPT) untuk bagian **implementasi dan komparasi Discrete Grey Wolf Optimizer (DGWO) terhadap Genetic Algorithm (GA)** pada proyek **Port Queue Optimizer** (penjadwalan armada truk peti kemas Pelabuhan Tanjung Perak, Surabaya).

---

## 1. Tujuan & Pemilihan 1 Case Pembanding

### Tujuan
Menyediakan pembanding metaheuristik standalone (**DGWO**) di samping **GA** dengan kondisi eksperimen yang identik dan adil sesuai kontrak data pada [`COMPARISON_DATA_CONTRACT.md`](COMPARISON_DATA_CONTRACT.md), sehingga performa kedua algoritma dapat dievaluasi langsung di dashboard Streamlit (`app.py`) dan dipresentasikan secara ringkas.

### Case Tunggal yang Dipilih
| Komponen | Nilai | Keterangan |
| :--- | :--- | :--- |
| **Instance** | `baseline_100` | 100 order, 67 pelanggan unik |
| **Skenario Jaringan** | `S0` | Estimasi waktu perjalanan OSM tanpa delay lampu lalu lintas |
| **Schedule Decoder** | `append` | Decoder cepat yang menugaskan order ke truk aktif terawal, buka truk baru bila terpaksa |
| **Horizon & Operasional** | 540 menit (9 jam) | Loading 15 mnt, service 15 mnt, return handling 10 mnt |
| **Time Window** | 60 menit (75% order) | Hard time window awal pelayanan di pelanggan; 25% sisanya `[0, 540]` |
| **Batas Armada** | 18 truk tersedia | Fleet lower bound = 16 truk; total workload = 8.532,67 menit |
| **Jadwal Acuan (LPT)** | 17 truk / 8.903,84 mnt | Dibentuk dengan Longest Processing Time First + jeda acak |
| **Seed Berpasangan** | `42, 43, 44, 45, 46` (5 run) | Menyamakan seed pada [`results/ga/baseline_100_s0_append.csv`](results/ga/baseline_100_s0_append.csv) |

**Mengapa memilih 1 case ini?**
- Instance `tiny` (8 order) terlalu mudah karena kedua algoritma langsung menyentuh nilai optimal yang sama (`2 truk, 651,93 menit`), sehingga tidak memperlihatkan perbedaan perilaku algoritma.
- `baseline_100` (`S0`, `append`) sudah memiliki data benchmark GA resmi di repositori (`results/ga/baseline_100_s0_append.csv`), cukup menantang (100 order, 18 truk), dan waktu run cepat (~5–15 detik/run).

---

## 2. Desain Discrete Grey Wolf Optimizer (`scheduler/gwo.py`)

### Mengapa Discrete Permutation DGWO?
Masalah penjadwalan ini memiliki ruang solusi berupa **urutan prioritas order** (permutasi indeks `0..99`). Alih-alih memakai vektor kontinu (yang saat dirata-ratakan pada 100 order berisiko merusak blok urutan jadwal), DGWO diimplementasikan langsung di **ruang permutasi** dengan mekanisme hierarki serigala GWO klasik (Mirjalili et al., 2014).

### Komponen Inti Algoritma
1. **Representasi Agen (Wolf):** Permutasi `order_id` sepanjang $N = 100$ (identik dengan kromosom GA).
2. **Inisialisasi Kawanan (`pack_size = 30`):** Menggunakan 7 *heuristic seed* yang sama dengan GA (`_seed_chromosomes`: LPT, SPT, EDD, earliest TW, outbound terjauh, slack terkecil, urutan asli) ditambah permutasi acak unik.
3. **Hierarki 3 Pemimpin ($\alpha, \beta, \delta$):** Setiap iterasi memilih 3 solusi unik terbaik berdasarkan fitness leksikografis:
   $$F(x) = (U, V, F_1, F_2)$$
   - $U$: order tidak terlayani (`unserved_orders`)
   - $V$: pelanggaran constraint (`0` dijaga decoder)
   - $F_1$: jumlah kendaraan digunakan (`vehicles_used`) — **prioritas utama**
   - $F_2$: total *active span* kendaraan ($\sum_k (C_k - S_k)$) — **prioritas kedua**
4. **Kontrol Eksplorasi $\to$ Eksploitasi ($a$ dan $A$):**
   - Parameter $a$ turun linear dari `2.0` ke `0.0` sepanjang iterasi (`t = 1..40`):
     $$a = a_{\text{start}} \cdot \left(1 - \frac{t - 1}{T - 1}\right)$$
   - Untuk tiap serigala, ditarik koefisien skalar acak $A = 2 \cdot a \cdot r_1 - a$ ($r_1 \sim U(0,1)$):
     - **Eksploitasi ($|A| < 1$ — mengepung mangsa):** Serigala memilih target pemimpin ($\alpha$ 50%, $\beta$ 30%, $\delta$ 20%) lalu melakukan *Order Crossover (OX)* dengan pemimpin tersebut (+ peluang 20% mutasi lokal *swap*/*insert*). Jika serigala sudah sama dengan pemimpin, dilakukan 1 langkah *local search* (*swap* atau *insert*).
     - **Eksplorasi ($|A| \ge 1$ — mencari mangsa baru):** 50% peluang *Order Crossover* dengan serigala lain secara acak + 1 *local move*, atau 50% peluang perturbasi acak sebanyak $k = \min(6, \max(2, \text{round}(2|A|)))$ langkah *swap/insert*.
5. **Early Stopping & Cache:** Menghentikan run jika solusi $\alpha$ tidak membaik selama `patience = 20` iterasi berturut-turut, serta memakai cache evaluasi permutasi yang sama dengan GA.

### Alur Kerja DGWO
```mermaid
flowchart TD
    A["Inisialisasi Pack (30 Permutasi: Heuristic Seeds + Acak)"] --> B["Evaluasi Fitness (U, V, F1, F2) via append decoder"]
    B --> C["Pilih 3 Leader Unik: Alpha, Beta, Delta"]
    C --> D{"Iterasi <= 40 dan stagnasi < 20?"}
    D -- "Tidak" --> E["Kembalikan Jadwal Alpha Terbaik + Validasi Independen"]
    D -- "Ya" --> F["Hitung a linear (2.0 -> 0.0) dan A = 2*a*r1 - a"]
    F --> G{"|A| < 1?"}
    G -- "Ya (Eksploitasi)" --> H["Order Crossover ke Alpha/Beta/Delta + Local Move"]
    G -- "Tidak (Eksplorasi)" --> I["Crossover Acak Antar-Serigala atau Multi-Swap/Insert"]
    H --> B
    I --> B
```

### Perbedaan Konseptual GA vs DGWO
| Aspek | Genetic Algorithm (`scheduler/ga.py`) | Discrete GWO (`scheduler/gwo.py`) |
| :--- | :--- | :--- |
| **Metafora Pencarian** | Evolusi seleksi alam (parent $\to$ offspring) | Hierarki berburu kawanan serigala ($\alpha, \beta, \delta$) |
| **Seleksi Pemandu** | Tournament selection (ukuran 3) + elitism 2 | Top-3 pemimpin tetap ($\alpha$ 50%, $\beta$ 30%, $\delta$ 20%) |
| **Mekanisme Update** | Crossover prob. 0,9 + mutasi swap prob. 0,1 | Dinamis oleh $A$: eksplorasi saat awal ($a$ besar), eksploitasi ke leader saat akhir ($a \to 0$) |
| **Operator Permutasi** | Order Crossover (OX) + Swap Mutation | Order Crossover (OX) + Swap & Insert Mutation |
| **Kesamaan Fair** | Decoder `append`, fitness, cache, 7 *heuristic seed*, budget `30 x 40`, `patience = 20`, seed `42..46` | Sama persis |

---

## 3. Hasil Eksperimen Nyata (`baseline_100` · `S0` · `append`)

Data diambil langsung dari [`results/ga/baseline_100_s0_append.csv`](results/ga/baseline_100_s0_append.csv) dan [`results/dgwo/baseline_100_s0_append.csv`](results/dgwo/baseline_100_s0_append.csv).

### Tabel Hasil Per-Run (Paired Seeds 42–46)

| Run | Seed | GA: Truk ($F_1$) | GA: Active Span ($F_2$, mnt) | GA: Evals | GA: Time (s) | DGWO: Truk ($F_1$) | DGWO: Active Span ($F_2$, mnt) | DGWO: Evals | DGWO: Time (s) | Feasible |
| :---: | :---: | :---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: | :---: |
| 1 | 42 | 18 | 8.596,39 | 1.027 | 7,06 | 18 | **8.592,40** | 933 | 11,00 | True / True |
| 2 | 43 | 18 | 8.608,37 | 729 | 5,15 | 18 | **8.578,79** | 1.186 | 12,37 | True / True |
| 3 | 44 | **17** | **8.566,39** | 1.025 | 6,79 | 18 | 8.590,92 | 1.192 | 13,58 | True / True |
| 4 | 45 | 18 | 8.610,10 | 516 | 3,67 | 18 | **8.565,18** | 1.208 | 14,88 | True / True |
| 5 | 46 | 18 | 8.603,20 | 603 | 4,32 | 18 | **8.594,30** | 1.192 | 13,98 | True / True |

### Ringkasan Statistik Komparasi

| Metrik | GA (Seluruh 5 Run) | GA (Subset 18 Truk, 4 Run) | DGWO (Seluruh 5 Run) | Acuan LPT |
| :--- | ---: | ---: | ---: | ---: |
| **Feasibility Rate** | 100% (5/5) | 100% (4/4) | 100% (5/5) | Valid (1/1) |
| **Best Kendaraan ($F_1$)** | **17** | 18 | 18 | 17 |
| **Median Kendaraan ($F_1$)** | 18 | 18 | 18 | 17 |
| **Best Active Span ($F_2$, mnt)** | 8.566,39 | 8.596,39 | **8.565,18** | 8.903,84 |
| **Median Active Span ($F_2$, mnt)** | 8.603,20 | 8.605,79 | **8.590,92** | 8.903,84 |
| **Mean ± Std Active Span (mnt)** | 8.596,89 ± 17,87 | 8.604,52 ± 6,16 | **8.584,32 ± 12,30** | 8.903,84 |
| **Median Unique Evaluations** | **729** | 666 | 1.192 | — |
| **Median Runtime (detik)** | **5,15 s** | 4,73 s | 13,58 s | — |

### Interpretasi & Temuan Kunci (Jujur & Objektif)
1. **Kedua algoritma 100% feasible** dan memadatkan *active span* lebih dari **300 menit** dibanding jadwal acuan LPT (`8.903,84` mnt) — mendekati batas bawah total workload `8.532,67` mnt (selisih idle hanya ~33–58 mnt untuk 100 order!).
2. **Prioritas Pertama (Jumlah Kendaraan $F_1$):** GA unggul tipis secara capaian puncak karena berhasil menemukan solusi **17 truk** pada 1 dari 5 run (seed 44), sedangkan DGWO konsisten di **18 truk** pada seluruh 5 run (median kedua algoritma sama-sama **18 truk**).
3. **Prioritas Kedua (Active Span $F_2$ pada armada setara 18 truk):** DGWO **unggul konsisten di seluruh 4 seed berpasangan yang sama-sama 18 truk** (seed 42, 43, 45, 46), dengan median active span lebih rendah **14,87 menit** (vs subset 18-truk GA) dan best 18-truk lebih rendah **31,21 menit** (`8.565,18` vs `8.596,39` mnt).
4. **Trade-off Komputasi:** GA lebih cepat (**median 5,15 s**, **729** evaluasi unik) karena sering berhenti lebih cepat saat populasi homogen; DGWO butuh waktu lebih lama (**median 13,58 s**, **1.192** evaluasi unik) karena fase eksplorasi dan 3 leader terus menghasilkan variasi permutasi unik hingga iterasi ke-40.

---

## 4. Blueprint Slide PPT (7 Slide Siap Pakai)

### Slide 1 — Judul & Konteks Masalah
- **Judul:** Optimasi Penjadwalan Container Drayage: Komparasi GA vs Discrete GWO
- **Isi:**
  - Studi kasus Pelabuhan Tanjung Perak, Surabaya (`baseline_100`: 100 order, 67 lokasi OSM, shift 540 mnt, *hard time windows* 60 mnt pada 75% order).
  - Objective leksikografis: **(1) Minimalkan jumlah truk ($F_1$)** $\to$ **(2) Minimalkan total *active span* ($F_2$)** dengan 0 pelanggaran (*feasible*).

### Slide 2 — Mengapa Membandingkan GA dan DGWO?
- **Judul:** Pembanding Metaheuristik Standalone yang Setara
- **Isi:**
  - **GA** (berbasis populasi & seleksi alam) vs **DGWO** (berbasis hierarki kawanan $\alpha, \beta, \delta$ & pergeseran eksplorasi $\to$ eksploitasi).
  - Keduanya memakai **input, decoder `append`, fungsi fitness, 7 *heuristic seed*, dan *paired seeds* (`42..46`) yang identik**.

### Slide 3 — Cara Kerja Discrete GWO (Diagram Alir)
- **Judul:** Adaptasi Grey Wolf Optimizer ke Ruang Permutasi
- **Isi:**
  - Tampilkan diagram alir dari Bagian 2 dokumen ini.
  - Jelaskan singkat dalam 3 poin:
    1. Setiap serigala = 1 permutasi urutan 100 order.
    2. $\alpha, \beta, \delta$ = 3 solusi unik terbaik saat ini.
    3. Parameter $a: 2 \to 0$ mengatur keseimbangan **eksplorasi** ($|A| \ge 1$, *crossover* acak / multi-*swap-insert*) dan **eksploitasi** ($|A| < 1$, *Order Crossover* mendekati $\alpha, \beta, \delta$).

### Slide 4 — Protokol Komparasi Adil
- **Judul:** Menjaga Fair Comparison (Sesuai Kontrak Data)
- **Isi:**
  - Tampilkan tabel ringkas parameter (`pop/pack = 30`, `gen/iter = 40`, `patience = 20`, `decoder = append`, `runs = 5`, `seed = 42..46`).
  - Tekankan bahwa setiap run diuji dengan **independent validator** (`validate_schedule`) dan dilaporkan bersama `unique_evaluations` serta `runtime_sec`.

### Slide 5 — Hasil Utama: Kualitas Solusi ($F_1$ & $F_2$)
- **Judul:** Hasil Komparasi pada `baseline_100` (`S0`, `append`)
- **Visual:** Screenshot grafik **Jumlah kendaraan per run** dan **Active span pada solusi feasible** dari halaman *Perbandingan GA vs DGWO* di dashboard Streamlit (`app.py`), ditambah tabel ringkasan statistik dari Bagian 3.
- **Highlight:**
  - Keduanya **100% feasible** dan memangkas *active span* >300 menit dari jadwal acuan LPT (`8.903,84` mnt).
  - GA menyentuh **17 truk** di 1/5 run (median 18); DGWO lebih stabil menekan *active span* di armada 18 truk (median **8.590,92** vs **8.603,20** mnt).

### Slide 6 — Trade-off Komputasi (Evaluasi & Runtime)
- **Judul:** Efisiensi Pencarian vs Biaya Komputasi
- **Visual:** Screenshot boxplot **Runtime per run** dari dashboard Streamlit (`app.py`).
- **Isi:**
  - GA: median **5,15 detik** (729 evaluasi unik) — konvergen cepat, cenderung stagnan lebih dini.
  - DGWO: median **13,58 detik** (1.192 evaluasi unik) — eksplorasi terjaga lebih lama sehingga kualitas *active span* lebih tajam.

### Slide 7 — Kesimpulan & Saran Pengembangan
- **Judul:** Kesimpulan Komparasi GA vs DGWO
- **Isi:**
  - **GA** unggul dalam kecepatan eksekusi dan berhasil menyentuh 17 truk (1/5 run).
  - **DGWO** unggul dalam konsistensi dan minimisasi *active span* pada jumlah kendaraan setara (18 truk).
  - *Next step* (jika ditanya penguji): meningkatkan jumlah run (mis. 30 run), menyamakan batas *fitness evaluations* secara ketat, dan menguji `decoder=insertion` atau skenario `TL1`.

### Antisipasi Pertanyaan Dosen / Penguji
- **Kenapa GWO tidak pakai rumus vektor kontinu $X_{\text{new}} = (X_1 + X_2 + X_3)/3$?**
  - Karena penjadwalan ini berbentuk **permutasi 100 order**; merata-ratakan koordinat kontinu merusak struktur blok urutan antarorder, sedangkan operator diskret (OX + *swap/insert*) menjaga urutan relatif yang baik tetap terpelihara.
- **Kenapa `fitness_evaluations` DGWO lebih banyak dari GA padahal `pack=30, iter=40` sama?**
  - Karena kedua algoritma memakai **cache evaluasi unik**: populasi GA lebih cepat mengalami duplikasi individu sehingga cache sering *hit*, sedangkan DGWO terus memicu variasi baru lewat 3 leader dan fase eksplorasi.

---

## 5. Cara Reproduksi & Upload ke Dashboard Streamlit

1. **Jalankan ulang DGWO (opsional, CSV sudah tersedia):**
   ```powershell
   python -m scheduler.gwo --instance synthetic/instances/baseline_100 --pack 30 --iterations 40 --patience 20 --decoder append --runs 5 --seed 42 --out-csv results/dgwo/baseline_100_s0_append.csv
   ```
2. **Buka dashboard Streamlit:**
   ```powershell
   streamlit run app.py
   ```
3. Pilih dataset **Baseline · S0 · 100 order** di sidebar, buka halaman **Perbandingan GA vs DGWO**, lalu upload:
   - Kolom GA: [`results/ga/baseline_100_s0_append.csv`](results/ga/baseline_100_s0_append.csv)
   - Kolom DGWO: [`results/dgwo/baseline_100_s0_append.csv`](results/dgwo/baseline_100_s0_append.csv)
