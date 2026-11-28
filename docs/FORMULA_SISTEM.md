# Formula & Rumus dalam Career Intelligence System

Dokumen ini merangkum **semua formula dan rumus perhitungan matematis/deterministik** yang digunakan dalam sistem, lengkap dengan file sumber, baris kode, variabel input/output, dan penjelasannya.

---

## 1. Perhitungan Career Fit Score (Skor Kesesuaian Karier)

> [!IMPORTANT]
> `app/services/career_fit_service.py::compute_career_fit()` adalah **single source of truth** untuk perhitungan kecocokan karier. Tidak ada modul lain yang boleh menghitung ulang secara independen.

**File:** `backend/app/services/career_fit_service.py` (Lines 141–210)  
**Config:** `backend/config/scoring_weights.yaml`

### 1.1 Bobot Skill (Skill Weight)
Setiap skill yang dibutuhkan oleh karier dihitung bobot kepentingannya:

$$W_i = W_{\text{base}} \times M_{\text{conf}}$$

* $W_{\text{base}}$: Bobot dasar dari tipe skill (`evidence_class`):
  * `core_weight = 1.0` jika `evidence_class == "CORE"`
  * `supporting_weight = 0.5` jika pendukung/supporting
* $M_{\text{conf}}$: Multiplier keyakinan kurasi KB (`kb_confidence`):
  * `high = 1.0`
  * `medium = 0.85`
  * `low = 0.7` (jika tidak diketahui, default 1.0)

Rentang $W_i$: `[0.35, 1.0]`

---

### 1.2 Kontribusi Skill (Skill Contribution)
Dihitung berdasarkan kecocokan skill pengguna dengan kebutuhan karier:

1. **Missing Skill** (pengguna tidak memiliki skill ini):
   $$C_i = 0.0$$
2. **Matched — Linked/Evidenced** (pengguna memiliki skill dan diverifikasi bukti/portofolio):
   $$C_i^{\text{base}} = W_i \times 1.0$$
3. **Matched — Claimed Only** (pengguna mengklaim skill, belum ada bukti terverifikasi):
   $$C_i^{\text{base}} = W_i \times M_{\text{claim}}$$
   * $M_{\text{claim}} = \text{claim\_only\_multiplier} = 0.5$

#### Modifier Profisiensi (Self-Reported Proficiency Bonus):
Jika pengguna mencantumkan profisiensi (bukan kosong/unspecified/none):

$$C_i = \min\left(C_i^{\text{base}} \times (1 + P_{\text{mod}}),\; W_i\right)$$

* $P_{\text{mod}} = \text{proficiency\_modifier} = 0.1$
* Fungsi $\min(\dots, W_i)$ memastikan nilai kontribusi tidak akan pernah melebihi bobot penuh skill ($W_i$).

---

### 1.3 Total Fit Score

$$\text{fit\_score} = \text{clamp}\left(\frac{\sum_{i=1}^{N} C_i}{\sum_{i=1}^{N} W_i},\; 0.0,\; 1.0\right)$$

* $N$: Total skill yang dibutuhkan oleh karier terkait.
* Jika total bobot $\sum W_i = 0$, maka $\text{fit\_score} = 0.0$.
* Output: Nilai desimal dalam rentang `[0.0, 1.0]`.

---

## 2. Pemeringkatan Karier (Career Ranking)

**File:** `backend/app/agents/career_recommendation_agent.py` (Line 199)

Diurutkan secara deterministik dengan kunci:
$$\text{Sort Key} = (-\text{fit\_score},\; \text{career\_id})$$
* Prioritas 1: `fit_score` terbesar (descending).
* Prioritas 2: `career_id` (ascending/alfabetis) sebagai *deterministic tie-break* jika skor sama.

---

## 3. Normalisasi Skill (Skill Normalizer & Fuzzy Matching)

**File:** `backend/app/agents/skill_normalizer.py`

Pencocokan klaim teks skill user ke katalog kanonikal KB:

1. **Exact Match (Case & Whitespace Insensitive):**
   Jika $\text{norm}(s_{\text{user}}) == \text{norm}(s_{\text{KB}})$, skor $= 1.0$.
2. **Fuzzy Similarity (difflib SequenceMatcher):**
   $$\text{similarity}(a, b) = \frac{2 \times M}{T}$$
   * $M$: Jumlah elemen yang cocok, $T$: Total elemen kedua string.
   * Ambang Batas: $\text{FUZZY\_THRESHOLD} = 0.88$.
   * Syarat Match: $\text{similarity} \ge 0.88$ dan merupakan pemenang unik (selisih skor $> 10^{-6}$ dari peringkat kedua).
3. **Ambiguity Check:**
   Jika dua kandidat sama-sama $\ge 0.88$ dengan selisih $\le 10^{-6}$ namun ID berbeda, status menjadi `ambiguous` (skill_id tidak diisi).

---

## 4. Klasifikasi Kesenjangan Skill (Skill Gap Categories)

**File:** `backend/app/services/skill_gap_service.py`

> [!NOTE]
> Modul ini **tidak membuat rumus perhitungan baru**, melainkan memetakan status langsung dari kalkulator `compute_career_fit()` agar selalu konsisten dengan skor rekomendasi.

| Kategori | Definisi & Logika Deterministik |
|---|---|
| **matched_evidenced** | Skill ada pada profil pengguna dengan `evidence_status == "linked"` |
| **matched_claimed_only** | Skill diklaim pengguna dengan `evidence_status == "none"` |
| **missing** | Skill dibutuhkan karier tapi tidak ada di profil pengguna |
| **unmatched_user_claims** | Klaim pengguna yang tidak dapat dinormalisasi ke KB (`skill_id IS NULL`) |

---

## 5. Metrik Evaluasi Sistem (Evaluation Metrics)

**File:** `backend/app/evaluation/metrics.py`

### 5.1 Ranking & Recommendation
* **Hit@k:**
  $$\text{Hit@k} = \begin{cases} 1.0, & \text{jika } \exists c \in \text{top-}k \text{ dengan rel}(c) \ge 1.0 \\ 0.0, & \text{lainnya} \end{cases}$$
* **Reciprocal Rank (RR / MRR):**
  $$\text{RR} = \frac{1}{\text{rank}_{\text{first relevant}}}$$
* **DCG@k & nDCG@k (Discounted Cumulative Gain):**
  $$\text{DCG@k} = \sum_{i=1}^{k} \frac{2^{\text{rel}_i} - 1}{\log_2(i + 1)}$$
  $$\text{nDCG@k} = \frac{\text{DCG@k}}{\text{IDCG@k}}$$
* **Top-k Overlap (Jaccard Index):**
  $$\text{Jaccard}(A, B) = \frac{|A \cap B|}{|A \cup B|}$$
* **Mean Pairwise Top-k Stability:**
  Rata-rata overlap Jaccard antar seluruh kombinasi pasangan run:
  $$\text{Stability} = \frac{1}{\binom{m}{2}} \sum_{i < j} \text{Jaccard}(R_i, R_j)$$

### 5.2 Klasifikasi & Gap Accuracy
* **Precision, Recall, F1-Score (per status):**
  $$P = \frac{TP}{TP + FP}, \quad R = \frac{TP}{TP + FN}, \quad F_1 = \frac{2 \times P \times R}{P + R}$$
* **Status Macro-F1:** Rata-rata aritmatika $F_1$ dari semua status yang memiliki support di ground truth.
* **Over-Credit Rate:**
  $$\text{Over-Credit Rate} = \frac{|\text{missing yang diprediksi sebagai matched}|}{|\text{total missing di reference}|}$$

### 5.3 Verifikasi, Grounding & Roadmap
* **Detection Recall & Precision (Fault Injection):**
  $$\text{Recall} = \frac{|F_{\text{injected}} \cap F_{\text{reported}}|}{|F_{\text{injected}}|}, \quad \text{Precision} = \frac{|F_{\text{injected}} \cap F_{\text{reported}}|}{|F_{\text{reported}}|}$$
* **False Positive Rate (FPR):**
  $$\text{FPR} = \frac{|F_{\text{clean yang dilaporkan fault}}|}{|F_{\text{total clean}}|}$$
* **Narrative Tolerance Check:**
  $$|\text{persentase teks naratif} - (\text{fit\_score} \times 100)| \le 0.5\%$$
* **Roadmap Coverage:**
  $$\text{Coverage} = \frac{|\text{gap\_expected} \cap \text{roadmap\_skills}|}{|\text{gap\_expected}|}$$
  *(Hanya skill `missing` dan `matched_claimed_only` yang menjadi target roadmap).*
