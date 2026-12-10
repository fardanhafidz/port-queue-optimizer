# port-queue-optimizer

Penjadwalan truk pengiriman peti kemas dari satu depot simulasi di Tanjung Perak, Surabaya. Dataset final **TL1** memakai waktu perjalanan OpenStreetMap dengan delay tetap 60?120 detik pada **422 node sinyal OSM yang terpetakan**. Dijkstra menghitung rute dan durasi sebelum Genetic Algorithm berjalan. GA menyusun order ke kendaraan untuk meminimalkan jumlah truk, lalu total rentang waktu aktif.

## Tim Pengembang

| Nama | NRP |
| :--- | :--- |
| Muhammad Fardan Hafidz | 5054251021 |
| Hilal Tsabitul Azmi Arba'i | 5054251008 |
| Firdaus Mangkona | 5054251003 |
| Fauzan Tamma Harish Kunfaza | 5054251035 |
| Rasya Gonawi | 5054251036 |

## Struktur

```text
preprocessing/
??? data/osm/             # Snapshot jalan, lokasi, dan sinyal OSM
??? data/benchmark/       # Tiga workbook Daily Drayage
??? hasil_preprocessing/ # Graph dasar dan final, snapping, delay, travel data, konfigurasi
??? preprocessing_osm.ipynb
??? preprocessing_daily_drayage.ipynb
??? requirements.txt
??? legacy/               # Source notebook eksplorasi
synthetic/
??? synthetic_generation.ipynb
??? validate_instance.py
??? instances/
    ??? tiny/
    ??? baseline_100/
scheduler/                # Loader, decoder, GA, CLI, dan visualisasi
docs/                     # Dokumentasi metodologi
```

## Menjalankan pipeline

1. Pilih kernel Python 3.13. Dari root repository, pasang dependensi.

   ```powershell
   python -m pip install -r preprocessing/requirements.txt
   ```

2. Buka [notebook OSM](preprocessing/preprocessing_osm.ipynb) dan pilih **Run All** untuk menghitung ulang graph final dan travel data. Notebook memakai [delay yang dikunci](preprocessing/hasil_preprocessing/node_delays.csv) dan input lokal.
3. Jalankan [notebook synthetic](synthetic/synthetic_generation.ipynb) untuk mereproduksi dan memvalidasi `tiny` serta `baseline_100`. [Notebook Daily Drayage](preprocessing/preprocessing_daily_drayage.ipynb) mendokumentasikan perolehan parameter acuan. Parameter ekspor yang tersimpan cukup untuk menjalankan generator.
4. Coba scheduler dari root repo.

   ```powershell
   python -m scheduler.cli --instance synthetic/instances/tiny --population 20 --generations 10 --decoder insertion --seed 7 --animate
   ```

Ganti `--instance` dengan `synthetic/instances/baseline_100`, seed `42`, populasi `16`, dan generasi `12` untuk smoke test 100 order. Keluaran default ada di `results/<instance>/`. Loader menggunakan [travel data final](preprocessing/hasil_preprocessing/travel_data.csv) dan animasi menggunakan [graph final](preprocessing/hasil_preprocessing/road_network_traffic_light.graphml.gz) dengan bobot `travel_time_adjusted`. Gunakan `--travel` untuk dataset khusus yang sesuai dengan konfigurasi instance.

## Dataset dan hasil

| Instance | Order / pelanggan | Batas bawah truk | LPT | Truk tersedia | Workload (menit) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tiny | 8 / 8 | 2 | 2 | 3 | 689,99 |
| Baseline 100 | 100 / 67 | 17 | 18 | 19 | 9.014,74 |

GA memakai `orders.csv`, `vehicles.csv`, dan `scenario_config.json`. Jadwal acuan `reference_schedule.csv` membuktikan kelayakan. Keluaran scheduler mencakup `best_schedule.csv`, `ga_history.csv`, `run_summary.json`, serta GIF dan PNG jika animasi diaktifkan.

Skema data, batas matematis, cara membuat instance baru, dan uji validasi dijelaskan di [Dokumentasi preprocessing](docs/PREPROCESSING.md).
