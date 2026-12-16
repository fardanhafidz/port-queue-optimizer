# Streamlit Dashboard - Port Queue Optimizer

## Isi paket

- `app.py`: dashboard awal yang terintegrasi dengan GA pada `scheduler/ga.py`.
- `requirements-streamlit.txt`: dependensi preprocessing yang sudah dipakai repository ditambah Streamlit dan Plotly.
- `.streamlit/config.toml`: tema teal-hijau dan putih yang selaras dengan PPT.

## Cara memasang pada repository

Salin `app.py`, `requirements-streamlit.txt`, dan folder `.streamlit/` ke root repository `port-queue-optimizer/`.
Jangan mengganti folder `scheduler/`, `synthetic/`, atau `preprocessing/` yang sudah ada.

## Menjalankan di Windows PowerShell

Jalankan perintah dari root repository:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-streamlit.txt
streamlit run app.py
```

Jika virtual environment sudah tersedia dan dependensi repository telah terpasang, cukup:

```powershell
python -m pip install streamlit plotly
streamlit run app.py
```

## Fitur versi awal

1. Overview dataset: jumlah order, pelanggan, armada, horizon, dan preview order.
2. Jalankan GA: memilih Tiny/Baseline, S0/TL1, decoder, parameter GA, seed, dan jumlah run.
3. Hasil optimasi: metrik fitness, independent validation, Gantt chart, convergence chart, tabel run, dan unduhan CSV/JSON.
4. Visualisasi rute: merender GIF menggunakan `scheduler.routes.animate_schedule` yang sudah ada.
5. Perbandingan GA vs DGWO: menampilkan protokol perbandingan; hasil DGWO belum ditampilkan sampai `scheduler/gwo.py` benar-benar tersedia.

## Catatan

- Jalankan Streamlit dari root repository agar path dataset dan aset OSM ter-resolve dengan benar.
- Mulai dari Tiny + S0 + append + 1 run untuk smoke test.
- Untuk Baseline 100, gunakan konfigurasi kecil terlebih dahulu. Insertion decoder lebih lambat daripada append.
- Aplikasi menampilkan output hasil run di session saat ini dan menyediakan tombol unduh. Hasil tidak otomatis ditulis ke folder `results/`.
- Angka pada dashboard berasal dari dataset dan optimasi yang dijalankan, bukan data transaksi aktual TPS.
