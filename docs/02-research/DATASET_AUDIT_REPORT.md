# CreatorMitra — Dataset Audit & Validation Report

**Document ID:** `CM-RES-003`  
**Phase:** Phase 2 (ML Workspace) — Dataset Audit & Validation *(aligns with Blueprint Section 7 & Phase 1 Dataset Audit)*  
**Primary References:** [`DATA_SOURCE_AUDIT.md`](./DATA_SOURCE_AUDIT.md), [`DATA_DICTIONARY.md`](./DATA_DICTIONARY.md), [`CreatorMitra_Blueprint.pdf`](../01-product/CreatorMitra_Blueprint.pdf) (Sections 6, 7, 10, 14, 17)  
**Audit Method:** Read-only programmatic inspection of all 6 files in `data/` (zero datasets modified, merged, or used for training).  
**Status:** Complete — Pending Human Review

---

## 1. Executive Summary

All 6 files uploaded to `data/` were audited for schema, completeness, anomalies, PII, cross-dataset overlap, ML feasibility, and licensing:

1. **Disjoint Datasets — Zero Meaningful Overlap:** `instagram_reels_clean.csv` (88 rows, 9 creators) has **0% overlap** (`0` shared `post_id`s, `0` shared `shortcode`s, `0` shared creators) with `Instagram - Reels.csv` (1,000 rows, 987 creators). Similarly, `influencers.txt` (33,935 rows) and `influencer_database.xlsx` (14,632 rows) share only **8 handles** (`0.02%`).
2. **Critical Data Quality & Label Gaps:**
   - `Instagram - Reels.csv`: `posts_count`, `followers`, and `following` are **100% missing**; `likes` contains **60 negative sentinel values (`-1`)**; `74` rows have `likes > views`; and `user_profile_url` is masked (`htt***//...`).
   - `instagram_reels_clean.csv`: Only **88 rows** across **9 creators** (`83/88` from 4 creators), far too small/narrow for generalizable ML.
   - `influencer_database.xlsx`: **29.90%** (`4,375/14,632`) failed API enrichment; **63.8%** (`9,336/14,632`) lack a usable `Niche` (`4,375` null + `4,961` `"Uncategorized"`); remaining `Niche` values are heuristic (`keyword` or `hf_local_zero_shot`), not human ground truth; and **`135` exact duplicate rows** exist.
   - `influencers.txt`: Clean tab-separated counts (`33,935` unique usernames), but contains a `====` separator line on row 2, 2 category typos (`"fasion"`, `"fashion 0.5"`), and **no bio, caption, timestamp, or engagement metrics**.
   - `top_insta_influencers_Cleaned_Data.csv`: Clean (`200` rows), but skewed exclusively to mega-celebrities (`32.8M–475.8M` followers) with `31%` `"Unknown"` country.
3. **Private Insights Missing Everywhere:** **None** of the 6 files contain Instagram `reach`, `saves`, `shares`, or `audience_demographics`. Private Reach-based Engagement Rate (`FR-PERF-02`) **cannot** be validated or computed on these files.
4. **PII & Licensing Blockers:** `influencer_database.xlsx` contains **897 email addresses** and **429 phone numbers** inside `Bio`; `Instagram - Reels.csv` contains commenter avatars/JSON (`top_comments`), tagged user IDs/full names, and `data_dictionary.csv` attributes Reels extraction to **`Instagram / Apify`**. **Zero uploaded datasets currently have verified commercial-use clearance.**

---

## 2. Dataset Inventory

| # | File | Location | Size (Bytes) | Records | Columns | Duplicate Rows |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: |
| 1 | `Instagram - Reels.csv` | `data/raw/instagram_reels/` | `6,774,555` | `1,000` | `27` | `0` |
| 2 | `instagram_reels_clean.csv` | `data/raw/cleaned_reels/` | `41,253` | `88` | `15` | `0` |
| 3 | `top_insta_influencers_Cleaned_Data.csv` | `data/raw/influencer_analytics/` | `15,277` | `200` | `10` | `0` |
| 4 | `influencer_database.xlsx` *(Sheet1)* | `data/raw/influencer_database/` | `2,748,736` | `14,632` | `23` | `135` |
| 4b | `influencer_database.xlsx` *(export_summary)* | `data/raw/influencer_database/` | *(same file)* | `4` | `2` | `0` |
| 5 | `influencers.txt` *(unverified provenance)* | `data/raw/influencers_txt/` | `1,207,117` | `33,935` *(33,937 lines)* | `5` | `0` |
| 6 | `data_dictionary.csv` | `data/metadata/` | `1,310` | `16` | `4` | `0` |

---

## 3. Schema & Quality Audit by Dataset

### 3.1 `Instagram - Reels.csv` (`1,000` rows × `27` cols)

- **Time Range (`date_posted`):** `2016-12-26T00:16:49Z` to `2025-12-04T02:01:39Z` (`0` parse failures).
- **Content Mix (`product_type`):** `clips` (`983`), `feed` (`12`), `igtv` (`5`).
- **Unique Creators (`user_posted`):** `987` (max `4` posts by one creator: `abpmajhatv`).

| Key Columns | Dtype | Missing (`%`) | Unique | Key Numeric Distribution / Observations |
| :--- | :---: | :---: | :---: | :--- |
| `post_id`, `shortcode`, `url`, `content_id` | `str` | `0.0%` | `1,000` | All unique per row (`0` duplicate posts). |
| `description` | `str` | `4.4%` (`44`) | `956` | Multilingual captions; `3` rows contain email addresses. |
| `hashtags` | `str` | `31.5%` (`315`) | `683` | JSON-formatted string list. |
| `views` | `int64` | `0.0%` | `901` | Min `0`, Median `2,236`, Mean `67,444.6`, P75 `14,244.8`, Max `6,359,163` (`7` zeros). |
| `video_play_count` | `float64` | `1.7%` (`17`) | `963` | Min `4`, Median `9,604`, Mean `173,287.8`, Max `11,125,800` (`> views` on `983` rows). |
| `likes` | `int64` | `0.0%` | `590` | **Min `-1` (`60` negative sentinel rows)**, Median `166`, Mean `7,214.4`, Max `582,506`. |
| `num_comments` | `int64` | `0.0%` | `183` | Min `0`, Median `7`, Mean `69.9`, Max `8,677` (`218` zeros). |
| `length` | `float64` | `0.0%` | `860` | Min `1.9s`, Median `30.77s`, Mean `69.28s`, Max `8,644.07s` (~2.4h due to `igtv`/`feed`). |
| `posts_count`, `followers`, `following` | `float64` | **`100.0%`** | `0` | **Completely empty across all 1,000 rows.** |
| `user_profile_url` | `str` | `0.0%` | `175` | **Masked/obfuscated** strings (`htt***//w***ins*********m/...`). |
| `is_paid_partnership` / `is_verified` | `bool`/`obj` | `0.0%` / `0.1%` | `2` / `2` | `8` paid partnerships; `417` verified, `582` unverified (`1` NaN). |
| `top_comments`, `tagged_users`, `coauthor_producers` | `str` | `0.0%` *(JSON)* | `777` / `434` / `261` | Non-empty `[]` exclusions: `776` top comments, `433` tagged users, `261` coauthors. |

- **Invalid / Suspicious Findings:**
  - `60` rows have `likes = -1` (hidden Instagram like counts encoded as `-1`).
  - `74` rows have `likes > views`, including `5` rows with `views == 0` and `likes > 0`.
  - `video_play_count > views` on `983` rows (likely differing Apify/Instagram metric definitions: total plays vs. 3s/unique views).
- **Sensitive / PII Information:** `top_comments` embeds commenter avatar URLs and comment payloads (`776` rows); `tagged_users` embeds user `id`, `full_name`, and `profile_pic_url` (`433` rows); `description` contains `3` email addresses; `video_url`, `thumbnail`, `profile_image_link` contain Instagram CDN URLs (`scontent-*.cdninstagram.com`).

---

### 3.2 `instagram_reels_clean.csv` (`88` rows × `15` cols)

- **Time Range (`timestamp_utc`):** `2024-03-09T11:20:14Z` to `2026-09-08T13:18:09Z`.
- **Unique Creators (`creator_handle`):** Only **`9` unique creators**, heavily concentrated in 4 accounts: `techburner` (`23`), `beerbiceps` (`21`), `kabitaskitchen` (`20`), `financewithsharan` (`19`), plus `ranveerallahbadia` (`1`), `onepercentclubshow` (`1`), `shreyahegde` (`1`), `manish.u.singh` (`1`), `onepercentclub` (`1`). *(Note: `beerbiceps` and `ranveerallahbadia` belong to the same creator; `financewithsharan` and `onepercentclub*` are affiliated.)*
- **Missingness & Duplicates:** `0.0%` missing values across all 15 columns; `0` duplicate rows (`1` duplicate `caption` + `timestamp_utc` count `2`).
- **Distributions & Categorical Breakdown:**
  - `niche` (`5` values): `Technology & Gadgets` (`23`), `Fitness & Lifestyle` (`21`), `Food & Cooking` (`20`), `Personal Finance` (`19`), `Entertainment` (`5`).
  - `video_duration_sec`: Min `15.7s`, Median `57.0s`, Mean `60.13s`, Max `123.2s`.
  - `views`: Min `8,919`, Median `217,533`, Mean `465,533.2`, Max `3,198,411`.
  - `likes`: Min `353`, Median `11,051.5`, Mean `42,440.8`, Max `371,478`.
  - `comments`: Min `6`, Median `145.5`, Mean `464.6`, Max `8,704`.
  - `engagement_rate_pct`: Min `1.06%`, Median `6.21%`, Mean `7.58%`, Max `66.01%` (matches `((likes + comments) / views) * 100` within `0.005` rounding).
  - `virality_score`: Min `51.4`, Median `72.6`, Mean `74.55`, Max `98.1` (correlates with `views` `r=0.5834` and `engagement_rate_pct` `r=0.5795`).
  - `virality_tier`: Only `High Reach` (`49`) and `Viral Hit` (`39`); `Moderate Reach` and `Standard` defined in `data_dictionary.csv` have `0` rows.
- **Invalid / Suspicious Findings:** Extreme selection bias (viral/high-reach Indian creators only; `9` creators total), and `engagement_rate_pct` uses `views` as denominator (not `reach` as defined in CreatorMitra `FR-PERF-02`). `0` email matches in captions.

---

### 3.3 `top_insta_influencers_Cleaned_Data.csv` (`200` rows × `10` cols)

- **Completeness & Duplicates:** `0` duplicate rows; `200` unique `rank` (`1`–`200`) and `channel_info`; only `1` missing value (`60_day_eng_rate`: `0.5%` missing).
- **Distributions & Categorical Breakdown:**
  - `followers`: Min **`32,800,000`**, Median `50,050,000`, Mean `77,409,500`, Max `475,800,000` (exclusively mega-celebrities).
  - `influence_score`: Min `22`, Median `84`, Mean `81.82`, Max `93`.
  - `posts`: Min `10`, Median `2,100`, Mean `3,499.9`, Max `17,500`.
  - `avg_likes`: Min `65,100`, Median `1,100,000`, Mean `1,787,103.5`, Max `15,400,000`.
  - `60_day_eng_rate`: Min `0.0001` (`0.01%`), Median `0.0088` (`0.88%`), Mean `0.0190`, Max `0.2641` (`26.41%`).
  - `new_post_avg_like`: Min `0` (`8` zeros), Median `532,150`, Max `12,600,000`.
  - `country` (`26` unique): `United States` (`66`), **`Unknown` (`62` — `31.0%`)**, `Brazil` (`13`), `India` (`12`), `Indonesia` (`7`).
- **Invalid / Suspicious Findings:** `country` encodes missing values as `"Unknown"`; `8` rows have `new_post_avg_like = 0` despite high follower counts; extreme upper-tail celebrity bias unrepresentative of everyday creators. No private PII beyond public celebrity handles.

---

### 3.4 `influencer_database.xlsx` (2 Sheets: `Sheet1` + `export_summary`)

#### Sheet 1 (`14,632` rows × `23` cols, `135` exact duplicate rows)
- **Column Naming Defect:** First column is named `Influencer me` (likely truncated/typo for `Influencer Name`).
- **Enrichment Status (`API_Status`):** `Success` (`10,257` — `70.10%`), `Empty JSON response` (`4,234`), `Excluded: missing_handle` (`80`), `error！` (`29`), `Request failed` (`17`), plus `15` other failure/status rows → **`4,375` rows (`29.90%`) lack enriched profile data**.
- **Missingness Summary:**
  - `0%`–`0.62%` missing: `Influencer me` (`0%`), `Subcategory Id` (`0%`), `API_Status` (`0%`), `Instagram Id` / `Normalized_Instagram_Handle` (`0.55%`, `80` missing), `Profile_URL` / `Fetch_Source` / `Fetch_Attempts` / `Last_Fetch_Attempt_At` (`0.62%`, `90` missing).
  - `29.90%` missing (`4,375` rows): `Niche`, `Niche_Source`, `Instagram_User_ID`, `Is_Private`, `Is_Verified`, `Last_Success_At`.
  - `33.24%`–`40.73%` missing: `Full_Name` (`33.24%`), `Follower_Count` (`37.64%`), `Following_Count` (`37.64%`), `Posts_Count` (`38.57%`), `Last_Post_Date` (`40.35%`), `Bio` (`40.73%`).
  - `93.92%` missing: `Youtube Id` (`13,742` missing; `884` unique IDs).
- **Numeric Distributions (on non-null rows):**
  - `Follower_Count`: Min `0` (`284` zeros), P25 `8,854`, Median `47,909`, Mean `181,183.3`, P75 `164,384`, Max `67,785,710`.
  - `Following_Count`: Min `0` (`554` zeros), Median `317`, Mean `839.8`, Max `22,292`.
  - `Posts_Count`: Min `0` (`962` zeros), Median `493`, Mean `1,065.8`, Max `76,509`.
  - `Is_Private`: `9.27%` private (`~951` accounts); `Is_Verified`: `26.41%` verified.
- **Niche & Provenance Findings:**
  - `Niche` (`22` non-null categories): `Uncategorized` (`4,961`), `Fashion` (`769`), `Lifestyle` (`552`), `Art` (`529`), `Food` (`502`), `Business` (`481`), `Travel` (`400`), `Music` (`364`), plus `4,375` NaN → **`9,336` of `14,632` rows (`63.8%`) have no niche label**.
  - `Niche_Source`: `none` (`4,961`), `keyword` (`4,499`), `hf_local_zero_shot` (`797`), `NaN` (`4,375`) → **zero human-verified ground-truth labels**.
- **Invalid / Suspicious Values & PII:**
  - `Instagram Id` / `Normalized_Instagram_Handle` equals `"p"` on `8` rows (likely parsed from `/p/<shortcode>` post URLs instead of profile URLs).
  - `Fetch_Source` (`user`, `user_id`, `user_by_user_id`), `Fetch_Attempts` (`1`–`9`), and `Last_Fetch_Attempt_At` (`2026-07-24`–`2026-07-28`) confirm this was built by an automated Instagram scraping/enrichment job.
  - **High PII Exposure:** `Bio` contains **`897` email addresses** and **`429` 10–12 digit phone numbers**, alongside `Full_Name`, `Instagram_User_ID`, `Profile_URL`, and `Youtube Id`.

#### Sheet 2: `export_summary` (`4` rows × `2` cols)
- Exact contents: `raw_rows = 14632`, `rows_mapped_from_enriched_handles = 14542`, `rows_excluded_during_normalization = 90`, `rows_without_enriched_match = 0`.

---

### 3.5 `data/influencers.txt` (Unmapped Investigation — `33,935` records × `5` cols)

- **Structure & Format:** Tab-separated (`\t`, 4 tabs/line across all `33,936` content lines), `33,937` total raw lines. Line `0` is header (`Username`, `Category`, `#Followers`, `#Followees`, `#Posts`); **line `1` is a `=======` separator line** that must be skipped during parsing.
- **Completeness & Uniqueness:** `0` missing values, `0` duplicate rows, **`33,935` unique usernames** (both exact and case-insensitive). Matches the `33,935`-row "Influencer Dataset" cited in Blueprint Section 7.
- **Category Distribution (`11` raw labels):** `fashion` (`11,911`), `other` (`5,720`), `travel` (`4,210`), `family` (`4,070`), `food` (`3,565`), `beauty` (`1,542`), `interior` (`1,195`), `fitness` (`1,133`), `pet` (`587`), plus **2 dirty labels**: `"fasion"` (`1` row) and `"fashion 0.5"` (`1` row).
- **Numeric Distributions (`0` non-numeric parse failures, `0` negatives):**
  - `#Followers`: Min `1,000`, P25 `4,951.5`, Median `16,125`, Mean `140,329.9`, P75 `53,565.5`, Max `96,476,007` (`0` zeros).
  - `#Followees`: Min `0` (`46` zeros), P25 `557`, Median `974`, Mean `1,531.6`, P75 `1,828`, Max `304,758`.
  - `#Posts`: Min `100`, P25 `538`, Median `937`, Mean `1,487.2`, P75 `1,732`, Max `127,520` (`0` zeros).
- **Limitations & PII:** Contains public usernames and aggregate counts only (no bios, captions, timestamps, or engagement metrics); original collection year and license are unrecorded locally.
- **Placement & Verification (Phase 1 Closure Decision 1):** Moved unmodified from `data/influencers.txt` to `data/raw/influencers_txt/influencers.txt` (`1,207,117` bytes, SHA-256 `8A7BBF463905E446357A3E8484176D0EEB0FBEF25522D730339F8A1A86167555`). Provenance remains **unverified**; excluded from production, ML training, and public demos until licensing is verified.

---

### 3.6 `data/metadata/data_dictionary.csv` (`16` rows × `4` cols)

- Defines 16 columns (`column`, `data_type`, `description`, `source`), `0` missing values, `0` duplicates.
- **Schema Mismatch Note:** Lists `video_play_count`, which exists in `Instagram - Reels.csv` (`1,000` rows) but **does not exist** in `instagram_reels_clean.csv` (`15` columns). Also documents 4 `virality_tier` classes, whereas `instagram_reels_clean.csv` only contains 2 (`High Reach`, `Viral Hit`).
- **Provenance Disclosure:** Explicitly attributes 10 core fields (`post_id`, `shortcode`, `creator_handle`, `caption`, `timestamp_utc`, `video_duration_sec`, `views`, `video_play_count`, `likes`, `comments`) to **`Instagram / Apify`**, and marks `caption_word_count`, `hashtag_count`, `niche`, `engagement_rate_pct`, `virality_score`, and `virality_tier` as derived/categorized.

---

## 4. Dataset Overlap Report

| Comparison Pair | Key(s) Checked | Left Unique | Right Unique | Exact Overlap | Interpretation |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `Instagram - Reels.csv` vs. `instagram_reels_clean.csv` | `post_id`, `shortcode`, `user_posted` / `creator_handle` | `1,000` posts (`987` creators) | `88` posts (`9` creators) | **`0` posts, `0` shortcodes, `0` creators** | Completely disjoint datasets; `instagram_reels_clean.csv` is **not** a cleaned subset of `Instagram - Reels.csv`. |
| `influencer_database.xlsx` vs. `influencers.txt` | `Normalized_Instagram_Handle` vs. `Username` | `14,097` handles | `33,935` handles | **`8` handles (`0.02%`)** | Disjoint creator pools (`Full_Name` match adds 3 coincidental name matches only). |
| `influencer_database.xlsx` vs. `top_insta_influencers_Cleaned_Data.csv` | `Normalized_Instagram_Handle` vs. `channel_info` | `14,097` handles | `200` handles | **`1` handle (`0.5%` of top 200)** | Virtually zero overlap. |
| `influencers.txt` vs. `top_insta_influencers_Cleaned_Data.csv` *(extra check)* | `Username` vs. `channel_info` | `33,935` handles | `200` handles | **`18` handles (`9%` of top 200)** | Minor celebrity overlap (`bellahadid`, `kendalljenner`, `jlo`, etc.). |
| `Instagram - Reels.csv` vs. `influencer_database.xlsx` / `influencers.txt` | Creator handle | `987` creators | `14,097` / `33,935` | **`11` (`xlsx`), `6` (`txt`)** | Too sparse to backfill missing follower counts on `Instagram - Reels.csv`. |

---

## 5. ML Feasibility Matrix & Data Leakage Risks

> **Baseline Verdict:** None of the uploaded datasets are production-ready for supervised ML training (`AD-004`). Custom ML remains deferred to **Phase 10** (`MASTER_ROADMAP.md`).

| Use Case | Required Features | Available Features in Audited Data | Target Variable & Reliability | Data Leakage Risks | Dataset Limitations | Suitable for Baseline Experiments? |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **A. Engagement Prediction** | Creator historical baseline (`followers`, past avg views), pre-publish caption/hashtags/format/duration/time | `Instagram - Reels.csv`: text, hashtags, duration, date (**`followers` 100% missing**); `instagram_reels_clean.csv`: 88 rows across 9 creators; `top_insta_influencers`: 200 mega-celebrities | `views`, `likes`, or `((likes+comments)/views)*100`. **Unreliable proxy** for CreatorMitra's private Reach-based Engagement Rate; `-1` likes (`60` rows) & `likes > views` (`74` rows) corrupt raw Reels | High risk of leaking `video_play_count`, `likes`, `comments`, `virality_score`, `virality_tier`, or `avg_likes`; random splits leak creator identity/time | No `reach`, `saves`, `shares`; raw Reels lacks `followers`; clean Reels has only `88` rows / `9` creators | **No** (pipeline smoke-test only; insufficient for meaningful predictive baselines) |
| **B. Creator Segmentation** | Follower/following/post counts, posting cadence, format mix, engagement metrics | `influencers.txt` (33,935) & `influencer_database.xlsx` (10,257 enriched) have followers, followees/following, posts, category/niche | Unsupervised (no target). **Missing engagement & cadence**, so clusters collapse to follower/post-ratio tiers | Including `API_Status` / `Fetch_Source` / `Subcategory Id` would cluster pipeline metadata rather than creator behavior | `29.9%` missing enrichment + `284` zero-follower rows in `xlsx`; zero engagement metrics in both large files | **Marginal / Low Value** (EDA clustering only; deterministic follower tiers are cleaner until engagement data exists) |
| **C. Niche Classification** | Clean bio/captions + **human-verified** niche taxonomy across target creators | `influencer_database.xlsx`: `Bio` (`59.3%`) + `Niche` (`36.2%` non-Uncategorized); `instagram_reels_clean.csv`: 88 captions + 5 niches; `influencers.txt`: `Category` only (**no text/bio**) | **Unreliable:** `xlsx` `Niche` comes from `keyword` / `hf_local_zero_shot` heuristics (no human ground truth); `clean` has only 9 creators; `txt` has 2 label typos + 16.9% `other` | Splitting `instagram_reels_clean.csv` at post level memorizes the 4 dominant creators; training on `xlsx` `Niche` distills heuristic/zero-shot noise | No human-labeled multi-creator bio/caption dataset; `Bio` in `xlsx` contains PII (emails/phones) | **No for valid benchmarking** (suitable only for manual label-auditing & taxonomy design) |
| **D. Content Performance Analysis** *(Analytics / LLM v1)* | Captions, hashtags, timestamps, format, duration, likes, comments, views (+ private reach/saves/shares when Meta-connected) | `Instagram - Reels.csv` & `instagram_reels_clean.csv` cover captions, hashtags, timestamps, duration, views, likes, comments | Descriptive analytics (non-ML). **Missing `reach`, `saves`, `shares`**, so `Engagement Rate by Reach` & `Save Rate` must return `Unavailable` (`AC-PERF-01`) | Must not substitute `views` for `reach` or display scraped counts as private Insights (`FR-DATA-07`) | Raw Reels mixes `feed`/`igtv` (`17` rows) & `-1` likes (`60` rows); clean Reels covers only 9 creators | **Yes — for Phase 4–5 ingestion & descriptive analytics testing only** |

---

## 6. Licensing & Provenance Status

Per Blueprint Section 7 & Section 17, public availability does not grant commercial reuse rights. **No uploaded file currently clears commercial SaaS use:**

| Dataset | Observed Provenance Evidence | Classification | Permitted Use & Restrictions |
| :--- | :--- | :--- | :--- |
| `Instagram - Reels.csv` | `data_dictionary.csv` cites **`Instagram / Apify`**; contains Instagram CDN URLs, `top_comments` avatars, `tagged_users` IDs/names, masked profile URLs | **Permission Required / High Compliance Risk** *(Scraped Instagram data)* | **Internal Research & Pipeline Testing Only.** Automated Instagram scraping violates Meta Terms of Use; **prohibited** for commercial production or redistribution without express rights. |
| `instagram_reels_clean.csv` | `data_dictionary.csv` cites **`Instagram / Apify`** for 10/15 columns | **License Unclear / Permission Required** | **Internal Prototype Testing Only.** Derived from scraped data; no commercial license verified. |
| `influencer_database.xlsx` | `API_Status`, `Fetch_Source`, `Last_Fetch_Attempt_At` show external automated Instagram fetching; `Bio` contains **897 emails & 429 phone numbers** | **License Unclear / Permission Required + PII Risk** | **Internal Audit Only (PII Scrubbing Required Before Any Use).** No user consent or commercial license; must not be exposed in Creator Discovery (`Phase 11`) or production DB. |
| `top_insta_influencers_Cleaned_Data.csv` | Unattributed CSV export (no source URL or license file in repo) | **License Unclear** | **Research/Educational Reference Only** until original source URL & license (e.g., CC0 vs. CC-BY-NC) are verified. |
| `data/raw/influencers_txt/influencers.txt` | Unattributed TSV (`33,935` rows; SHA-256 `8A7BBF463905E446357A3E8484176D0EEB0FBEF25522D730339F8A1A86167555`); no URL or license file in repo | **License Unclear (Unverified Provenance)** | **Restricted Raw Storage Only.** Prohibited for production, ML training, or public demos until licensing is verified. |
| `data/metadata/data_dictionary.csv` | Project-authored metadata schema documenting `Instagram / Apify` and derived fields | **Internal Project Metadata** | Safe for internal schema documentation; reflects external scraped source attribution. |

---

## 7. Recommended Next Steps

1. **Unmapped `data/influencers.txt` Placement (Resolved):** Moved unmodified to `data/raw/influencers_txt/influencers.txt` (`1,207,117` bytes, SHA-256 `8A7BBF463905E446357A3E8484176D0EEB0FBEF25522D730339F8A1A86167555`) under restricted unverified provenance.
2. **Enforce MVP Data Reality (`Phase 2` Prep):** Confirm that CreatorMitra MVP analytics (`Phase 5`) and AI Growth Strategy (`Phase 6`) will rely on **Creator-Authorized Uploads (`user_upload`) + Official Meta API (`meta_api`, Phase 7) + clearly labeled `synthetic_demo` fixtures**, rather than any of the unverified/scraped datasets audited above.
3. **PII Redaction Rule Before Any Internal EDA:** If running exploratory cleaning notebooks (`02_data_cleaning/`) on `Instagram - Reels.csv` or `influencer_database.xlsx`, strip `top_comments`, `tagged_users`, `Bio` emails/phones, and CDN/profile URLs before writing to `data/processed/`.
4. **Defer Phase 10 ML Training:** Keep `ml/src/models/*` as scaffolds until verified, consented, human-labeled/Meta-connected historical data accumulates (`UD-05`), and build a proper evaluation dataset before attempting Engagement Prediction or Niche Classification.
5. **Proceed to Phase 2 (Project Foundation Architecture & Specs) Upon Approval:** Finalize `ARCHITECTURE.md`, `DATABASE_SCHEMA.md`, `API_SPEC.md`, and backend/frontend foundation once this audit is approved.
