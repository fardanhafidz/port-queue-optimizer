# port-queue-optimizer

Proyek ini mempersiapkan simulasi penjadwalan perjalanan truk kontainer dari Pelabuhan Tanjung Perak, Surabaya. Tahap saat ini mencakup preprocessing OpenStreetMap untuk memperoleh jarak dan estimasi waktu tempuh pergi-pulang antara depot dan calon pelanggan.

## Tim Pengembang

| Nama | NRP |
| :--- | :--- |
| Muhammad Fardan Hafidz | 5054251021 |
| Hilal Tsabitul Azmi Arba'i | 5054251008 |
| Firdaus Mangkona | 5054251003 |
| Fauzan Tamma Harish Kunfaza | 5054251035 |
| Rasya Gonawi | 5054251036 |

## Struktur repositori

```text
preprocessing/
├── preprocessing_osm.ipynb
├── requirements.txt
├── data/
│   ├── osm/                  # GeoJSON dan jaringan jalan GraphML
│   └── benchmark/            # Workbook referensi Daily Drayage
├── hasil_preprocessing/      # CSV depot, pelanggan, dan perjalanan
└── legacy/                   # Notebook eksplorasi lama, peta, dan CSV awal
```

## Menjalankan preprocessing

Gunakan Python 3.13. Dari root repositori, pasang dependensi untuk kernel notebook.

```powershell
python -m pip install -r preprocessing/requirements.txt
```

Buka [notebook preprocessing](preprocessing/preprocessing_osm.ipynb) di VS Code atau Jupyter, pilih kernel tersebut, lalu jalankan **Run All**. Notebook membaca snapshot lokal dari `data/osm/` di dalam `preprocessing/` dan menulis tiga CSV ke `hasil_preprocessing/`. Workbook benchmark disimpan sebagai referensi tahap penjadwalan.

| Hasil | Isi |
| --- | --- |
| [depot_snapped.csv](preprocessing/hasil_preprocessing/depot_snapped.csv) | Titik depot dan node jaringan jalan terpilih |
| [customers_snapped.csv](preprocessing/hasil_preprocessing/customers_snapped.csv) | 110 kandidat pelanggan, node awal, dan node akhir |
| [travel_data.csv](preprocessing/hasil_preprocessing/travel_data.csv) | Jarak dalam meter dan estimasi waktu dalam menit, untuk kedua arah pada 110 pelanggan |

Semua pelanggan memiliki rute pergi-pulang yang valid pada jaringan simulasi. C084 dipetakan ulang ke node yang terhubung dua arah dengan depot. Estimasi waktu menggunakan atribut dan asumsi kecepatan jaringan jalan. Data peta © kontributor OpenStreetMap. [Atribusi OpenStreetMap](https://www.openstreetmap.org/copyright)

## Tahap penjadwalan

Rencana berikutnya adalah membuat instance kecil dengan order, armada, durasi layanan, dan batas waktu. Jadwal acuan diperlukan untuk menguji kelayakan sebelum implementasi dan perbandingan GA, GWO, dan hybrid. Objektif usulan memprioritaskan jumlah kendaraan, kemudian total rentang waktu aktif kendaraan. Total jarak tetap jika order, depot, dan rute tiap perjalanan sudah ditetapkan.

## Referensi Paper

- Inspirasi pendekatan hybrid GA–GWO dari penjadwalan komputasi awan. [Behera dan Sobhanayak, Journal of Parallel and Distributed Computing](https://www.sciencedirect.com/science/article/pii/S0743731523001363)
- Referensi workbook Daily Drayage. [Daily Drayage Problem](https://zenodo.org/records/18071390)
