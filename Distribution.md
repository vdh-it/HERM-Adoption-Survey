# Distribution Plan

**Last updated:** 2026-12-04
**Texts:** all invitation and reminder texts are in `Survey_Invitation.md`. This file holds links, process, rules and tracking only.

## 1. Current status

- [+] **Channel attributes** require the LamaPoll Gold licence; the licence is acquired.
- [+] Distribution links are built (syntax: `?Country_<ISO>=1&Distribution_<NAME>=1&main=1`, reminders with `reminder=1` instead of `main=1`).
- [+] First test with data representation was done.
- [+] Survey is open since 2026-10-08.
- [+] Board endorsement message sent to the national organisations (requested in `Letter to the board.md`).
- [+] First field-day check of the export (see rule 6). ✅ 2026-10-26
- [ ] Observe where people get distracted and break off. Consider any question that reduces participation. Should we rephrase or cancel this question?
	2026-11-03: 11 of 28 participants broke off; 4 of them right after consent (first profile page, starting with institution name), the rest scattered. Watch.
- [ ] Observe the participation rate per distribution channel.
	1) Can we support a specific distribution channel?
	2) Have we finished the main field phase?
- [+] Observe if people give reasons for not participating and consider whether any of these reasons can be changed. ✅ 2026-11-16
- [ ] Observe the 'Other' categories: is there a missing item that we need to add? ✅ 2026-11-03
- [ ] Test the raw data: are there any issues that motivate change? ✅ 2026-10-26 (CSV import with ";" works)
- [ ] Define the end of the first field phase (cut-off for the first-phase analysis and the EUNIS paper, deadline end of February 2027). The survey itself stays formally open for a second field phase (decided 2026-12-04, rule 8).
- [ ] Send reminders with the final date of the first phase to the channels.

---

## 2. Commitments made to distribution partners

As promised in `Survey_Invitation.md`; any change here must also be made there.

- Each partner has its own link; it identifies the channel, never the respondent.
- Partners are asked to send the invitation **soon** (no fixed date, since invitations go out over several days); members are asked to respond **within three weeks**.
- Reminder text and reminder link are **not** part of the first mail; we send them when a reminder is due.
- The closing date is announced **at least two weeks in advance**; the final reminder goes through all channels and the EUNIS mailing lists. For the first-phase channels, this is the end date of the first phase. The survey stays formally open for the second phase, and late responses through first-phase links are kept (rule 8).
- Channel-specific results are reported only if **at least 5 institutions** responded through the channel (Analysis Matrix E1).
- Partners can analyse their channel in the published de-identified dataset; no raw data are shared before publication.

**Internal only:** the field phase is planned for about two months. This is not communicated (see `Survey_Invitation.md`, internal note).

---

## 3. Process

| Step | When | What | Owner |
|---|---|---|---|
| 1 | Now | Board endorsement message to national organisations | EUNIS Board |
| 2 | Shortly after step 1 | Invitation (Part 1 and 2 of `Survey_Invitation.md`) with main link to each partner | [OWNER] |
| 3 | First field day after each partner mailing | Check export: attribute columns present, channel values match the sent link | [OWNER] |
| 4 | Weekly | Count responses and institutions per channel; update tracking table and contact status (5.1) | [OWNER] |
| 5 | About two weeks after the invitation without confirmation | Friendly follow-up to the partner | [OWNER] |
| 6 | About 2–3 weeks after a partner's mailing | Reminder text (Part 3) and reminder link to the partner; priority for channels below 5 institutions | [OWNER] |
| 7 | When participation levels off, at the latest after about 6 weeks | Decide the closing date | EA SIG |
| 8 | At least 2 weeks before closing | Final reminder with closing date via all partners and via EUNIS (`Distribution_EUNIS`, `reminder=1`) | [OWNER], EUNIS |
| 9 | End of first phase | Export (cut-off for the first-phase analysis; record the date here: [DATE]); apply Blueprint data rules 12 and 13 to the analysis copy. The survey is **not** closed (rule 8) | [OWNER] |
| 10 | End of second phase | Close the survey; final export; apply Blueprint data rules 12 and 13. The deletion period of the privacy information starts here | [OWNER] |

---

## 4. Rules

1. Send each partner only its own link. Never send the reminder link in the first mail.
2. Country parameters `EU` and `XX` are neutral; question 1.2 is authoritative for country analyses.
3. Do not change link syntax once a link has been sent.
4. New channels: copy the template, add the channel to the tracking table, test the link before sending.
5. SIG channels are expected to show selection bias; plan a sensitivity analysis without them.
6. Check the export after the first real responses of each new channel; correct broken links immediately.
7. Additional channels of an existing partner or outside the partner mailings: newsletters use `Distribution_Newsletter`, social media channels use the platform name (e.g. `Distribution_LinkedIn`). The country parameter distinguishes the activities. In the analysis, all platform channels are merged into the category "SocialNet" (decided 2026-11-23).
8. **Second field phase (decided 2026-12-04).** The survey stays formally open. Links of the second phase add the attribute `Phase_2`: `?Country_<ISO>=1&Distribution_<NAME>=1&main=1&Phase_2=1` (reminders: `reminder=1&Phase_2=1`). First-phase links stay unchanged (rule 3); a partner that already has a first-phase link gets a new second-phase link with the same channel name. Create the attribute in LamaPoll and test every link before sending (rules 4 and 6). In the analysis, `FIELD_PHASE` = 2 only for links with `Phase_2` (Analysis Matrix B).

---

## 5. Tracking table

"Membership" is taken from `National_Higher_Education_IT_Networks_Europe.md` and is only a rough denominator; replace it with the number the partner reports. "Contact": names and e-mail addresses of contact persons are kept only in `EUNIS_contacts.csv`, which is excluded from Git (`.gitignore`). "in CSV" means a representative is listed there; "not on EUNIS map" means the contact must come from elsewhere.

| Channel      | Country | Contact                         | Membership (inventory)  | Invitation sent    | Follow-up due                 | Partner sent | Reached (reported) | Reminder sent | Institutions     |
| ------------ | ------- | ------------------------------- | ----------------------- | ------------------ | ----------------------------- | ------------ | ------------------ | ------------- | ---------------- |
| AMRES        | RS      | NREN contacts                   | undefined               | contacted          |                               |              |                    |               |                  |
| AMUE         | FR      | in CSV                          | 178 institutions        | distributed        | reminder                      |              |                    |               | 178              |
| Arge ZID     | AT      | not on EUNIS                    | 22 institutions         | distributed        | reminder                      |              |                    |               | 43               |
| ARNES        | SI      | not on EUNIS map                | undefined               | distributed        | done, reminders: 10/28, 11/18 |              |                    |               |                  |
| Asiera       | IE      | in CSV                          | 9 institutions          | invited            | done, reminders: 11/18        |              |                    |               |                  |
| Belnet       | BE      | NREN contacts                   | undefined               | contacted          |                               |              |                    |               |                  |
| BREN         | BG      | NREN contacts                   | 26 members (early 2024) | contacted          |                               |              |                    |               |                  |
| CINECA       | IT      | not on EUNIS map                | 71 HE institutions      | distributed        | done, reminders: 11/03, 11/18 |              |                    |               | 76               |
| CIO          | DE      | in CSV (not on EUNIS map)       | 56 individuals          | distributed        | -                             |              | yes                |               | 56               |
| Crue         | ES      | not on EUNIS map                | undefined               | invited            | done, reminders: 10/28, 11/18 |              |                    |               |                  |
| CSC          | FI      | in CSV                          | undefined               | distributed        | done                          |              |                    |               |                  |
| CSIESR       | FR      | in CSV                          | 145 institutions        | distributed        | done                          |              |                    |               | smaller EA Group |
| CYNET        | CY      | NREN contacts                   | 14 members              | contacted          |                               |              |                    |               |                  |
| DeiC         | DK      | NREN contacts                   | 8 universities          | 2B contacted       |                               |              |                    |               |                  |
| EUNIS_CZ     | CZ      | in CSV                          | undefined               | distributed        | -                             |              |                    |               | 48+9 = 57        |
| Newsletter   | CZ      | in CSV (EUNIS_CZ)               | undefined               | invited            |                               |              |                    |               | 211              |
| EUNIS_SK     | SK      | in CSV                          | 20 full + 1 associate   | endorsed           | done, reminders: 10/28, 11/18 |              |                    |               |                  |
| FCCN         | PT      | NREN contacts                   | undefined               | contacted          |                               |              |                    |               |                  |
| Funidata     | FI      | in CSV                          | 8 owner organisations   | invited            | reminders: 11/03, 11/18       |              |                    |               |                  |
| GUnet        | GR      | in CSV                          | 25 universities         | distributed        | reminder                      |              |                    |               | 25               |
| HIS          | DE      | in CSV                          | 223 members             | invited            | done, reminders: 10/28, 11/18 |              |                    |               |                  |
| HKdir        | NO      | in CSV                          | undefined               | declined -> Sikt   | done                          |              |                    |               |                  |
| HUNGARNET    | HU      | NREN contacts                   | undefined               | contacted          |                               |              |                    |               |                  |
| IZM          | LV      | NREN contacts                   | undefined               | contacted          |                               |              |                    |               |                  |
| Jisc         | GB      | in CSV                          | undefined               | invited            | done, reminders: 10/28, 11/18 |              |                    |               |                  |
| KREN         | XK      | NREN contacts                   | 16 member institutions  | contacted          |                               |              |                    |               |                  |
| Ladok        | SE      | in CSV                          | 43 institutions         | declined -> UniDig | -                             |              |                    |               |                  |
| LITNET       | LT      | NREN contacts                   | 5 universities          | contacted          |                               |              |                    |               |                  |
| MARnet       | MK      | NREN contacts                   | undefined               | contacted          |                               |              |                    |               |                  |
| MUCI         | PL      | in CSV                          | > 100 institutions      | declined           | -                             |              |                    |               |                  |
| UniDig       | SE      | not on EUNIS map                | 38 institutions         | distributed        | -                             |              | yes                |               | 35               |
| OPI          | PL      | in CSV                          | undefined               | distributed        | -                             |              |                    |               |                  |
| RASH         | AL      | in CSV                          | undefined               | distributed        | done, reminders: 10/30, 11/18 |              |                    |               |                  |
| RedIRIS      | ES      | new contact                     | undefined               | invited            |                               |              |                    |               |                  |
| RENAM        | MD      | NREN contacts                   | undefined               | contacted          |                               |              |                    |               |                  |
| RoEduNet     | RO      | NREN contacts                   | undefined               | contacted          |                               |              |                    |               |                  |
| SANET        | SK      | NREN contacts                   | undefined               | contacted          |                               |              |                    |               |                  |
| SWITCH       | CH      | not on EUNIS map                | undefined               | distributed        | -                             |              | yes                |               |                  |
| SIGMA        | ES      | in CSV                          | 17 universities         | invited            | reminders: 11/03, 11/18       |              |                    |               |                  |
| Sikt         | NO      | in CSV                          | undefined               | distributed        | -                             |              |                    |               |                  |
| SRCE         | HR      | in CSV                          | undefined               | distributed        | reminders: 11/03, 11/18       |              |                    |               | 117              |
| SURF         | NL      | in CSV                          | > 120 institutions      | distributed        | reminder                      |              | yes                |               | 42               |
| UCISA        | GB      | not on EUNIS map                | undefined               | distributed        | reminder                      |              | yes                |               |                  |
| ULAKBIM      | TR      | NREN contacts                   | undefined               | contacted          |                               |              |                    |               |                  |
| UIIT         | BY      | self-initiated (see NextWave D) | undefined               | invited            |                               |              |                    |               |                  |
| EENet        | EE      | in CSV                          | undefined               | invited            | done, reminders: 11/03, 11/18 |              |                    |               |                  |
| Rectors      | EE      | in CSV                          | undefined               | distributed        | -                             |              |                    |               | 6                |
| Uni          | PT      | in CSV                          | undefined               | invited            | reminders: 11/08, 11/18       |              |                    |               |                  |
| URAN         | UA      | NREN contacts                   | undefined               | contacted          |                               |              |                    |               |                  |
| UTIC         | BA      | NREN contacts                   | undefined               | contacted          |                               |              |                    |               |                  |
| VLIR         | BE      | in CSV (not on EUNIS map)       | 5 universities          | distributed        | reminders: 11/03, 11/18       |              |                    |               |                  |
| VPC          | LV      | in CSV                          | 4 founders              | invited            | reminders: 11/03, 11/18       |              |                    |               |                  |
| ZKI          | DE      | in CSV                          | > 250 members           | distributed        | done, reminder                |              | yes                |               |                  |
| EA SIG DE    | DE      | in CSV                          | 40 members              | distributed        | starting 11/23                |              |                    |               | 43               |
| EA SIG DK    | DK      | in CSV                          | 8 universities          | invited            | reminders: 11/03, 11/18       |              |                    |               |                  |
| EA SIG FI    | FI      | in CSV                          | n/a                     | distributed        | starting 11/23                |              |                    |               | 38               |
| EA SIG EUNIS | EU      | in CSV                          | 98 members              | distributed        |                               |              |                    |               |                  |
| EA Week      | EU      | EA Week                         | n/a                     | -                  |                               |              |                    |               |                  |
| EUNIS        | EU      | EUNIS secretariat               | n/a                     | -                  |                               |              |                    |               |                  |
| Projects     | DE      | state projects (Landesprojekte) | BY:7                    | distributed        |                               |              |                    |               | 7                |
| LinkedIn     | FR      | own post                        | n/a                     | distributed        |                               |              |                    |               |                  |

Current Stats - 60 potential channels: ✅ 2026-12-02
2 not addressed (EA Week + EUNIS members)
1 endorsed (EUNIS_SK/SK) - no response
17 contacted (additional NRENs)
3 declined (doubles in SE, NO,  PL)
13 invited (BY, DK, ES, IE, LV, PT) - double CZ, DE, EE, ES, FI, GB
25 distributed - 18 countries (AL, AT, BE, CZ, CH, 3xDE, EE, FI, 3xFR, GB, GR, HR, IT, NL, NO, PL, SE, SI; SIGs: FI, DE, EUNIS)
Overall: 25 countries in total - 24 countries participate - missing: SK (and the NREN wave)

### 5.1 Contact status in `EUNIS_contacts.csv`

The column **"Distribution status"** in `EUNIS_contacts.csv` holds the current lifecycle state of each contact. Any value other than `not relevant` marks a contact as relevant for the study. The tracking table above keeps dates and numbers; the CSV keeps the current state. Update both when a step of section 3 is done.

| Status                | Meaning                                                                                                                                           | Set when                              | Next status                                                           |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------- | --------------------------------------------------------------------- |
| `not relevant`        | Default. No direct contact planned: institutions (reached through the EUNIS channel), solution providers, test entries                            | —                                     | —                                                                     |
| `contact missing`     | Relevant, but no usable address yet                                                                                                               | Initial state                         | `to invite` once an address is known, e.g. from the EUNIS secretariat |
| `to invite`           | Relevant, address available, first mail not yet sent                                                                                              | Initial state, or address found       | `invited`                                                             |
| `invited`             | First mail (Part 1 and 2 of `Survey_Invitation.md`) sent                                                                                          | Step 2                                | `confirmed`, `declined` or, after about two weeks, `follow-up sent`   |
| `contacted`           | Partner contacted directly by the EA SIG (e.g. NRENs of the next wave, `NREN_Contacts.md`); equivalent to `endorsed`, but not via the EUNIS Board | Step 2                                | `confirmed`, `declined` or, after about two weeks, `follow-up sent`   |
| `follow-up sent`      | About one weeks after the invitation without reaction; friendly follow-up sent                                                                    | Step 5                                | `confirmed`, `declined` or `no response`                              |
| `confirmed`           | Partner agreed to distribute or announced its mailing date                                                                                        | Partner reply                         | `distributed`                                                         |
| `distributed`         | Partner has sent the invitation to its members                                                                                                    | Partner confirms mailing              | `reminder sent`                                                       |
| `reminder sent`       | Reminder text (Part 3) and reminder link sent to the partner                                                                                      | Step 6                                | `final reminder sent`                                                 |
| `final reminder sent` | Final reminder with closing date sent through the partner                                                                                         | Step 8                                | `closed`                                                              |
| `declined`            | Partner will not distribute                                                                                                                       | Partner reply                         | End state; channel only reached through EUNIS                         |
| `no response`         | No reaction after the follow-up                                                                                                                   | About one week after `follow-up sent` | End state; channel only reached through EUNIS                         |
| `closed`              | Field phase closed; thank-you mail with pointer to the results sent                                                                               | Step 9                                | —                                                                     |

**One status carrier per channel:** if a channel has several contacts, the contact we actually write to carries the status; the others are `not relevant` with a note naming the carrier (CSIESR, SRCE). Exception: the SIG channels, where both co-leads are contacted.

---

## 6. Links

### Main links (first mail)

Known organisations from eunis.org:
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_FR=1&Distribution_AMUE=1&main=1
https://fynl.in/nPqnMK
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_IT=1&Distribution_CINECA=1&main=1
https://fynl.in/XyvbKtuw
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_FR=1&Distribution_CSIESR=1&main=1
https://fynl.in/Uv3KfjhL
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_FI=1&Distribution_CSC=1&main=1
https://fynl.in/DdkXosB
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_CZ=1&Distribution_EUNIS_CZ=1&main=1
https://fynl.in/pPZMWDa
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_SK=1&Distribution_EUNIS_SK=1&main=1
https://fynl.in/iIKpNL
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_GR=1&Distribution_GUnet=1&main=1
https://fynl.in/9ck0yJ
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_GB=1&Distribution_Jisc=1&main=1
https://fynl.in/wmal3fTb
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_PL=1&Distribution_MUCI=1&main=1
https://fynl.in/K9SF2eq
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_SE=1&Distribution_UniDig=1&main=1
https://fynl.in/jYrRVP
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_SE=1&Distribution_LADOK=1&main=1
https://fynl.in/FbHldb
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_PL=1&Distribution_OPI=1&main=1
https://fynl.in/kUu2ug
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_ES=1&Distribution_SIGMA=1&main=1
https://fynl.in/1QW3xZzG
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_NL=1&Distribution_SURF=1&main=1
https://fynl.in/dya6rK2Q
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_GB=1&Distribution_UCISA=1&main=1
https://fynl.in/TD8laEF
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DE=1&Distribution_ZKI=1&main=1
https://fynl.in/SxjDyR
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_AT=1&Distribution_ArgeZID=1&main=1
https://fynl.in/MsChi0gN
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_SI=1&Distribution_ARNES=1&main=1
https://fynl.in/U4e0Mh
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_CH=1&Distribution_SWITCH=1&main=1
https://fynl.in/LIL5pD
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_ES=1&Distribution_Crue=1&main=1
https://fynl.in/1D4rmZU
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_BE=1&Distribution_VLIR=1&main=1
https://fynl.in/0DktfKL
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_PT=1&Distribution_Uni=1&main=1
https://fynl.in/cIshlH
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_EE=1&Distribution_EENet=1&main=1
https://fynl.in/NLagh7vX
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_EE=1&Distribution_Rectors=1&main=1
https://fynl.in/WtGTqhw5
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_BY=1&Distribution_UIIT=1&main=1
https://fynl.in/pEVzK4cR
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_ES=1&Distribution_RedIRIS=1&main=1
https://fynl.in/HS3vrZhX

Additional organisations which also are EUNIS members:
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DE=1&Distribution_CIO=1&main=1
https://fynl.in/NXdSxC
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DE=1&Distribution_HIS=1&main=1
https://fynl.in/yPmj6I
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_AL=1&Distribution_RASH=1&main=1
https://fynl.in/CJujqY
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_IE=1&Distribution_Asiera=1&main=1
https://fynl.in/sbT3Yc
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_HR=1&Distribution_SRCE=1&main=1
https://fynl.in/XUC5kb
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_LV=1&Distribution_VPC=1&main=1
https://fynl.in/RqDnxg6i
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_NO=1&Distribution_Sikt=1&main=1
https://fynl.in/1JQLaaO
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_FI=1&Distribution_Funidata=1&main=1
https://fynl.in/mZ4Ug4n
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_NO=1&Distribution_HKdir=1&main=1
https://fynl.in/8XiM5hjC

NRENs (next wave, see `NextWave.md`; contacts in `NREN contacts.md`):
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_BA=1&Distribution_UTIC=1&main=1
https://fynl.in/i5FpqB
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_BE=1&Distribution_Belnet=1&main=1
https://fynl.in/1yVZ3X
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_BG=1&Distribution_BREN=1&main=1
https://fynl.in/SDe3ain
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_CY=1&Distribution_CYNET=1&main=1
https://fynl.in/Z1w5wJ
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DK=1&Distribution_DeiC=1&main=1
https://fynl.in/Jv77AmRs
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_HU=1&Distribution_HUNGARNET=1&main=1
https://fynl.in/ndfei2
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_LT=1&Distribution_LITNET=1&main=1
https://fynl.in/M33lPaq
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_LV=1&Distribution_IZM=1&main=1
https://fynl.in/qw1AfbB
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_MD=1&Distribution_RENAM=1&main=1
https://fynl.in/VsbHJWRb
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_MK=1&Distribution_MARnet=1&main=1
https://fynl.in/n2u8my
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_PT=1&Distribution_FCCN=1&main=1
https://fynl.in/MirDTLw
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_RO=1&Distribution_RoEduNet=1&main=1
https://fynl.in/SiRnVkO
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_RS=1&Distribution_AMRES=1&main=1
https://fynl.in/ofcUjZd4
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_SK=1&Distribution_SANET=1&main=1
https://fynl.in/KqAwCR2
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_TR=1&Distribution_ULAKBIM=1&main=1
https://fynl.in/g11Vfg5
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_UA=1&Distribution_URAN=1&main=1
https://fynl.in/aWSxZlSp
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_XK=1&Distribution_KREN=1&main=1
https://fynl.in/InxQdrZj

Special Interest Groups (expected selection bias, see rule 5):
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DE=1&Distribution_SIG=1&main=1
https://fynl.in/w2XL1L
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_FI=1&Distribution_SIG=1&main=1
https://fynl.in/Oq7Z4N22
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_EU=1&Distribution_SIG=1&main=1
https://fynl.in/Q6CYM1HS
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DK=1&Distribution_SIG=1&main=1
https://fynl.in/v1S3as

EA Week:
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_EU=1&Distribution_EAWeek=1&main=1
https://fynl.in/Ya0kwnXt

All EUNIS members:
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_EU=1&Distribution_EUNIS=1&main=1
https://fynl.in/celc50mt

Projects (German state projects, Landesprojekte):
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DE=1&Distribution_Projects=1&main=1
https://fynl.in/9i6JWDum

Social media and Newsletter:
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_FR=1&Distribution_LinkedIn=1&main=1
https://fynl.in/TaD3z5IG
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_CZ=1&Distribution_Newsletter=1&main=1
https://fynl.in/JGcWrv

Template:
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_XX=1&Distribution_XX=1&main=1

### Reminder links (only with Part 3, never in the first mail)

https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_FR=1&Distribution_AMUE=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_IT=1&Distribution_CINECA=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_FR=1&Distribution_CSIESR=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_FI=1&Distribution_CSC=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_CZ=1&Distribution_EUNIS_CZ=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_CZ=1&Distribution_Newsletter=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_SK=1&Distribution_EUNIS_SK=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_GR=1&Distribution_GUnet=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_GB=1&Distribution_Jisc=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_PL=1&Distribution_MUCI=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_SE=1&Distribution_LADOK=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_PL=1&Distribution_OPI=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_ES=1&Distribution_SIGMA=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_NL=1&Distribution_SURF=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_GB=1&Distribution_UCISA=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DE=1&Distribution_ZKI=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DE=1&Distribution_CIO=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DE=1&Distribution_HIS=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_AL=1&Distribution_RASH=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_IE=1&Distribution_Asiera=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_HR=1&Distribution_SRCE=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_LV=1&Distribution_VPC=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_NO=1&Distribution_Sikt=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_FI=1&Distribution_Funidata=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_NO=1&Distribution_HKdir=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_EE=1&Distribution_EENet=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_EE=1&Distribution_Rectors=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_BY=1&Distribution_UIIT=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_ES=1&Distribution_RedIRIS=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DE=1&Distribution_SIG=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_FI=1&Distribution_SIG=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_EU=1&Distribution_SIG=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_EU=1&Distribution_EUNIS=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DE=1&Distribution_Projects=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_FR=1&Distribution_LinkedIn=1&reminder=1

NRENs:
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_BA=1&Distribution_UTIC=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_BE=1&Distribution_Belnet=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_BG=1&Distribution_BREN=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_CY=1&Distribution_CYNET=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_DK=1&Distribution_DeiC=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_HU=1&Distribution_HUNGARNET=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_LT=1&Distribution_LITNET=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_LV=1&Distribution_IZM=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_MD=1&Distribution_RENAM=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_MK=1&Distribution_MARnet=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_PT=1&Distribution_FCCN=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_RO=1&Distribution_RoEduNet=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_RS=1&Distribution_AMRES=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_SK=1&Distribution_SANET=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_TR=1&Distribution_ULAKBIM=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_UA=1&Distribution_URAN=1&reminder=1
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_XK=1&Distribution_KREN=1&reminder=1

Template:
https://survey.lamapoll.de/EA-and-HERM-Adoption?Country_XX=1&Distribution_XX=1&reminder=1

---

## 7. EUNIS member map: summary

**Source:** public member map embedded on https://eunis.org/eunis-members/ (iframe `community.eunis.org/company-map/eunis`), retrieved 2026-10-08 via the map's public endpoints. **118 entries.**

**Contact details are not kept in this file.** The full list with representatives, roles, websites and e-mail addresses is in `EUNIS_contacts.csv` (excluded from Git). Use it only to contact organisations about this survey.

| Type on the map | Entries | Survey channel |
|---|---|---|
| National / sectoral organisations | 21 | their own channel |
| Institutions | 93 | EUNIS |
| Solution providers (SAP, SemaLogic) | 2 | none |
| Other (EUNIS itself, platform test entry) | 2 | none |

**Findings**

- **All 21 national / sectoral organisations on the map** are covered by a channel. Funidata (FI) and the Norwegian Directorate for Higher Education and Skills (NO) were added on 2026-10-08 as a result of this comparison.
- **CINECA, UCISA and Hochschul-CIO are not on the map**, although they have channels. Contacts must come from elsewhere, e.g. the EUNIS Board introduction.
- **SURF's representative on the map is the Board member** to whom `Letter to the board.md` is addressed.
- **Institutions in countries without a national channel** can only be reached through the EUNIS channel: AT 3, BE 5, CH 7, DK 5, EE 1, LU 1, PT 3, RO 1, SI 1. For these countries the EUNIS mailing and its reminders are the only distribution route.
