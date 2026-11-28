# EXPERIMENT DESIGN FREEZE v1.0
## Evaluasi Hybrid Verification Multi-Agent System

**Status:** Design Approved  
**Versi:** 1.0  
**Tahap:** Pra-implementasi eksperimen  
**Ruang lingkup:** B0, B2, B3, F dan perbandingan C1, C2, C3

---

## 1. Tujuan Design Freeze

Dokumen ini menetapkan rancangan eksperimen yang menjadi acuan implementasi dan evaluasi Hybrid Verification Multi-Agent System.

Tujuannya adalah memastikan bahwa:

1. Setiap konfigurasi eksperimen memiliki definisi dan batasan yang jelas.
2. Perbandingan antar-konfigurasi dilakukan secara konsisten dan dapat direproduksi.
3. Setiap konfigurasi hanya berbeda pada aspek yang memang ingin dievaluasi.
4. Evaluasi menggunakan data, metrik, dan prosedur yang telah ditentukan.
5. Tidak ada perubahan terhadap arsitektur, taxonomy, atau mekanisme penilaian utama tanpa persetujuan eksplisit.

**Persetujuan terhadap dokumen ini berarti menyetujui desain eksperimen berikut, bukan menyetujui perubahan implementasi tertentu.**

## 2. Prinsip dan Batasan yang Dibekukan

Ketentuan berikut berlaku untuk seluruh implementasi eksperimen:

| Komponen | Ketentuan |
|---|---|
| Jumlah career | Tetap 10 career IT yang telah ditentukan |
| Occupational Knowledge Base | Menggunakan OKB yang telah tersedia dan dibekukan untuk eksperimen |
| Canonical skills | Tidak menambah atau mengubah taxonomy |
| Career requirements | Tidak mengubah relasi career–skill |
| Scoring weights | Tidak mengubah bobot atau formula |
| Skill-gap categories | Tetap menggunakan empat kategori yang sudah ada |
| Agent responsibilities | Tidak mengubah pembagian tanggung jawab agent |
| Semantic matching / embeddings | Tidak ditambahkan sebagai konfigurasi eksperimen |
| External knowledge sources | Tidak menambahkan sumber baru selama eksperimen |
| CV input | Menggunakan teks yang diekstrak dari CV; tidak melakukan crawling tautan eksternal |
| Soft skills | Di luar ruang lingkup evaluasi |

Empat kategori skill-gap yang digunakan:

- `matched_evidenced`
- `matched_claimed_only`
- `missing`
- `unmatched_user_claims`

Semua konfigurasi yang menghasilkan skill-gap harus mengikuti kontrak keluaran yang sesuai dengan kategori tersebut. Jika suatu konfigurasi tidak dapat menghasilkan kategori secara setara, keterbatasan itu harus dicatat dan tidak boleh disamarkan sebagai hasil yang setara.

## 3. Definisi Konfigurasi Eksperimen

### 3.1 B0 — LLM-Only Baseline

**Tujuan:** Menjadi baseline untuk mengukur kemampuan LLM tanpa dukungan Occupational Knowledge Base dan mekanisme penilaian deterministik.

Karakteristik:

- LLM melakukan analisis CV dan menghasilkan rekomendasi berdasarkan instruksi prompt.
- Tidak menggunakan OKB sebagai sumber pengetahuan.
- Tidak menggunakan deterministic career matching atau scoring engine.
- Tidak menggunakan Verification Agent.
- Tidak menggunakan mekanisme revision loop.

Batasan:

- B0 tidak boleh menerima data career–skill dari OKB.
- B0 tidak boleh menerima canonical skill catalog atau bobot scoring yang dapat membocorkan informasi OKB.
- Kontrak output harus ditetapkan agar hasilnya dapat diproses oleh evaluator tanpa mengubah substansi prediksi.

B0 merupakan baseline LLM-only, bukan implementasi alternatif dari pipeline produksi.

### 3.2 B2 — LLM + OKB Relations

**Tujuan:** Mengevaluasi pendekatan pencocokan dan penilaian berbasis LLM dengan dukungan informasi relasi dalam OKB.

Karakteristik:

- LLM menerima informasi seluruh 10 career beserta relasi Career–Skill dari OKB.
- LLM melakukan pencocokan, pemeringkatan career, dan klasifikasi skill-gap.
- Tidak menggunakan deterministic career scoring sebagai pengambil keputusan.
- Tidak menggunakan Verification Agent.
- Tidak menggunakan revision loop.

Ketentuan input:

LLM harus memperoleh informasi yang diperlukan untuk melakukan penilaian, termasuk:

- Career dan skill requirements.
- `skill_id`.
- `evidence_class`.
- `confidence`.
- User skill `skill_id`.
- `evidence_status`.
- `proficiency`.

Batasan:

- B2 bukan semantic matching atau embedding-based matching.
- B2 tidak boleh menggunakan deterministic scoring engine untuk menentukan hasil.
- Informasi OKB yang diterima harus konsisten dengan versi OKB yang digunakan konfigurasi lain.

### 3.3 B3 — Deterministic Pipeline Without Verification

**Tujuan:** Mengukur kontribusi Verification Agent dan mekanisme revisi melalui perbandingan dengan konfigurasi F.

Karakteristik:

- Menggunakan deterministic career matching dan scoring.
- Menggunakan skill-gap classification yang sudah tersedia.
- Menggunakan mekanisme pembentukan learning roadmap yang sudah tersedia.
- Tidak menjalankan Verification Agent.
- Tidak menjalankan verification-based revision loop.

Batasan:

- Formula scoring, bobot, dan aturan klasifikasi tidak berubah.
- Tidak boleh ada pemeriksaan atau revisi yang secara fungsional menggantikan Verification Agent.
- Keluaran B3 tetap harus memenuhi kontrak data yang dibutuhkan evaluator.

### 3.4 F — Full Hybrid Verification Multi-Agent System

**Tujuan:** Mengevaluasi sistem lengkap yang menjadi rancangan utama penelitian.

Karakteristik:

- Menggunakan keseluruhan pipeline produksi.
- Menggunakan OKB.
- Menggunakan deterministic career matching dan scoring.
- Menggunakan skill-gap classification.
- Menggunakan learning roadmap generation.
- Menggunakan Verification Agent.
- Menggunakan mekanisme bounded revision sesuai implementasi yang telah dirancang.

F merupakan konfigurasi sistem lengkap dan menjadi representasi implementasi utama yang dievaluasi.

## 4. Definisi Perbandingan Eksperimen

Tiga perbandingan berikut menjadi perbandingan utama.

| ID | Perbandingan | Aspek yang dievaluasi | Interpretasi |
|---|---|---|---|
| C1 | F vs B0 | Sistem hybrid lengkap dibandingkan baseline LLM-only | Perbedaan kinerja antara pendekatan sistem lengkap dan LLM tanpa OKB maupun mekanisme deterministik |
| C2 | F vs B3 | Sistem lengkap dibandingkan deterministic pipeline tanpa verification | Kontribusi Verification Agent dan mekanisme revision loop |
| C3 | B2 vs B3 | LLM dengan relasi OKB dibandingkan deterministic pipeline | Perbedaan pendekatan pengambilan keputusan berbasis LLM dan deterministic scoring |

### Catatan interpretasi

- **C1** mengukur perbedaan dua pendekatan sistem secara keseluruhan. Hasilnya tidak dapat digunakan untuk mengisolasi kontribusi satu komponen tertentu.
- **C2** merupakan perbandingan ablation utama untuk mengukur kontribusi Verification Agent dan revision mechanism.
- **C3** membandingkan dua pendekatan penilaian yang berbeda. Perbandingan ini bukan ablation satu komponen karena mekanisme pengambilan keputusannya juga berbeda.
- F vs B2 dapat dilaporkan sebagai perbandingan tambahan apabila diperlukan, tetapi bukan perbandingan utama yang telah ditetapkan.

Tidak boleh menyimpulkan bahwa suatu agent secara individual menyebabkan peningkatan tertentu hanya berdasarkan C1 atau C3.

## 5. Protokol Kesetaraan Eksperimen

Untuk menjaga fairness dan reproducibility, ketentuan berikut dibekukan.

### 5.1 Input yang sama

Setiap konfigurasi harus menerima CV atau profile bundle yang sama untuk satu kasus eksperimen.

Jika proses ekstraksi CV dilakukan satu kali dan menghasilkan profile bundle, profile bundle tersebut harus dibekukan dan digunakan bersama oleh seluruh konfigurasi pada kasus yang sama.

Dengan demikian, perbedaan hasil tidak tercampur dengan perbedaan proses ekstraksi atau interpretasi input.

### 5.2 Tidak ada label leakage

Label career dari dataset evaluasi:

- Hanya digunakan oleh evaluator.
- Tidak boleh diberikan kepada agent.
- Tidak boleh dimasukkan ke prompt.
- Tidak boleh digunakan untuk memengaruhi profile bundle atau proses rekomendasi.

Label harus disimpan sebagai metadata evaluasi yang terpisah dari input sistem.

### 5.3 Versi OKB yang konsisten

B2, B3, dan F harus menggunakan snapshot OKB yang sama.

Versi OKB, jumlah entitas, jumlah relasi, dan fingerprint snapshot harus dicatat dalam manifest eksperimen.

B0 tidak menggunakan data OKB.

### 5.4 Konfigurasi model dan prompt

Setiap run harus mencatat:

- Nama dan versi model.
- Model identifier yang benar-benar digunakan.
- Prompt version atau prompt hash.
- Temperature, top-p, top-k, seed, dan parameter lain yang tersedia.
- Versi kode.
- Versi OKB jika digunakan.
- Timestamp dan identitas run.

Parameter yang tidak didukung oleh provider atau model harus dicatat sebagai tidak tersedia, bukan diasumsikan telah diterapkan.

### 5.5 Pengulangan eksperimen

Eksperimen yang melibatkan LLM perlu mendukung pengulangan run.

Jumlah pengulangan dan kebijakan penanganan kegagalan harus ditentukan sebelum eksperimen formal dimulai. Setiap pengulangan harus memiliki identitas run yang berbeda dan tetap dapat ditelusuri ke kasus CV serta konfigurasi asalnya.

## 6. Dataset dan Ground Truth

Dataset CV dengan label kategori career dari penyedia dataset dapat digunakan sebagai referensi evaluasi rekomendasi career setelah melalui audit.

Sebelum digunakan secara formal, perlu diverifikasi:

1. Identitas dan sumber dataset.
2. Metode pemberian label oleh penyedia.
3. Distribusi label dan jumlah CV per kategori.
4. Kesesuaian kategori dataset dengan 10 career dalam OKB.
5. Kualitas ekstraksi teks CV.
6. Duplikasi dan potensi kemiripan antar-CV.
7. Potensi data leakage.

Label dari penyedia dataset harus disebut sebagai **label referensi penyedia dataset** sampai validitas dan kesesuaiannya dengan taxonomy penelitian selesai diverifikasi.

Label tunggal pada setiap CV tidak otomatis membuktikan bahwa career lain tidak relevan. Karena itu, hasil evaluasi harus diinterpretasikan sebagai kesesuaian rekomendasi terhadap label referensi, bukan ukuran mutlak kesesuaian kandidat terhadap seluruh career yang mungkin.

Label dataset ini hanya mendukung evaluasi career recommendation. Label tersebut tidak dapat digunakan sebagai ground truth untuk:

- Skill extraction.
- Skill normalization.
- Skill-gap classification.
- Learning roadmap quality.
- Verification Agent.

Evaluasi komponen-komponen tersebut membutuhkan anotasi atau validasi independen yang sesuai.

## 7. Metrik Evaluasi

Metrik dipilih berdasarkan keluaran dan tujuan setiap komponen.

### 7.1 Career Recommendation

Metrik yang digunakan:

- Hit@1.
- Hit@3.
- Mean Reciprocal Rank (MRR).
- nDCG@3, dengan relevansi biner jika hanya tersedia satu label referensi.
- Tie@3 dan stability jika prosedur pengukurannya telah ditetapkan.

Metrik ini mengukur kesesuaian hasil rekomendasi terhadap label referensi dataset.

### 7.2 Skill-Gap Analysis

Metrik yang direncanakan:

- Precision, Recall, dan F1-score per kategori.
- Macro-F1.
- Accuracy.
- Set-based metrics.
- Over-credit rate.
- Unmatched-claim recall.

Pengukuran formal memerlukan anotasi referensi independen yang mencakup skill dan statusnya. Dataset berlabel career saja tidak cukup.

### 7.3 Verification Agent

Metrik yang direncanakan:

- Verification outcome.
- Revision rate.
- Fault detection precision, recall, dan F1-score jika tersedia fault labels yang sesuai.

Untuk B3 dan konfigurasi tanpa verifier, metrik deteksi verifier harus dilaporkan sebagai **N/A**, bukan diberi nilai nol. Tidak adanya verifier bukan berarti verifier gagal mendeteksi fault.

### 7.4 Traceability

Metrik yang direncanakan:

- Traceability level 1–3.
- Evidence lineage.
- Gap lineage.

Pengukuran harus mengacu pada definisi operasional dan struktur bukti yang ditetapkan sebelum eksperimen formal.

### 7.5 Learning Roadmap

Metrik yang direncanakan:

- Roadmap coverage.
- Unsupported item rate.
- Grounding.
- Consistency.

Penilaian kualitas roadmap membutuhkan kriteria referensi atau validasi ahli yang telah ditentukan.

### 7.6 Operational Metrics

Jika tersedia dan dapat dicatat secara konsisten:

- Latency.
- Token usage.
- API-call count.
- Failure rate.

Metrik operasional harus berasal dari data run aktual, bukan estimasi.

## 8. Aturan Evaluator dan Adapter

Evaluator harus memisahkan output asli konfigurasi dari representasi yang digunakan untuk menghitung metrik.

Ketentuan:

1. Setiap konfigurasi memiliki kontrak output yang terdokumentasi.
2. Adapter hanya melakukan transformasi yang diperlukan untuk evaluasi.
3. Adapter tidak boleh mengarang informasi yang tidak dihasilkan konfigurasi.
4. Field yang tidak tersedia harus ditandai secara eksplisit.
5. Data evidence count harus mencerminkan jumlah bukti aktual, bukan nilai default yang diasumsikan.
6. Item roadmap yang tidak dapat diproses tidak boleh dihilangkan secara diam-diam.
7. Metrik yang tidak relevan atau tidak tersedia untuk suatu konfigurasi harus dilaporkan sebagai N/A dengan alasan.

Khusus B3, evaluator tidak boleh menganggap ketiadaan output verifier sebagai kegagalan deteksi.

## 9. Statistik dan Pelaporan Hasil

Perbandingan utama dilakukan menggunakan kasus CV yang sama.

Laporan eksperimen harus memuat:

- Jumlah kasus valid dan tidak valid.
- Jumlah run per konfigurasi.
- Hasil metrik per konfigurasi.
- Perbedaan hasil untuk setiap perbandingan utama.
- Variasi hasil antar-run untuk konfigurasi yang menggunakan LLM.
- Kegagalan dan data yang dikeluarkan beserta alasannya.

Jika hasil digunakan untuk menyatakan perbedaan kinerja, gunakan analisis berpasangan dan laporkan ukuran efek serta uji statistik yang sesuai dengan jenis metrik dan struktur data.

Tidak boleh menyimpulkan adanya peningkatan yang signifikan hanya dari selisih nilai rata-rata.

## 10. Experiment Manifest dan Reproducibility

Setiap eksperimen harus menghasilkan manifest yang setidaknya mencatat:

- `experiment_id`
- `run_id`
- `configuration_id` (B0, B2, B3, atau F)
- `comparison_id`, jika relevan
- `case_id`
- Dataset version dan dataset fingerprint
- OKB version dan fingerprint, jika digunakan
- Code version atau Git commit hash
- Model identifier
- Prompt version/hash
- Inference parameters
- Timestamp
- Run status
- Error atau failure reason
- First-pass status, jika berlaku
- Final status
- Revision count
- Latency, token usage, dan API-call count jika tersedia

`configuration_id` merupakan metadata eksperimen, bukan perubahan terhadap taxonomy atau struktur domain OKB.

Manifest eksperimen harus dipisahkan dari schema historis `analysis_log/1.0`, kecuali perubahan schema tersebut disetujui secara terpisah.

## 11. Fault Injection dan Anotasi

Evaluasi Verification Agent memerlukan kasus dengan kondisi atau kesalahan yang diketahui.

Fault injection harus memiliki:

- Jenis fault yang didefinisikan.
- Kondisi awal yang terdokumentasi.
- Expected detection atau expected outcome.
- Identitas kasus.
- Prosedur pengulangan yang konsisten.

Anotasi untuk skill-gap, traceability, dan roadmap harus menggunakan pedoman anotasi yang terdokumentasi dan dapat ditinjau.

Dataset label career tidak boleh digunakan sebagai pengganti anotasi untuk komponen-komponen tersebut.

## 12. Urutan Implementasi Setelah Design Freeze

Implementasi dilakukan secara bertahap:

| Tahap | Aktivitas | Hasil yang diharapkan |
|---|---|---|
| 0 | Mengunci keputusan desain dan kontrak output | Dokumen desain dan kontrak konfigurasi |
| 1 | Membuat workflow/configuration-aware | Pemilihan konfigurasi yang eksplisit |
| 2 | Mengimplementasikan B3 | Deterministic pipeline tanpa verifier |
| 3 | Mengimplementasikan B0 | LLM-only baseline |
| 4 | Mengimplementasikan B2 | LLM + OKB relations |
| 5 | Membuat experiment runner dan manifest | Eksekusi eksperimen terkontrol |
| 6 | Memperbaiki evaluator dan adapter | Evaluasi lintas konfigurasi yang valid |
| 7 | Menyiapkan anotasi dan fault injection | Ground truth untuk komponen non-career |
| 8 | Melengkapi metrik dan analisis statistik | Prosedur evaluasi lengkap |
| 9 | Pilot experiment | Validasi pipeline eksperimen |
| 10 | Formal experiment | Pengumpulan hasil penelitian |

Urutan tersebut merupakan urutan implementasi yang direncanakan, bukan pernyataan bahwa tahap-tahap tersebut sudah selesai.

## 13. Kriteria Kesiapan Eksperimen Formal

Eksperimen formal hanya boleh dimulai apabila:

- [ ] Definisi B0, B2, B3, dan F sudah diterapkan sesuai dokumen.
- [ ] Seluruh konfigurasi dapat dipilih dan dijalankan secara eksplisit.
- [ ] Kontrak input dan output telah diverifikasi.
- [ ] Tidak terjadi label leakage.
- [ ] Seluruh konfigurasi menggunakan kasus input yang sama.
- [ ] Snapshot OKB dan versi kode tercatat.
- [ ] Model serta prompt version tercatat.
- [ ] Experiment runner menghasilkan manifest dan run ID.
- [ ] Adapter tidak menghasilkan informasi sintetis atau menghilangkan data secara diam-diam.
- [ ] Metrik N/A ditangani dengan benar.
- [ ] Dataset career labels telah diaudit.
- [ ] Anotasi skill-gap, traceability, roadmap, dan fault labels tersedia sesuai kebutuhan.
- [ ] Pilot experiment berhasil diverifikasi.
- [ ] Prosedur analisis statistik dan pelaporan telah ditetapkan.

## 14. Keputusan yang Dibekukan

| ID | Keputusan | Status |
|---|---|---|
| D-01 | B2 tetap didefinisikan sebagai LLM + OKB relations | Disetujui |
| D-02 | Perbandingan utama tetap C1, C2, dan C3 | Disetujui |
| D-03 | Metrik verifier untuk konfigurasi tanpa verifier dilaporkan N/A | Disetujui |
| D-04 | `configuration_id` dicatat pada experiment manifest, terpisah dari `analysis_log/1.0` | Disetujui |
| D-05 | First-pass status dicatat untuk mendukung evaluasi verification dan revision | Disetujui |
| D-06 | Evaluasi skill-gap memerlukan anotasi independen; keterbatasan B0 harus dilaporkan | Disetujui |
| D-07 | Klaim kualitas extraction memerlukan metrik extraction tersendiri | Disetujui |
| D-08 | Perbandingan formal menggunakan analisis berpasangan dan ukuran efek yang sesuai | Disetujui |
| D-09 | Model, prompt, inference settings, dan fingerprint OKB harus dicatat | Disetujui |
| D-10 | Evidence count harus merepresentasikan jumlah bukti aktual | Disetujui |

## 15. Batas Perubahan Setelah Design Freeze

Perubahan terhadap hal-hal berikut memerlukan persetujuan eksplisit sebelum diterapkan:

- Definisi atau tujuan B0, B2, B3, dan F.
- Definisi C1, C2, dan C3.
- Jumlah dan identitas career.
- OKB taxonomy dan relasi career–skill.
- Scoring formula dan weights.
- Empat kategori skill-gap.
- Tanggung jawab agent.
- Metrik utama dan definisi operasionalnya.
- Protokol dataset, anotasi, dan ground truth.
- Kriteria interpretasi hasil.

Perbaikan bug implementasi yang tidak mengubah desain eksperimen dapat dilakukan tanpa mengubah Design Freeze, tetapi harus dicatat dalam changelog dan diverifikasi.

---

## Pernyataan Akhir

Design Freeze v1.0 menetapkan B0, B2, B3, dan F sebagai konfigurasi eksperimen serta C1, C2, dan C3 sebagai perbandingan utama.

Dokumen ini menjadi acuan untuk tahap implementasi konfigurasi, experiment runner, evaluator, dan persiapan data evaluasi.

**Tidak ada implementasi atau perubahan source code yang diotorisasi hanya melalui dokumen ini. Implementasi dilakukan setelah tahap desain dinyatakan selesai dan dimulai berdasarkan tugas implementasi yang terpisah.**