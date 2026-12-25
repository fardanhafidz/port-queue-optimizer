# port-queue-optimizer

Simulasi dan optimasi penjadwalan armada truk peti kemas (*container drayage*) dari Pelabuhan Tanjung Perak, Surabaya, menggunakan pendekatan metaheuristik **Genetic Algorithm (GA)** dan **Discrete Grey Wolf Optimizer (DGWO)**.

Data jaringan jalan nyata dari OpenStreetMap (OSM) dipadukan dengan parameter operasional *Daily Drayage* untuk membangun dataset sintetis (skenario **S0** tanpa delay sinyal dan **TL1** dengan delay pada 422 node sinyal lalu lintas) serta benchmark skalabilitas hingga **1.000 order**.

**Dokumentasi & Laporan Utama:**
- [Dokumentasi Preprocessing & Dataset Sintetis](docs/PREPROCESSING.md)
- [Laporan Perbandingan GA vs DGWO & Sensitivitas Hyperparameter](EXPERIMENT_INSIGHTS_REPORT.md)
- [PRD & Protokol Perbandingan DGWO](DGWO_COMPARISON_PRD.md) · [Kontrak Data Perbandingan](COMPARISON_DATA_CONTRACT.md)
- [Notebook Benchmark Skalabilitas (100–1.000 order)](experiments/benchmark.ipynb) · [Metodologi Benchmark](results/reports/experimental_methodology.md) · [Laporan Akhir Benchmark](results/reports/final_experiment_report.md)
- [Panduan Setup Streamlit Dashboard](STREAMLIT_SETUP.md)

## Tim Pengembang

| Nama | NRP |
| :--- | :--- |
| Muhammad Fardan Hafidz | 5054251021 |
| Hilal Tsabitul Azmi Arba'i | 5054251008 |
| Firdaus Mangkona | 5054251003 |
| Fauzan Tamma Harish Kunfaza | 5054251035 |
| Rasya Gonawi | 5054251032 |

## Formulasi Masalah & Fungsi Objektif

Permasalahan dimodelkan sebagai penjadwalan *single-depot container drayage* dengan satu shift 540 menit (9 jam), *hard time window* di sisi pelanggan, serta durasi operasional loading 15 menit, pelayanan 15 menit, dan *return handling* 10 menit.

Kedua algoritma (GA dan DGWO) memakai representasi kromosom permutasi `order_id`, decoder jadwal yang identik, dan fungsi objektif leksikografis yang diminimalkan secara berurutan:

$$F(x) = (U,\; V,\; F_1,\; F_2)$$

- $U$: jumlah order yang tidak terlayani (*unserved orders*, target $= 0$)
- $V$: jumlah pelanggaran batasan (*constraint violations*, target $= 0$)
- $F_1$: jumlah kendaraan yang digunakan (*vehicles used*)
- $F_2$: total rentang waktu aktif seluruh kendaraan (*active span*, dalam menit)

Dua mode decoder tersedia di [scheduler/decoder.py](scheduler/decoder.py):
- **`append`**: cepat, menambahkan order di akhir jadwal truk yang masih muat; cocok untuk eksplorasi cepat.
- **`insertion`**: lebih lambat namun jauh lebih efektif pada *time window* ketat dan volume besar karena mencoba seluruh posisi penyisipan (*idle gap*) pada truk yang sudah aktif.

## Struktur Repositori

```text
port-queue-optimizer/
├── .streamlit/
│   └── config.toml                       # Konfigurasi tema dan tampilan Streamlit
├── docs/
│   └── PREPROCESSING.md                  # Metode, asumsi, skema file, dan pengujian preprocessing
├── preprocessing/
│   ├── preprocessing_osm.ipynb           # Ekstraksi jaringan jalan OSM & matriks waktu tempuh
│   ├── preprocessing_daily_drayage.ipynb # Ekstraksi parameter operasional Daily Drayage
│   ├── requirements.txt                  # Dependensi inti (notebook, OSM, scheduler)
│   ├── data/
│   │   ├── osm/                          # GeoJSON dan jaringan jalan GraphML
│   │   └── benchmark/                    # Workbook referensi Daily Drayage
│   ├── hasil_preprocessing/              # Hasil OSM (S0 & traffic_refined TL1) dan parameter JSON
│   └── legacy/                           # Notebook eksplorasi awal, peta, dan CSV lama
├── synthetic/
│   ├── synthetic_generation.ipynb        # Generator instance Tiny & Baseline 100
│   ├── benchmark_instances.py            # Generator instance benchmark 100–1.000 order & D1–D5
│   ├── validate_instance.py              # Validator independen kelayakan jadwal & instance
│   └── instances/
│       ├── tiny/                         # Instance S0 (8 order)
│       ├── baseline_100/                 # Instance S0 (100 order)
│       ├── traffic_refined/              # Instance TL1 (Tiny & Baseline 100)
│       └── benchmark/                    # 45 dataset TL1 (scalability/ & time_window_difficulty/)
├── scheduler/
│   ├── data.py                           # Loader instance, representasi jadwal, validator
│   ├── decoder.py                        # Decoder jadwal (append & insertion)
│   ├── ga.py                             # Implementasi Genetic Algorithm (GA)
│   ├── gwo.py                            # Implementasi & CLI Discrete Grey Wolf Optimizer (DGWO)
│   ├── cli.py                            # CLI untuk menjalankan GA dan animasi rute
│   ├── routes.py                         # Routing jaringan jalan dan animasi GIF perjalanan truk
│   ├── benchmark.py                      # Runner eksperimen benchmark dengan checkpoint SQLite
│   ├── benchmark_pilot.py                # Pilot run benchmark
│   ├── benchmark_decoder.c               # Backend decoder C99 opsional untuk benchmark skala besar
│   └── native_decoder.py                 # Wrapper ctypes untuk benchmark_decoder.c
├── experiments/
│   ├── benchmark.ipynb                   # Notebook reproduksi benchmark TL1 hingga 1.000 order
│   └── benchmark_analysis.py             # Agregasi tabel & generator grafik benchmark
├── results/
│   ├── tiny/                             # Output GA pada instance Tiny S0
│   ├── baseline_100/                     # Output GA pada instance Baseline 100 S0
│   ├── ga/                               # Rekap independent runs GA (format kontrak perbandingan)
│   ├── dgwo/                             # Rekap independent runs DGWO (format kontrak perbandingan)
│   ├── scalability/                      # Tabel & grafik benchmark skalabilitas (100–1.000 order)
│   ├── time_window_difficulty/           # Tabel & grafik benchmark tingkat kesulitan TW (D1–D5)
│   ├── validation/                       # Checkpoint SQLite, parity check native decoder, & ablation
│   └── reports/                          # Laporan metodologi, audit, & hasil akhir benchmark
├── app.py                                # Dashboard interaktif Streamlit (GA, DGWO, & Perbandingan)
├── requirements-streamlit.txt            # Dependensi inti + Streamlit & Plotly
├── COMPARISON_DATA_CONTRACT.md           # Standar format 12 kolom CSV perbandingan GA vs DGWO
├── comparison_runs_template.csv          # Template CSV hasil eksperimen GA dan DGWO
├── DGWO_COMPARISON_PRD.md                # Desain algoritma & rencana integrasi DGWO
├── EXPERIMENT_INSIGHTS_REPORT.md         # Analisis perbandingan GA vs DGWO & sensitivitas parameter
├── STREAMLIT_SETUP.md                    # Panduan pemasangan & penggunaan dashboard Streamlit
├── ide_project_optimasi_container_drayage_GA.md
└── README.md
```

## Instalasi & Quickstart

Gunakan **Python 3.13** dan jalankan seluruh perintah dari root repositori.

```bash
# 1. Buat dan aktifkan virtual environment (Linux/macOS)
python3 -m venv .venv
source .venv/bin/activate
# (Windows PowerShell: py -3.13 -m venv .venv && .\.venv\Scripts\Activate.ps1)

# 2. Pasang dependensi inti (notebook, preprocessing, CLI GA/DGWO)
python -m pip install -r preprocessing/requirements.txt

# 3. Atau pasang sekaligus dengan dependensi dashboard Streamlit
python -m pip install -r requirements-streamlit.txt
```

> **Catatan benchmark native:** Runner benchmark skala besar (`scheduler/benchmark.py`) secara default mengompilasi [scheduler/benchmark_decoder.c](scheduler/benchmark_decoder.c) menggunakan **`gcc`** melalui [scheduler/native_decoder.py](scheduler/native_decoder.py). Jika `gcc` tidak tersedia, gunakan `--backend python`.

## Skenario Data & Preprocessing

| Skenario | Data Perjalanan | Instance |
| :--- | :--- | :--- |
| **S0** | [Estimasi waktu tanpa delay](preprocessing/hasil_preprocessing/travel_data.csv) | [Tiny (8 order)](synthetic/instances/tiny/) dan [Baseline (100 order)](synthetic/instances/baseline_100/) |
| **TL1** | [Waktu dan delay pada 422 node sinyal OSM](preprocessing/hasil_preprocessing/traffic_refined/travel_data.csv) | [Tiny](synthetic/instances/traffic_refined/tiny/), [Baseline](synthetic/instances/traffic_refined/baseline_100/), dan [Benchmark 100–1.000 order](synthetic/instances/benchmark/) |

Dijkstra menghitung rute dan durasi perjalanan sebelum optimasi dijalankan. Perbandingan sensitivitas dan validasi skenario TL1 tersimpan di [comparison.csv (OSM)](preprocessing/hasil_preprocessing/traffic_refined/comparison.csv) dan [validation.json (synthetic)](synthetic/instances/traffic_refined/validation.json).

### Menjalankan Notebook Preprocessing & Synthetic

Pilih kernel virtual environment di VS Code / Jupyter dan jalankan berurutan:

1. [preprocessing_osm.ipynb](preprocessing/preprocessing_osm.ipynb) — membaca snapshot lokal OSM, membentuk data perjalanan, dan menyimpan graph berbobot serta konfigurasi preprocessing.
2. [preprocessing_daily_drayage.ipynb](preprocessing/preprocessing_daily_drayage.ipynb) — memeriksa workbook referensi dan menyimpan [daily_drayage_parameters.json](preprocessing/hasil_preprocessing/daily_drayage_parameters.json). Lokasi pelanggan tetap berasal dari OSM.
3. [synthetic_generation.ipynb](synthetic/synthetic_generation.ipynb) — membangkitkan instance `tiny` (8 order) dan `baseline_100` (100 order), memvalidasi jadwal acuan LPT, dan menampilkan distribusi serta Gantt chart.

| Berkas Hasil Preprocessing | Isi |
| :--- | :--- |
| [depot_snapped.csv](preprocessing/hasil_preprocessing/depot_snapped.csv) | Titik depot dan node jaringan jalan terpilih |
| [customers_snapped.csv](preprocessing/hasil_preprocessing/customers_snapped.csv) | 110 kandidat pelanggan, node awal, dan node akhir |
| [travel_data.csv](preprocessing/hasil_preprocessing/travel_data.csv) | Jarak (meter) dan estimasi waktu (menit) dua arah untuk 110 pelanggan |
| [road_network_processed.graphml.gz](preprocessing/hasil_preprocessing/road_network_processed.graphml.gz) | Graph berarah dengan panjang edge (meter) dan bobot waktu (detik) |
| [preprocessing_config.json](preprocessing/hasil_preprocessing/preprocessing_config.json) | Asumsi kecepatan (km/jam), depot, versi library, dan checksum data |

Semua pelanggan memiliki rute pergi-pulang yang valid pada jaringan simulasi (`C084` dipetakan ulang ke node yang terhubung dua arah dengan depot). Data peta © kontributor OpenStreetMap ([Atribusi OpenStreetMap](https://www.openstreetmap.org/copyright)).

### Struktur Instance Penjadwalan

Tiap folder instance berisi `orders.csv`, `vehicles.csv`, `scenario_config.json` (atau `instance_config.json` pada benchmark), serta `reference_schedule.csv`. Tiga file pertama menjadi input bagi GA maupun DGWO; `reference_schedule.csv` (berbasis heuristik LPT) hanya digunakan untuk membuktikan kelayakan (*feasibility*) dan bukan solusi optimal.
- **`tiny` (S0)**: 8 order, lower bound 2 truk (active span optimal 651,93 menit).
- **`baseline_100` (S0)**: 100 order (75% memiliki *time window* 60 menit), lower bound 16 truk, jadwal acuan LPT 17 truk, armada tersedia 18 truk.

## Menjalankan Optimasi via CLI

### 1. Genetic Algorithm (GA) — `scheduler.cli`

Menjalankan GA dengan seleksi turnamen, *Order Crossover (OX)*, mutasi *swap*, *elitism*, dan *heuristic seeding* awal:

```bash
# Contoh Tiny (S0) lengkap dengan animasi GIF rute
python -m scheduler.cli \
  --instance synthetic/instances/tiny \
  --population 100 --generations 200 --patience 50 \
  --seed 7 --runs 1 \
  --out results/tiny --animate --frames 80 --fps 10

# Contoh Baseline 100 (S0) dengan decoder insertion
python -m scheduler.cli \
  --instance synthetic/instances/baseline_100 \
  --population 12 --generations 12 --patience 5 \
  --seed 42 --runs 1 --decoder insertion \
  --out results/baseline_100

# Contoh skenario TL1 (output default ke results/traffic_refined/<instance>/)
python -m scheduler.cli \
  --instance synthetic/instances/traffic_refined/tiny \
  --population 20 --generations 10 --decoder insertion --seed 7 --animate
```

Tambahkan `--polish` untuk mendekode ulang kromosom terbaik dengan decoder `insertion`.

Berkas keluaran pada `--out`:

| Berkas | Isi |
| :--- | :--- |
| `best_schedule.csv` | Jadwal terbaik: order, kendaraan, waktu loading, mulai layanan, selesai |
| `ga_history.csv` | Fitness terbaik dan rata-rata per generasi untuk setiap run |
| `run_summary.json` | Parameter, fitness, hasil validasi independen, dan ringkasan setiap run |
| `schedule.gif` | Animasi pergerakan truk pada jaringan jalan (jika `--animate`) |
| `schedule_preview.png` | Cuplikan frame tengah animasi (jika `--animate`) |

### 2. Discrete Grey Wolf Optimizer (DGWO) — `scheduler.gwo`

[scheduler/gwo.py](scheduler/gwo.py) mengimplementasikan adaptasi diskrit berbasis permutasi dari Grey Wolf Optimizer dengan 3 pemimpin unik ($\alpha, \beta, \delta$), kontrol transisi eksplorasi-eksploitasi linear $a: 2 \to 0$, *Order Crossover*, serta operator lokal *swap/insert*.

```bash
# Menjalankan 5 independent runs DGWO pada Baseline 100 (S0) dan menyimpan CSV kontrak perbandingan
python -m scheduler.gwo \
  --instance synthetic/instances/baseline_100 \
  --pack 30 --iterations 40 --patience 20 \
  --decoder append --runs 5 --seed 42 \
  --out-csv results/dgwo/baseline_100_s0_append.csv

# Contoh dengan output detail direktori (best_schedule.csv, dgwo_history.csv, comparison_runs.csv, run_summary.json)
python -m scheduler.gwo \
  --instance synthetic/instances/baseline_100 \
  --pack 12 --iterations 12 --patience 6 \
  --decoder insertion --runs 2 --seed 42 \
  --out-dir results/dgwo/baseline_100_insertion
```

Opsi tambahan: `--no-heuristic-seeds` untuk menonaktifkan inisialisasi heuristik pada populasi awal.

## Ringkasan Hasil Eksperimen

### 1. Perbandingan GA vs DGWO & Sensitivitas Hyperparameter

Detail lengkap tersedia di [EXPERIMENT_INSIGHTS_REPORT.md](EXPERIMENT_INSIGHTS_REPORT.md). Ringkasan hasil pada beberapa karakteristik input (*paired random seeds*):

| Skenario | Konfigurasi | GA ($F_1$ Best/Med, $F_2$ Med, Runtime) | DGWO ($F_1$ Best/Med, $F_2$ Med, Runtime) | Catatan Utama |
| :--- | :--- | :--- | :--- | :--- |
| `tiny` S0 | `30×40`, `p=20`, `append` | 2 / 2 · 651,93 mnt · **0,08 s** | 2 / 2 · 651,93 mnt · 0,23 s | Kualitas seri (optimum eksak); GA lebih cepat |
| `baseline_100` S0 | `30×40`, `p=20`, `append` | **17** / 18 · 8.603,20 mnt · **5,15 s** | 18 / 18 · **8.590,92 mnt** · 13,58 s | GA lebih cepat & menyentuh 17 truk; DGWO lebih rapat di median |
| `baseline_100` TL1 | `30×40`, `p=20`, `append` | 18 / 19 · 9.097,59 mnt · **12,04 s** | 18 / 19 · **9.019,90 mnt** · 15,37 s | Pada lalu lintas padat, DGWO hemat ~78 menit median *active span* |
| `baseline_100` S0 (`insertion`) | `12×12`, `p=6`, `insertion` | 17 / 17 · 8.576,02–8.576,93 mnt | 17 / 17 · **8.538,42**–8.569,71 mnt | Keduanya 100% tembus 17 truk; DGWO tersisa hanya 5,75 mnt idle |

**Insight hyperparameter utama:**
- **Pemilihan decoder (`insertion` vs `append`)** memberikan dampak penghematan armada terbesar (turun ke 17 truk di 100% run meski dengan budget `12×12`).
- **Interaksi `patience` pada DGWO**: dengan $a_{\text{start}} = 2.0$, separuh iterasi awal bersifat eksploratif, sehingga `patience` sebaiknya diatur minimal `0.5 × iterations` agar pencarian tidak berhenti dini sebelum fase eksploitasi.
- ***Heuristic seeding*** sangat penting untuk menjamin 100% kelayakan (*feasibility*) pada budget terbatas.

### 2. Benchmark Skalabilitas TL1 (100–1.000 Order & Kesulitan Time Window D1–D5)

Sebanyak **1.130 run unik** pada 45 dataset TL1 dijalankan untuk menguji skalabilitas (100 hingga 1.000 order) dan lima tingkat kesulitan *time window* (`D1`–`D5`). Laporan lengkap tersedia di [final_experiment_report.md](results/reports/final_experiment_report.md) dan [experimental_methodology.md](results/reports/experimental_methodology.md).

| Jumlah Order (TL1, D3: TW 60 mnt, 75%) | Greedy `append` | GA `append` | Greedy `insertion` | GA `insertion` | Median Runtime GA `insertion` |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 3/5 | 18/25 | 5/5 | 25/25 | 0,0321 s |
| 250 | 1/5 | 6/25 | 3/5 | 19/25 | 0,0818 s |
| 500 | 0/5 | 0/25 | 5/5 | 25/25 | 0,2163 s |
| 750 | 0/5 | 0/25 | 3/5 | 19/25 | 0,4171 s |
| 1.000 | 0/5 | 0/25 | 3/5 | 17/25 | 0,7050 s |

- Pada 500–1.000 order skenario normal (`D3`), decoder `append` tidak lagi menghasilkan solusi feasible, sedangkan `insertion` menjaga kelayakan dengan rata-rata gap armada sekitar **4,05%** di atas batas bawah matematis pada 1.000 order.
- Reproduksi eksperimen dapat dijalankan melalui notebook [experiments/benchmark.ipynb](experiments/benchmark.ipynb) atau via CLI:

```bash
python -m scheduler.benchmark --backend native
python experiments/benchmark_analysis.py
```

![Trade-off Kualitas dan Runtime pada Skalabilitas 100–1.000 Order](results/scalability/figures/quality_runtime_tradeoff.png)

![Performa Metode pada Variasi Kesulitan Time Window D1–D5 (1.000 Order)](results/time_window_difficulty/figures/difficulty_performance.png)

## Streamlit Dashboard

[app.py](app.py) menyediakan dashboard interaktif berbasis Streamlit yang sudah terintegrasi penuh dengan **GA** dan **DGWO** (panduan rinci ada di [STREAMLIT_SETUP.md](STREAMLIT_SETUP.md)).

```bash
python -m pip install -r requirements-streamlit.txt
streamlit run app.py
```

Aplikasi dapat diakses melalui `http://localhost:8501`.

### Halaman & Fitur Dashboard

1. **Overview**: ringkasan dataset, jumlah order/pelanggan/armada, skenario (`S0`/`TL1`), dan pratinjau data.
2. **Jalankan Optimasi**: pemilihan algoritma (**GA** atau **DGWO**), skenario, decoder (`append`/`insertion`), hyperparameter, seed, dan jumlah independent runs.
3. **Hasil Optimasi**: metrik fitness, validasi jadwal independen, Gantt chart kendaraan, grafik *convergence*, ringkasan antar-run, serta ekspor CSV/JSON.
4. **Visualisasi Rute**: animasi GIF pergerakan truk pada jaringan jalan OpenStreetMap.
5. **Perbandingan GA vs DGWO**: membandingkan hasil GA dan DGWO langsung dari sesi berjalan, file hasil tersimpan di repositori (`results/ga/` dan `results/dgwo/`), maupun unggahan CSV sesuai [COMPARISON_DATA_CONTRACT.md](COMPARISON_DATA_CONTRACT.md).

## Referensi Paper

- **Penjadwalan Container Drayage**: Huang et al. (2024). *Container drayage problem integrated with truck appointment system and separation mode*. Computers & Industrial Engineering, 193, 110307. Model lokal mengadaptasi satu depot dan *hard time window* pelanggan (paper juga membahas appointment terminal dan *separation mode*). [DOI: 10.1016/j.cie.2024.110307](https://doi.org/10.1016/j.cie.2024.110307)
- **Grey Wolf Optimizer (GWO)**: Mirjalili, S., Mirjalili, S. M., & Lewis, A. (2014). *Grey Wolf Optimizer*. Advances in Engineering Software, 69, 46–61. [DOI: 10.1016/j.advengsoft.2013.12.007](https://doi.org/10.1016/j.advengsoft.2013.12.007)
- **Dataset Referensi Daily Drayage**: [Daily Drayage Problem (Zenodo)](https://zenodo.org/records/18071390)
