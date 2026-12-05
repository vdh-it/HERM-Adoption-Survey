# EA and HERM Adoption Survey of Higher Education in Europe

The EUNIS Enterprise Architecture Special Interest Group (EA SIG) runs a European survey on how higher education institutions use Enterprise Architecture (EA) and the Higher Education Reference Models (HERM). The survey is endorsed by the EUNIS Board, distributed through national higher education IT networks, NRENs and EUNIS channels, and implemented in LamaPoll. SemaLogic analyses the responses for the community. Results are discussed in the EA SIG first and then published, together with a de-identified dataset on Zenodo.

**Status (2026-12-05):** the survey has been open since 2026-10-08. The analysis of the first field phase is being prepared for the EUNIS community in 2027. A second field phase through NRENs in countries without EUNIS presence is being prepared; the survey stays formally open until it ends.

## Repository structure

| Path | Content |
|---|---|
| **Project and governance** | |
| `Adoption_of_EA_in_HE.md` | Proposal to the EUNIS Board: scope, governance, budget, deliverables |
| `Letter to the board.md` | Request for the Board's endorsement message (sent) |
| `Endorsement.md` | Messages by the EUNIS President to the national organisations |
| **Instrument** | |
| `Blueprint.md` | Questionnaire, routing, data rules and decided open items; **source of truth for the instrument** |
| `LamaPoll_Realisation.pdf`, `LamaPoll_Codebook.pdf` | The survey as implemented in LamaPoll, with its question and variable numbering |
| `Introduction-text.md` | Welcome and privacy text of the survey |
| `extraInformationWebPage.md` | Additional information page: privacy, data preparation, retention, FAQ |
| `Countries.md` | Country list of question 1.2 |
| **Distribution** | |
| `Distribution.md` | Channels, links with LamaPoll attributes, tracking and field-phase steps |
| `Survey_Invitation.md` | Invitation, member and reminder texts for national organisations |
| `National_Higher_Education_IT_Networks_Europe.md` | Inventory of national higher education IT networks in Europe |
| `NextWave.md` | Proposal for reaching the countries not yet covered |
| `he_statistics/` | Statistics on types and numbers of higher education institutions per European country |
| **Analysis** | |
| `Analysis-Matrix.md` | Research questions, derived variables, checks and reporting language; **source of truth for the analysis** |
| `DraftToolBox.md` | Design, decisions and implementation status of the analysis toolbox |
| `tools/` | Analysis toolbox: `select.py` and `transform.py` (export to canonical JSONL), `filter.py`, `tab.py`, `derive.py` (derived variables), `duration.py`, `plot.py` and `dotplot.py` (charts), `synth.py` (synthetic exports), `build_codebook.py` |
| `tools/lib/` | Shared modules of the toolbox: readers, codebook, canonical records, filter expressions, derived variables |
| `tools/legacy/` | Earlier scripts: `duration_stats.py` (completion time on a raw export, replaced by `duration.py`); QA scripts and synthetic data for the Blueprint of 2026-09-01 (outdated numbering) |
| `tests/` | Tests of the analysis tools, on synthetic data; tests on real exports are skipped where `data/` is absent |
| `codebook/` | Generated codebook (`codebook.jsonl`, `codebook.md`) and its manual corrections (`overrides.toml`); the reference for variable names and filter values |
| `LamaPoll_ExportCodes.md` | Missing-value codes of the LamaPoll export, read by the toolbox |
| `LamaPoll_Filters.md` | Example of LamaPoll's filter syntax |
| **Repository** | |
| `AGENTS.md` | Working rules for AI agents; `CLAUDE.md` points to it |
| `LICENSES/` | Licence texts (see [Licences](#licences)) |

If documents disagree, `Blueprint.md` wins for the instrument and `Analysis-Matrix.md` for the analysis.

## Data and privacy

Raw LamaPoll exports contain personal data. They are kept locally in `data/`, which is excluded from the repository, as are contact lists. Before publication, identifiers and technical metadata are removed and preview and leave responses are excluded (Blueprint data rules 12 and 13). Only the de-identified dataset is published.

## Running the tools

**Requirements:** Python 3.12 with scipy, statsmodels and matplotlib; `pdftotext` (poppler) for `build_codebook.py`; for charts, a virtual environment `.venv` with `vl-convert-python` (`plot.py` runs with `.venv/bin/python`; `dotplot.py` calls it there); Typst for PDF reports. Details in `DraftToolBox.md` (decision D15).

**Quick start** on a local LamaPoll export in `data/`:

```sh
tools/build_codebook.py                     # only after a new codebook PDF or a change of overrides.toml
tools/transform.py "$(tools/select.py)"     # newest export -> data/derived/<date>/
D=data/derived/latest/responses.jsonl
tools/filter.py $D --preset analysis -w "q11 in #1|#2" --jsonl | tools/tab.py q21 by q11
tools/dotplot.py q13 by COUNTRY_GROUP       # chart under data/derived/<date>/fig/
python3 -m unittest discover -s tests       # tests
```

The tools print aggregates only. Individual records pass only through pipes between tools or into files under `data/derived/`, never to the terminal. Variable names follow the LamaPoll numbering (`q<N>`); see `codebook/codebook.md`.

## Licences

All data and analysis tools will be published in the [EUNIS Zenodo community](https://zenodo.org/communities/it-in-highered/), together with the questionnaire and the results. Data, questionnaire and results are published under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), the analysis tools as open source under [AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.html).

| Content | Licence | Licence text |
|---|---|---|
| Analysis tools: source code in `tools/` and its tests in `tests/` | GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later) | [`LICENSES/AGPL-3.0-or-later.txt`](LICENSES/AGPL-3.0-or-later.txt) |
| Everything else: data, questionnaire, codebook, results and documentation | Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0) | [`LICENSES/CC-BY-NC-SA-4.0.txt`](LICENSES/CC-BY-NC-SA-4.0.txt) |

Copyright © 2026 SemaLogic, except where rights in prior work lie with others. In particular, the Higher Education Reference Models (HERM) are published by CAUDIT under CC BY-NC-SA 4.0. Where this repository uses HERM names or codes, the rights in HERM remain with CAUDIT.

Each Python source file states its licence in a machine-readable [SPDX](https://spdx.dev/learn/handling-license-info/) header (`SPDX-License-Identifier: AGPL-3.0-or-later`).

The licence texts were taken unchanged from [gnu.org](https://www.gnu.org/licenses/agpl-3.0.txt) and [creativecommons.org](https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.txt) on 2026-12-05.

## Contact

[EUNIS Enterprise Architecture Special Interest Group](https://eunis.org/task-forces/enterprise-architecture/)
