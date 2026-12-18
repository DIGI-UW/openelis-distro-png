# PNG distro configuration set – from the JDHS Production server, 18 November 2026

Prepared by JDHS (Karen Johnson) for UW DIGI (Casey Iiams-Hauser, Piotr) for the `DIGI-UW/openelis-distro-png` repository.

**Purpose.** This set is a backup of the CPHL configuration and a starting point for other PNG sites. It is **not** to be
pulled onto the CPHL VPS. The CPHL VPS already holds this configuration, loaded and checked on 18 November 2026.

**Source.** The JDHS Production server (the source of truth), after the 18 November data fixes. The existing `png-*` files in the repository are out of date and are replaced by these files.

## Layout

The files follow the repository layout and names, so each one shows as a change to an existing file or as a new file in
the same folder.

| Folder (`configs/configuration/backend/…`) | File | Rows | Status in the repository |
|---|---|---|---|
| tests | png-tests.csv | 116 | replaces |
| test-sections | png-test-sections.csv | 8 | replaces |
| sample-types | png-sample-types.csv | 69 | replaces |
| panels | png-panels.csv | 10 | replaces |
| test-results | png-test-results.csv | 4,371 | replaces |
| dictionaries | png-dictionary-entries.csv | 2,649 | replaces |
| eqa-programs | png-eqa-programs.csv | 13 | replaces |
| nce-categories | nce-categories.csv | 5 | replaces the default file |
| nce-types | nce-types.csv | 62 | replaces the default file |
| organizations | organizations_1_facilities.csv … organizations_3_wards_part4_ac.csv (11 files) | 11,929 | replaces (same file names and splits) |
| result-components | png-result-components.csv | 304 | new |
| result-limits | png-result-limits.csv | 60 | new |
| terminology | png-terminology.csv | 25 | new |
| sample-handling | png-sample-handling.csv | 28 | new |
| reflex-rules | png-reflex-rules.csv | 120 | new |
| compliance-standards | png-standards.csv, png-parameter-groups.csv, png-thresholds.csv, png-threshold-value-maps.csv | 1 / 3 / 8 / 0 | new |
| microbiology-organisms | png-microbiology-organisms.csv | 2,377 | new |
| microbiology-antimicrobials | png-microbiology-antimicrobials.csv | 401 | new |
| microbiology-ast-panels | png-microbiology-ast-panels.csv | 146 | new |
| microbiology-patient-origins | png-microbiology-patient-origins.csv | 6 | new |
| `configs/menu/` | menu_config.json | – | replaces |

**Columns.** Several files carry columns the older `png-*` files did not have, such as `localCode`, `reportingName`, `componentCode`, `domain` and the French localisation. All of them loaded on the 18 November develop build.

## What differs from Production on purpose

- **Malaria test order.** The BIOCREDIT Malaria Ag Pf RDT sorts before Malaria Blood Film Examination, because RDT is first for other sites. At CPHL, Blood Film Examination is first.
- **Malaria reflex set switched off.** MAL-DET, MAL-SPP, MAL-DENS and MAL-GAM are included, switched off.
- **Left out:**
  - Gram stain Structured, a CPHL test build
  - all training, QA and test records (TRN EQA programmes, QA_AUTO, case-study data)
  - the training organisation "JDHS OpenELIS Global Training"
  - inventory lots
  - all patient data
- **Organisations with no type left out.** Three organisations have no type on Production: Eweli Aid Post, 3C PMGH and the training organisation.

## Notes for loading at a new site

1. **Breakpoints are in `extras/microbiology-breakpoints/`, not in the backend folder.**
   - Four editions are included: EUCAST 2025 v15.0 (**the active edition**), EUCAST 2026 v16.0, CLSI 2025 M100 ed35 and CLSI 2026 M100 ed36.
   - Rules for particular specimens carry `{{ST:<sample type description>}}` in `specimen_type_id`, for example `{{ST:Urine (Midstream)}}`. Replace each one with that site's `type_of_sample` id before loading.
   - Load only the active edition into `backend/microbiology-breakpoints/`, then switch it on. New editions load switched off.
   - In 29 rules per EUCAST edition, an empty or overlapping intermediate band was removed. Four rules with S and R out of order are left out (see `extras/export-review-notes.csv`).
2. **Water microbiology zero limits.** E. coli, total coliforms and thermotolerant coliforms have a limit of 0 per 100 mL, but the loader only accepts values above 0. These are in `extras/compliance-zero-thresholds.csv` and must be inserted by SQL. `extras/compliance-threshold-tests.csv` links the 7 thresholds to their tests.
3. **AST panels.** The loader does not read a panel's organism group, so set it in the editor after loading.
4. **Microbiology flags.** `extras/micro-organism-flags.csv` and `extras/micro-antibiotic-flags.csv` hold the active flags for organisms and antibiotics. On the CPHL VPS, 2,363 organisms and 74 antibiotics are active.
5. **Units of measure.** `extras/units-of-measure.csv` lists the 80 units on Production. The 16 the catalog names ship in `backend/units-of-measure/png-units-of-measure.csv`, with the UCUM codes of CFU/mL and MPN/g corrected. OpenELIS builds with OGC-1752 create them from that file; the pinned build does not load units.
6. **Organisations.**
   - The ward files keep each ward's `serviceType` from the previous distro files: 7,034 matched. Production does not store service types, so the 500 wards added since have it blank.
   - Seven organisations have more than one type, written in the distro's form (`referralLab;referring clinic`):
     - CPHL, QMRL, VIDRL, RITM and CDC are each a referral laboratory and a referring clinic.
     - National Lung Hospital is a department, a referral laboratory and a referring clinic.
     - Water PNG is a department and a referring clinic.
   - Health Regions (26) and Health Districts (90) are listed first in the facilities file, so their names resolve as parents.
7. **Not loadable as CSV, included as JSON for backup** (loaded at CPHL through the admin API):
   - `extras/container-types.json`: 52 container types, with their sample types and the default container for each sample type.
   - `extras/text-macros.json`: 50 Macro Library phrases, in the report wording CPHL approved on 18 November.
8. **Menu.** `configs/menu/menu_config.json` is an allow-list re-applied at every start. It now matches Production: 116 items, with Immunohistochemistry and Pathology left out at CPHL's request.
9. **Banner (needs UW).** CPHL's banner is "Papua New Guinea Laboratory Information System - CPHL". On the CPHL VPS it is set in the server's `TotalSystemConfiguration.properties` (`localization.en.BANNER_TEXT`), which is not in the repository. Please set it in the distro so a fresh deploy carries it. The organisation with code CPHL01 takes its name from the banner.

## Not in this set

- address-hierarchy, locales, roles, site-information, questionnaires, observation-history-types: unchanged from the repository.
- `configs/nginx/nginx.conf`: changed on the CPHL VPS for that server only. Do not use it.
