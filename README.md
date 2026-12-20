<div align="center">

<img width="100%" src="https://capsule-render.vercel.app/api?type=rect&color=0:1f150d,50:34241a,100:4b3626&height=230&section=header&text=RootCause&fontSize=58&fontColor=8bd450&fontAlignY=40&desc=Crop%20Disease%20Expert%20System%20%E2%80%94%20Every%20Diagnosis%20Comes%20With%20a%20Proof&descSize=18&descAlignY=64&descColor=eef6e0&animation=fadeIn&fontFamily=Georgia" alt="RootCause banner"/>

<br/>

![Python](https://img.shields.io/badge/Python-3.10%2B-8bd450?style=for-the-badge&logo=python&logoColor=1f150d&labelColor=1f150d)
![Rules](https://img.shields.io/badge/Rules-300%2B_Sourced-eef6e0?style=for-the-badge&labelColor=1f150d)
![Verification](https://img.shields.io/badge/Verification-PySAT_%28Glucose3%29-8d918a?style=for-the-badge&labelColor=1f150d)
![Database](https://img.shields.io/badge/Database-SQLite-8bd450?style=for-the-badge&logo=sqlite&logoColor=1f150d&labelColor=1f150d)
![GUI](https://img.shields.io/badge/GUI-Tkinter_%C2%B7_Pixel_Theme-eef6e0?style=for-the-badge&labelColor=1f150d)
![Course](https://img.shields.io/badge/AI_Semester_Project-Fall_2026-8d918a?style=for-the-badge&labelColor=1f150d)

<br/><br/>

**Pick a crop. Tick what you see. Get a diagnosis you can check.**

<br/>

</div>

A diagnostic expert system for crop diseases, built with **Python, SQLite, forward-chaining Horn-clause inference, CNF/SAT verification (PySAT)** and a **Minecraft-inspired Tkinter interface**.

> [!IMPORTANT]
> RootCause is decision support for an academic project. It does not replace an agronomist or a laboratory diagnosis. Chemical advice is deliberately generic and always requires checking the product label and local regulations.

---

## ◈ What It Does

Pick a crop, tick the symptoms you can see, add weather and field conditions, and RootCause derives the likely disease, how fast it can spread and a prioritised, safety-checked action plan.

Every conclusion comes with a **proof chain**, a **plain-English justification with source citations**, and an independent **SAT check**.

### The Hotbar

| 🍊 | 🥭 | 🍇 | 🍅 | 🥔 | 🫑 |
|:-:|:-:|:-:|:-:|:-:|:-:|
| Orange | Mango | Grapes | Tomato | Potato | Pepper |

Six crop slots in the Field Journal. Click one, and the symptom checklist changes to match.

![Field Journal](interface/field_journal.PNG)

---

## ◈ Features

- **Role-gated single-window GUI:** Farmer (guest or standard) and Admin access in one `CropExpertApp` window, with a custom pixel-art / cobblestone theme (`PixelPanel`, `PixelButton`, `CraftingProgressBar`, `PixelScrollFrame`).
- **Forward-chaining inference engine:** evaluates crop, symptom and environment atoms against active Horn-clause rules stored in SQLite, resolves priority-based conflicts and produces readable justifications.
- **Large, sourced rule base:** 300+ rules, each carrying the codes of the sources it was written from.
- **Live proof stream:** a three-column Field Journal with clickable crop slots (Orange, Mango, Grapes, Tomato, Potato, Pepper), crop-specific symptom checklists, environment toggles and an animated proof-chain stream.
- **Formal verification (CNF + PySAT):** the knowledge base is converted to Conjunctive Normal Form (`CNFVerifier`) to check that KB + facts are satisfiable and that the conclusion is entailed (`KB + facts + NOT conclusion` is UNSAT), using PySAT's `glucose3`.
- **Role-gated Rule Manager:** an admin-only, three-column editor to browse, create, edit, enable/disable and delete rules, with an automatic CNF/SAT consistency check before anything is saved.
- **Report export:** diagnostic reports, live proof traces and CNF/SAT logs can be exported to `.txt`, `.md`, JSON or CSV.

---

## ◈ How It Works

```mermaid
flowchart LR
    A[Crop, symptoms,<br/>environment] --> B[Atoms in<br/>working memory]
    B --> C[Active Horn rules<br/>from SQLite]
    C --> D[Conflict<br/>resolution]
    D --> E[Forward chaining]
    E --> F[Proof trace +<br/>explanation]
    E --> G[CNF conversion]
    G --> H[PySAT glucose3:<br/>consistency + entailment]
    F --> I[Field Journal,<br/>results, export]
    H --> I
```

1. The user selects a crop and enters symptoms, weather, growth stage, harvest window and field conditions.
2. Inputs become **atoms** (true/false statements) in working memory.
3. Applicable rules are collected, and **conflicts are resolved by rule priority**.
4. The engine fires rules until nothing new can be derived, recording a **trace**.
5. The `ExplanationBuilder` turns the trace into a proof chain and a plain-English report that cites each rule's sources.
6. The knowledge base, the facts and the negated conclusion are converted to **CNF** and checked with **PySAT**. If the SAT check and the engine ever disagree, the interface flags it.

---

## ◈ Knowledge Base

Every statement the system reasons about is an **atom**, and the prefix tells you its role in the chain:

| Prefix | Role | Example |
|---|---|---|
| `Crop_` | Which crop | `Crop_Tomato` |
| `Sym_` | A symptom you observe | `Sym_ConcentricRings` |
| `Wx_` | Weather and field conditions | `Wx_HumidityHigh` |
| `Sus_` | The disease the rules point to | `Sus_Tomato_LateBlight` |
| `Risk_` | How fast it can spread | `Risk_HighSpread` |
| `Act_` | A recommended action | `Act_RemoveInfectedLeaves` |
| `Safe_` | A safety check on that action | `Safe_CheckLabelPHIandREI` |
| `Path_` | Shared pathogen knowledge, reused across crops | |

A diagnosis climbs this ladder one rung at a time (simplified):

```
 FACTS     Crop_*   Sym_*   Wx_*              what you picked
             └────────┼───────┘
 RULES     Horn clauses, lowest priority number fires first
                      ▼
 DISEASE   Sus_*                              what it is likely to be
                      ▼
 RISK      Risk_*                             how fast it can spread
                      ▼
 ACTION    Act_*  ──▶  Safe_*                 what to do, then the label / PHI / REI check
                      ▼
 PROOF     trace ──▶ CNF ──▶ PySAT            KB + facts + NOT conclusion = UNSAT  ✔
```

- **Rules:** Horn clauses of the form `A AND B AND ... THEN C`, each with a module, a numeric priority (lower fires first), a status (active or disabled), an explanation template and source codes.
- **Safety first:** chemical recommendations chain to safety rules that force a check of the product label, pre-harvest interval (PHI) and restricted-entry interval (REI), and a short harvest window can block a treatment.
- **Shared pathogen layer:** diseases that occur on several crops (for example late blight on tomato and potato) share their knowledge through `Path_` atoms, so it is written once.
- **Storage:** four SQLite tables: `users`, `atoms`, `rules` and `rule_conditions`.
- **Sources:** university extension publications, government agriculture pages and peer-reviewed papers. Thresholds with no published source (for example lesion-coverage bands for severity) are marked as design decisions.

---

## ◈ Project Structure

```text
rootCause/
|
├── core/
│   ├── engine.py            # Forward-chaining InferenceEngine and DB loaders
│   ├── explainations.py     # ExplanationBuilder and source loader
│   ├── models.py            # Atom, Rule and InferenceResult models
│   └── verify.py            # CNF conversion and PySAT satisfiability/entailment checker
|
├── data/
|   ├── seed/                # atoms, rules for six crops & sources
│   └── expert_system.sqlite # SQLite knowledge base
|
├── db/
│   ├── auth.py              # Authentication module
|   ├── database.py          # Database operations
|   └── schema.sql           # Database schema
|
├── gui/
|   ├── app.py               # Crop Expert App shell
|   ├── login_view.py        # Sign-in card and Farmer guest access
|   ├── diagnose_view.py     # 3-column Field Journal
|   ├── results_view.py      # Fired rules, justification panel and SAT/CNF verification
|   ├── admin_view.py        # 3-column Admin Rule Manager and atoms reference list
|   └── theme.py             # Palette, fonts, canvas bevels and custom widgets
|
├── kb/
|   └── loader.py            # Operations for loading the KB into Database
|
├── scripts/
|   ├── build_db.py         # Script to build and populate the database
|   └── run_cases.py        # Script to run the test cases 
|
├── tests/
|   └── cases.json          # Test-cases
|
├── main.py                  # Entrypoint
├── requirements.txt         # Python dependencies
└── README.md
```

---

## ◈ Requirements and Setup

- Python **3.10+** (`tkinter`, `sqlite3`, `dataclasses` and `pathlib` are in the standard library)
- PySAT for CNF/SAT verification

```bash
git clone https://github.com/MuhammadAhmadHamim/rootCause.git
cd rootCause
pip install -r requirements.txt
```

`requirements.txt`:

```text
python-sat>=1.8.22
```

Optional: install **Pillow** if you want to use external image sprites with `SpriteCache`.

---

## ◈ Usage

Run from the project root:

```bash
python main.py
```

Use a different SQLite database by passing its path:

```bash
python main.py path/to/expert_system.sqlite
```

### Typical session

1. Sign in, or choose **Continue as Farmer**.
2. In the **Field Journal**, click a crop slot, then tick the symptoms you observe.
3. Add environment toggles, growth stage, days until harvest and field conditions.
4. Press **Run Forward Chaining** and watch the proof stream.
5. Open **Inference Rules** for the justification and the SAT verification, and **Export Report** if you need a copy.

---

## ◈ Login and Roles

If `db/auth.py` is present, `main.py` authenticates against the SQLite `users` table (it looks for `authenticate_user`).

Following are the **demo credentials**:

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Farmer | `farmer` | `farmer` |

> [!WARNING]
> Demo mode is for development only. Remove it and use real accounts with hashed passwords before any real deployment.

Non-admin users can run diagnoses and view proofs and SAT results. For them, the **Admin Settings / Rule Manager** tab shows a lock overlay and rule edits are refused.

---

## ◈ GUI Overview

<details>
<summary><b>🔑 Knowledge Base Sign-In</b> &nbsp;|&nbsp; <code>gui/login_view.py</code></summary>
<br/>

Login card with Enter-key submission, inline error feedback, **Sign In**, **Continue as Farmer** and an upfront admin-only notice.

</details>

<details>
<summary><b>📓 Field Journal</b> &nbsp;|&nbsp; <code>gui/diagnose_view.py</code></summary>
<br/>

| Column | What it holds |
|---|---|
| **Left: Field Observations** | Pixel-art crop selector, crop-specific symptom checkboxes and shared environment and field toggles |
| **Centre: Crafting Proof Chain** | Progress bar and an animated trace that streams each fired rule |
| **Right: Diagnosis and Field Remedy** | Diagnosis title, priority badge, symptom match meter, confidence, recommended actions and cited source codes |

</details>

<details>
<summary><b>📜 Inference Rules</b> &nbsp;|&nbsp; <code>gui/results_view.py</code></summary>
<br/>

Fired rules with per-rule justification and a full SAT/CNF panel: solver, clause count, satisfiable, `entailment_verified`, contradictions and the CNF conversion log.

</details>

<details>
<summary><b>🛠️ Admin Rule Manager</b> &nbsp;|&nbsp; <code>gui/admin_view.py</code></summary>
<br/>

Browse rules as `[ON/OFF] CODE (P:prio) IF ... -> THEN ...`, edit fields in a compact form, pick valid atom names from a reference list, and save, toggle or delete rules with pre-save SAT checks.

</details>

---

## ◈ Verification

- **Pipeline wiring:** `build_diagnosis_pipeline(db_path)` in `main.py` loads atoms, active rules and sources, runs `InferenceEngine`, builds the explanation report, extracts the trace and priority conflicts, and runs `CNFVerifier`.
- **Rule validation:** `build_rule_validator(db_path)` temporarily substitutes an edited rule into the knowledge base CNF and checks satisfiability with PySAT `glucose3` before changes are committed to SQLite.
- **Entailment by refutation:** a conclusion is verified when `KB + facts + NOT conclusion` is unsatisfiable. A mismatch between the engine and the SAT result is reported in the interface.

---

## ◈ Limitations

- Decision support only; it does not replace an agronomist.
- Most knowledge sources are North American extension and government publications, so product registrations, labels and safe intervals may differ in your country. Chemical rules are kept generic for this reason.
- Reasoning is propositional and deterministic, with no probabilities.
- Symptom entry is manual, so results depend on what the user observes.

---

## ◈ Credits

Built as an Artificial Intelligence semester project by  two **Members**.

Knowledge was written from university extension and government publications, each cited by code on the rule that uses it. Verification uses [PySAT](https://pysathq.github.io/) with the Glucose3 solver.

---

<div align="center">

<img width="100%" src="https://capsule-render.vercel.app/api?type=waving&color=0:4b3626,50:34241a,100:1f150d&height=100&section=footer&animation=fadeIn" alt="footer"/>

*Every diagnosis shows its work.*

</div>