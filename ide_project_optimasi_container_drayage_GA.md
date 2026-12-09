# Optimasi Penjadwalan Armada Truk Peti Kemas Menggunakan Genetic Algorithm

## 1. Ringkasan Proyek

Proyek ini mengembangkan sistem optimasi penjadwalan armada truk peti
kemas (*container drayage scheduling*) dengan menggunakan **Genetic
Algorithm (GA)**.

Permasalahan yang diangkat adalah bagaimana menyelesaikan seluruh order
pengiriman peti kemas dengan jumlah kendaraan sesedikit mungkin,
kemudian meminimalkan total waktu aktif kendaraan, dengan tetap memenuhi
batasan waktu pelayanan pelanggan (*hard time windows*) dan batasan
operasional kendaraan.

Lingkungan geografis simulasi dibangun menggunakan data jalan dari
**OpenStreetMap (OSM)** di wilayah Surabaya. Sementara itu, data **Daily
Drayage** digunakan sebagai referensi parameter operasional untuk
membentuk order sintetis. Karena data perjalanan aktual yang
menghubungkan setiap pelanggan tidak tersedia, eksperimen menggunakan
*synthetic dataset* yang dibangkitkan dari parameter dan jaringan jalan
tersebut.

Penelitian ini merupakan penyederhanaan dan adaptasi dari studi Huang et
al. (2024), bukan replikasi persis dari model maupun algoritma pada
paper tersebut.

## 2. Latar Belakang

Operasional pengiriman peti kemas melibatkan sejumlah order yang harus
dilayani oleh armada truk. Setiap order memiliki lokasi pelanggan,
durasi perjalanan, waktu pelayanan, dan batas waktu pelayanan tertentu.

Jika penjadwalan dilakukan tanpa optimasi, kendaraan dapat digunakan
secara berlebihan atau memiliki waktu operasional yang tidak efisien.
Oleh karena itu, dibutuhkan metode yang dapat menentukan urutan
pengerjaan order dan pembagian order ke kendaraan.

Genetic Algorithm dipilih karena dapat mengeksplorasi berbagai kombinasi
urutan order melalui proses evolusi populasi. Kualitas solusi dinilai
menggunakan fungsi fitness yang mempertimbangkan kelayakan jadwal,
jumlah kendaraan, dan total waktu aktif.

## 3. Rumusan Masalah

1.  Bagaimana membangun lingkungan simulasi container drayage
    menggunakan jaringan jalan OpenStreetMap?
2.  Bagaimana membentuk dataset order sintetis berdasarkan parameter
    operasional Daily Drayage?
3.  Bagaimana merepresentasikan urutan order sebagai kromosom Genetic
    Algorithm?
4.  Bagaimana menghasilkan jadwal kendaraan yang memenuhi hard time
    windows dan batasan operasional?
5.  Seberapa baik Genetic Algorithm dalam meminimalkan jumlah kendaraan
    dan total waktu aktif dibandingkan metode baseline atau exact solver
    pada instance kecil?

## 4. Tujuan

-   Membangun jaringan jalan dan lokasi pelanggan simulasi berbasis
    OpenStreetMap.
-   Membentuk data order sintetis dengan parameter operasional yang
    terdokumentasi.
-   Mengimplementasikan Genetic Algorithm untuk optimasi penjadwalan
    armada.
-   Menghasilkan jadwal berupa pembagian order ke kendaraan, urutan
    pelayanan, dan waktu mulai/selesai.
-   Mengevaluasi kualitas solusi, waktu komputasi, dan perilaku
    konvergensi GA.
-   Membandingkan GA dengan Greedy Scheduling dan, jika memungkinkan,
    MILP atau CP-SAT pada instance kecil.

## 5. Ruang Lingkup dan Asumsi Model

Model awal proyek menggunakan asumsi berikut.

1.  **Single depot**: seluruh kendaraan memulai dan mengakhiri
    perjalanan di satu depot.
2.  **Multi-trip**: satu kendaraan dapat mengerjakan beberapa order
    dalam satu shift.
3.  **Fixed round-trip**: satu order merupakan satu perjalanan lengkap
    dari depot ke pelanggan dan kembali ke depot.
4.  **Independent orders**: tidak ada hubungan precedence atau
    ketergantungan kontainer antarorder.
5.  **Hard time windows**: pelayanan pelanggan harus dimulai dalam
    rentang waktu yang diizinkan.
6.  **Homogeneous fleet**: pada model awal, kendaraan diasumsikan
    memiliki karakteristik dan kapasitas yang sama.
7.  **Synthetic demand**: order dibuat secara sintetis karena data
    perjalanan aktual tidak tersedia.
8.  **Deterministic travel time**: waktu perjalanan dianggap tetap
    selama satu eksperimen, sesuai matriks waktu tempuh yang dibentuk
    dari jaringan jalan dan asumsi kecepatan.
9.  **No truck appointment system**: model tidak mengoptimalkan
    pemesanan slot waktu terminal.
10. **No empty-container allocation**: perpindahan dan alokasi kontainer
    kosong tidak dimodelkan secara terpisah.

Asumsi tersebut perlu dituliskan secara eksplisit dalam laporan agar
batas kemampuan model jelas.

## 6. Dataset dan Sumber Data

### 6.1 OpenStreetMap

OpenStreetMap digunakan untuk membentuk lingkungan geografis simulasi,
terutama jaringan jalan dan lokasi kandidat pelanggan.

Alur pemrosesan geografis:

1.  Mengambil jaringan jalan pada wilayah studi.
2.  Mengidentifikasi kandidat lokasi pelanggan berdasarkan kategori
    bangunan atau POI yang relevan, misalnya warehouse dan industrial
    building.
3.  Melakukan *graph snapping*, yaitu memetakan koordinat depot dan
    pelanggan ke node terdekat pada jaringan jalan.
4.  Menghitung lintasan dan jarak terpendek menggunakan algoritma
    Dijkstra.
5.  Mengestimasi waktu perjalanan berdasarkan panjang ruas jalan dan
    asumsi kecepatan.
6.  Menyimpan koordinat asli, node hasil snapping, jarak, waktu
    perjalanan, serta hasil visualisasi.

**Catatan:** lokasi kandidat yang diekstrak dari OSM bukan otomatis
pelanggan aktual. Lokasi tersebut merupakan kandidat lokasi dalam
simulasi. Jumlah kandidat harus berasal dari hasil ekstraksi dan proses
penyaringan yang benar-benar dilakukan, bukan angka asumsi yang tidak
terdokumentasi.

### 6.2 Daily Drayage

Dataset Daily Drayage digunakan sebagai **referensi parameter
operasional**, bukan sebagai sumber rute aktual antar pelanggan apabila
data perjalanan tersebut memang tidak tersedia.

Parameter yang dapat dipelajari dari dataset harus diperiksa terlebih
dahulu berdasarkan kolom dan dokumentasi yang benar-benar tersedia.
Contohnya dapat mencakup distribusi durasi layanan, waktu operasional,
atau parameter order apabila kolom tersebut tersedia.

Jangan mengasumsikan suatu parameter ada di dalam dataset sebelum
memeriksa struktur datanya.

### 6.3 Synthetic Order Dataset

Order sintetis dibentuk dengan menggabungkan:

-   lokasi depot dan pelanggan dari lingkungan OSM;
-   matriks jarak dan waktu perjalanan hasil pemrosesan jaringan jalan;
-   parameter operasional yang dirujuk dari Daily Drayage;
-   aturan pembangkitan time windows dan karakteristik order yang
    ditetapkan dalam eksperimen.

Setiap order setidaknya perlu memiliki atribut yang didefinisikan secara
konsisten, seperti:

  -----------------------------------------------------------------------
  Atribut                             Deskripsi
  ----------------------------------- -----------------------------------
  `order_id`                          Identitas unik order

  `customer_id`                       Identitas lokasi pelanggan

  `customer_node`                     Node jaringan hasil snapping

  `travel_time_out`                   Estimasi waktu depot ke pelanggan

  `travel_time_return`                Estimasi waktu pelanggan ke depot

  `travel_distance_out`               Jarak perjalanan pergi

  `travel_distance_return`            Jarak perjalanan pulang

  `service_time`                      Durasi pelayanan di pelanggan

  `earliest_start`                    Waktu paling awal pelayanan boleh
                                      dimulai

  `latest_start`                      Waktu paling akhir pelayanan boleh
                                      dimulai

  `loading_time`                      Waktu penanganan di depot jika
                                      dimodelkan

  `return_handling_time`              Waktu penanganan setelah kembali
                                      jika dimodelkan
  -----------------------------------------------------------------------

Kolom yang tidak digunakan atau tidak tersedia dapat dihilangkan.
Definisi satuan waktu, zona waktu, dan cara pembangkitan setiap kolom
harus dicatat.

## 7. Formulasi Permasalahan

### 7.1 Notasi

-   (i): indeks order.
-   (k): indeks kendaraan.
-   (K): jumlah kendaraan yang tersedia.
-   (S_k): waktu mulai aktivitas kendaraan (k).
-   (C_k): waktu selesai aktivitas kendaraan (k).
-   (y_k): bernilai 1 jika kendaraan (k) digunakan, dan 0 jika tidak.
-   (U): jumlah order yang tidak terlayani.
-   (V): jumlah pelanggaran batasan.

### 7.2 Durasi Satu Order

Untuk order (i), durasi round-trip dapat dihitung sebagai:

\[ p_i = l_i + t\_{0i} + s_i + t\_{i0} + r_i \]

Keterangan:

-   (l_i): loading time di depot;
-   (t\_{0i}): waktu perjalanan depot ke pelanggan;
-   (s_i): service/unloading time;
-   (t\_{i0}): waktu perjalanan pelanggan kembali ke depot;
-   (r_i): return handling time di depot.

Komponen yang tidak dimodelkan dapat ditetapkan nol atau dikeluarkan,
tetapi keputusan tersebut harus konsisten di seluruh eksperimen.

### 7.3 Objective Function

Project menggunakan optimasi bertingkat (*lexicographic optimization*).

**Prioritas pertama: minimisasi jumlah kendaraan**

\[ `\min `{=tex}F_1 = `\sum`{=tex}\_{k=1}\^{K} y_k \]

**Prioritas kedua: minimisasi total waktu aktif kendaraan**

\[ `\min `{=tex}F_2 = `\sum`{=tex}\_{k:y_k=1}(C_k-S_k) \]

Objective kedua baru digunakan sebagai pembeda ketika solusi memiliki
tingkat kelayakan dan jumlah kendaraan yang sama.

### 7.4 Constraint Utama

Model perlu memastikan:

1.  Setiap order dilayani tepat satu kali, kecuali eksperimen secara
    eksplisit mengizinkan order tidak terlayani.
2.  Satu kendaraan tidak dapat mengerjakan dua order secara bersamaan.
3.  Order berikutnya pada kendaraan hanya dapat dimulai setelah order
    sebelumnya selesai dan kendaraan kembali ke depot.
4.  Waktu mulai pelayanan pelanggan berada dalam hard time window.
5.  Seluruh aktivitas kendaraan berada dalam batas shift.
6.  Jumlah kendaraan yang digunakan tidak melebihi armada tersedia.
7.  Jadwal memenuhi batasan waktu dan operasional lain yang ditetapkan.

**Penting:** definisi time window harus konsisten. Jika `earliest_start`
dan `latest_start` membatasi waktu mulai pelayanan di pelanggan, maka
waktu kedatangan dihitung dari waktu keberangkatan depot ditambah waktu
perjalanan pergi. Jika yang dibatasi adalah waktu kedatangan atau waktu
selesai pelayanan, formulasi constraint harus disesuaikan.

## 8. Metode Optimasi: Genetic Algorithm

Genetic Algorithm diimplementasikan dari awal (*from scratch*)
menggunakan Python dan NumPy agar setiap tahap algoritma dapat
dijelaskan serta diuji.

### 8.1 Representasi Kromosom

Menggunakan **Permutation Encoding**. Setiap gen merepresentasikan satu
order, sedangkan kromosom menyatakan urutan prioritas pengerjaan order.

Contoh untuk delapan order:

``` text
[3, 1, 5, 2, 8, 4, 6, 7]
```

Setiap order harus muncul tepat satu kali. Kromosom belum secara
langsung menentukan kendaraan; pembagian kendaraan dilakukan oleh
decoder.

### 8.2 Inisialisasi Populasi

Populasi awal dibentuk dari sejumlah permutasi acak seluruh order.
Ukuran populasi menjadi salah satu parameter eksperimen.

### 8.3 Schedule Decoder

Decoder mengubah kromosom menjadi jadwal kendaraan konkret.

Proses yang direncanakan:

1.  Membaca order sesuai urutan kromosom.
2.  Menguji apakah order dapat dimasukkan ke salah satu kendaraan yang
    sudah digunakan.
3.  Memeriksa waktu kendaraan tersedia, durasi round-trip, time window,
    dan batas shift.
4.  Jika memungkinkan, memasukkan order ke kendaraan tersebut.
5.  Jika tidak ada kendaraan yang feasible, mencoba membuka kendaraan
    baru selama armada masih tersedia.
6.  Mencatat waktu mulai, waktu selesai, kendaraan yang ditugaskan, dan
    order yang tidak dapat dijadwalkan.

Aturan pemilihan kendaraan harus ditentukan secara eksplisit, misalnya
memilih kendaraan feasible dengan waktu penyelesaian paling awal. Aturan
decoder yang sama digunakan untuk mengevaluasi seluruh kromosom.

### 8.4 Fitness Evaluation

Fitness menggunakan tuple yang diminimalkan secara berurutan:

\[ F(x)=(U,V,F_1,F_2) \]

-   (U): jumlah order yang tidak terlayani;
-   (V): jumlah pelanggaran constraint;
-   (F_1): jumlah kendaraan digunakan;
-   (F_2): total waktu aktif kendaraan.

Urutan prioritas:

1.  Meminimalkan order yang tidak terlayani.
2.  Meminimalkan pelanggaran constraint.
3.  Meminimalkan jumlah kendaraan.
4.  Meminimalkan total waktu aktif.

Jika seluruh order wajib dilayani dan seluruh solusi yang dievaluasi
harus feasible, decoder sebaiknya menghasilkan solusi feasible atau
menandai solusi infeasible secara eksplisit. Jangan membiarkan solusi
dengan order tidak terlayani dianggap lebih baik hanya karena
menggunakan lebih sedikit truk.

### 8.5 Selection

Menggunakan **Tournament Selection**. Beberapa individu dipilih secara
acak, kemudian individu dengan fitness terbaik menjadi parent.

### 8.6 Crossover

Menggunakan **Order Crossover (OX)** karena kromosom berbentuk
permutasi. Operator ini mempertahankan setiap order tepat satu kali pada
offspring.

### 8.7 Mutation

Menggunakan **Swap Mutation**, yaitu menukar posisi dua gen secara acak.
Operator ini mengubah urutan prioritas tanpa menghilangkan atau
menggandakan order.

### 8.8 Elitism

Sejumlah individu terbaik dari generasi sebelumnya dipertahankan ke
generasi berikutnya agar solusi terbaik yang telah ditemukan tidak
hilang.

### 8.9 Stopping Criteria

Eksperimen dapat dihentikan ketika:

-   jumlah generasi maksimum tercapai; atau
-   tidak ada peningkatan fitness selama sejumlah generasi tertentu.

Kriteria penghentian dan nilai parameternya harus dicatat.

## 9. Parameter Eksperimen Awal

Berikut konfigurasi awal untuk diuji, bukan parameter optimal yang telah
terbukti.

  Parameter                      Nilai awal
  ----------------------- -----------------
  Population size                       100
  Maximum generations                   200
  Tournament size                         3
  Crossover                 Order Crossover
  Crossover probability                 0.9
  Mutation                    Swap Mutation
  Mutation probability                  0.1
  Elitism                        2 individu
  Independent runs                       30

Lakukan pengujian sensitivitas terhadap ukuran populasi, probabilitas
crossover, probabilitas mutation, dan jumlah generasi.

## 10. Baseline dan Evaluasi

GA perlu dibandingkan dengan metode lain untuk mengetahui apakah
optimasi memberikan peningkatan.

### 10.1 Greedy Scheduling

Greedy digunakan sebagai baseline. Metode ini membangun jadwal
menggunakan aturan heuristik yang ditentukan, misalnya memilih order
feasible berdasarkan waktu mulai paling awal atau aturan prioritas lain.

Aturan Greedy harus didefinisikan dan didokumentasikan agar perbandingan
adil.

### 10.2 Exact Solver

Jika memungkinkan, gunakan MILP atau OR-Tools CP-SAT pada instance kecil
untuk memperoleh solusi optimal atau batas pembanding. Exact solver
tidak harus dijalankan pada seluruh dataset besar.

### 10.3 Metrik Evaluasi

  -----------------------------------------------------------------------
  Metrik                              Tujuan
  ----------------------------------- -----------------------------------
  Number of vehicles                  Mengukur jumlah kendaraan yang
                                      dibutuhkan

  Total active time                   Mengukur total waktu aktif armada

  Unserved orders                     Memeriksa order yang tidak
                                      terlayani

  Constraint violations               Memeriksa kelayakan jadwal

  Runtime                             Mengukur waktu komputasi

  Convergence curve                   Mengamati perubahan fitness per
                                      generasi

  Optimality gap                      Membandingkan solusi GA dengan
                                      solusi optimal/batas bawah jika
                                      tersedia

  Mean dan standard deviation         Mengukur kestabilan hasil dari
                                      beberapa run
  -----------------------------------------------------------------------

Untuk eksperimen GA, lakukan beberapa run independen dengan seed
berbeda. Laporkan hasil terbaik, rata-rata, dan standar deviasi, bukan
hanya satu hasil terbaik.

## 11. Visualisasi dan Output Sistem

Output yang diharapkan:

1.  Peta jaringan jalan OSM.
2.  Peta lokasi depot dan kandidat pelanggan.
3.  Visualisasi hasil graph snapping.
4.  Visualisasi rute round-trip setiap order.
5.  Tabel synthetic order dataset.
6.  Jadwal pembagian order ke setiap kendaraan.
7.  Timeline/Gantt chart jadwal kendaraan.
8.  Grafik konvergensi Genetic Algorithm.
9.  Perbandingan GA, Greedy, dan exact solver pada instance kecil.
10. Ringkasan jumlah kendaraan, total waktu aktif, runtime, dan
    kelayakan solusi.

Contoh struktur hasil jadwal:

  Vehicle   Urutan order   Start   Finish
  --------- -------------- ------- --------
  Truck 1   O3 → O1 → O5   08:00   14:30
  Truck 2   O2 → O4        08:30   13:00

Angka di atas hanya ilustrasi format output, bukan hasil eksperimen.

## 12. Alur Kerja Proyek

``` mermaid
flowchart TD
    A[Mulai] --> B[Pengumpulan Data]
    B --> C[Ekstraksi Road Network OSM]
    B --> D[Analisis Dataset Daily Drayage]
    C --> E[Ekstraksi Kandidat Pelanggan]
    E --> F[Graph Snapping]
    F --> G[Shortest Path dan Matriks Jarak/Waktu]
    D --> H[Penentuan Parameter Operasional]
    G --> I[Generator Synthetic Orders]
    H --> I
    I --> J[Formulasi Model dan Constraints]
    J --> K[Inisialisasi Populasi GA]
    K --> L[Greedy Schedule Decoder]
    L --> M[Fitness Evaluation]
    M --> N{Stopping Criteria?}
    N -- Belum --> O[Selection]
    O --> P[Order Crossover]
    P --> Q[Swap Mutation]
    Q --> R[Elitism]
    R --> L
    N -- Ya --> S[Best Schedule]
    S --> T[Evaluasi Baseline dan Exact Solver]
    T --> U[Visualisasi dan Analisis]
    U --> V[Selesai]
```

## 13. Referensi Utama dan Posisi Penelitian

**Referensi utama:**

Huang et al. (2024). *Container drayage problem integrated with truck
appointment system and separation mode*. Computers & Industrial
Engineering, 193, 110307.

DOI: https://doi.org/10.1016/j.cie.2024.110307

### Hubungan paper dengan project

Paper menjadi referensi untuk konteks container drayage, integrasi
penjadwalan truk, dan penggunaan pendekatan optimasi berbasis Genetic
Algorithm.

Project ini mengadaptasi konteks permasalahan tersebut dengan ruang
lingkup yang lebih sederhana:

  -----------------------------------------------------------------------
  Aspek                   Paper                   Project
  ----------------------- ----------------------- -----------------------
  Problem                 Integrated container    Simplified multi-trip
                          drayage                 drayage scheduling

  Depot                   Struktur depot pada     Single depot
                          model paper             

  Pekerjaan               Beberapa jenis task     Independent round-trip
                          kontainer               orders

  Separation mode         Dimodelkan              Tidak dimodelkan

  Truck appointment       Dimodelkan              Tidak dimodelkan
  system                                          

  Empty container         Dimodelkan              Tidak dimodelkan
  allocation                                      

  Task precedence         Ada                     Tidak ada

  Geografi                Hypothetical network    OpenStreetMap Surabaya

  Demand                  Instance eksperimen     Synthetic orders
                          paper                   

  Objective               Total truck operating   Jumlah kendaraan, lalu
                          time                    total waktu aktif

  Optimasi                Improved Genetic        Genetic Algorithm
                          Algorithm               dengan decoder dan
                                                  operator yang dirancang
                                                  untuk model ini
  -----------------------------------------------------------------------

**Penting:** tabel ini merupakan ringkasan konseptual perbedaan
berdasarkan informasi paper yang telah ditinjau. Detail operator GA
paper asli perlu diverifikasi dari full text sebelum menyatakan bahwa
operator tertentu identik atau berbeda.

### Kontribusi yang ingin ditunjukkan

1.  Pipeline pembentukan lingkungan simulasi berbasis OpenStreetMap.
2.  Pembentukan synthetic order dengan parameter operasional yang
    transparan.
3.  Integrasi permutation-based Genetic Algorithm dengan schedule
    decoder.
4.  Optimasi bertingkat jumlah kendaraan dan total waktu aktif.
5.  Evaluasi eksperimental terhadap baseline dan exact solver pada
    instance kecil.

## 14. Batasan dan Risiko Penelitian

-   Dataset sintetis tidak mewakili seluruh variasi operasi drayage
    nyata.
-   Hasil sangat bergantung pada aturan pembangkitan order dan asumsi
    kecepatan perjalanan.
-   Estimasi waktu OSM bukan data GPS atau waktu tempuh aktual.
-   Asumsi fixed round-trip mengabaikan kemungkinan penggabungan
    pekerjaan kontainer.
-   Greedy decoder dapat memengaruhi ruang solusi yang dapat dijangkau
    GA.
-   GA tidak menjamin memperoleh optimum global.
-   Perbandingan dengan paper tidak boleh dilakukan langsung menggunakan
    angka hasil karena dataset, model, dan objective berbeda.

## 15. Kesimpulan

Project ini bertujuan membangun dan menguji Genetic Algorithm untuk
menyelesaikan masalah penjadwalan multi-trip armada truk peti kemas pada
lingkungan simulasi berbasis OpenStreetMap. Daily Drayage digunakan
sebagai referensi parameter operasional, sedangkan order dibangkitkan
secara sintetis.

GA menggunakan permutation encoding, greedy schedule decoder,
lexicographic fitness, tournament selection, Order Crossover, swap
mutation, dan elitism. Fokus optimasi adalah meminimalkan jumlah
kendaraan yang digunakan, kemudian meminimalkan total waktu aktif
kendaraan, dengan seluruh order harus terlayani dan seluruh constraints
dipenuhi.

Hasil akhir bukan hanya kromosom terbaik, melainkan jadwal kendaraan
yang dapat diperiksa: kendaraan mana yang mengerjakan setiap order,
urutan pengerjaan, waktu pelayanan, waktu kembali ke depot, serta metrik
evaluasi performanya.
