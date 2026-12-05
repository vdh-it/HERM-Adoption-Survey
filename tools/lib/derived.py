# SPDX-FileCopyrightText: 2026 SemaLogic
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Derived variables (Analysis Matrix B), first set: country of a response and country groups.

Decisions of 2026-12-04 and 2026-12-05 (Analysis-Matrix.md B, E1; Blueprint data rule 14; DraftToolBox.md 15.7):

- COUNTRY: the answer to q3 (1.2). Only where q3 has no answer is the country filled from the link
  attribute, and only where this is unambiguous: exactly one distinct link country after removing the
  neutral values EU and XX, a value that is a country option of q3, and no platform channel
  (Distribution.md rule 7: the country parameter of a platform link names the activity, not the
  audience). A neutral link next to a geographic one does not make it ambiguous.
- COUNTRY_SOURCE: "q3", "link" or None.
- CHANNEL_COUNTRY_MISMATCH: 1 if q3 and an unambiguous link country differ (q3 wins), 0 if they agree,
  None otherwise (Analysis Matrix B, check 29).
- COUNTRY_GROUP: COUNTRY if the whole snapshot holds at least MIN_RECORDS consented responses
  (q1 = participate) of that country that submitted the page of q3, and these come from at least
  MIN_INSTITUTIONS institutions (inst_key; a record without an institution name counts as one institution);
  otherwise "_other" ("Other countries"). Records are counted; the institution guard only matters where one
  institution sent several responses, and then the promise to participants ("at least five institutions")
  wins. q3 = "Other (please specify below)" is never a group of its own. Group membership is computed on
  the whole snapshot, never on a filtered stream. One variable for analysis, reports and publication.
- FIELD_PHASE (decided 2026-12-04): 2 if the link carries the attribute Phase_2, otherwise 1. The survey
  stays formally open, so responses through first-phase links that arrive during the second phase keep
  FIELD_PHASE 1 (use FIELD_WEEK or the first-phase cut-off for timing).
"""

from collections import Counter

NEUTRAL_LINK_COUNTRIES = {"EU", "XX"}
PLATFORM_CHANNELS = {"linkedin", "facebook", "instagram", "mastodon", "bluesky", "x", "twitter", "threads",
                     "youtube", "xing", "reddit", "socialnet"}
COUNTRY_Q = "q3"
CONSENT_Q, CONSENT_SLUG = "q1", "participate"
MIN_RECORDS = 5
MIN_INSTITUTIONS = 5
OTHER_GROUP = "_other"
OTHER_LABEL = "Other countries"
FIELDS = ("COUNTRY", "COUNTRY_SOURCE", "CHANNEL_COUNTRY_MISMATCH", "COUNTRY_GROUP", "FIELD_PHASE")
LABELS_FROM = {"COUNTRY": COUNTRY_Q, "COUNTRY_GROUP": COUNTRY_Q}
TITLES = {"COUNTRY": "country", "COUNTRY_SOURCE": "source of the country", "COUNTRY_GROUP": "country group",
          "CHANNEL_COUNTRY_MISMATCH": "link country differs from q3", "FIELD_PHASE": "field phase"}


class StaleSnapshot(Exception):
    """The records lack _meta.countries (built before 2026-12-04): re-run transform.py."""


def country_options(cb):
    """q3 slugs that name a country (all options except 'other')."""
    return {o["slug"] for o in cb.choices(COUNTRY_Q) if o["slug"] != "other"}


def link_country(rec, valid):
    """The unambiguous link country (q3 slug) of a record, or None."""
    meta = rec.get("_meta") or {}
    if "countries" not in meta:
        raise StaleSnapshot()
    if any(str(c).lower() in PLATFORM_CHANNELS for c in meta.get("channels") or []):
        return None
    found = {str(c).upper() for c in meta["countries"] if c} - NEUTRAL_LINK_COUNTRIES
    if len(found) != 1:
        return None
    slug = found.pop().lower()
    return slug if slug in valid else None


def country(rec, valid):
    """(COUNTRY, COUNTRY_SOURCE, CHANNEL_COUNTRY_MISMATCH) of one record."""
    q3 = rec.get(COUNTRY_Q)
    link = link_country(rec, valid)
    if q3 is not None:
        mismatch = None if link is None or q3 not in valid else int(q3 != link)
        return q3, "q3", mismatch
    if link is not None:
        return link, "link", None
    return None, None, None


def page_submitted(rec, page):
    pages = (rec.get("_meta") or {}).get("pages_s") or []
    return page is not None and len(pages) >= page and (pages[page - 1] or 0) > 0


def country_groups(records, cb, min_records=MIN_RECORDS):
    """Group definition from the whole snapshot.

    groups: countries with >= min_records counted records from >= MIN_INSTITUTIONS institutions;
    pooled_by_institutions: countries with enough records but too few institutions (pooled, flagged).
    """
    valid = country_options(cb)
    page = cb.questions[COUNTRY_Q].get("page")
    n, inst, filled = Counter(), {}, Counter()
    for rec in records:
        if rec.get(CONSENT_Q) != CONSENT_SLUG or not page_submitted(rec, page):
            continue
        c, src, _ = country(rec, valid)
        if c is None:
            continue
        n[c] += 1
        filled[c] += src == "link"
        key = (rec.get("_meta") or {}).get("inst_key") or ("rid", rec.get("rid"))  # no name: own institution
        inst.setdefault(c, set()).add(key)
    enough = sorted((c for c in n if c in valid and n[c] >= min_records), key=lambda c: (-n[c], c))
    groups = [c for c in enough if len(inst[c]) >= MIN_INSTITUTIONS]
    return {"base": f"{CONSENT_Q} = {CONSENT_SLUG}, page {page} submitted", "min_records": min_records,
            "min_institutions": MIN_INSTITUTIONS, "groups": groups,
            "pooled_by_institutions": [c for c in enough if c not in groups], "records": dict(n),
            "institutions": {c: len(s) for c, s in inst.items()}, "filled_from_link": dict(filled)}


def apply(rec, valid, groups):
    c, src, mismatch = country(rec, valid)
    rec["COUNTRY"] = c
    rec["COUNTRY_SOURCE"] = src
    rec["CHANNEL_COUNTRY_MISMATCH"] = mismatch
    rec["COUNTRY_GROUP"] = None if c is None else (c if c in groups else OTHER_GROUP)
    rec["FIELD_PHASE"] = field_phase(rec)
    return rec


def field_phase(rec):
    """2 for links with the attribute Phase_2, otherwise 1 (first phase; no marker before 2027)."""
    return (rec.get("_meta") or {}).get("phase") or 1


def label(cb, field, value):
    if value == OTHER_GROUP:
        return OTHER_LABEL
    if field in LABELS_FROM and value is not None:
        return cb.label(LABELS_FROM[field], value)
    return str(value)
