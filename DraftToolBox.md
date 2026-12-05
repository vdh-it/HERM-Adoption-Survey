# DraftToolBox: Analysis Toolbox for the EA and HERM Adoption Survey

**Status:** phases 0–3 implemented, plus `synth.py` and `duration.py` (section 15) · **Last updated:** 2026-12-05
**Related:** `AGENTS.md` (rules), `Analysis-Matrix.md` (analysis), `LamaPoll_Codebook.pdf`, `LamaPoll_ExportCodes.md`, `tools/` (implementation), `codebook/` (generated codebook)

This plan describes a toolbox that turns LamaPoll raw exports into one canonical, agent-friendly JSONL format and builds chainable filters, tables, statistics and charts on top of it. Section 15 records what is implemented and what the implementation found.

---

## 1. Goals and constraints

**Goals**

1. Select a data snapshot reproducibly (newest, or chosen on the command line) and record it with a checksum.
2. Transform every export, whatever its format, into **one canonical record format**. All later tools read only this format.
3. A machine- and human-readable codebook controls column names, short forms, options, pages and question sets.
4. Filters and selections chain through Unix pipes, are validated against the codebook, and fail loudly instead of silently returning 0 rows.
5. Tables, statistics and charts reuse the same building blocks.

**Constraints**

- **Privacy first** (`AGENTS.md` rule 2). By default the tools print aggregates to the terminal. Individual records leave a tool only as a file under `data/derived/` or through an explicit pipe switch (section 7.5). Free text is hidden by default.
- **Storage.** Derived data with personal content stays under `data/derived/`, which `data/` in `.gitignore` already excludes. Only code and the codebook (which holds no response values) go into git.
- **Dependencies.** The core tools (`select`, `transform`, `filter`, `build_codebook`) use only the Python 3.12 standard library. Statistics and charts use the packages listed in section 10.
- **Location.** The survey scripts live in `tools/` (decision of 2026-12-03). The landscape scripts were moved to `landscape/`, which is not in git (D14).

---

## 2. Decisions of 2026-12-03

| No. | Topic | Decision |
|---|---|---|
| D1 | Export format | Both export kinds can be pulled. The tools must give **identical canonical records** from the label export and the code export (section 5.2). |
| D2 | Missing-value codes | Set in the LamaPoll export dialogue and documented in `LamaPoll_ExportCodes.md` (section 3.2). The toolbox reads them from that file. |
| D3 | Codebook source | `LamaPoll_Codebook.pdf` is the only codebook export available. |
| D4 | Link attributes | Links with more attributes create more columns; the order of the attributes is arbitrary. |
| D5 | "(filtered)" | This is a filter chosen in the export dialogue. Recent exports are complete raw data. Data rule 13 is applied by the toolbox (`--preset analysis`), never by the file name. |
| D6 | Variable ID | `q<LamaPoll question number>`. For selecting variables and filter values the Blueprint is not relevant; codebook and filters follow LamaPoll. The Blueprint remains the source of truth for the instrument design (`AGENTS.md` rule 3); its numbering is kept as an alias (`bp`) for the Analysis Matrix. |
| D7 | Codebook format | JSONL for machines plus generated Markdown for people. No translated question titles. |
| D8 | Location | `tools/` |
| D9 | Charts | Vega-Lite rendered with vl-convert; matplotlib as fallback; Typst for PDF reports. |
| D10 | Minimum cell size | 5 |
| D11 | Storage format | JSONL only; no SQLite. |
| D12 | Language | Toolbox documents and code in English. |
| D13 | Several distribution values | A response counts for **every** channel in its link (`_meta.channels` is a list). Channel tables therefore can add up to more than n; `tab.py` says so in a footnote. |
| D14 | Migration scope | The tracked `qa/` files move to `tools/` with `git mv`. The landscape scripts (`landscape_analysis.py`, `open_science_hub_search.py`) stay where they are for now; they will move to another repository later (revised 2026-12-03). On 2026-12-05 they were moved to `landscape/` together with their outputs and `test_landscape_analysis.py`; `.gitignore` excludes `landscape/`. |
| D16 | Slugs | Workflow of section 6.5 agreed: rule-based proposal in `codebook/overrides.toml`, one review, then frozen. |
| D15 | Installation | Done on 2026-12-03 and verified: scipy 1.11.4, statsmodels 0.14.1, matplotlib 3.6.3 (apt); vl-convert-python 1.9.0 in `.venv` (SVG and PDF rendering tested); Typst 0.15.1 (snap). |

---

## 3. Findings from the exports

Only structure, headers and aggregated value patterns were inspected. Files: the 18 CSV files in `data/` and the code export of 2026-12-03 (still in `~/Downloads`; to be moved to `data/`).

### 3.1 Export kinds

| Property | Label export | Code export |
|---|---|---|
| Headers | `Question 11 - Current status …` (English UI) or `Frage 11 - …` (German UI); metadata in UI language (`completed` / `abgeschlossen`, `Duration for Page 1 (in s)` / `Dauer für Seite 1 (in s)`) | `vID`, `V1 … V185`, `V5.1` (Other text), `V24.C1` (matrix row), `vCOMPLETED`, `vATTR1 …`, `vPAGETIME1 …` |
| Single select | option text | numeric code |
| Multi select | one column per option; option text or empty | one column per option; `1` = ticked, `-1` = not ticked, `-2` = not seen |
| Matrix | one column per row; column label (`Established`, `Pilot` …) | one column per row; column code 1–5 |
| Missing values | empty cell | codes as in section 3.2 |
| Encoding, delimiter | UTF-8 with BOM; `,` since November (`;` in some October variants) | UTF-8 with BOM; `,` |

Question texts and option labels are English in both UI languages. The German/English difference affects only question prefixes, `Input for` / `Eingabe für` and metadata names.

### 3.2 Missing-value codes (`LamaPoll_ExportCodes.md`)

| Code | Meaning | Seen in 2026-12-03 export |
|---|---|---|
| `-1` | no response (question shown, nothing submitted); for a multi-select option: not ticked | yes |
| `-2` | not seen | yes |
| `-3` | empty number input | no (no number inputs) |
| `-4` | empty text input | yes |
| `-5` | value of a "no answer" option | no |

Text inputs never get `-2`: an empty text field is `-4` whether or not it was shown. Whether a text field was seen therefore has to come from its parent question or its page (section 5.4).

### 3.3 Column count and link attributes

- Every file is rectangular: each data row has exactly as many fields as the header.
- Header width: 238 columns from 2026-10-26 to 2026-12-02 (label exports, attributes 1–3); **239 columns** on 2026-12-03 (code export with `vATTR4`). The width differences in the same-day variants of 2026-10-07 (232, 235, 238) predate the field phase; their cause is unknown.
- The attributes confirm D4. On 2026-12-03, two responses have four attributes: `Country_DE`, `Distribution_Projects`, `main`, `Distribution_SIG`. That is **two distribution values in one link**.
- Consequences:
  - Attributes are parsed **by prefix**, never by position: `Country_*` → country, `Distribution_*` → channel(s), `main` / `reminder` → wave. Any other value is reported as unknown.
  - The number of attribute columns is open-ended; the reader accepts `Attribute N` / `Attribut N` / `vATTRN` for any N.
  - Several `Distribution_*` values are kept as a list, and the response counts for each channel (D13).
  - The header fingerprint ignores the attribute and page-time count, so an added attribute column does not break processing. Any other change in the header stops processing.

### 3.4 Text content

- The latest label export has 28 fields with embedded line breaks (free text).
- In label exports LamaPoll alters option texts: it **removes commas** ("Risk security or compliance analysis"), leaves **trailing spaces** ("Zachman Framework␣") and inserts **non-breaking spaces** (the Leave option of question 1). Matching against the codebook therefore needs a normal form (section 5.3).

### 3.5 Pages and break-offs

The survey has 12 pages. LamaPoll's PDFs contain no page numbers, but the code export reveals them. Among completed responses, a choice variable is seen (`≠ -2`) exactly when the time of its page is above 0. This allows the page of every question to be inferred (section 6.3). The inference is clean for whole pages; questions shown conditionally within a page fit less well and need manual confirmation.

**Is there a page time for an abandoned page?** The data answer this question:

| Question (page) | Code | Page time > 0 | Responses |
|---|---|---|---|
| Q3 Country (first Section 1 page) | answered | yes | 142 |
| | `-1` | yes | 95 |
| | `-1` | **no** | **42** |
| | `-2` | no | 8 |
| Q11 EA status (own page) | `-1` | **no** | **8** |
| | `-2` | no (previous page has time) | 13 |

**Conclusion:**

- LamaPoll writes a page time only when a page is **submitted**.
- The questions on the page where a person stopped are coded `-1`, as if they had been skipped on purpose, but that page has no page time.
- The abandoned page of an incomplete response is therefore the first page after the last page with a time. Its `-1` codes mean **not submitted**, not item non-response (Analysis Matrix F‑9, F‑13).
- The 13 responses with `-2` on Q11 after a submitted previous page are unexplained. They could be closing between pages or a routing effect. They are flagged, not reinterpreted.

### 3.6 Three numbering systems

| System | Example | Use in the toolbox |
|---|---|---|
| LamaPoll question | `Question 11` → **`q11`** | canonical ID for variables and filters (D6) |
| LamaPoll variable | `V23`, `V24.C1` | code export columns; alias |
| Blueprint | `2.1` | alias (`bp`), so that the Blueprint-numbered definitions in `Analysis-Matrix.md` can be implemented; not used to resolve filter values |

---

## 4. Architecture

```
data/*.csv ──► select.py ──► transform.py ──► data/derived/<snapshot>/responses.jsonl   (analysis)
                                   │                                restricted.jsonl  (contact/PII)
                                   │                                manifest.json
                                   └── reads codebook/codebook.jsonl + LamaPoll_ExportCodes.md

LamaPoll_Codebook.pdf ─┐
export headers ────────┼──► build_codebook.py ──► codebook/codebook.jsonl + codebook/codebook.md
code export (codes) ───┘          ▲
                                  └── codebook/overrides.toml  (slugs, short names, sets, presets, page confirmations)

responses.jsonl ──► filter.py ──► filter.py ──► … ──► tab.py / stats.py / plot.py / check.py
```

**Directory layout**

```
tools/
  select.py  transform.py  filter.py  build_codebook.py   # core, phases 1–3
  tab.py  derive.py  check.py  duration.py               # phase 4
  stats.py  plot.py  export_public.py  synth.py          # phases 5–6
  lib/  readers.py  codebook.py  expr.py  privacy.py  normalise.py  jsonl.py
codebook/
  codebook.jsonl  codebook.md  overrides.toml
tests/
  fixtures/    # synthetic exports only
```

**Migration into `tools/`:**

- `qa/duration_stats.py` becomes `tools/duration.py`, rebuilt on the toolbox.
- `tests/test_duration_stats.py` follows it.
- Done with `git mv`: `qa/duration_stats.py` → `tools/duration_stats.py`, unchanged and still tested by `tests/test_duration_stats.py`. `tools/duration.py` is the rebuild on the toolbox. Because it gives the same report, `duration_stats.py` moved on to `tools/legacy/` on 2026-12-05 (its data path and the test's `sys.path` line were adjusted); Analysis Matrix F1-35 now cites `duration.py`.
- `qa/eval_survey_flow.py`, `qa/stats_summary.py` and `qa/synthetic_responses.csv` use the outdated numbering of 2026-09-01. They moved to `tools/legacy/` (history kept); `synth.py` replaces them.
- The landscape scripts are not part of this migration (D14).

**Common conventions:**

- Every tool has `--help`.
- Exit codes: 0 ok, 1 data error, 2 usage error (e.g. unknown option), 3 privacy block.
- `--json` gives machine-readable output.
- `data/derived/latest.txt` names the newest snapshot. It is a pointer file rather than a symlink (confirmed 2026-12-05): symlinks need extra rights on Windows, are skipped or duplicated by sync services, archives and Zenodo packages, and agents and editors follow them differently; a text file works everywhere and is written atomically (`paths.write_pointer`). Every tool resolves `latest` through `tools/lib/paths.py`: as a bare argument (`tools/derive.py latest`), as a path component (`data/derived/latest/fig/x.svg`) and as output (`-o latest/x.jsonl` writes into the snapshot; no directory called `latest` is ever created). A snapshot directory as input stands for its `responses.jsonl`. The pointer must hold one existing snapshot name (no path, no `..`); a Windows line end is accepted. In a shell: `data/derived/$(cat data/derived/latest.txt)`. Tests: `tests/test_toolbox_paths.py`.

---

## 5. `transform.py` and `select.py`

### 5.1 `select.py`: choosing the snapshot

**What it records for each file:**

- date from the file name, UI language (`de` / `en`)
- kind (`labels` / `codes`), delimiter
- rows, columns, header fingerprint, SHA-256
- whether the file matches the codebook

**Selection rule:**

1. Sort by the **date in the file name**, not by mtime, because mtime is unreliable under the sync tool.
2. If several files share the newest date, prefer the code export (more precise status, section 5.4), then the plain comma CSV over variants, then the name without `(1)`. If a tie remains, stop with a list instead of guessing.
3. A file whose fingerprint does not match the codebook is only selected with `--allow-schema-mismatch`.

```bash
tools/select.py                        # path of the newest matching export
tools/select.py --list [--json]        # all exports with classification
tools/select.py --date 2026-12-03
tools/select.py --kind labels          # override the preference for code exports
tools/select.py --path "data/…csv"     # describe and check one file
```

### 5.2 Format independence (D1)

The input layer has one reader for each export dialect: label export in English UI, label export in German UI, and code export. Each reader yields the same internal form: question column → raw value, plus metadata. After that point, every step works on the codebook alone.

| Step | Label export | Code export |
|---|---|---|
| Identify the column | header text → codebook (`header_en` / `header_de`) | `V…` → codebook (`var`) |
| Identify the value | normalised text → option slug | numeric code → option slug |
| Missing value | empty cell | `-1` … `-5` per `LamaPoll_ExportCodes.md` |

**Guarantee:**

- Choice values are identical for both export kinds. Free text is identical up to the export delimiter, which LamaPoll removes from all texts (F12, section 15.3).
- Only the precision of `_status` differs (section 5.4).
- A regression test checks the guarantee whenever a label export and a code export of the same day exist. It compares all answer values and reports differences as counts per variable.

### 5.3 Canonical record

One line is one LamaPoll response, and **every record has the same set of keys**: all codebook variables, with `null` when there is no value. This normalises row length at the level of the canonical format.

```json
{"rid":"…","snapshot":"2026-12-03","source_kind":"codes",
 "q1":"participate","q3":"de","q5":"university","q5_other":null,
 "q8":["architect","cio"],"q8_other":null,
 "q11":"early",
 "q12":{"central_it":"established","central_admin":"early","decentral_it":null,"faculties":null,"other":null},
 "q13":null,
 "q24":{"brm":"pilot","drm":"evaluating","arm":null,"trm":null,"srm":null},
 "q30":"<free text>",
 "_meta":{"completed":true,"response_rate":63.4,"duration_s":1043,"pages_s":[12,40,…],
          "last_page":12,"abandoned_page":null,"start":"…","end":"…","language":"en",
          "country":"DE","channels":["ZKI"],"wave":"main","device":"PC/Desktop","inst_key":"<hash>"},
 "_status":{"q13":"not_seen","q29":"no_response"}}
```

- **Single select:** option slug from the codebook. The full label and the numeric code can be looked up in the codebook.
- **Multi select:**
  - A list of slugs.
  - No ticked option gives `null`, as for every unanswered question; `_status` says why (`no_response`, `not_seen`, `not_submitted`). An empty list would differ between the export kinds and break D1.
  - "Other" text goes into `qN_other`.
- **Matrix:** an object mapping each row to a column slug; the ordinal codes (1 = Established …) are in the codebook.
- **Free text:** the original string, flagged as `free_text` in the codebook.
- **Raw values:** `--keep-raw` adds `_raw` with the unchanged export value, for checks.

**Line breaks in JSONL:**

- `json.dumps` always escapes `\n`, `\r` and `\t`, so embedded line breaks cannot break a record. The original text is preserved.
- With `ensure_ascii=False`, three characters stay unescaped: `U+2028`, `U+2029` and `U+0085`. Python's `str.splitlines()` splits on them. The writer therefore escapes them explicitly.
- The reader always iterates over the file object (`for line in f`) and never calls `read().splitlines()`.

**Normal form for matching labels:** Unicode NFC, NBSP → space, commas removed, whitespace collapsed and trimmed, casefold. Texts that cannot be matched stop processing (`--strict`, the default). With `--lenient` they go to `unmatched.json` (column, normalised text, count). Values from free-text columns are never written there.

**Numbers:**

- `63,4%` → `63.4`
- `hh:mm:ss` (with or without a leading space) → seconds
- page times → a list

### 5.4 Status of unanswered questions

| Status | Code export | Label export |
|---|---|---|
| `not_seen` | `-2`; for text fields: parent question or page not seen | page time of the question's page is 0 and the page is not the abandoned page |
| `not_submitted` | incomplete response, question on the abandoned page (section 3.5), code `-1` / `-4` | incomplete response, question on the abandoned page, empty |
| `no_response` | `-1`, page submitted; multi select: all options `-1` | empty, page time > 0 (conditionally shown questions on the page cannot be told apart from skipped ones) |
| `empty` | `-3`, `-4` on a submitted page | – (folded into `no_response`) |
| `no_answer_option` | `-5` | – |

The code export gives the more precise status, which is why `select.py` prefers it. Answer values are the same in both cases (D1).

**Derived fields:**

- `_meta.abandoned_page` is the first page after the last page with a time; it applies only to incomplete responses.
- `_meta.last_page` is the last page with a time.

### 5.5 Separating personal data

`transform.py` writes two files:

- **`responses.jsonl`** holds the analysis data. It does **not** contain e-mail, name, institution name (Q2), contact e-mail (Q46), referrer, browser or operating system. For the duplicate check (`DUPLICATE_INSTITUTION_FLAG`) it carries `_meta.inst_key`, a salted hash of the normalised institution name. The salt is a local file outside git.
- **`restricted.jsonl`** holds `rid` plus the removed fields. It is meant only for the Data Steward and the Case and Follow-up Screener (`AGENTS.md` 4.3, 4.6).

### 5.6 Manifest

`data/derived/<snapshot>/manifest.json` records:

- source file, SHA-256, header fingerprint, UI language, export kind, delimiter
- codebook version (hash), toolbox version (git commit), timestamp
- row counts: total, participate, preview, leave, completed, incomplete
- number of unmatched texts and of unknown attribute values

```bash
tools/transform.py "$(tools/select.py)"     # → data/derived/2026-12-03/, updates latest.txt
tools/transform.py --check-only             # match against the codebook, write nothing
```

---

## 6. `build_codebook.py`: the codebook as control file

### 6.1 Sources

1. **`LamaPoll_Codebook.pdf`** supplies question number, type (single, multi, matrix, input, dropdown), mandatory flag, "bedingt sichtbar" (shown conditionally), V-codes, and numeric codes with labels for single selects and matrix columns. The PDF overview does not list multi-select options; their labels come from the headers.
   - Extraction uses `pdftotext -raw`. Labels wrap over several lines and must be rejoined, including hyphenation such as "Einfach-/Auswahl".
   - The parser is the most fragile part of the toolbox. Its output is therefore compared with the export headers and with `overrides.toml`.
2. **Export headers.** One code export and one label export of each UI language give:
   - full question titles (the PDF truncates them)
   - multi-select option labels and matrix rows
   - the column mapping `V…` ↔ `Question N - …` ↔ `Frage N - …`, aligned by position within each question block (the order of question columns is the same in all exports)
3. **Code export, choice codes only.** These are used to infer the page of each question (section 6.3). Values of text variables are never read.
4. **`codebook/overrides.toml`** is maintained by hand. It holds:
   - slugs (short forms) for options and matrix rows, and short names for questions
   - question sets and presets
   - Blueprint aliases (`bp`)
   - page confirmations

`build_codebook.py` cross-checks sources 1–3 and prints a **mismatch report**: missing options, different texts, order, type, and inferred page versus confirmed page. It does not resolve mismatches silently.

**Privacy rule:** `build_codebook.py` reads headers and the status codes of choice variables only. It never reads values of text variables. No response value can therefore reach the codebook, which is tracked in git.

### 6.2 `codebook.jsonl` (D7)

There is one line per question. Each line holds the options and matrix rows of that question, so `grep '"id":"q11"'` or `jq 'select(.id=="q11")'` returns everything about it.

```json
{"kind":"question","id":"q11","var":"V23","bp":"2.1","type":"single","page":3,"required":false,"conditional":false,
 "title":"Current status of Enterprise Architecture at your institution","short":"EA status",
 "header_en":"Question 11 - Current status of Enterprise Architecture at your institution",
 "header_de":"Frage 11 - Current status of Enterprise Architecture at your institution",
 "options":[
   {"slug":"established","code":1,"label":"Established operational practice","ordinal":1},
   {"slug":"early","code":2,"label":"Early operational practice / currently being established","ordinal":2},
   {"slug":"exploring","code":3,"label":"Exploring or planning EA","ordinal":3},
   {"slug":"none","code":4,"label":"No EA practice","ordinal":4},
   {"slug":"dk","code":5,"label":"Don't know / Cannot assess","dont_know":true}],
 "free_text":false,"pii":false,"sets":["ea_core"]}
```

Further record kinds in the same file:

- `{"kind":"meta",…}`: metadata columns in English, German and the code export (`completed` / `abgeschlossen` / `vCOMPLETED` …)
- `{"kind":"set",…}`: question sets (`profile`, `ea_core`, `herm_usage`, `barriers`, `support`, `follow_up`, `free_text`, `pii`, one set per page)
- `{"kind":"preset",…}`: named filters, for example:
  - `analysis`: `q1=participate`, data rule 13
  - `completed`, `incomplete`, `previews`, `leavers`
  - `heavy_users`, `short_path`: the groups of `duration_stats.py`
- `{"kind":"missing_codes",…}`: copied from `LamaPoll_ExportCodes.md`
- `{"kind":"version",…}`: hash of the content and the sources

`codebook.md` is generated from the same data. For each question it shows the IDs (q, V, bp), type, page, options with slug, code and label, and the flags. It serves people and an agent's first look alike.

```bash
tools/build_codebook.py                    # rebuild codebook.jsonl + codebook.md, print mismatch report
tools/build_codebook.py --show q11         # readable entry for one question
tools/build_codebook.py --search HERM      # find questions by title or option
```

### 6.3 Page inference

Among completed responses, the page of a choice question is the page whose time > 0 best matches "code ≠ `-2`". Pages must not decrease along the question order. A text field inherits the page of its parent question. Questions shown conditionally within a page fit less well; their page is confirmed in `overrides.toml`. The page map is required for `not_submitted` (section 5.4), for `duration.py` and for the per-page break-off report.

### 6.4 Header styles

The reader recognises both LamaPoll conventions and the code export. On output, `--headers` selects the style:

| `--headers` | Example |
|---|---|
| `id` (default) | `q11` |
| `var` | `V23` |
| `en` | `Question 11 - Current status …` |
| `de` | `Frage 11 - Current status …` |
| `short` | `EA status` |
| `bp` | `2.1` |

### 6.5 Slugs and short names

**What they are.** A slug is the short, stable name of an answer option, a matrix row or a multi-select item. It is used in filters (`q1=preview`), in the canonical records (`"q11":"early"`), in sub-variable paths (`q12.central_it`) and in table and chart labels. A short name labels a whole question (`EA status`).

**Where they come from.** They exist in no source. The LamaPoll codebook gives numeric codes and full labels; the exports give full labels. The short forms used in this plan, such as `preview`, `early` or `central_it`, are examples. The slugs therefore have to be created once.

**What is expected of a slug:**

| Requirement | Reason | Example |
|---|---|---|
| Unique within its question | A filter value must resolve to exactly one option. | `q8`: `architect`, `strategy`, `cio`, `cdo` |
| Lower case ASCII, `snake_case`, no spaces | Can be typed in a shell and used in `jq` paths without quoting. | `central_admin` |
| Short but readable | It appears in commands, tables and charts. | `Early operational practice / currently being established` → `early` |
| The same option gets the same slug in every question | Filters and derived variables can be written uniformly. | `Don't know / Cannot assess` → `dk`; `Other` → `other`; `None of these` / `None currently` → `none` |
| Aligned with the Analysis Matrix where it names categories | Derived variables read like their definitions. | Q21 options aligned with `HERM_ADOPTION_CATEGORY` (non-adoption, considering, pilot, operational, embedded, discontinued) |
| Countries use the ISO code | Matches the `Country_*` link attribute and `Countries.md`. | `DE - Deutschland` → `de` |
| **Stable once released** | Scripts, presets, derived variables and saved commands depend on them. A renamed slug breaks them. | Renaming needs an alias entry, not an edit. |

**Proposed workflow:**

1. `build_codebook.py --propose-slugs` generates a proposal for every option and question by rule:
   - standard tokens for recurring options (`dk`, `other`, `none`)
   - ISO codes for countries
   - otherwise the first significant words of the label, shortened and deduplicated within the question
   It writes the proposal to `codebook/overrides.toml`, with the full label as a comment next to each slug.
2. **One review by you.** You go through `codebook.md` and correct the slugs in `overrides.toml`. Rule-based slugs are usually fine; the review should focus on the questions used most in filters and derived variables: Q1, Q5, Q8, Q9, Q10, Q11, Q12, Q20, Q21, Q24 and the Section 5 questions.
3. After the review, the slugs are frozen. `build_codebook.py` keeps them and flags only new or changed options in the mismatch report. A later change keeps the old slug as an alias, so existing commands keep working.

Agents may propose slugs, but they enter `overrides.toml` only after your review.

**Scale:** 48 questions with about 180 options, items and matrix rows, plus about 45 countries (ISO codes, no review needed).

---

## 7. `filter.py`: selecting rows and columns

### 7.1 Principle

- Reads JSONL from stdin or a file and writes JSONL. Stages **chain through pipes**, and each stage validates against the codebook.
- Several `-w` in one call are combined with AND; `--any` combines them with OR. More complex logic comes from chaining, from derived variables (`derive.py`), or, as a last resort, from `jq`.

### 7.2 Expression language

| Expression | Meaning |
|---|---|
| `q1=preview` | single select equals slug |
| `q1="Preview the questionnaire only. My responses will not be included in the study."` | the same with the full label (normalised comparison) |
| `q1=#2` | the same with the LamaPoll code |
| `q1!=preview` | not equal |
| `q11=established\|early` or `q11 in established\|early` | one of several options |
| `q8 has architect` | multi select contains option |
| `q8 has-all architect\|cio` / `has-any` | all of / at least one of |
| `q12.central_it<=early` | ordinal comparison in codebook order |
| `q13 is answered` / `is missing` / `is not_seen` / `is no_response` / `is not_submitted` | status (section 5.4) |
| `_meta.channels has ZKI` / `_meta.duration_s>600` | metadata |
| `EA_ACTIVE=1` | derived variable (after `derive.py`) |

A value is resolved in this order: slug → `#code` → normalised full label → unique label prefix (only with `--prefix`). An unknown or ambiguous value **exits with code 2** and lists the valid options. This is the main advantage over plain `jq`: a typo cannot produce a silent empty result.

Variables can be named in any form: `q11`, `Q11`, `V23`, `bp:2.1`.

### 7.3 Selecting question sets

```bash
--keep q1,q11,q12            # single variables
--keep set:ea_core           # set from the codebook
--keep page:6-8              # pages
--keep q20-q28               # range of LamaPoll questions
--keep meta:channels,meta:completed
--drop set:free_text
```

**Filtering after selection:**

- Within one call, filters are applied before the projection, so a call can filter on a variable it does not output.
- In a pipe, a later stage that needs a removed variable stops with a clear message ("`q11` was dropped in stage 1") instead of filtering on nothing.

### 7.4 Stream header

The first line of a pipe stream is a header object: `{"_stream":{"snapshot":…,"codebook":…,"fields":[…],"filters":[…]}}`. Every stage therefore knows the snapshot, the codebook version and the filter chain. `tab.py` prints the filter chain as a footnote under each table. `--plain` omits the header for direct use with `jq`.

### 7.5 Privacy block for agents

- **Terminal output** (no `--jsonl`, no `-o`): only `n=…`, the field list and the filter chain.
- **Records:** go to stdout only with `--jsonl`, which is meant for pipes. With `-o`, they go to a file under `data/derived/`; `-o` anywhere else exits with code 3.
- **Free-text and PII fields** are removed by default. `--text` keeps free text, and only together with `-o`.
- **Usage rule** for `AGENTS.md`: "Toolbox pipelines end in an aggregating tool or in a file under `data/derived/`."

### 7.6 Output

- `--format jsonl|tsv|csv`
- `--headers …` (section 6.4)
- `--labels slug|full|code`
- `--count` prints n only

In TSV/CSV, `\n`, `\r` and `\t` in text are written as visible escapes.

### 7.7 Examples

```bash
D=data/derived/latest/responses.jsonl

# Previews per channel
tools/filter.py $D -w q1=preview --jsonl | tools/tab.py _meta.channels

# Data rule 13, then EA operational, then HERM status by EA status
tools/filter.py $D --preset analysis --jsonl \
 | tools/filter.py -w "q11 in established|early" --jsonl \
 | tools/tab.py q21 by q11

# Barrier questions for non-users, as a file for the Quantitative Analyst
tools/filter.py $D --preset analysis -w "q21 in not_considered|previously_used" \
  --keep set:barriers,meta:channels -o data/derived/latest/barriers_nonusers.jsonl
```

---

## 8. Further tools

| Tool | Purpose | Reference |
|---|---|---|
| `tab.py` | Frequencies and cross-tabulations. Multi selects use the correct base (respondents who saw the question). Cells below 5 are suppressed (D10). Output as Markdown, JSON or TSV. Refuses free-text columns. | Analysis Matrix C, D; evidence weight in `AGENTS.md` |
| `derive.py` | Derived variables of Analysis Matrix B (`EA_ACTIVE`, `HERM_ADOPTION`, `EA_COVERAGE_TYPE`, `CHANNEL_TYPE`, `COUNTRY_GROUP`, `FIELD_WEEK`, `PARTIAL_RESPONSE` …) as extra fields. Definitions are declarative, using the expression language of section 7.2. | Analysis Matrix B |
| `check.py` | Checks F0–F13 and F1‑13 to F1‑35. Hard and soft checks are kept apart. Output is a count per check plus a flag in each record. | Analysis Matrix F, F1 |
| `duration.py` | `qa/duration_stats.py` rebuilt on the toolbox: same report, per-page break-offs using `abandoned_page`. A regression test compares its output with `Duration.md` (aggregates only). | F1‑34, F1‑35 |
| `stats.py` | Tests and effect sizes (section 10) | Analysis Matrix D, E |
| `plot.py` | Charts from `tab.py --format json` (section 9). First chart type `strip` exists (section 15.6). | reports |
| `dotplot.py` | Meta-script (section 15.6): `filter.py` → `tab.py` → pooling of small groups → `plot.py strip`. One dot per response, a single-select question on the y axis, groups on the x axis. | reports |
| `export_public.py` | Data rules 12 and 13, disclosure control, Zenodo package with codebook | data rules 12–15 |
| `synth.py` | Synthetic code and label exports generated from the codebook, including pages and missing-value codes. Used for tests and for agent development without real data. | tests |

---

## 9. Charts (D9)

**Requirements:**

- SVG for web and Markdown, PDF for reports
- reproducible from a text specification and produced without a GUI
- every chart shows n and the base; cells below 5 are suppressed; no free text

**Toolchain:**

1. `plot.py` turns an aggregate table (`tab.py --format json`) into a Vega-Lite specification and stores it next to the chart (`fig/q21_by_q11.vl.json`). The data in the specification are **aggregates only**.
2. `vl-convert-python` renders the specification to SVG or PDF in-process, without a browser or Node.
3. For special forms that Vega-Lite handles poorly, matplotlib is the fallback.
4. PDF reports are written as Markdown plus SVG and compiled with Typst.

**Chart types by question type:**

- **Single select:** horizontal bars with n and percentage, in codebook order.
- **Multi select:** horizontal bars whose base is the respondents who saw the question.
- **Matrices Q12 and Q24 (ordinal):** diverging stacked bars, with "Don't know" shown separately.
- **Cross-tabulations:** heat map with cell counts.
- **Field phase:** response curve by `FIELD_WEEK`, with reminder dates from `Distribution.md` marked.
- **Break-offs:** bars by abandoned page.
- **Strip chart (`plot.py strip`, implemented):** one dot per response, groups on the x axis, an ordinal single select on the y axis by codebook rank, "Don't know" in a separate band. The dots are laid out from the cell counts of a two-way table, so the specification still holds aggregates only. Because single dots show cells below 5, such a chart is internal: `plot.py` writes it only under `data/derived/` (exit 3 otherwise).

---

## 10. Statistics

numpy alone is not enough: it has no distributions, p-values, rank tests, tie corrections or exact tests.

| Package (Ubuntu 24.04) | Use |
|---|---|
| `python3-scipy` 1.11.4 (`scipy.stats`) | `ttest_ind(equal_var=False)` (Welch), `mannwhitneyu`, `wilcoxon`, `kruskal`, `spearmanr`, `kendalltau` (tau-b), `chi2_contingency`, `fisher_exact` (2×2 only in 1.11), `permutation_test` (exact or Monte Carlo test for R×C tables), `bootstrap` |
| `python3-statsmodels` 0.14.1 | multiple-testing correction (`multipletests`: Holm, Benjamini–Hochberg), Wilson intervals (`proportion_confint`), logistic regression later |

**How these data should be analysed:**

- **Categorical and ordinal data.** Most variables are categorical or ordinal.
  - Associations: chi-squared, Fisher's exact test for 2×2 tables, or a permutation test for larger tables, each with Cramér's V.
  - Group comparisons: Mann–Whitney U or Kruskal–Wallis, with rank-biserial r or Cliff's delta.
  - Correlations: Spearman or Kendall tau-b.
  - t-tests apply only to metric quantities (duration, counts such as `HERM_TASK_COUNT`). These are usually skewed, so the t-test is reported as a sensitivity check next to the rank test.
- **Small n.** Use exact tests and give effect sizes with confidence intervals before p-values; give proportions with Wilson intervals.
- **Exploratory inference.** The sample is not random, and some institutions have several respondents (Analysis Matrix E3). Results are repeated at institution level as a sensitivity check, and reporting follows Analysis Matrix G.
- **Multiple testing.** A series of tests always gets a Holm or BH correction, and the number of tests is reported.

`stats.py` reports n per group, test, statistic, corrected p, effect size and CI, as JSON and as a line in the findings format of `AGENTS.md`.

```bash
tools/filter.py $D --preset analysis --jsonl | tools/derive.py --jsonl \
 | tools/stats.py assoc q21 q11 --test permutation --effect cramers_v
tools/filter.py $D --preset completed --jsonl | tools/derive.py --jsonl \
 | tools/stats.py compare _meta.duration_s by EA_ACTIVE --test mwu,welch
tools/filter.py $D --preset analysis --jsonl | tools/stats.py corr q12.central_it q12.faculties --method kendall
```

### 10.1 Installation

Done on 2026-12-03 and verified (D15). Commands used:

```bash
# statistics and fallback plotting (numpy, python3-venv and python3-pip are already installed)
sudo apt install python3-scipy python3-statsmodels python3-matplotlib

# project venv that reuses the apt packages, plus vl-convert (not packaged in apt)
python3 -m venv --system-site-packages .venv
.venv/bin/pip install vl-convert-python==1.9.0

# Typst is not in the Ubuntu 24.04 archive; the official snap is published by Typst GmbH
sudo snap install typst
```

`.venv/` is listed in `.gitignore`. The core tools run with the system `python3`. `stats.py` and `plot.py` run with `.venv/bin/python`.

---

## 11. Tests

- Unit tests use **synthetic fixtures only** (`tests/fixtures/`, generated by `synth.py`). They cover:
  - English and German label headers, and code exports
  - `;` and `,` delimiters
  - NBSP and removed commas
  - multi-line free text and `U+2028`
  - missing attributes, four attributes in any order, two `Distribution_*` values
  - an abandoned page without a page time
- **Format equivalence:** the label export and the code export generated from the same synthetic responses give identical answer values (D1).
- **Round trip:** synthetic export → `transform` → `filter --format csv --headers en` gives the same values.
- **Regression:** `duration.py` reproduces `Duration.md` for the snapshot of 2026-12-02.
- **Privacy:**
  - terminal output of `filter.py` contains no records
  - `tab.py` refuses free-text columns
  - `build_codebook.py` never reads values of text variables

---

## 12. Phases

| Phase | Content | Result |
|---|---|---|
| 0 | `tools/`, `lib/`, test skeleton, `.venv`, usage rule in `AGENTS.md`, migration of `qa/` | skeleton |
| 1 | `build_codebook.py`: PDF + headers + page inference + `overrides.toml`, mismatch report | `codebook.jsonl`, `codebook.md` |
| 2 | `select.py`, `transform.py`: readers for both export kinds, status, PII split, manifest | `data/derived/<snapshot>/` |
| 3 | `filter.py`, `tab.py` | chainable analyses |
| 4 | `derive.py`, `check.py`, `duration.py` | Analysis Matrix B, F, F1 |
| 5 | `stats.py`, `plot.py`, Typst report template | tests, charts, PDF |
| 6 | `export_public.py`, extended `synth.py` | Zenodo package |

---

## 13. Contradictions to resolve

1. **Blueprint and LamaPoll numbering.** Resolved by D6: the Blueprint stays the source of truth for the instrument, and filters and variable selection use the LamaPoll-based codebook. `Analysis-Matrix.md` defines derived variables and checks in Blueprint numbering, so the `bp` alias is required. Proposal: add `codebook/codebook.jsonl` to the document map in `AGENTS.md` §2 as the reference for variable names and filter values.
2. **`qa/` in the document map.** `AGENTS.md` §2 calls `qa/` "outdated numbering", yet `qa/duration_stats.py` is current and is cited in Analysis Matrix F1‑35. This is resolved by the migration to `tools/`; the document map was updated on 2026-12-05.
3. **File name of the duration script.** It was referred to as `qa/duration.py`; the actual file is `qa/duration_stats.py`.

---

## 14. Open questions

None. Q1, Q2 and Q3 were decided on 2026-12-03 (D13, D14, D16). Items to confirm in the slug review are listed in section 15.4.

---

## 15. Implementation status (2026-12-04)

### 15.1 What exists

| Tool | State | Notes |
|---|---|---|
| `tools/lib/` | done | `readers` (three export dialects, attributes and page times by pattern), `normalise`, `jsonl` (escaped line separators, stream header), `pdfcodebook`, `codebook` (name and value resolution), `canonical` (record and status), `expr` (filter language), `selection`, `stream`, `paths` |
| `build_codebook.py` | done | PDF parsed from word boxes (`pdftotext -bbox`), because `-raw` interleaves wrapped table cells. `--propose-slugs`, `--check`, `--show`, `--search`, mismatch report |
| `select.py` | done | `--list`, `--date`, `--kind`, `--path`; files without a date are ignored; a remaining tie stops with a list |
| `transform.py` | done | strict by default, `--lenient`, `--keep-raw`, `--check-only`; writes `responses.jsonl`, `restricted.jsonl` (mode 600), `manifest.json`; `latest.txt` moves only forward unless `--set-latest` |
| `filter.py` | done | expressions of section 7.2, presets, `--keep` / `--drop`, stream header with filter chain and dropped fields, privacy block (exit 3), JSONL/TSV/CSV with header styles and label styles |
| `tab.py` | done | one-way and two-way tables, multi-select base, list fields (D13 footnote), suppression below 5, refuses free text |
| `duration.py` | done | reproduces `Duration.md` for 2026-12-02 line by line; adds break-offs by abandoned page |
| `synth.py` | done | the same synthetic responses as code, English and German label export, `,` or `;` |
| `derive.py` | started | `COUNTRY`, `COUNTRY_SOURCE`, `CHANNEL_COUNTRY_MISMATCH`, `COUNTRY_GROUP` (section 15.7); the other variables of Analysis Matrix B open |
| `check.py` | open | phase 4 |
| `plot.py` | started | chart type `strip` (Vega-Lite + vl-convert, `.venv/bin/python`); other chart types of section 9 open |
| `dotplot.py` | done | meta-script, section 15.6 |
| `stats.py` | open | phase 5 (packages installed, D15) |
| `export_public.py` | open | phase 6 |

Quick start:

```bash
tools/build_codebook.py                     # only after a new codebook PDF or overrides change
tools/transform.py "$(tools/select.py)"     # newest export -> data/derived/<date>/, latest.txt
D=data/derived/latest/responses.jsonl
tools/filter.py $D --preset analysis -w "q11 in #1|#2" --jsonl | tools/tab.py q21 by q11
tools/duration.py
```

Presets use LamaPoll codes (`q1=#3`), so they survive slug renames. `!=` and `not in` are true for a missing value (as in `duration_stats.py`: "HERM not in use" includes unanswered).

### 15.2 Tests

`python3 -m unittest discover -s tests` runs 83 tests (2026-12-05: the 20 landscape tests moved to `landscape/tests/`; 12 tests of the `latest` pointer added in `test_toolbox_paths.py`):

- `test_toolbox_lib.py`: normal form, JSONL escaping, readers, ranking, PDF parser (48 questions; regressions for `V58.1=` without a space and the wrapped `AT - Österreich`), codebook structure and name/value resolution.
- `test_toolbox_synth.py`: synthetic exports (code, English, German; `,` and `;`) compared with the generator's ground truth: answer values identical across export kinds (D1), `_status` per section 5.4, page metadata, attributes in any order and two channels, multi-line free text, PII split, privacy blocks, filter chains and errors, CSV round trip, tables (also: `rid`, timestamps and near-unique metadata are refused), `duration.py`, and `build_codebook.py` on synthetic exports (no free text reaches the codebook; slugs and pages rebuilt identically; the version hash is stable across data; a snapshot built with an older codebook is refused with exit 1 instead of filtering to n=0). Also passes with seeds 1, 7, 11, 23, 42.
- `test_toolbox_real.py` (skipped without `data/`; aggregates only): every matching export transforms strictly with no unmatched value; the 2026-10-07 variants are rejected; the same-day pair of 2026-10-28 gives identical values; F11 anchor counts; `Duration.md` reproduced.
- `test_toolbox_plot.py` (skipped without `.venv` with vl-convert): `dotplot.py` on a hand-built stream with known counts per country and q13 category: threshold "more than five" (a country with exactly 5 responses is pooled, `--group-min 5` keeps it), "Other" last, one dot per consented answer, ordinal y positions and the "Don't know" band, aggregates-only specification, footnote, terminal output names no pooled country, exit 3 for a chart with small cells outside `data/derived/`, exit 2 for usage errors.
- `test_toolbox_real.py` also checks `dotplot.py q13 by q3 --group-min 6` on 2026-12-03 against counts taken directly from the records, and the `COUNTRY_GROUP` groups against the rule of section 15.7 applied to the records inside the test.
- `test_toolbox_derive.py`: `derive.py` on a hand-built stream covering every rule of section 15.7 (a record that abandoned page 2 does not count; link fill-in lifts a country to 5; `EU`/`XX`, two link countries, a platform channel and an unknown link value are not filled; a neutral link next to a geographic one is filled; q3 and link differ → q3 wins and `CHANNEL_COUNTRY_MISMATCH = 1`; q3 = "Other" is never a group; previews do not count; institutions counted separately), groups identical after an earlier filter, `derive | filter --keep | tab`, aggregates-only summary, exit 3 outside `data/derived/`, exit 1 for a snapshot without `_meta.countries`, `dotplot.py … by COUNTRY_GROUP`; and that `canonical.py` keeps every link country. A mutation check (breaking each rule in turn) makes the tests fail.
- `test_duration_stats.py` unchanged; `test_landscape_analysis.py` moved to `landscape/tests/` with the landscape scripts (D14).
- The `Duration.md` regression test now takes the export named in the `Source:` line of `Duration.md` instead of a fixed 2026-12-02 file, because `Duration.md` was regenerated for 2026-12-03 (2026-12-04). The comparison itself is unchanged; `duration.py` reproduces the new `Duration.md` as well.
- `Duration.md` holds aggregates of real data and is not in git (decided 2026-12-05); the regression test is skipped where the file is absent.

Bugs found by the tests and fixed in the tools: `bp:2.1` was split at the dot; the status of PII questions leaked into `responses.jsonl` (it now goes to `restricted.jsonl`); the ID join counted LamaPoll's spelling variants of one matrix label as different labels; a label export passed as `--codes` crashed instead of stopping with a message.

Test changes, for transparency:

- One expectation of mine was wrong and was corrected to match section 5.4, without changing the tool: a conditionally hidden **text** field on the abandoned page is `not_submitted` (LamaPoll codes hidden text fields `-4`, never `-2`, so only the page tells). The generator now records the page state separately from "hidden".
- `test_pii_split` uses `assertFalse(... in text)` instead of `assertNotIn`, so that a failure does not print file contents.
- `test_duration_stats.py`: only its `sys.path` line changed (`qa/` → `tools/`, on 2026-12-05 → `tools/legacy/`).

Snapshots record the codebook version. After any change of slugs, pages or flags, every snapshot that is still used has to be transformed again; the tools refuse older snapshots. Losing `data/.inst_salt` changes every `inst_key`; keep it with the data.

### 15.3 Findings from the implementation

- **F12 Delimiter removed from all texts.** LamaPoll removes the export delimiter from every text, including free text: commas in comma exports, semicolons in semicolon exports. The 2026-10-28 pair differs in 9 free-text values only by this. Choice values are unaffected (normal form). **Recommendation:** export with `;` when free text is to be analysed, because commas are far more common in text than semicolons. The 2026-10-26 export (`;`) matched the codebook only after `;` was added to the normal form.
- **F13 Page map.** Inferred from the code export (choice codes and page times, including the abandoned page of incomplete responses):

  | Page | Questions | | Page | Questions |
  |---|---|---|---|---|
  | 1 | q1 | | 7 | q22–q28 |
  | 2 | q2–q10 | | 8 | q29–q34 |
  | 3 | q11 | | 9 | q35–q39 |
  | 4 | q12–q19 | | 10 | q40–q42 |
  | 5 | q20–q21 | | 11 | q43–q47 |
  | 6 | **no question** | | 12 | q48 |

  Page 6 holds no exported question, yet 3 participants (2026-12-02) stopped there. It is probably a text-only page (for example a section introduction or routing notice). Please confirm.
- **F14 Completed responses can change.** One response that was complete on 2026-12-02 had different values in 18 questions on 2026-12-03. LamaPoll apparently lets a respondent return and edit. Snapshots are therefore not strictly cumulative.
- **F15 Matrix columns.** The PDF gives only the column codes 1–5. The labels come from joining a code and a label export on the response ID (choice columns only) and are written to `overrides.toml` for confirmation: Q12 `1 Established`, `2 Early operational`, `3 Exploring or planning`, `4 No EA`, `5 Don't know / n.a.`; Q24 `1 Operational`, `2 Pilot`, `3 Evaluating`, `4 Not used`, `5 Don't know / n.a.`.
- The single-select codes of the PDF agree with the label export for all responses that did not change between the two exports.

### 15.4 To confirm in the slug review (`codebook/overrides.toml`, status `proposed`)

- Slugs of the frequently filtered questions (section 6.5), for example `q9`/`q12` row `central` → `central_it`, `q10` `am_directly`.
- Pages of text questions decided by rule: q2, q39, q40, q41 (by section), q29, q30 and q48 (ambiguous; the latest consistent page was used).
- Ordinal flags proposed for q6, q7, q10, q11, q12, q13, q20, q22, q24, q37.
- Q3 uses ISO codes, so Denmark is `dk`, the same token as "Don't know" elsewhere. Q3 has no "Don't know" option, so this is unambiguous, but it may read oddly.
- The examples in sections 5.3, 7.7 and 10 use illustrative slugs (`central_it`, `previously_used`, `not_considered` …); align them with the reviewed slugs.
- Then set `slug_status = "frozen"`, run `tools/build_codebook.py` and transform the snapshots again.

### 15.5 Changes to `AGENTS.md` (made on 2026-12-05)

- Document map: replace the `qa/` row by `tools/` (toolbox) and add `codebook/codebook.jsonl` as the reference for variable names and filter values.
- Usage rule: "Toolbox pipelines end in an aggregating tool or in a file under `data/derived/`."

### 15.6 Meta-scripts: `dotplot.py` (2026-12-04)

First use case: "Organisational age of the EA practice (q13) by country (q3), consented responses only, one dot per response; a country gets its own group with more than five responses, all others are pooled as 'Other'."

```bash
tools/dotplot.py q13 by q3                    # -> data/derived/<snapshot>/fig/q13_by_q3.svg
tools/dotplot.py q13 by q3 --group-min 6 --other-label Other -o data/derived/latest/fig/ea_age_by_country.svg
tools/dotplot.py q22 by q5 -w "q11 in #1|#2"  # any single select by any grouping field
```

- **Language: Python.** A meta-script calls the tools as subprocesses, exactly as a user would chain them, so every check and exit code (2 usage, 3 privacy) applies and is passed through. Python is used rather than Bash for argument handling, the pooling of the JSON table, the codebook lookup of labels, the choice of interpreter (`plot.py` needs `.venv/bin/python`, the core tools need only the standard library) and for tests with `unittest`. A Bash one-liner remains fine for ad-hoc chains.
- **Chain:** `filter.py --preset analysis [-w …] --keep X,Y --jsonl` → `tab.py Y` (missing values by status) and `tab.py X by Y` (cell counts) → pooling → `plot.py strip`. Records stay inside the pipe; the chart specification and `OUT.table.json` hold aggregates only.
- **Consent:** the preset `analysis` (`q1=#3`, participate) is always applied.
- **Grouping:** a group is kept if it has at least `--group-min` (default 6) *plotted* responses, i.e. responses with an answer to both X and Y, "Don't know" included. All other groups are pooled into `--other-label`. Multilingual option labels are shortened to their first variant (`CH - Schweiz`).
- **Footnote** (chart subtitle and `OUT.table.json`): n, consent filter in words (`q1 = participate`) and further filters, snapshot and codebook version, the pooled groups and their n, the responses not shown by status, the number of plotted responses from institutions with more than one plotted response (`inst_key`; only when there are any), the meaning of the dashed line.
- **Output:** `OUT.svg|.pdf|.png`, `OUT.vl.json` (reproducible: `plot.py strip OUT.table.json -o …`), `OUT.table.json`.

**Contradictions and decisions for this use case:**

1. **Country grouping.** `Analysis-Matrix.md` defines `COUNTRY_GROUP` as the country if it has **at least 5 participating institutions** (E1, `DUPLICATE_INSTITUTION_FLAG`), otherwise "Other countries". The request was **more than five responses**. These differ in threshold (5 vs 6) and unit (institutions vs responses). `dotplot.py` implements the request as a parameter; the matrix-conformant `COUNTRY_GROUP` needs `derive.py`. **Decided on 2026-12-04 and implemented: section 15.7.**
2. **D10 and dot charts.** One dot per response shows cells below 5 that `tab.py` suppresses. Such charts are internal (written only under `data/derived/`). Publishing one needs a decision (for example a larger `--group-min`, pooling of rare categories, or bars with suppression instead of dots).
3. **Mean and standard deviation (planned overlay).** q13 is ordinal and its top category ("More than 7 years") is open-ended. A mean ± SD on the ranks 1–4 assumes equal distances between the categories; median and interquartile range, or the category shares, fit the data better (section 10). The table JSON carries the rank of every cell, so either overlay can be added to `plot.py strip` later. "Don't know" has no rank and is excluded from any summary.

**What the use case showed to be missing** (and how phases 4–6 change):

| Gap | Where | Phase |
|---|---|---|
| `derive.py` with `COUNTRY_GROUP` on institutions (`inst_key`, duplicate flag), plus a generic data-dependent "pool below N" rule | phase 4 | 4 (first) |
| `tab.py --pool-below N --pool-label TEXT`, so the pooling of `dotplot.py` is also available for tables and for the public dataset (data rule 14) | phase 4 | 4 |
| `plot.py`: the remaining chart types of section 9 and overlays on `strip` (median/IQR or mean ± SD from the table, computed by `stats.py` functions) | phase 5 | 5 |
| `stats.py describe` for ordinal summaries with confidence intervals by group | phase 5 | 5 |
| Meta-scripts as a layer of their own: one script per *kind* of analysis (dot chart, cross-table with test, response curve), each a thin chain of the tools with its own tests | new | 5 |
| A D10 rule for charts that show single responses | decision | before phase 6 |

### 15.7 Country groups: decisions of 2026-12-04/05 and `derive.py`

Decisions (user, 2026-12-04):

1. The threshold counts **records** (responses), not institutions.
2. A record counts only if it is consented (`q1 = participate`) and **submitted page 2** (the page of q3). It does not have to answer the question being analysed.
3. Where q3 is unanswered, the country may be **filled from the link attribute**, but only where this is unambiguous.

Implementation (`tools/lib/derived.py`, `tools/derive.py`):

- `COUNTRY` = q3; if q3 is unanswered, the link country when exactly one distinct link country remains after removing `EU` and `XX`, it is a country option of q3, and no channel is a platform channel (`Distribution.md` rule 7). A neutral link next to a geographic one is filled (the neutral link carries no country). `COUNTRY_SOURCE` = `q3` / `link`. `CHANNEL_COUNTRY_MISMATCH` = 1 / 0 where q3 and an unambiguous link country both exist (q3 wins).
- `COUNTRY_GROUP` = `COUNTRY` if the whole snapshot holds at least 5 counted records of that country from at least 5 institutions, otherwise `_other` ("Other countries"). Countries with enough records but too few institutions are listed in the header as `pooled_by_institutions` and flagged by `derive.py` and the `dotplot.py` footnote. q3 = "Other (please specify below)" is never its own group. Groups are computed on the whole snapshot (also when `derive.py` runs after a filter) and recorded in the stream header with records and institutions per country and the number filled from the link.
- `canonical.py` now keeps every link country (`_meta.countries`); `_meta.country` still holds the last one. Snapshots 2026-12-02 and 2026-12-03 were transformed again; `derive.py` refuses older snapshots (exit 1).
- `dotplot.py … by COUNTRY_GROUP` uses these groups; its own pooling by plotted responses (`--group-min`) is now off by default (it was 6). The footnote states the group rule, the size of "Other countries", how many counted records got their country from the link, countries pooled for fewer than 5 institutions, and groups without a plotted response.

Result for 2026-12-03 (126 counted records): 12 country groups (AL, AT, CH, CZ, DE, FI, FR, GB, HR, NL, PL, SE); 7 countries in "Other countries" with 16 counted records; 10 counted records have their country from the link; no record has two different link countries; 9 records (all responses, including previews) have a link country that differs from q3. Every group has at least 5 institutions (DE: 11 records, 10 institutions).

**"Five institutions" promised to participants: resolved on 2026-12-04, simplified on 2026-12-05.** The documents for participants and partners (`extraInformationWebPage.md`, `Survey_Invitation.md`, `Endorsement.md`, `01_NREN_Invitation.md`), Blueprint data rule 14 and OI-10, `AGENTS.md` and `Distribution.md` promise at least five *institutions*. On 2026-12-04 a second variable `COUNTRY_GROUP_REPORT` added the institution count for reports and publication. Decisions of 2026-12-05 (user):

1. The threshold is at least 5 (≥ 5).
2. Records are counted after data cleaning, which combines repeat attempts of the same person (Analysis Matrix E3 point 5, Blueprint data rules 8 and 9). Normally each remaining record is a different institution.
3. Safeguard: a country with at least 5 records but fewer than 5 institutions is pooled; the promise wins. With this, one variable (`COUNTRY_GROUP`) serves analysis, reports, figures and publication; `COUNTRY_GROUP_REPORT` was removed. None of the participant texts changes.
4. The country is replaced only in the published dataset; the internal dataset keeps q3 and `COUNTRY` (peer matching) until Blueprint data rule 15 applies. Blueprint data rule 14 now names the link fill-in.
5. Channels follow the same rule (not implemented yet: no channel group variable exists; due with `export_public.py`).
6. Figures may restrict further but need not.

Because combining repeat attempts only joins records with the same explicit institution, it never changes the number of institutions; group membership under the safeguard therefore does not depend on the cleaning step. On 2026-12-03 the institution guard pools no country (12 groups as before). One institution name appears in two consented records; the E3 rule classifies the pair as two perspectives, so nothing would be combined.

Still open: the threshold for "substantial agreement" in E3 point 5 is proposed (at least two of 1.6–1.8 comparable, all of them agree) and needs confirmation; the classification and combination step is not implemented yet (planned for `check.py` as a flag list with reviewed decisions, not a silent merge).
