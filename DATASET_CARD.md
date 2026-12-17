# Dataset Card — CivicFlow Datasets

## 1. Historical v1 Dataset (`data/grievances_dataset.csv`, `data/dataset_card.json`)
- **Size:** 1,235 deduplicated English records (864 train / 185 val / 186 test)
- **Taxonomy:** `Roads`, `Water Supply`, `Electricity`, `Sanitation`, `Drainage`, `Public Health`, `Others`
- **Provenance:** Curated synthetic academic benchmark aligned to Appendix D of the project report. Not live CPGRAMS data.

## 2. Upgraded v2 Multilingual Dataset (`data/grievances_v2_dataset.csv`, `data/dataset_card_v2.json`)
- **Size & Languages:** Group-labeled dataset across English (`en`), Hindi (`hi`), Marathi (`mr`), and Hinglish (`hinglish`), tagged with `template_family` for zero-leakage group splitting.
- **Challenging Evaluation Suite (`data/challenging_eval_dataset.csv`):** 41 independent edge-case complaints covering spelling typos, very short inputs, negation, ambiguity, multi-issue phrasing, Hindi, Marathi, Hinglish, incomplete info, and out-of-domain queries.

## 3. Operational Demo Dataset (Separate from ML Training/Eval)
- Generated into SQLite (`is_demo=True`) for 90-day Mumbai analytics, SLA escalation, and map visualization (~320 cases). Kept strictly separate from ML training/test partitions.

## 4. Known Limitations
- Synthetic/curated phrasing cannot fully capture the vocabulary diversity of real municipal portals.
- Production deployment requires locally annotated citizen complaints with formal data-governance approval.
