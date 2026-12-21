# Audit repository sebelum benchmark

Audit dilakukan pada `main` di commit `d19d7d5`. Working tree sudah memuat perubahan lokal pada satu baris CSV S0. Eksperimen baru membaca CSV TL1 melalui path pada konfigurasi TL1 dan menyimpan hasil di direktori baru.

| Komponen | Bukti dari checkout |
| --- | --- |
| Sumber geografis | `preprocessing/hasil_preprocessing/traffic_refined/travel_data.csv` memuat durasi tetap untuk 110 pelanggan dengan delay sinyal OSM. |
| Generator | Notebook S0 mengambil sampel pelanggan secara uniform dengan replacement. Fungsi TL1 untuk instance lama membaca demand dan ID restricted yang dikunci. Bagian custom TL1 punya sampling uniform tersendiri. Seed 42 pada eksperimen baru menghasilkan demand baru yang terpisah dari baseline TL1 historis. |
| LPT dan armada | Mulai pada ceil(workload / horizon). Tambah kendaraan sampai beban tiap truk muat dalam shift, lalu tambah satu unit cadangan. Jadwal acuan menambahkan idle acak dengan batas 10 menit dan slack yang tersisa. |
| Time window | Berlaku untuk awal pelayanan. Awal window restricted diambil dari interval yang memuat waktu pelayanan acuan. Lebar 60 menit dengan coverage 75%. Parameter lokal lainnya sesuai brief. |
| Kromosom dan GA | Permutasi indeks order, tujuh urutan deterministik dan permutasi acak untuk inisialisasi, tournament, order crossover, satu swap per kejadian mutasi, elitism, cache fitness, dan penghentian setelah stagnasi. |
| Decoder | Append mencoba akhir jadwal truk aktif dahulu. Insertion menguji tiap posisi dan menghitung kembali urutan kandidat. Kedua decoder mengatur keberangkatan agar kendaraan tiba saat window dibuka bila memungkinkan. Aturan penempatan bersifat greedy dan penugasan yang sudah dibuat tidak dipindahkan ke truk lain. |
| Fitness dan validasi | Tuple `(unserved, violations, used_vehicles, active_span)`. Decoder mengecek kelayakan lokal dan memakai violations 0. Validator independen memeriksa jadwal lengkap dengan data sumber, window, shift, dan overlap. |
| Pembanding | Cabang lokal dan remote-tracking yang tersedia memuat GA serta dua decoder. Tujuh urutan greedy sudah dipakai untuk inisialisasi GA dan dapat dijalankan sendiri sebagai kontrol. LPT adalah acuan kelayakan. Dokumen lama menyebut rancangan GWO dan solver eksak tanpa implementasi untuk benchmark saat ini. |
| Pipeline dan hasil | CLI menjalankan satu instance untuk satu atau beberapa seed. Artefak GA yang tersimpan untuk 100 order berasal dari S0, dengan 17 truk dan active time 8.576,023 menit. Perbandingan TL1 yang tersimpan memuat jadwal acuan 18 truk serta batas bawah 17. |

## Menguji angka 18 pada TL1 historis

Replay sebelum pengembangan memakai baseline TL1 yang sama, yaitu 100 order, 75 restricted, workload 9.014,743 menit, horizon 540 menit, dan 19 truk tersedia. GA memakai seed 42, populasi 16, maksimal 12 generasi, dan patience 6.

| Metode | Status | Truk | Active time (menit) |
| --- | --- | ---: | ---: |
| Jadwal acuan LPT | Feasible | 18 | 9.317,518 |
| Urutan slack + insertion | Feasible | 18 | 9.071,688 |
| Urutan EDD + append | Feasible | 19 | 9.219,422 |
| Urutan EDD + insertion | Feasible | 19 | 9.164,486 |
| GA append | Feasible | 19 | 9.114,375 |
| GA insertion | Feasible | 18 | 9.071,688 |

Angka 18 muncul dari LPT dan urutan slack dengan insertion. GA insertion sudah menemukan solusi itu pada generasi 0 dari urutan awal dan berhenti setelah enam generasi tanpa perbaikan. Sebagian urutan greedy menghasilkan order tidak terlayani. Faktanya, hasil antaralgoritma pada checkout ini bervariasi. Batas 17 berarti hasil 18 berada satu truk di atas lower bound, atau 5,88%. Eksistensi solusi 17 truk belum dibuktikan.

Append melewatkan posisi sebelum trip yang telah dijadwalkan. Insertion memperluas pilihan posisi dan tetap memakai penugasan greedy. Window yang berasal dari LPT menjamin sedikitnya satu jadwal feasible dan dapat menguntungkan pencarian dengan karakteristik serupa. Peran konfigurasi pencarian, window, dan decoder diuji terpisah di benchmark. Stagnasi pada satu replay menunjukkan batas pencarian pada konfigurasi tersebut.

Profil satu decode insertion EDD pada 100 order menunjukkan 6.542 pemanggilan evaluasi urutan. Fungsi itu memakai sekitar 0,052 dari 0,070 detik CPU yang diprofilkan. Perulangan ini menjadi kandidat utama untuk pengukuran dan percepatan.
