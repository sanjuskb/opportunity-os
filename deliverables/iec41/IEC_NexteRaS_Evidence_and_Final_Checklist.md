# 41st IEC Smart Campus Submission — Evidence Audit & Final Checklist

**Project:** NexteRaS — The Upcoming Era (Team SyNtRax)  
**Target Event:** 41st IEC Hackathon — *Own Your Campus: Hack for a Sustainable Future* (`SMART CAMPUS`)  
**Submission Deck:** [NexteRaS_IEC41_Smart_Campus_Submission.pptx](file:///d:/ai%20career%20intelligence%20autonomous%20system/deliverables/iec41/NexteRaS_IEC41_Smart_Campus_Submission.pptx)  
**Submission PDF:** [NexteRaS_IEC41_Smart_Campus_Submission.pdf](file:///d:/ai%20career%20intelligence%20autonomous%20system/deliverables/iec41/NexteRaS_IEC41_Smart_Campus_Submission.pdf)  
**Video Script:** [IEC_NexteRaS_2_3_Minute_Demo_Video_Script.md](file:///d:/ai%20career%20intelligence%20autonomous%20system/deliverables/iec41/IEC_NexteRaS_2_3_Minute_Demo_Video_Script.md)

---

## 1. Engineering Truthfulness Audit (Presentation Claims vs. Repository Reality)

Every technical and performance statement placed in the 8-slide IEC deck was audited against verified state across repository branches (`ml`, `sanju`, `develop`, `main`, `ramaraju`). Zero fabricated statistics or aspirational API claims are stated as live production behavior.

| Presentation Claim (Slide) | Classification | Verified Repository / Measurement Reality | Notes for Jury Q&A |
|---|---|---|---|
| **Next.js 15 multi-role frontend & Agent Control Center** (`Slides 04, 05`) | Implemented on `sanju` / `develop` (`a8022a3` / `52ffca3`) | Live Next.js 15 App Router UI (29 routes + ACC interface; Playwright 19-route browser inspection on `sanju` branch; live screenshots `04_Opportunities.png`, `09_ACC_Events.png`, `10_Applications.png`). Currently binds to typed demo state (`mockStore.ts`) until API/DB integration completes. | Explicitly disclosed on Slide 04 footnote and Slide 05 (*Source Transparency* + *Feasibility* matrix). |
| **CPU fine-tuned bi-encoder `minilm-nexteras-v1`** (`Slides 03, 04, 05`) | Implemented & benchmarked on `ml` branch (`f14190d615e1db038384567fe27080a943b8eff2`) | Fine-tuned on CPU into `ml/artifacts/minilm-nexteras-v1` (384-dim). Synthetic held-out eval (`matching_curriculum_v2.json`, 24 queries vs 48 docs): `Recall@1` improved `0.7917 → 1.0000`, `mean_pos_neg_margin` improved `+0.0982 → +0.2357`, `60.04 ms/query`. See [NEXTERAS_COMPLETE_ML_ENGINEERING_REPORT.md](file:///d:/ai%20career%20intelligence%20autonomous%20system/ml/reports/NEXTERAS_COMPLETE_ML_ENGINEERING_REPORT.md). | Always clarify benchmark corpus is curated synthetic career pairs, not campus logs. |
| **Multilingual support across English, Hinglish & 6 Indic scripts** (`Slides 01, 03, 05`) | Implemented with translation fallback on `ml` branch | `paraphrase-multilingual-MiniLM-L12-v2` 8-locale eval: `en` & `hinglish` `1.0` `Recall@1`; `hi` & `ta` `0.6667`; `bn` & `kn` `0.3333`; `te` & `ml` `0.0` explicitly routed to translation fallback hooks instead of overclaiming direct vector recall. | Slide 03 & Slide 05 clearly state *translation fallback hooks* / *routing lower-margin scripts through fallback*. |
| **Deterministic eligibility rules, PDF/JSON parser & NLI verification** (`Slides 03, 04, 05`) | Implemented & unit-tested on `ml` branch (`f14190d6...`) | Hard rule gate checks branch, degree equivalence, CGPA, graduation batch, backlogs, experience & location rules; `.txt/.md/.json`/PyMuPDF `.pdf` extraction; `nli-deberta-v3-small` achieved `0.8889` accuracy and `0.0` false-supported rate on 9 synthetic claim cases. | Verified across `5` API tests (`apps/api`) and `32` ML tests (`29` fast + `3` slow `ml` pytest tests) on `ml` branch. |
| **LangGraph `StateGraph` & `M11` human approval halt gate** (`Slides 01, 03, 04, 05, 08`) | Compiled graph verified on `ml` branch (`f14190d6...`) | Compiled LangGraph `StateGraph` implements `interrupt()` / `resume()` pause at `M11` before external submission; `apps/api` exposes `/api/v1/ml/*` and `/api/v1/eligibility/evaluate` on `ml`. | Protected `sanju` (`a8022a3`), `develop` (`52ffca3`), `ramaraju` (`2242d24`), and `main` (`9cee065`) remain untouched until `ml → develop` merge. |
| **Live external connectors & LLM/DB keys** (`Slides 04, 05, 08`) | Scoped for integration by **5 Dec 2026** | `GEMINI_API_KEY`, `OLOSTEP_API_KEY`, `CRUSTDATA_API_KEY`, `NEXT_PUBLIC_SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `DATABASE_URL`, and `REDIS_URL` are unbound in local offline workspace; additive `vector(384)` migration sits alongside existing `vector(768)` schema ready for `develop` integration. | Clearly separated into *"In Integration by 5 Dec 2026 Demo"* and *"Planned / Post-Hackathon"* on Slide 05. |
| **Environmental sustainability benefits** (`Slide 06`) | Qualitative indirect impact only | Slide 06 frames paper circular reduction, reusable digital Career Passports, and redundant process avoidance strictly as *indirect operational savings* with **zero fabricated CO2 numbers**. | Do not quote any unmeasured CO2 kg or percentage savings during Q&A. |

---

## 2. Claims Requiring Real Campus Validation (Do Not Present as Observed Today)

The following items are **explicitly framed as hypotheses or pilot goals** in Slides 02, 06, and 08 and must still be measured on campus before claiming empirical percentages:

1. **Campus Problem Baseline Rates (Slide 02):** Exact % of students at `[INSTITUTION NAME — CONFIRM]` missing placement deadlines due to scattered WhatsApp/PDF notices or language barriers (none invented in the deck).
2. **Verified Eligibility Match Precision Baseline (Slide 06):** Must be recorded at pilot kickoff by comparing NexteRaS deterministic eligibility audit logs against placement-officer ground-truth review on a pilot batch of real opportunities and anonymized student profiles.
3. **Regional Query Accuracy in Real Student Speech (Slides 05, 08):** Live accuracy across Telugu (`te`), Malayalam (`ml`), Hindi (`hi`), Tamil (`ta`), Bengali (`bn`), and Kannada (`kn`) with real student slang and voice queries via translation fallback.
4. **Placement Coordinator Hours Saved (Slide 06):** Actual screening time reduction measured across one real campus placement drive.
5. **Supervised GBDT Ranker Training (Slide 05):** Collection of `>= 500` real campus interaction sessions before fitting supervised gradient-boosted re-rankers.

---

## 3. Manual Edits Required Before Final IEC Upload

Complete every placeholder item below before exporting your final submission PDF and uploading to IEC:

- [ ] **Slide 01 — Participating Institution Name:** Replace `[INSTITUTION NAME — CONFIRM]` with your team's verified official college/university name matching your IEC registration form *(repo docs only contained synthetic fixture `"NIT Tiruchirappalli"`, so no institution was assumed)*.
- [ ] **Slide 01 — IEC Registration Number:** Replace `[IEC REGISTRATION NUMBER — TO BE ADDED]` with your official 41st IEC Team Registration ID.
- [ ] **Slide 01 — Team Group Photo (Optional):** Optionally replace `[TEAM GROUP PHOTOGRAPH — OPTIONAL PLACEHOLDER]` with a clean photo of **Sanjay, Nikhil, Ravi, Ramaraju, and Sanjeeth**; or leave the crisp card neatly edited/removed if omitting photo.
- [ ] **Slide 07 — 2–3 Minute Demo Video Link:** Upload your final video (`<= 3:00`) to YouTube (**Public** or **Unlisted**) or Google Drive (**"Anyone with the link"** — test in an incognito browser!) and paste the exact URL into Slide 7 `[PASTE 2–3 MINUTE DEMO VIDEO LINK HERE]`.
- [ ] **Re-export PDF After Editing Slide 01 & Slide 07:** Export fresh PDF from PowerPoint (`File → Save As → PDF`) so both Slide 01 metadata and Slide 07 hyperlink are active and match the PPTX 1:1.

---

## 4. IEC Formatting & Submission Compliance Verification

| IEC Requirement | Status After Build | Notes |
|---|---|---|
| **Exact Team Roster (5 Members)** | Verified | `1. Sanjay`, `2. Nikhil`, `3. Ravi`, `4. Ramaraju`, `5. Sanjeeth` under `Team SyNtRax`. |
| **IEC Branding / Template Clutter Check** | Verified Clean | Zero IEC, iFocus Mission, TEKSHETRA logos, `1/10` footers, contact emails, or grey template instructions anywhere in the 8 slides. |
| **Slide Count & Structure** | Verified (`8` slides) | Slide 1 Cover · Slide 2 Problem · Slide 3 Goal & Solution · Slide 4 Solution Design + UI Prototype Captures · Slide 5 AI, Technology & Feasibility · Slide 6 Benefits & Sustainability · **Slide 7 Mandatory Team Video** · Slide 8 Next Steps & Vision. |
| **PDF Size Limit (`< 10 MB`)** | Verified (`1.939 MB`) | Exported `NexteRaS_IEC41_Smart_Campus_Submission.pdf` is `~1.94 MB` (`< 20%` of the `10 MB` cap). Check size again after adding optional team photo on Slide 1. |
| **No Embedded Raw Video File** | Verified | Slide 7 uses URL placeholder only per IEC guidelines. |
| **Protected Git Branches Untouched** | Verified | `sanju`, `develop`, `main`, and `ramaraju` were not modified during deck creation. |
