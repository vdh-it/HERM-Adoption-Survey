# HERM Usage Survey: Understanding EA Adoption in Higher Education

## Project Vision
**Goal:** Understand and improve Enterprise Architecture (EA) adoption in Higher Education institutions by studying real-world HERM usage patterns, motivations, and outcomes.

**Core Question:** What are the many "Whys" driving EA adoption in HE? Who uses HERM as a core artifact collection, for what purposes, and with what outcomes?

## Project Phases

### Phase 1: Case Study Collection & Analysis (Current)
- Systematic collection of HERM adoption case studies from HE institutions
- Analysis of motivations, implementation patterns, and outcomes
- Identification of success factors and common challenges
- Development of a case study taxonomy

### Phase 2: Research Outputs
- Comprehensive research whitepaper/report
- Academic publication(s) on EA adoption drivers in HE

### Phase 3: Knowledge Base & Resources
- Interactive case study database & knowledge base
- Best practices & guidance materials
- Educational frameworks for EA adoption

## Target Audience
1. **Primary:** HERM practitioners & active adopters in HE
2. **Secondary:** EA/IT leadership in HE institutions

## How to Use This Repository

### For Researchers & Project Owners
- See [`CLAUDE.md`](./CLAUDE.md) for AI agent configuration and specialized workflows
- Check [`AGENTS.md`](./AGENTS.md) for available AI agents and their capabilities
- Review project structure in `.instructions.md`

### For Contributors
- Start with case study templates in `data/case-studies/`
- Use analysis frameworks in `analysis/`
- Follow contribution guidelines below
- Contribute at https://github.com/vdh-it/HERM-Adoption-Survey

## Directory Structure

```
.
├── README.md                    # This file
├── CLAUDE.md                    # AI configuration for this project
├── AGENTS.md                    # Custom agents available
├── .instructions.md             # Detailed project instructions for AI
├── data/
│   ├── case-studies/           # Raw case study data
│   ├── interviews/             # Interview transcripts & notes
│   └── metadata.json           # Case study index & metadata
├── analysis/
│   ├── patterns/               # Pattern discovery & themes
│   ├── frameworks/             # Analysis frameworks & templates
│   └── reports/                # Analysis reports
└── docs/
    ├── methodology/            # Research methodology
    └── templates/              # Case study collection templates
```

## Getting Started

1. **For AI-supported research:** Ask me to help with case study analysis, pattern identification, or synthesis
2. **To add a case study:** Use the template in `docs/templates/case-study-template.md`
3. **To analyze data:** Use agents specialized in research synthesis (see `AGENTS.md`)


## Licences

All data and analysis tools will be published in the [EUNIS Zenodo community](https://zenodo.org/communities/it-in-highered/), together with the questionnaire and the results. Data, questionnaire and results are published under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), the analysis tools as open source under [AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.html).

| Content | Licence | Licence text |
|---|---|---|
| Analysis tools: source code in `tools/` and its tests in `tests/` | GNU Affero General Public License v3.0 (AGPL-3.0) | [`LICENSES/AGPL-3.0.txt`](LICENSES/AGPL-3.0.txt) |
| Everything else: data, questionnaire, codebook, results and documentation | Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0) | [`LICENSES/CC-BY-NC-SA-4.0.txt`](LICENSES/CC-BY-NC-SA-4.0.txt) |

The Higher Education Reference Models (HERM) are published by CAUDIT under CC BY-NC-SA 4.0. Where this repository uses HERM names or codes, the rights in HERM remain with CAUDIT.

The licence texts were taken unchanged from [gnu.org](https://www.gnu.org/licenses/agpl-3.0.txt) and [creativecommons.org](https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.txt) on 2026-12-05.

---

*This project uses AI-assisted research workflows. See [`CLAUDE.md`](./CLAUDE.md) for configuration details.*
