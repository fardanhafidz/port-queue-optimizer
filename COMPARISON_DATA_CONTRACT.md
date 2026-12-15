# Kontrak data perbandingan GA vs DGWO

Dashboard membandingkan dua algoritma standalone: GA dan DGWO. Tidak ada data hasil DGWO contoh/fiktif di starter ini.

## CSV hasil eksperimen

Satu baris mewakili satu independent run. Header yang diharapkan:

```csv
algorithm,instance,scenario,decoder,run,seed,unserved_orders,vehicles_used,active_span_min,runtime_sec,fitness_evaluations,feasible
```

Definisi penting:

- `algorithm`: `GA` atau `DGWO`.
- `instance`: `tiny` atau `baseline_100`.
- `scenario`: `S0` atau `TL1`.
- `decoder`: `append` atau `insertion`.
- `runtime_sec`: runtime satu run, bukan total runtime seluruh batch.
- `fitness_evaluations`: jumlah evaluasi fitness dengan definisi yang disepakati dan konsisten antaralgoritma.
- `feasible`: `True` hanya jika jadwal lengkap dan lulus independent validation.

File harus berisi hasil eksperimen nyata. Jangan mengisi angka ilustrasi sebagai hasil.

## Keadilan komparasi

Sebelum membandingkan GA dan DGWO, samakan instance, scenario, decoder, objective, constraint, dan seed berpasangan. Tetapkan evaluation budget yang sebanding; jumlah generasi GA dan iterasi DGWO belum tentu setara. Laporkan runtime dan fitness evaluation secara terpisah.

Jumlah kendaraan adalah objective prioritas pertama. Active span hanya menjadi objective kedua. Karena itu, jangan menyimpulkan algoritma terbaik hanya dari active span apabila jumlah kendaraan berbeda.
