# Preprocessing dan dataset penjadwalan TL1

OpenStreetMap menyediakan lokasi, jaringan jalan, dan sinyal lalu lintas yang dipetakan. Daily Drayage memberi acuan waktu pelayanan. Generator memakai data tersebut untuk mereproduksi dua kasus penjadwalan yang telah divalidasi.

## 1. Snapshot, pelanggan, dan depot

- [export.geojson](../preprocessing/data/osm/export.geojson) berisi 344 fitur. Penyaringan menghasilkan 48 gudang dan 62 bangunan industri dengan ID OSM unik.
- [GraphML mentah](../preprocessing/data/osm/road_network_raw.graphml) disimpan sebagai sumber jaringan. [Graph dasar berbobot](../preprocessing/hasil_preprocessing/road_network_processed.graphml.gz) adalah input langsung notebook, dengan **70.540 node dan 172.004 edge berarah**. Panjang dan `travel_time` dasar tersimpan dalam meter dan detik. Estimasi waktu dasar memakai `maxspeed` yang tersedia, acuan per kelas jalan, dan fallback 25 km/jam jika kelas tidak punya acuan atau observasi.
- [customers_snapped.csv](../preprocessing/hasil_preprocessing/customers_snapped.csv) mempertahankan **110 ID pelanggan**, lokasi asal, node terdekat awal, node yang dipakai, dan jarak snapping. [depot_snapped.csv](../preprocessing/hasil_preprocessing/depot_snapped.csv) menetapkan depot simulasi pada node **6794875720**. Offset titik ke jaringan dicatat terpisah dari jarak perjalanan.

Preprocessing membaca snapshot lokal. Notebook mencocokkan ID pelanggan dan koordinat node terhadap GeoJSON dan graph. Sumber geografis ? kontributor OpenStreetMap. [Atribusi dan lisensi OpenStreetMap](https://www.openstreetmap.org/copyright)

## 2. Sinyal OSM dan Dijkstra dengan delay

[Snapshot sinyal](../preprocessing/data/osm/traffic_signals_snapshot.json) menyimpan **554 rekod** dengan tag `highway=traffic_signals`. Tahap pemetaan awal mencocokkan 92 lewat ID OSM dan 414 secara spasial. Spatial match memakai proyeksi EPSG:32749, jarak maksimal 25 m, dan OSM way ID yang sama pada persimpangan terhubung. Sebanyak 48 rekod belum cocok dan 84 pemetaan ganda digabung. Hasilnya **422 node unik**.

[node_delays.csv](../preprocessing/hasil_preprocessing/node_delays.csv) menyimpan `graph_node`, `osm_signal_ids`, dan `delay_sec` untuk 422 node tersebut. Delay **60?120 detik** diambil saat konfigurasi ditetapkan dengan seed **42**. Run All memakai lokasi dan nilai yang tersimpan, sehingga hasil berikutnya tidak memerlukan sampling ulang. Satu node mendapat satu delay walaupun lebih dari satu rekod OSM terpetakan ke node itu. Beberapa node berbeda yang berdekatan masih dapat merepresentasikan satu persimpangan fisik. Delay berlaku statis sepanjang shift.

Untuk setiap edge berarah dari `u` ke `v`, bobot `travel_time_adjusted` adalah `travel_time` dasar ditambah delay node `v`. Node awal tidak dikenai delay pada saat berangkat. Dijkstra dijalankan dari depot pada graph asli untuk rute pergi dan pada graph terbalik untuk rute pulang. Statistik rute pulang memakai urutan pelanggan ke depot. Untuk edge paralel, pilih bobot waktu terkecil dengan panjang edge sebagai tie-breaker.

| Keluaran final | Isi |
| --- | --- |
| [road_network_traffic_light.graphml.gz](../preprocessing/hasil_preprocessing/road_network_traffic_light.graphml.gz) | Topologi, node, dan panjang ruas dari graph dasar. `travel_time` asli tetap disimpan bersama `travel_time_adjusted`, flag sinyal, dan delay setiap node. |
| [travel_data.csv](../preprocessing/hasil_preprocessing/travel_data.csv) | 110 pelanggan dengan ID node tetap. Kolom `*_distance_m` memberi jarak pada rute terpilih, `*_base_min` waktu berkendara, `*_delay_min` delay sinyal, dan `*_travel_min` waktu termasuk delay. Prefix `outbound` berarti pergi, `inbound` berarti pulang, dan `roundtrip` merupakan jumlah kedua arah. |
| [preprocessing_config.json](../preprocessing/hasil_preprocessing/preprocessing_config.json) | Metode, satuan, pemetaan sinyal, asumsi speed dan delay, versi library, serta checksum input dan travel data. Checksum teks dihitung setelah normalisasi akhir baris ke LF. |

Untuk 110 pelanggan, rata-rata perjalanan pergi-pulang **50,61 menit** dan **42,80 km**. Kedua arah tersedia untuk seluruh pelanggan. Periksa peta sinyal dan histogram waktu di bagian 10 [notebook OSM](../preprocessing/preprocessing_osm.ipynb). Waktu perjalanan merupakan estimasi statis berdasarkan peta dan sinyal terpetakan.

## 3. Acuan operasional Daily Drayage

[Notebook Daily Drayage](../preprocessing/preprocessing_daily_drayage.ipynb) membaca `C1_100.xlsx`, `R1_100.xlsx`, dan `RC1_100.xlsx`. Ketiganya terdiri dari 28 sheet skenario dengan total 2.800 record order. Atribut durasi, window, dan jumlah kendaraan diperiksa. Parameter lokasi simulasi tetap memakai OSM. [Dataset Daily Drayage](https://zenodo.org/records/18071390)

| Parameter | Nilai final | Asal |
| --- | ---: | --- |
| Loading | 15 menit | Benchmark |
| Pelayanan pelanggan | 15 menit | Unloading benchmark |
| Window terbatas | 60 menit pada 75% order | Kombinasi yang ada pada workbook |
| Shift | 540 menit | Asumsi lokal |
| Penanganan setelah kembali | 10 menit | Asumsi lokal |

Konfigurasi ini disimpan di [daily_drayage_parameters.json](../preprocessing/hasil_preprocessing/daily_drayage_parameters.json).

## 4. Instance sintetis dan bentuk masalah

Model memakai satu depot, armada homogen, dan satu peti kemas per trip. Tiap trip mulai loading di depot, pergi ke pelanggan, mulai layanan dalam hard time window, kembali ke depot, lalu menyelesaikan penanganan dalam shift. Durasi minimum trip menjumlahkan kelima komponen waktu tersebut. Waktu perjalanan dari CSV sudah mengandung delay sinyal. Tugas GA adalah menentukan penugasan order, urutan trip, dan waktu mulai tanpa tumpang tindih pada satu truk. [Rujukan metodologi Huang et al.](https://doi.org/10.1016/j.cie.2024.110307)

Untuk horizon `H` dan durasi minimum `p_i`, batas bawah jumlah truk adalah `ceil(sum(p_i) / H)`. Workload `sum(p_i)` menjadi batas bawah total rentang aktif. Rentang aktif per truk dihitung dari mulai loading pertama sampai trip terakhir selesai. Optimasi meminimalkan jumlah truk terlebih dahulu, lalu total rentang aktif. Delay lampu adalah **parameter waktu perjalanan tetap** dalam `p_i`. GA tidak memilih node lampu, delay, atau rute jalan.

[Notebook synthetic](../synthetic/synthetic_generation.ipynb) memakai heuristic LPT untuk menyusun jadwal acuan. Trip lebih panjang ditempatkan lebih dahulu pada truk dengan beban terkecil. Jeda antartip memakai slack yang masih tersedia. Time window dihasilkan di sekitar waktu mulai layanan acuan. `scenario_config.json` menyimpan urutan pasangan order-pelanggan dan restricted order IDs, sehingga regenerasi tiny dan baseline memakai demand yang sama. Seed 7 dan 42 mereproduksi jadwal dan posisi window masing-masing.

| Instance | Order / lokasi | Workload (menit) | Lower bound / LPT / tersedia | Time window | Status |
| --- | ---: | ---: | ---: | --- | --- |
| Tiny | 8 / 8 | 689,99 | 2 / 2 / 3 | 6 order dengan window 60 menit | Jadwal acuan lulus |
| Baseline 100 | 100 / 67 | 9.014,74 | 17 / 18 / 19 | 75 order dengan window 60 menit | Jadwal acuan lulus |

Pada tiny, jumlah minimum dua truk terbukti dan rentang aktif minimum **689,99 menit** telah dicapai. Pada baseline, jumlah minimum berada di **17?18 truk**. Jadwal acuan 18 truk menunjukkan batas atas yang layak.

| File per instance | Apa yang disimpan |
| --- | --- |
| `orders.csv` | `order_id`, `customer_id`, waktu pergi dan pulang, tiga durasi penanganan, durasi minimum trip, dan batas waktu awal pelayanan |
| `vehicles.csv` | ID kendaraan dan batas shift |
| `scenario_config.json` | Parameter, seed, demand terkunci, ID order dengan window terbatas, dan checksum masukan |
| `reference_schedule.csv` | Truk untuk tiap order serta waktu mulai loading, layanan, dan selesai trip dalam menit sejak awal shift |

[Order tiny](../synthetic/instances/tiny/orders.csv) dan [order baseline](../synthetic/instances/baseline_100/orders.csv) memakai schema yang sama. [Validator](../synthetic/validate_instance.py) membaca order, kendaraan, jadwal, travel, dan konfigurasi. Ia memeriksa assignment tepat sekali, kecocokan waktu perjalanan, layanan dalam window, shift, kapasitas, dan overlap.

## 5. Reproduksi dan eksperimen

Ikuti langkah instalasi di [README](../README.md). Jalankan Run All pada notebook OSM lalu notebook synthetic. Jika tiga CSV instance belum ada, notebook membangunnya dari `scenario_config.json` dan `travel_data.csv`. Jika CSV masih ada, notebook membandingkan hasil regenerasi sebelum menulis. Perhitungan ulang OSM harus menghasilkan checksum travel final yang sama.

Untuk membuat instance baru, isi `CUSTOM_INSTANCE` di sel awal notebook synthetic. Contoh ini memakai 12 order, window 90 menit dengan coverage 50%, dan enam truk yang tersedia.

```python
CUSTOM_INSTANCE = {
    "name": "experiment_12",
    "n_orders": 12,
    "seed": 9,
    "time_window_width_min": 90,
    "time_window_coverage": 0.5,
    "vehicles_available": 6,
}
```

Gunakan `None` pada `vehicles_available` untuk mengikuti kebijakan satu truk cadangan di atas jadwal LPT. Jika armada yang ditentukan terlalu kecil untuk jadwal acuan heuristic, generator melaporkan kegagalannya. Gunakan nama folder khusus untuk setiap instance eksperimen.

Scheduler membaca file instance dan data perjalanan final. Dengan `--animate`, rute digambar dari graph final memakai `travel_time_adjusted`, dan kendaraan berhenti di node sesuai delay tetap. Output berada di `results/<instance>/` atau path `--out`. Untuk dataset custom, `--travel` bisa mengarah ke CSV yang sesuai dengan checksum instance. File konfigurasi bisa menetapkan `road_graph_path` dan `routing_weight` jika visualisasi memerlukan graph khusus.
