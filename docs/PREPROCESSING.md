# Dokumentasi preprocessing dan dataset sintetis

Proyek ini menyiapkan data untuk penjadwalan pengiriman peti kemas dari satu depot simulasi di Tanjung Perak, Surabaya. OpenStreetMap memberi lokasi dan estimasi perjalanan, Daily Drayage memberi acuan parameter, lalu generator membentuk dua instance yang mempunyai jadwal layak. Keduanya siap dijadikan masukan pengembangan Genetic Algorithm (GA). Tahap yang didokumentasikan berakhir pada validasi jadwal acuan.

```mermaid
flowchart LR
    osm["Snapshot OpenStreetMap"] --> network["Snapping, bobot jalan, dan Dijkstra"]
    network --> travel["travel_data.csv"]
    workbooks["Tiga workbook Daily Drayage"] --> audit["Audit parameter benchmark"]
    audit --> params["daily_drayage_parameters.json"]
    travel --> gen["Generator instance"]
    params --> gen
    gen --> inputs["Order, kendaraan, konfigurasi"]
    gen --> witness["Jadwal acuan LPT"]
    inputs --> check["Validator"]
    witness --> check
```

## 1. Cara menjalankan

Bagian 1 sampai 6 mendokumentasikan S0. Skenario TL1 dan uji sensitivitas dijelaskan pada bagian 7 dan 8.

Gunakan Python **3.13**. Dari root repositori, pasang dependensi yang tercatat di [requirements.txt](../preprocessing/requirements.txt).

```powershell
python -m pip install -r preprocessing/requirements.txt
```

Buka notebook di VS Code atau Jupyter, pilih kernel Python tersebut, dan jalankan **Run All** secara berurutan.

| Urutan | Notebook | Membaca | Menulis |
| --- | --- | --- | --- |
| 1 | [preprocessing_osm.ipynb](../preprocessing/preprocessing_osm.ipynb) | GeoJSON dan GraphML mentah | CSV depot, pelanggan, dan perjalanan, GraphML berbobot, serta konfigurasi OSM |
| 2 | [preprocessing_daily_drayage.ipynb](../preprocessing/preprocessing_daily_drayage.ipynb) | Tiga workbook benchmark | JSON parameter benchmark dan simulasi |
| 3 | [synthetic_generation.ipynb](../synthetic/synthetic_generation.ipynb) | CSV perjalanan, konfigurasi OSM, dan JSON parameter | Empat file per instance, hasil validasi, dan grafik di notebook |

Notebook memakai input lokal. Notebook OSM dan Daily Drayage dapat berjalan dari root repo atau dari `preprocessing/`. Notebook generator dapat berjalan dari root repo atau dari `synthetic/`. Jalankan ulang notebook untuk memperbarui keluarannya di folder yang sama. Arsip eksplorasi lama tersedia di `preprocessing/legacy/`.

## 2. Preprocessing OpenStreetMap

### Input dan pemilihan lokasi

- [export.geojson](../preprocessing/data/osm/export.geojson) berisi **344 fitur**. Filter memilih geometri titik yang valid dengan tag bangunan `warehouse` atau `industrial`, membuang duplikasi berdasarkan OSM ID, lalu menetapkan `customer_id` sesuai urutan snapshot. Hasilnya **110 pelanggan**, terdiri dari 48 gudang dan 62 bangunan industri. Nama kosong pada 101 pelanggan. Penggabungan tabel menggunakan ID sehingga kolom nama dapat tetap kosong.
- [road_network_raw.graphml](../preprocessing/data/osm/road_network_raw.graphml) memuat jaringan jalan berarah dengan **70.540 node** dan **172.034 edge**. Format multigraph memungkinkan beberapa edge dengan arah dan pasangan node yang sama. Koordinat menggunakan EPSG:4326. Panjang setiap edge diperiksa agar positif dan finite.
- Depot dipilih melalui OSM ID `way/138096139`, titik Terminal Petikemas Surabaya. Lokasi depot dan pelanggan dipetakan ke node terdekat. Node depot `6794875720` berjarak **530,82 m** dari titik OSM dan dipakai sebagai akses depot simulasi.

### Kecepatan, konektivitas, dan perhitungan rute

1. **Beri bobot waktu pada edge.** OSMnx menggunakan nilai `maxspeed` yang dapat dibaca pada edge. Untuk kecepatan yang kosong, OSMnx menggunakan acuan kelas jalan, atau pengamatan pada kelas yang tidak punya acuan eksplisit. Kelas tanpa acuan maupun pengamatan memakai fallback **25 km/jam**. Sebanyak **30 edge** dengan kecepatan tidak valid dikeluarkan dari graph routing. Graph berbobot memuat **172.004 edge** dan tetap memakai 70.540 node. Panjang edge dalam meter dan bobot `travel_time` dalam detik. [Dokumentasi routing OSMnx](https://osmnx.readthedocs.io/en/stable/user-reference.html#osmnx-routing-module)
2. **Cari rute pergi dan pulang.** Dijkstra dijalankan dari depot pada graph berarah asli untuk perjalanan pergi, lalu pada graph dengan arah edge dibalik untuk memperoleh perjalanan pulang. Node pelanggan harus ada pada hasil kedua pencarian.
3. **Petakan ulang jika perlu.** Pelanggan yang node awalnya hanya mempunyai satu arah atau berada di luar jaringan depot dipetakan ke node terdekat yang dapat digunakan dua arah. Ini terjadi pada **C084**, dari node `3218956382` pada jarak **97,184 m** ke node `1512353413` pada jarak **163,275 m**. Setelah pemetaan ulang, 110 pelanggan memakai 61 node unik. Satu node dapat mewakili beberapa lokasi pelanggan.
4. **Hitung jarak pada rute tercepat.** Untuk edge paralel pada pasangan node yang sama, pilih waktu terkecil. Jika waktunya sama, pilih edge terpendek. Jumlahkan panjang edge yang dipilih untuk memperoleh jarak, dan bagi waktu dalam detik dengan 60 untuk memperoleh menit di CSV. Offset snapping hanya dicatat sebagai jarak titik ke node.

| Kelas jalan | Acuan km/jam | Kelas jalan | Acuan km/jam |
| --- | ---: | --- | ---: |
| motorway | 60 | motorway_link | 40 |
| trunk | 50 | trunk_link | 35 |
| primary | 40 | primary_link | 30 |
| secondary | 35 | secondary_link | 30 |
| tertiary | 30 | tertiary_link | 25 |
| unclassified | 25 | residential | 25 |
| living_street | 15 | fallback | 25 |

### Hasil pemeriksaan dan EDA

Sel audit membandingkan ID dan node depot/pelanggan antar-CSV, memeriksa koordinat node terhadap graph, dan menghitung ulang jarak serta waktu untuk kedua arah. Graph terkompresi juga berhasil dimuat ulang dan pemeriksaan rute mencocokkan **220 arah perjalanan**. Ketiga CSV awal menghasilkan isi yang identik setelah notebook dijalankan ulang.

| Ukuran | Minimum | Rata-rata | Median | Maksimum |
| --- | ---: | ---: | ---: | ---: |
| Jarak pergi (km) | 2,28 | 20,30 | 21,19 | 36,84 |
| Jarak pulang (km) | 2,15 | 19,88 | 19,78 | 36,07 |
| Jarak pergi-pulang (km) | 4,43 | 40,18 | 41,34 | 72,91 |
| Waktu pergi (menit) | 4,14 | 23,41 | 24,16 | 40,39 |
| Waktu pulang (menit) | 3,92 | 22,65 | 24,39 | 39,07 |
| Waktu pergi-pulang (menit) | 8,06 | 46,06 | 48,93 | 79,46 |

Sebanyak **66** pelanggan memiliki perjalanan pergi-pulang antara 40 dan kurang dari 60 menit. Jarak snapping akhir memiliki median **116,96 m** dan maksimum **429,56 m**. Histogram jarak dan waktu pergi-pulang tersedia pada bagian 7 notebook OSM.

### Artefak OSM dan arti kolom

| File | Isi |
| --- | --- |
| [depot_snapped.csv](../preprocessing/hasil_preprocessing/depot_snapped.csv) | Satu baris dengan `depot_osm_id`, koordinat titik OSM (`latitude`, `longitude`), `road_node`, koordinat node, dan `snap_distance_m` |
| [customers_snapped.csv](../preprocessing/hasil_preprocessing/customers_snapped.csv) | Identitas `customer_id` dan `osm_id`, `name`, kategori `building`, koordinat pelanggan, node awal dan akhir, offset awal dan akhir, penanda `resnapped`, dan koordinat node akhir |
| [travel_data.csv](../preprocessing/hasil_preprocessing/travel_data.csv) | Satu baris per pelanggan dengan ID depot/pelanggan, node dan offset snapping, `outbound_distance_m`, `inbound_distance_m`, `outbound_travel_min`, dan `inbound_travel_min`. Outbound berarti depot ke pelanggan dan inbound berarti pelanggan kembali ke depot. |
| [road_network_processed.graphml.gz](../preprocessing/hasil_preprocessing/road_network_processed.graphml.gz) | Graph berarah terkompresi dengan atribut `length` (meter), `speed_kph` (km/jam), dan `travel_time` (detik) |
| [preprocessing_config.json](../preprocessing/hasil_preprocessing/preprocessing_config.json) | Depot, ukuran graph, jumlah edge yang dikeluarkan, metode snapping dan bobot routing, acuan kecepatan, satuan, versi OSMnx/NetworkX, serta SHA-256 GeoJSON, graph mentah, dan CSV perjalanan |

Dari root repo, muat kembali graph berbobot dengan perintah berikut.

```python
import osmnx as ox

road = ox.load_graphml("preprocessing/hasil_preprocessing/road_network_processed.graphml.gz")
print(road.number_of_nodes(), road.number_of_edges())
```

## 3. Preprocessing Daily Drayage

Notebook membuka `C1_100.xlsx`, `R1_100.xlsx`, dan `RC1_100.xlsx` dari `preprocessing/data/benchmark/`. Jumlah sheet masing-masing **9, 10, dan 9**. Setiap sheet mewakili satu skenario 100 order, dengan total **2.800 record lintas 28 skenario**. [Publikasi dataset Daily Drayage](https://zenodo.org/records/18071390)

| Atribut workbook | Arti |
| --- | --- |
| `Tipo` | Tipe 1 berangkat dari depot dan tipe 2 kembali ke depot |
| `Ox`, `Oy`, `Dx`, `Dy` | Koordinat origin dan destination di benchmark |
| `TWO1`, `TWO2`, `TWD1`, `TWD2` | Batas awal dan akhir window origin dan destination |
| `Load`, `Unload` | Waktu loading dan unloading dalam menit |
| `TW Length` | Lebar time window pelanggan dalam menit |
| Metadata `ORDERS`, `VEHICLES`, `DEPOT`, `TW DEPOT`, `ORDERS WITH TW` | Jumlah order, kapasitas armada, koordinat depot, horizon, dan coverage yang tercatat pada sheet |

Pemeriksaan meliputi kelengkapan dan tipe data, validitas endpoint depot, batas time window, durasi nonnegatif, duplikasi di dalam sheet, serta kecocokan jumlah order aktual dengan metadata. Hasilnya **0 atribut order kosong, 0 baris invalid, dan 0 duplikasi di dalam sheet**. Coverage dihitung sebagai bagian order dengan window pelanggan yang lebih pendek daripada horizon. Pada `RC1_100.xlsx` sheet `04`, hasil aktual **26%** dan metadata **25%**.

| Parameter | Hasil benchmark | Pilihan simulasi Tanjung Perak |
| --- | --- | --- |
| Loading | 15 menit | 15 menit |
| Unloading | 15 menit | Pelayanan di pelanggan 15 menit |
| Horizon | 720 menit | Shift 540 menit, asumsi lokal |
| Jumlah kendaraan | 35 per sheet | Ditentukan dari beban kerja dan jadwal acuan per instance |
| Lebar window terbatas | 30, 60, 90, 120, dan 240 menit | 60 menit |
| Coverage aktual | 25%, 26%, 50%, 75%, dan 100% | 75% |
| Penanganan setelah kembali ke depot | Di luar parameter yang diambil | 10 menit, asumsi lokal |

Kombinasi **window 60 menit dan coverage 75%** ditemukan pada workbook. Satuan menit didukung oleh pembahasan durasi layanan dan time window dalam paper benchmark. Notebook menyimpan statistik, selisih coverage, asal parameter, dan keputusan lokal di [daily_drayage_parameters.json](../preprocessing/hasil_preprocessing/daily_drayage_parameters.json). Grafik menunjukkan distribusi lebar window terbatas dan coverage aktual per instance. Koordinat workbook dipakai untuk pemeriksaan benchmark. Lokasi simulasi berasal dari OSM. [Paper Escudero-Santana et al.](https://doi.org/10.1016/j.retrec.2020.100884) · [Bagian parameter benchmark](https://idus.us.es/server/api/core/bitstreams/570b6f54-7a85-4119-866b-17402f4101a4/content#page=22)

## 4. Pembuatan instance sintetis

### Model dan definisi

Satu **pelanggan** berarti satu lokasi tujuan. Satu **order** berarti satu pengiriman peti kemas. Satu **instance** berarti satu kasus penjadwalan lengkap dengan daftar order, armada, dan aturan waktu. Armada homogen tersedia pada shift yang sama. Setiap trip berawal dari depot dan kembali ke depot. Waktu perjalanan statis. Model lokal memakai satu depot dan hard time window pada awal pelayanan pelanggan. Huang et al. menjadi acuan penjadwalan drayage. Paper tersebut juga membahas sistem appointment terminal dan separation mode. [Huang et al. (2024)](https://doi.org/10.1016/j.cie.2024.110307)

| Istilah | Perhitungan |
| --- | --- |
| Durasi minimum trip | Loading + perjalanan pergi + pelayanan + perjalanan pulang + penanganan di depot |
| Waktu kendaraan tiba di pelanggan | Waktu mulai loading + loading + perjalanan pergi |
| Waktu selesai trip | Awal pelayanan + durasi pelayanan + perjalanan pulang + penanganan di depot |
| Fleet lower bound | Jumlah durasi minimum seluruh trip dibagi horizon lalu dibulatkan ke atas |
| Coverage | Proporsi order yang mendapat window terbatas. Sisanya memakai seluruh shift `[0, 540]`. |

Durasi minimum dihitung tanpa waktu tunggu. Validator mengizinkan layanan mulai setelah kendaraan tiba selama awal layanan dan waktu selesai memenuhi batas. Awal layanan tepat di batas window dan trip berikutnya yang dimulai tepat saat trip sebelumnya selesai sama-sama diperbolehkan.

### Langkah generator

1. Verifikasi SHA-256 `travel_data.csv` terhadap konfigurasi OSM. Muat waktu pergi dan pulang serta parameter harian. Catat hash CSV dan file parameter pada konfigurasi tiap instance.
2. Ambil pelanggan secara acak **dengan pengembalian** dan buat ID order unik. Lokasi yang sama dapat muncul pada beberapa order. Hitung durasi minimum setiap trip dan fleet lower bound.
3. Susun jadwal acuan dengan **Longest Processing Time First (LPT)**. Urutkan trip dari durasi terpanjang dan alokasikan ke truk dengan beban terkecil. Mulai dari fleet lower bound dan tambah kendaraan jika LPT melewati batas shift. Armada yang tersedia adalah jumlah kendaraan pada jadwal acuan ditambah satu truk cadangan.
4. Sisipkan jeda acak antartip dalam slack shift yang tersedia, hingga 10 menit per jeda. Hitung waktu mulai loading, awal pelayanan, dan selesai kembali ke depot.
5. Pilih 75% order untuk mendapat window dengan lebar 60 menit. Untuk awal layanan acuan `s`, lebar `w`, dan horizon `H`, acak batas bawah di antara `max(0, s - w)` dan `min(s, H - w)`. Tambahkan `w` untuk batas atas. Dengan aturan ini window tetap berada dalam shift dan mencakup awal pelayanan acuan.
6. Acak urutan baris order, validasi hasil, simpan empat file per skenario, lalu baca ulang dan validasi file yang tersimpan. Seed yang dipakai adalah **7** untuk tiny dan **42** untuk baseline.

### Peran kedua instance dan hasil aktual

**Tiny** adalah kasus kecil untuk menguji decoder dan menelusuri kendaraan satu per satu. **Baseline 100** adalah skenario standar pertama untuk menguji GA pada 100 order. Histogram durasi trip dan awal window terbatas serta Gantt chart untuk kedua kasus tersedia di notebook generator. Pada Gantt chart, bar menandai pemakaian truk dari mulai loading sampai selesai di depot, dan titik menandai awal pelayanan.

| Ukuran | Tiny | Baseline 100 |
| --- | ---: | ---: |
| Seed | 7 | 42 |
| Order / pelanggan unik | 8 / 8 | 100 / 67 |
| Order dengan window 60 menit | 6 | 75 |
| Durasi minimum trip (min, rata-rata, maks), menit | 60,32 / 81,49 / 91,89 | 51,67 / 85,33 / 114,01 |
| Total workload, menit | 651,93 | 8.532,67 |
| Fleet lower bound | 2 | 16 |
| Kendaraan dipakai pada jadwal acuan | 2 | 17 |
| Kendaraan tersedia | 3 | 18 |
| Waktu selesai order terakhir, menit | 348,41 | 539,17 |
| Total rentang waktu aktif jadwal acuan, menit | 684,58 | 8.903,84 |
| Validasi | Lulus | Lulus |

Pada tiny, jadwal acuan memakai dua truk dan mencapai batas bawah, sehingga dua truk adalah jumlah minimum. Pada baseline, batas bawah adalah 16 dan jadwal acuan memakai 17. Kelayakan jadwal dengan 16 truk masih terbuka. Jadwal acuan memberikan satu solusi feasible. Kualitas urutan, waktu, dan rentang aktif masih menjadi bagian evaluasi algoritma.

### Struktur dan skema file

Dua instance tersimpan di `synthetic/instances/tiny/` dan `synthetic/instances/baseline_100/`. Keduanya mempunyai skema yang sama.

| File | Kolom atau informasi |
| --- | --- |
| `orders.csv` | `order_id`, `customer_id`, `outbound_travel_min`, `inbound_travel_min`, `loading_min`, `service_min`, `return_handling_min`, `trip_duration_min`, `tw_earliest_min`, dan `tw_latest_min` |
| `vehicles.csv` | `vehicle_id`, `shift_start_min`, dan `shift_end_min` |
| `scenario_config.json` | Nama instance, seed, jumlah order, horizon, satuan waktu, parameter layanan dan window, batas bawah dan kapasitas armada, strategi sampling, node depot, dan hash input |
| `reference_schedule.csv` | `order_id`, `vehicle_id`, `start_min` saat loading mulai, `service_start_min` saat pelayanan mulai, dan `finish_min` saat trip selesai di depot |

Waktu dalam file instance dihitung dalam menit sejak awal shift, termasuk pecahan menit. Gunakan `order_id` untuk menghubungkan order dengan jadwal dan `vehicle_id` untuk menghubungkan kendaraan dengan jadwal. Gunakan `customer_id` untuk merujuk kembali ke data perjalanan.

Contoh dari tiny. Order `O002` menuju pelanggan `C069`. Truk `V001` mulai loading pada menit 0, mulai pelayanan pada menit **41,14** di dalam window **40,68–100,68**, lalu selesai pada menit **91,89**. [Order tiny](../synthetic/instances/tiny/orders.csv) · [Jadwal tiny](../synthetic/instances/tiny/reference_schedule.csv)

## 5. Validasi dan reproduksibilitas

[Validator independen](../synthetic/validate_instance.py) memeriksa tabel hasil ekspor tanpa memanggil generator. Pemeriksaannya meliputi hal berikut.

1. Jumlah order dan kendaraan sesuai konfigurasi. ID order, pelanggan sumber, dan kendaraan terisi dan unik pada tabelnya masing-masing. Pelanggan setiap order terdaftar pada data perjalanan.
2. Waktu order finite dan nonnegatif. Waktu pergi dan pulang sesuai dengan CSV perjalanan. Parameter layanan, jumlah durasi, lebar dan coverage window, serta fleet lower bound konsisten.
3. Jadwal melayani setiap order tepat satu kali dengan kendaraan yang tersedia. Layanan baru boleh mulai setelah kendaraan tiba dan saat time window berlaku.
4. Waktu selesai mencakup pelayanan, perjalanan pulang, dan penanganan setelah kembali. Trip mematuhi shift dan dua trip pada kendaraan yang sama tidak tumpang tindih. Toleransi pembandingan waktu pecahan adalah `1e-7` menit.

Pengujian negatif membuktikan validator menolak order hilang, order ganda, overlap, awal layanan terlambat, kembali setelah shift, dan waktu perjalanan yang diubah. Menjalankan ulang generator dengan seed yang sama menghasilkan kedelapan CSV dan JSON identik pada lingkungan yang diuji.

Untuk mengecek satu instance langsung dari file hasil, jalankan contoh berikut dari root repo.

```python
import json
from pathlib import Path

import pandas as pd
from synthetic.validate_instance import validate_instance

folder = Path("synthetic/instances/tiny")
travel = pd.read_csv("preprocessing/hasil_preprocessing/travel_data.csv")
config = json.loads((folder / "scenario_config.json").read_text(encoding="utf-8"))
stats = validate_instance(
    pd.read_csv(folder / "orders.csv"),
    pd.read_csv(folder / "vehicles.csv"),
    pd.read_csv(folder / "reference_schedule.csv"),
    travel,
    config,
)
print(stats["feasible"], stats["reference_vehicles_used"])
```

## 6. Batas pemakaian dan masukan GA

- Waktu perjalanan adalah estimasi statis berdasarkan snapshot jalan dan asumsi kecepatan. Rute dimulai dan berakhir pada node depot simulasi. Offset snapping, kondisi lalu lintas saat itu, dan akses khusus truk berada di luar bobot jaringan yang dipakai. Data geografis © kontributor OpenStreetMap dan tersedia di bawah ODbL. [Atribusi dan lisensi OpenStreetMap](https://www.openstreetmap.org/copyright)
- Time window dibentuk dari jadwal acuan. Ini memastikan kedua skenario layak dan dapat memberi struktur tertentu pada kasus. Kedua skenario cukup untuk pengujian awal. Kesimpulan tentang performa GA pada berbagai tingkat kesulitan memerlukan skenario tambahan.
- GA dapat memakai `orders.csv`, `vehicles.csv`, dan `scenario_config.json`. Gunakan `reference_schedule.csv` untuk pembanding kelayakan. Penugasan order ke kendaraan dan urutan keberangkatan ditentukan oleh algoritma.
- Untuk rute tetap, total jarak semua order yang dilayani sama pada setiap penjadwalan lengkap. Objektif berikutnya adalah meminimalkan jumlah kendaraan, lalu total rentang aktif kendaraan pada jumlah kendaraan yang sama. Rentang aktif satu kendaraan dihitung dari mulai trip pertama hingga selesai trip terakhir, termasuk jeda di antaranya.

## 7. Skenario TL1 dan Dijkstra dengan delay

[Snapshot sinyal](../preprocessing/data/osm/traffic_signals_snapshot.json) menyimpan **554 rekod** dengan tag `highway=traffic_signals`. Tahap pemetaan awal mencocokkan 92 lewat ID OSM dan 414 secara spasial. Spatial match memakai proyeksi EPSG:32749, jarak maksimal 25 m, dan OSM way ID yang sama pada persimpangan terhubung. Sebanyak 48 rekod belum cocok dan 84 pemetaan ganda digabung. Hasilnya **422 node unik**.

[node_delays.csv](../preprocessing/hasil_preprocessing/traffic_refined/node_delays.csv) menyimpan `graph_node`, `osm_signal_ids`, dan `delay_sec` untuk 422 node tersebut. Delay **60?120 detik** diambil saat konfigurasi ditetapkan dengan seed **42**. Run All memakai lokasi dan nilai yang tersimpan, sehingga hasil berikutnya tidak memerlukan sampling ulang. Satu node mendapat satu delay walaupun lebih dari satu rekod OSM terpetakan ke node itu. Beberapa node berbeda yang berdekatan masih dapat merepresentasikan satu persimpangan fisik. Delay berlaku statis sepanjang shift.

Untuk setiap edge berarah dari `u` ke `v`, bobot `travel_time_adjusted` adalah `travel_time` dasar ditambah delay node `v`. Node awal tidak dikenai delay pada saat berangkat. Dijkstra dijalankan dari depot pada graph asli untuk rute pergi dan pada graph terbalik untuk rute pulang. Statistik rute pulang memakai urutan pelanggan ke depot. Untuk edge paralel, pilih bobot waktu terkecil dengan panjang edge sebagai tie-breaker.

| Keluaran final | Isi |
| --- | --- |
| [road_network_traffic_light.graphml.gz](../preprocessing/hasil_preprocessing/traffic_refined/road_network_traffic_light.graphml.gz) | Topologi, node, dan panjang ruas dari graph dasar. `travel_time` asli tetap disimpan bersama `travel_time_adjusted`, flag sinyal, dan delay setiap node. |
| [travel_data.csv](../preprocessing/hasil_preprocessing/traffic_refined/travel_data.csv) | 110 pelanggan dengan ID node tetap. Kolom `*_distance_m` memberi jarak pada rute terpilih, `*_base_min` waktu berkendara, `*_delay_min` delay sinyal, dan `*_travel_min` waktu termasuk delay. Prefix `outbound` berarti pergi, `inbound` berarti pulang, dan `roundtrip` merupakan jumlah kedua arah. |
| [preprocessing_config.json](../preprocessing/hasil_preprocessing/traffic_refined/preprocessing_config.json) | Metode, satuan, pemetaan sinyal, asumsi speed dan delay, versi library, serta checksum input dan travel data. Checksum teks dihitung setelah normalisasi akhir baris ke LF. |

Untuk 110 pelanggan, rata-rata perjalanan pergi-pulang **50,61 menit** dan **42,80 km**. Kedua arah tersedia untuk seluruh pelanggan. Periksa peta sinyal dan histogram waktu pada [notebook OSM](../preprocessing/preprocessing_osm.ipynb). Waktu perjalanan merupakan estimasi statis berdasarkan peta dan sinyal terpetakan.

## 8. Instance TL1 dan hasil perbandingan

Demand, parameter pelayanan, dan cakupan window mengikuti S0. LPT membentuk ulang jadwal acuan dan window sesuai waktu perjalanan TL1. Validasi terpisah juga menguji dampak memakai window dan armada S0.

| Instance TL1 | Order / pelanggan | Workload (menit) | Lower bound / LPT / tersedia |
| --- | ---: | ---: | --- |
| [Tiny](../synthetic/instances/traffic_refined/tiny/) | 8 / 8 | 689,99 | 2 / 2 / 3 |
| [Baseline](../synthetic/instances/traffic_refined/baseline_100/) | 100 / 67 | 9.014,74 | 17 / 18 / 19 |

Pada TL1 tiny, dua truk mencapai batas bawah workload. Pada TL1 baseline, lower bound 17 dan jadwal acuan dengan 18 truk lulus validasi.

- [Perbandingan TL0 sampai TL4](../preprocessing/hasil_preprocessing/traffic_refined/comparison.csv) mencatat jumlah sinyal aktif, rute yang berubah, waktu perjalanan, dan workload baseline. TL0 memakai tanpa delay, TL1 memakai sinyal terpetakan, serta TL2 sampai TL4 menambah sampel kandidat sintetis sebagai uji sensitivitas.
- [Keanggotaan node per skenario](../preprocessing/hasil_preprocessing/traffic_refined/scenario_node_delays.csv) menyimpan kandidat dan status aktif pada tiap uji. [Perbandingan rute tiap pelanggan](../preprocessing/hasil_preprocessing/traffic_refined/route_comparison.csv) menunjukkan perubahan rute dan waktu dari S0 ke TL1.
- [Perbandingan instance](../synthetic/instances/traffic_refined/comparison.csv) dan [hasil validasi](../synthetic/instances/traffic_refined/validation.json) mencatat metrik S0 dan TL1, uji window tetap, serta optimum untuk TL1 tiny.

Run All pada kedua notebook memakai artefak S0 yang tersimpan. Gunakan `REBUILD_S0` untuk reproduksi S0 secara eksplisit. `CUSTOM_INSTANCE` di notebook synthetic membuat instance TL1 tambahan dari parameter pengguna. Perintah CLI tanpa `--instance` memakai S0 tiny. Untuk TL1, gunakan folder instance di bawah `synthetic/instances/traffic_refined` supaya scheduler membaca travel dan graph yang sesuai. Keluaran TL1 ditulis ke `results/traffic_refined/<instance>`.
