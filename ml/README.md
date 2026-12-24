# CreatorMitra — Machine Learning Engineering Workspace

This directory houses CreatorMitra's hybrid ML research, data validation, feature engineering, model training/evaluation pipelines, and artifact structure.

> **Engineering Guardrail:** Per [`MASTER_ROADMAP.md`](../docs/00-project-management/MASTER_ROADMAP.md) and [`DECISIONS.md`](../docs/03-architecture/DECISIONS.md) (`AD-004`), CreatorMitra v1 relies on rule-based analytics + LLM APIs. Custom ML model training begins only after dataset quality, provenance, licenses, labels, and target variables are validated.

---

## 1. Folder Responsibilities

| Path | Purpose |
| :--- | :--- |
| `data/raw/` | Immutable, read-only source datasets (`instagram_reels/`, `cleaned_reels/`, `influencer_analytics/`, `influencer_database/`). Never edit or overwrite raw files in place. |
| `data/external_api/` | Outputs collected from vetted external sources (`dexfluence/`, `engagement_eda/`). |
| `data/processed/` | Cleaned, normalized, deduplicated datasets ready for experiments (`reels/`, `influencers/`, `engagement/`). |
| `data/synthetic/` | Clearly tagged `synthetic_demo` fixtures for onboarding previews and tests (never mixed into production model training). |
| `data/metadata/` | Schema definitions and metadata files (`data_dictionary.csv`). |
| `ml/notebooks/` | Numbered Jupyter notebooks (`01_data_exploration/` → `05_model_evaluation/`) for interactive EDA, cleaning, visualization, and prototyping. |
| `ml/src/common/` | Reusable Python modules shared across pipelines (`data/loaders.py`, `data/validators.py`, `data/preprocessors.py`, `features/feature_engineering.py`, `evaluation/metrics.py`). Centralized relative paths live in `ml/src/common/__init__.py`. |
| `ml/src/models/` | Independent model packages (`engagement_prediction/`, `creator_segmentation/`, `niche_classification/`), each containing `train.py`, `predict.py`, `evaluate.py`, and `config.yaml`. |
| `ml/artifacts/` | Non-committed outputs from future runs: serialized binaries (`models/`), evaluation JSON/CSV summaries (`metrics/`), and diagnostic plots/reports (`reports/`). |
| `ml/tests/` | Automated unit and validation tests for loaders, validators, feature transforms, and model contracts. |

---

## 2. Hybrid Workflow: Notebooks vs. Python Modules

- **Use Notebooks (`ml/notebooks/*.ipynb`) for:** Exploratory data analysis, missing-value/duplicate inspection, distribution plots, cleaning prototypes, feature hypotheses, and visual model comparison.
- **Use Python Modules (`ml/src/**/*.py`) for:** Repeatable, testable logic—data loading, schema validation, deterministic preprocessing, feature transforms, training, inference, and metric evaluation.
- **Promote Proven Logic:** Once a cleaning or feature step is validated in a notebook, move it into `ml/src/common/` and import it from notebooks so logic is never duplicated.

---

## 3. Dataset Locations

All paths are resolved relative to the repository root via `ml/src/common/__init__.py` (no hardcoded machine-specific paths):

- `data/raw/instagram_reels/Instagram - Reels.csv`
- `data/raw/cleaned_reels/instagram_reels_clean.csv`
- `data/raw/influencer_analytics/top_insta_influencers_Cleaned_Data.csv`
- `data/raw/influencer_database/influencer_database.xlsx`
- `data/metadata/data_dictionary.csv`

*(Note: Datasets, notebook checkpoints, and trained model binaries are excluded from Git via `.gitignore`.)*

---

## 4. How to Run Notebooks

1. Create and activate a dedicated Python virtual environment (`.venv/`) outside Git tracking.
2. Install ML dependencies when ready for experimentation:
   ```powershell
   pip install -r ml/requirements.txt
   ```
3. Launch JupyterLab from the **repository root** (`CreatorMitra/`) so relative imports (`ml.src.common...`) and relative `data/` paths resolve consistently:
   ```powershell
   jupyter lab ml/notebooks
   ```
4. Clear large cell outputs before committing any notebook updates.

---

## 5. How to Train & Evaluate Models (Future Phases)

Model modules in `ml/src/models/` are currently **scaffolds only** and raise `NotImplementedError` until:
1. `01_data_exploration/` and `02_data_cleaning/` validate actual row counts, missingness, target availability, license compliance, and data leakage risks.
2. `03_feature_engineering/` confirms feature definitions and leakage-free time/group splits.
3. Each model's `config.yaml` is finalized with verified input paths, target columns, and split strategy.

Once implemented, run training and evaluation from the repository root via module execution (e.g., `python -m ml.src.models.engagement_prediction.train`).

---

## 6. Artifact Storage Conventions

- **Trained Models:** `ml/artifacts/models/<model_name>/<run_id>/`
- **Metrics:** `ml/artifacts/metrics/<model_name>/<run_id>.json`
- **Reports:** `ml/artifacts/reports/<model_name>/<run_id>/`
- Never commit binary artifacts (`.pkl`, `.joblib`, `.pt`, `.onnx`, `.h5`) or unverified placeholder metrics.
