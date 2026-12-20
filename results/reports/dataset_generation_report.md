# Dataset eksperimen TL1

Eksperimen utama memuat 25 instance dari lima ukuran dan lima seed dataset. Eksperimen difficulty memakai 25 kombinasi seed dan window pada 1.000 order. D3 memakai ulang lima instance utama, sehingga totalnya 45 folder unik. Seluruhnya lolos validasi setelah dibaca dari CSV dan menghasilkan isi empat file yang identik saat dibangun ulang dengan seed yang sama. [Ringkasan validasi](../validation/validation_report.csv)

## Sumber dan parameter

Travel TL1 memuat 110 pelanggan dengan delay sinyal yang sudah dihitung. Generator memeriksa hash CSV travel dan parameter Daily Drayage terhadap konfigurasi TL1 historis. Setiap order mengambil pelanggan secara uniform dengan replacement. Seed dataset 42, 123, 456, 789, dan 2026 masing-masing memiliki empat stream independen untuk demand, idle jadwal acuan, window, dan pengacakan baris.

Shift berlangsung 540 menit. Durasi loading, pelayanan, dan return handling masing-masing 15, 15, dan 10 menit. Durasi minimum trip menjumlahkan ketiganya serta perjalanan pergi dan pulang. Generator memulai LPT dari ceil(workload / 540), menambah truk sampai seluruh beban muat, lalu menyediakan satu truk cadangan. Idle referensi dibatasi 10 menit per sela serta slack shift yang tersisa.

Window utama berdurasi 60 menit dengan coverage 75%. Jumlah restricted memakai pembulatan Python sebagaimana generator lama. Coverage tersebut menghasilkan 188 restricted order dari 250 dan 562 dari 750. Window restricted dibangkitkan di sekitar awal pelayanan acuan, dengan awal window uniform pada [max(0, S−W), min(S, H−W)]. D1 memakai window [0, 540] pada seluruh order. Pada 1.000 order D2 memilih 500 order pertama dari satu urutan acak, D3 dan D4 memakai 750 ID yang sama, dan D5 memakai semua ID. Kuantil uniform per order juga sama antarvarian satu seed. Demand, CSV armada, dan CSV jadwal referensi sama antarvarian.

## Rentang hasil pada lima seed

| Order | Pelanggan unik | Workload (menit) | Batas bawah armada | Armada referensi LPT | Armada tersedia |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 62–71 | 8.727,95–9.321,73 | 17–18 | 17–19 | 18–20 |
| 250 | 96–104 | 22.450,43–23.172,84 | 42–43 | 43–46 | 44–47 |
| 500 | 107–110 | 44.908,93–45.889,57 | 84–85 | 86–91 | 87–92 |
| 750 | 110 | 67.368,31–69.168,47 | 125–129 | 129–137 | 130–138 |
| 1.000 | 110 | 90.013,09–91.310,74 | 167–170 | 173–179 | 174–180 |

Tabel per instance juga melaporkan minimum, maksimum, dan rata-rata durasi trip, jumlah restricted order, waktu aktif, waktu idle, serta makespan acuan. Penggunaan 110 pelanggan berulang merepresentasikan kenaikan volume order pada jaringan yang sama.

Setiap folder menyimpan `orders.csv`, `vehicles.csv`, `reference_schedule.csv`, dan `instance_config.json`. Loader mendukung nama konfigurasi ini serta `scenario_config.json` yang digunakan instance lama. Jadwal acuan memberi jaminan kelayakan dan menjadi sumber struktur window. Hal ini bisa menguntungkan aturan yang menghasilkan susunan mirip LPT.

[Generator](../../synthetic/benchmark_instances.py) · [Instance eksperimen](../../synthetic/instances/benchmark/) · [Hasil validasi](../validation/validation_report.csv)
