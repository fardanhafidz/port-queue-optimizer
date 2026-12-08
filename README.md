# port-queue-optimizer

Repositori ini berisi implementasi optimasi penjadwalan dan rute truk kontainer (*container truck routing & scheduling*) di Pelabuhan Tanjung Perak, Surabaya menggunakan pendekatan metaheuristik **Genetic Algorithm (GA)** dan **Grey Wolf Optimizer (GWO)** yang dilengkapi dengan antarmuka interaktif berbasis Streamlit.

## Tim Pengembang

| Nama | NRP |
| :--- | :--- |
| Muhammad Fardan Hafidz | 5054251021 |
| Hilal Tsabitul Azmi Arba'i | 5054251008 |
| Firdaus Mangkona | 5054251003 |
| Fauzan Tamma Harish Kunfaza | 5054251035 |
| Rasya Gonawi | 5054251036 |

## Problem

Operasional distribusi kontainer di area Pelabuhan Tanjung Perak sering menghadapi kemacetan *gate*, waktu tunggu bongkar muat yang tidak merata, serta alokasi armada yang kurang efisien akibat rute dan jadwal pengiriman yang masih ditentukan secara statis atau manual.

## Solusi

Permasalahan dimodelkan sebagai variasi *Vehicle Routing Problem* (VRP) dengan fungsi objektif untuk meminimalkan total jarak tempuh, waktu tunggu, dan penalti keterlambatan. Penyelesaian dilakukan dengan membandingkan performa konvergensi dan kualitas solusi antara **Genetic Algorithm (GA)** dan **Grey Wolf Optimizer (GWO)**, lalu memvisualisasikan hasilnya pada dashboard **Streamlit**.

## Referensi Paper

Implementasi pemodelan dan algoritma pada repositori ini merujuk pada studi berikut:

- **Journal of Parallel and Distributed Computing (2023)** — *PII: S0743-7315(23)00136-3*. [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0743731523001363?via%3Dihub)
