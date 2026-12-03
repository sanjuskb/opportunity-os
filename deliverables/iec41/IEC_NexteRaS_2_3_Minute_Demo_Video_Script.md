# 41st IEC Smart Campus Hackathon — 2–3 Minute Demo Video Script

**Product:** NexteRaS — The Upcoming Era (AI-Powered Campus Career Intelligence & Autonomous Employability System)  
**Team:** Team SyNtRax (`1. Sanjay`, `2. Nikhil`, `3. Ravi`, `4. Ramaraju`, `5. Sanjeeth`)  
**Institution:** `[INSTITUTION NAME — CONFIRM]`  
**IEC Theme:** `SMART CAMPUS` (Overarching Theme: *AI for Sustainable Development*)  
**Target Runtime:** `2:30` (~150 seconds, strictly under the 3:00 IEC ceiling)  
**Spoken Word Count:** `320` words (~128 words per minute — clear, unhurried delivery)  
**Upload Target:** Public/Unlisted YouTube URL or Google Drive link set to **"Anyone with the link"** -> paste into Slide 7 `[PASTE 2–3 MINUTE DEMO VIDEO LINK HERE]` (never embed raw video in the `.pptx` or `.pdf`).

---

## Recording & Visual Pacing Plan

| Segment | Time | Speaker | On-Screen Visuals / UI Screen Cues | Transition In | Spoken Words |
|---|---|---|---|---|---:|
| **1. Team & Campus Intro** | `0:00 – 0:20` | **Sanjay** | Full-screen Slide 01 (`NexteRaS` Cover + Team SyNtRax card; optional team webcam grid in top-right) | Clean fade-in from title card | 45 |
| **2. Campus Problem** | `0:20 – 0:50` | **Nikhil** | Slide 02 (Problem breakdown & *Fragmented Reality vs. Unified Smart Campus* diagram) | Smooth slide transition (`0:20`) | 59 |
| **3. Solution & Prototype Walkthrough** | `0:50 – 1:30` | **Sanjeeth** | Slide 03 (`01–10` capabilities briefly) -> Live Next.js captures / screencast: `05_CareerPassport.png` / multilingual selector -> `04_Opportunities.png` (Green/Red eligibility badges) -> `06_ResumeStudio.png` -> `08_UniversityDashboard.png` / `07_CompanyDashboard.png` *(label caption: Demo data fixtures)* | Quick cut to browser tab at `0:58` | 84 |
| **4. AI vs. Deterministic Rules & M11 Gate** | `1:30 – 2:05` | **Ramaraju** | Slide 04 left diagram + Slide 05 top-left -> Live/captured `09_ACC_Events.png` (Agent Control Center 14-node graph & NLI log) -> `10_Applications.png` highlighting `M11` **Approve & Dispatch** halt card *(mention `ml` branch API + tests)* | Slide-in to Agent Control Center at `1:45` | 76 |
| **5. Sustainability Impact & Closing** | `2:05 – 2:30` | **Ravi** | Slide 06 (Environmental, Social & Operational benefits + *Verified Eligibility Match Precision* metric) -> Slide 08 closing vision banner (`2:22`) | Clean crossfade to Slide 06 -> Slide 08 | 56 |
| **Total** | **`2:30`** | **All 5 Members** | — | — | **320** |

---

## Segment-by-Segment Narration Script

> [!IMPORTANT]
> Only read the quoted **Spoken Narration** lines on camera/mic. Replace `[Say Verified Institution Name]` with the exact confirmed college/university name matching Slide 01 before recording.

### 1. Team & Campus Introduction (`0:00 – 0:20`) — **Sanjay**
- **On-Screen Cue:** Slide 01 (`NexteRaS_IEC41_Smart_Campus_Submission` Cover Page) with verified Institution Name & Registration Number filled in.
- **Transition:** Start on Slide 01 -> slow zoom toward the Smart Campus Ecosystem loop (`Students → Placement Cell → NexteRaS AI Core → Employers`).

**Spoken Narration:**
> Hello everyone. We are Team SyNtRax from [Say Verified Institution Name]: Sanjay, Nikhil, Ravi, Ramaraju, and Sanjeeth. For the 41st IEC Smart Campus challenge, we built NexteRaS, The Upcoming Era, an AI-powered campus career intelligence and employability system unifying students, placement cells, universities, and recruiters.

---

### 2. Real Campus Placement Problem (`0:20 – 0:50`) — **Nikhil**
- **On-Screen Cue:** Slide 02 (`What is happening on our campuses?`), cursor/highlight scanning left problem points (`0:22–0:36`) and right `Today → Target` diagram (`0:36–0:50`).
- **Transition:** Cut cleanly to Slide 02 at `0:20`.

**Spoken Narration:**
> Across Indian colleges, strong students miss real internships and placement drives not from lack of ability, but from fragmented workflows. Notices scatter across messaging groups and dense PDF circulars with buried CGPA, branch, and backlog rules. English-only portals disadvantage regional-language learners, while students apply blindly without knowing eligibility, and placement teams manually filter spreadsheets while employers receive mismatched shortlists.

---

### 3. NexteRaS Solution & Prototype Demo (`0:50 – 1:30`) — **Sanjeeth**
- **On-Screen Cue:**
  - `0:50 – 0:58`: Slide 03 (`Ten Core Smart Campus Capabilities`).
  - `0:58 – 1:18`: Switch to Next.js 15 app (or Slide 04 / captured UI views): toggle language selector showing 7 regional options (`en`, `hi`, `te`, `ta`, `kn`, `ml`, `bn`), open **Career Passport** (`05_CareerPassport.png`) and **Opportunity Discovery** (`04_Opportunities.png`), hovering Green/Red eligibility badges with clear bottom banner *"Demo data fixtures — Next.js 15 UI"*.
  - `1:18 – 1:30`: Show **ATS Resume Studio** (`06_ResumeStudio.png`) and **University Placement / Company Dashboard** (`08_UniversityDashboard.png` / `07_CompanyDashboard.png`).
- **Transition:** Smooth swipe from Slide 03 into live browser viewport at `0:58`.

**Spoken Narration:**
> NexteRaS replaces this guesswork with a single smart campus pipeline, demonstrated here in our live Next.js prototype running over demonstration campus fixtures. Students start by uploading a resume or querying in English, Hinglish, or six Indian regional languages into a verified Career Passport. In Opportunity Discovery, each internship displays source provenance alongside transparent Green or Red eligibility checks before students spend time applying. Our Fact-Constrained Resume Studio then tailors ATS bullets strictly from Career Passport facts, while University and Company views track clean shortlists.

---

### 4. Where AI Fits, Deterministic Rules & M11 Gate (`1:30 – 2:05`) — **Ramaraju**
- **On-Screen Cue:**
  - `1:30 – 1:46`: Slide 05 top-left (*Where AI Helps vs. Deterministic Control*), pointing out hard rules first, CPU-tuned `minilm-nexteras-v1`, `nli-deberta-v3-small`, and translation fallback.
  - `1:46 – 2:05`: Switch to **Agent Control Center** (`09_ACC_Events.png` 14-node topology + live event stream) and **Applications Command Center** (`10_Applications.png` showing paused application awaiting `Approve & Dispatch`).
- **Transition:** Dissolve from Slide 05 diagram to Agent Control Center UI at `1:46`.

**Spoken Narration:**
> Where does AI help, and where do strict rules lead? Eligibility checks like CGPA, batch year, active backlogs, and location are deterministic so ineligible roles never outrank eligible fits. Our fine-tuned MiniLM semantic matcher bridges student projects and formal job descriptions, DeBERTa NLI warns on unsupported resume claims, and regional scripts route cleanly through translation fallback. Most importantly, LangGraph pauses every application at our M11 gate inside Agent Control Center for explicit student approval before dispatch.

---

### 5. Sustainability Impact & Closing Vision (`2:05 – 2:30`) — **Ravi**
- **On-Screen Cue:**
  - `2:05 – 2:22`: Slide 06 (`Benefits & Sustainability Impact`), highlighting indirect paper/manual reduction, regional inclusivity, and the single pilot metric (*Verified Eligibility Match Precision*).
  - `2:22 – 2:30`: Slide 08 closing vision card (*Different students. Different opportunities. One intelligent campus ecosystem.*).
- **Transition:** Crossfade Slide 06 -> Slide 08 at `2:22`; hold Slide 08 for final 2 seconds before fade-out.

**Spoken Narration:**
> By digitizing notices, eligibility audits, and application preparation into reusable Career Passports, campuses cut repetitive paper circulars and manual screening while expanding fair access across regional languages. Next, we merge our ML endpoints with live placement pilot onboarding and measure Verified Eligibility Match Precision. Different students, different opportunities, one intelligent campus ecosystem. NexteRaS, The Upcoming Era.

---

## Pre-Upload Self-Check Before Pasting Link on Slide 7
- [ ] Replace `[Say Verified Institution Name]` in Segment 1 with confirmed college/university name.
- [ ] Confirm runtime is between **2:15 and 2:55** (strictly `<= 3:00`).
- [ ] Ensure every speaker (`Sanjay`, `Nikhil`, `Ravi`, `Ramaraju`, `Sanjeeth`) appears clearly on voice/camera.
- [ ] Verify demo caption honestly states UI captures run over `mockStore.ts` demonstration fixtures (or shows freshly merged live backend if recorded after `ml -> develop` merge).
- [ ] Never cite unmeasured campus survey percentages or fabricated CO2 numbers in ad-libbed remarks.
- [ ] Paste final public/unlisted YouTube URL or Google Drive *"Anyone with the link"* URL into Slide 7 `[PASTE 2–3 MINUTE DEMO VIDEO LINK HERE]` and re-export PDF (`< 10 MB`).
