# port-queue-optimizer

Eksperimen TL1 hingga 1.000 order tersedia di [notebook benchmark](experiments/benchmark.ipynb). Protokol, hasil, dan interpretasi ada di [metodologi benchmark](results/reports/experimental_methodology.md) dan [laporan eksperimen](results/reports/final_experiment_report.md).

Proyek ini mengembangkan simulasi penjadwalan truk
kontainer dari Pelabuhan Tanjung Perak, Surabaya,
menggunakan pendekatan optimasi berbasis metaheuristik.

Genetic Algorithm (GA) telah diimplementasikan sebagai
metode optimasi awal, sedangkan Discrete Grey Wolf
Optimizer (DGWO) direncanakan sebagai metode pembanding.

Data geografis OpenStreetMap dan parameter operasional
Daily Drayage digunakan untuk membentuk dataset sintetis
sebagai dasar eksperimen optimasi.

Metode, asumsi, skema file, dan hasil pengujian dijelaskan di [Dokumentasi preprocessing dan dataset sintetis](docs/PREPROCESSING.md).

## Tim Pengembang

| Nama | NRP |
| :--- | :--- |
| Muhammad Fardan Hafidz | 5054251021 |
| Hilal Tsabitul Azmi Arba'i | 5054251008 |
| Firdaus Mangkona | 5054251003 |
| Fauzan Tamma Harish Kunfaza | 5054251035 |
| Rasya Gonawi | 5054251032 |

## Struktur repositori

```text
port-queue-optimizer/
│
├── .streamlit/
│   └── config.toml              # Konfigurasi tema dan tampilan Streamlit
│
├── preprocessing/
│   ├── preprocessing_osm.ipynb
│   ├── preprocessing_daily_drayage.ipynb
│   ├── requirements.txt
│   ├── data/
│   │   ├── osm/                  # GeoJSON dan jaringan jalan GraphML
│   │   └── benchmark/            # Workbook referensi Daily Drayage
│   ├── hasil_preprocessing/      # Hasil OSM dan parameter Daily Drayage
│   └── legacy/                   # Notebook eksplorasi lama, peta, dan CSV awal
│
├── synthetic/
│   ├── synthetic_generation.ipynb
│   ├── validate_instance.py
│   └── instances/
│       ├── tiny/                 # Instance sintetis S0 dengan 8 order
│       ├── baseline_100/         # Instance sintetis S0 dengan 100 order
│       └── traffic_refined/      # Instance sintetis dengan skenario TL1
│
├── scheduler/
│   ├── cli.py                    # Entry point untuk menjalankan optimasi melalui CLI
│   ├── data.py                   # Instance loader dan representasi jadwal
│   ├── decoder.py                # Konversi kromosom menjadi jadwal kendaraan
│   ├── ga.py                     # Implementasi Genetic Algorithm (GA)
│   └── routes.py                 # Routing dan visualisasi animasi perjalanan kendaraan
│
├── results/
│   ├── tiny/                     # Hasil optimasi GA untuk instance Tiny
│   ├── baseline_100/             # Hasil optimasi GA untuk instance Baseline 100
│   └── ga/                       # Rekap hasil independent runs Genetic Algorithm
│       ├── tiny_s0_append.csv
│       └── baseline_100_s0_append.csv
│
├── app.py                        # Aplikasi dashboard interaktif berbasis Streamlit
├── requirements-streamlit.txt    # Dependencies untuk dashboard Streamlit
├── STREAMLIT_SETUP.md            # Panduan instalasi dan menjalankan dashboard
├── COMPARISON_DATA_CONTRACT.md   # Standar format dan protokol perbandingan algoritma
├── comparison_runs_template.csv  # Template CSV hasil eksperimen GA dan DGWO
├── ide_project_optimasi_container_drayage_GA.md
├── README.md
└── .gitignore
```



## Skenario data

| Skenario | Data perjalanan | Instance |
| --- | --- | --- |
| S0 | [Estimasi waktu tanpa delay](preprocessing/hasil_preprocessing/travel_data.csv) | [Tiny](synthetic/instances/tiny/) dan [baseline](synthetic/instances/baseline_100/) |
| TL1 | [Waktu dan delay pada 422 node sinyal OSM](preprocessing/hasil_preprocessing/traffic_refined/travel_data.csv) | [Tiny](synthetic/instances/traffic_refined/tiny/) dan [baseline](synthetic/instances/traffic_refined/baseline_100/) |

Dijkstra menghitung rute dan durasi sebelum algoritma optimasi dijalankan. Untuk mengikuti skenario TL1, jalankan notebook OSM lalu notebook synthetic. Kedua notebook membaca S0 yang tersimpan dengan pengaturan awal. Perbandingan sensitivitas dan validasi jadwal tersimpan di [hasil OSM](preprocessing/hasil_preprocessing/traffic_refined/comparison.csv) dan [hasil synthetic](synthetic/instances/traffic_refined/validation.json).

```powershell
python -m scheduler.cli --instance synthetic/instances/traffic_refined/tiny --population 20 --generations 10 --decoder insertion --seed 7 --animate
```

Konfigurasi memilih CSV, graph, dan bobot secara otomatis. Keluaran TL1 masuk ke `results/traffic_refined/<instance>/`. Hasil S0 tersedia di [results/tiny](results/tiny/) dan [results/baseline_100](results/baseline_100/). Peta dan visualisasi eksplorasi awal tersedia di [preprocessing/legacy](preprocessing/legacy/).

## Menjalankan notebook

Gunakan Python 3.13. Dari root repositori, pasang dependensi untuk kernel notebook.

```powershell
python -m pip install -r preprocessing/requirements.txt
```

Pilih kernel Python tersebut di VS Code atau Jupyter dan jalankan notebook secara berurutan.

1. [Preprocessing OpenStreetMap](preprocessing/preprocessing_osm.ipynb) membaca snapshot lokal, membentuk data perjalanan, dan menyimpan graph berbobot serta konfigurasi preprocessing.
2. [Preprocessing Daily Drayage](preprocessing/preprocessing_daily_drayage.ipynb) memeriksa workbook dan menyimpan [parameter benchmark dan simulasi](preprocessing/hasil_preprocessing/daily_drayage_parameters.json). Lokasi pelanggan tetap berasal dari OSM.
3. [Synthetic generation](synthetic/synthetic_generation.ipynb) membuat dua instance dari perjalanan OSM dan parameter simulasi. Notebook memuat ulang file hasil, memvalidasi jadwal, dan menampilkan distribusi serta Gantt chart.

| Hasil | Isi |
| --- | --- |
| [depot_snapped.csv](preprocessing/hasil_preprocessing/depot_snapped.csv) | Titik depot dan node jaringan jalan terpilih |
| [customers_snapped.csv](preprocessing/hasil_preprocessing/customers_snapped.csv) | 110 kandidat pelanggan, node awal, dan node akhir |
| [travel_data.csv](preprocessing/hasil_preprocessing/travel_data.csv) | Jarak dalam meter dan estimasi waktu dalam menit, untuk kedua arah pada 110 pelanggan |
| [road_network_processed.graphml.gz](preprocessing/hasil_preprocessing/road_network_processed.graphml.gz) | Graph berarah dengan panjang edge dalam meter dan bobot waktu dalam detik |
| [preprocessing_config.json](preprocessing/hasil_preprocessing/preprocessing_config.json) | Asumsi kecepatan dalam km/jam, depot, versi library, dan checksum data |

Semua pelanggan memiliki rute pergi-pulang yang valid pada jaringan simulasi. C084 dipetakan ulang ke node yang terhubung dua arah dengan depot. Estimasi waktu menggunakan atribut dan asumsi kecepatan jaringan jalan. Data peta © kontributor OpenStreetMap. [Atribusi OpenStreetMap](https://www.openstreetmap.org/copyright)

## Instance penjadwalan

Tiny berisi 8 order dan baseline berisi 100 order. Keduanya memakai shift 540 menit, loading dan pelayanan masing-masing 15 menit, serta return handling 10 menit. Sebanyak 75% order mendapat window 60 menit untuk awal pelayanan. Armada tersedia ditentukan dari jadwal acuan LPT plus satu kendaraan cadangan.

Tiap folder instance mempunyai `orders.csv`, `vehicles.csv`, `scenario_config.json`, dan `reference_schedule.csv`. Tiga file pertama merupakan masukan untuk algoritma optimasi, baik GA maupun DGWO. Jadwal acuan dipakai untuk membuktikan kelayakan dan disimpan terpisah dari masukan tersebut. Baseline memakai 17 kendaraan pada jadwal acuan, dengan lower bound 16 dan 18 kendaraan tersedia. Jumlah minimum kendaraan masih perlu diuji. Objektif usulan memprioritaskan jumlah kendaraan, kemudian total rentang waktu aktif kendaraan.

## Implementasi awal GA

Paket `scheduler/` memuat loader instance, decoder, Genetic Algorithm, dan animasi rute. Chromosome berupa permutation `order_id`; decoder menentukan pembagian kendaraan. Dua decoder tersedia:

- `append`: cepat, dipakai di dalam GA.
- `insertion`: lebih lambat, mencoba semua posisi sisip pada truk yang sudah dipakai.

Contoh menjalankan instance `tiny` dan membuat GIF:

```bash
python -m scheduler.cli \
  --instance synthetic/instances/tiny \
  --population 100 --generations 200 --patience 50 \
  --seed 7 --runs 1 \
  --out results/tiny --animate --frames 80 --fps 10
```

Untuk `baseline_100`, gunakan decoder insertion dan parameter kecil saat pengembangan:

```bash
python -m scheduler.cli \
  --instance synthetic/instances/baseline_100 \
  --population 12 --generations 12 --patience 5 \
  --seed 42 --runs 1 --decoder insertion \
  --out results/baseline_100
```

Smoke test yang sudah dijalankan:

| Instance | Decoder | Hasil |
| --- | --- | --- |
| `tiny` | `append` | 2 truk, active span 651,9256 menit; ini sama dengan lower bound |
| `baseline_100` | `insertion` | 17 truk, active span 8.576,023 menit; 16 truk masih lower bound |

Hasil yang ditulis ke folder `--out`:

| Berkas | Isi |
| --- | --- |
| `best_schedule.csv` | Jadwal terbaik: order, kendaraan, mulai loading, mulai layanan, selesai |
| `ga_history.csv` | Fitness terbaik dan rata-rata per generasi untuk setiap run |
| `run_summary.json` | Parameter, fitness, hasil validasi, dan ringkasan setiap run |
| `schedule.gif` | Animasi pergerakan truk pada jaringan jalan |
| `schedule_preview.png` | Cuplikan frame tengah animasi |

Gunakan `--decoder insertion` atau `--polish` bila ingin decoder yang lebih agresif dalam menghemat kendaraan. `reference_schedule.csv` bukan solusi optimal; jadwal acuan hanya membuktikan kelayakan dan masih mengandung jeda acak.

## Referensi Paper

- Referensi metodologi penjadwalan drayage. Model lokal memakai satu depot dan hard time window pelanggan. Model paper juga membahas appointment terminal dan separation mode. [Huang et al. (2024)](https://doi.org/10.1016/j.cie.2024.110307)
- Referensi workbook Daily Drayage. [Daily Drayage Problem](https://zenodo.org/records/18071390)


## Streamlit Dashboard

Port Queue Optimizer menyediakan dashboard interaktif berbasis Streamlit untuk menjalankan Genetic Algorithm dan memvisualisasikan hasil optimasi penjadwalan armada truk kontainer.

### Menjalankan aplikasi

Pastikan virtual environment sudah aktif, kemudian install dependencies:

```bash
python -m pip install -r requirements-streamlit.txt
```

Jalankan dashboard:

```bash
streamlit run app.py
```

Aplikasi dapat diakses melalui `http://localhost:8501`.

### Fitur dashboard

- Overview dataset dan skenario.
- Konfigurasi dan eksekusi Genetic Algorithm.
- Visualisasi Gantt chart jadwal kendaraan.
- Visualisasi rute perjalanan berbasis OpenStreetMap.
- Convergence visualization.
- Export hasil eksperimen.
- Halaman perbandingan GA dan Discrete GWO
  (antarmuka perbandingan telah disiapkan;
  integrasi DGWO menunggu implementasi algoritma
  dan hasil eksperimen).
