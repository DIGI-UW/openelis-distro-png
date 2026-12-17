# PNG analyzer catalog

The analyzer types (Analyzer Bridge profiles) this distribution offers on
Admin > Analyzer types. The Bridge loads every `<type>/<revision>.json` here
**in place of its built-in types** (`BRIDGE_PROFILE_CATALOG_SHIPPED_PATTERN` in
`docker-compose.analyzers.yml`), so a PNG site is offered only these. Types a
site creates itself are kept in the Bridge's state (`DATA_ROOT/bridge`) and
appear alongside them.

| Type | Name on Admin > Analyzer types | Instrument |
|---|---|---|
| `png-cepheid-genexpert-astm` | Cepheid GeneXpert (PNG, ASTM results) | GeneXpert, results upload only |
| `png-bd-epicenter-astm` | BD EpiCenter (PNG, ASTM) | BD EpiCenter: MGIT 960, Phoenix M50, BACTEC FX |
| `png-bruker-maldi-astm` | Bruker MALDI Biotyper (PNG, ASTM) | MALDI Biotyper sirius, MBT Compass IVD |

They were built at CPHL on the training server in September 2026 and checked
against the messages those instruments sent.

GeneXpert revision 2 (December 2026) reads results the way the Bridge's own
`cepheid-genexpert-astm` type does: every result line, with its analyte and
complement (`HIV-1`, `HIV-1&Ct`, `&LOG`), its call and number apart, and the
range and flag that make a below-range result `<40`. A failed internal
quantitation standard (IQS-H, IQS-L) or sample processing control flags the
sample. Revision 1 read only the lines naming the assay, so CPHL's first HIV-1
VL send stored the log value as a second copies/mL value and lost `<40`, the Ct
and the controls.

## Test codes and OpenELIS tests

Tests with a known terminology hint carry a LOINC code, and
each coded answer a LOINC answer code (`value_codes`). OpenELIS pre-fills an
analyzer's mapping from them when an OpenELIS test, or one of its answers,
carries the same code. The PNG catalog gives its tests and answers these codes
(`loinc` in `tests/png-tests.csv`, `loincCode` in
`dictionaries/png-dictionary-entries.csv`):

| Instrument code | LOINC | OpenELIS test |
|---|---|---|
| `HIV-1_VL 2 2 2` (also read: `HIV-1_VL`, `HIV-1_VL 2`, `HIV-1_VL 2 2`) | 20447-9 | Xpert HIV-1 Viral Load XC |
| `HIV-1` (Xpert HIV-1 Qual main call) | 79380-2 | Xpert HIV-1 Qual XC |
| `MTB` (Xpert MTB/RIF Ultra main call) | 85362-2 | Xpert MTB/RIF Ultra |
| `MGIT_960_GND` | 543-9 | Mycobacterial Culture Result |
| `PLUSAEF`, `STDAEF` | 600-7 | Microbiology Culture Result |
| `ORGANISM` | 11475-1 | Microbiology Culture Identification |

`NEGATIVE` on the culture codes is "No growth" (LA21123-7). The GeneXpert's
ERROR, INVALID and NO RESULT, and the MALDI's "no peaks found", "no reliable
identification" and "not reliable identification" in place of an organism,
are run failures, held for review rather than saved as results. The Bridge matches these
exactly, so each is listed in the casings Bruker uses. The BD type declares
no run failures; a value outside its declared ones is held for review. Codes with no OpenELIS test or answer yet (BD
susceptibility results, a culture `POSITIVE`, `IN PROGRESS`)
are mapped or left out in each analyzer's setup.

`HIV-1_VL 2 2 2` is the code CPHL's GeneXpert sends for Xpert HIV-1 Viral Load
XC. Its records are the call (`DETECTED`, `NOT DETECTED`) with the copies/mL
number, `&LOG` (log copies/mL) and the `HIV-1` probe with its `Ct`, `EndPt` and
`Delta Ct`. The type names the test's own components, so OpenELIS pre-fills
the call on PRIMARY, `&LOG` on VL_LOG and `HIV-1&Ct` on CT. The number goes to
VL, chosen in the mapping: that choice needs an OpenELIS build with
OGC-1746 (DIGI-UW/OpenELIS-Global-2#5538). Before it, OpenELIS sends the number
to the test's primary result, which here is the coded call, so it holds the
main record, the number with its call, for review; the log and the Ct still
arrive as results. The other codes CPHL's instrument has used for the assay
are read as the same test.

Xpert MTB/RIF Ultra, MTB/XDR and HIV-1 Qual send their main calls with the
assay code in R.3.2 and the result name in R.3.7 (`MTB`, `MTB Trace`,
`RIF Resistance`, `INH Resistance`, `HIV-1`). The pinned Bridge reads results
as release 3.5.0 does and drops these lines; the Bridge release that reads them
names each by its R.3.7 (openelis-analyzer-bridge#128). `MTB` and `HIV-1` are
declared for that
release, so their tests are pre-filled once it is pinned; the resistance calls
are mapped to the RIF and MTB/XDR resistance components by hand. The probe and
detail lines of these assays arrive under `MTB-RIF_ULTRA`, `MTB-XDR` and
`HIV-1_QUAL`, which no test claims; set them to Do not receive.

## Current contract and limits

These files use the current schema and explicitly declare where each ASTM
result's code, value, unit, status and timestamps are read. The Bridge computes
catalog fingerprints itself. There is no signing script or operator hash gate.
The PNG types expose TCP/IP and results upload only. The connection role is
separate: a Bridge client can connect to an instrument without sending orders.

MALDI `SCORE` has no PNG destination test. Its previous organism-identification
LOINC hint was incorrect and has been removed. It remains an unconfigured raw
value for review; it is not an organism answer or an imported numeric score.
BD susceptibility codes and unconfigured culture answers also need explicit
lab-approved mappings.
Do not map them speculatively or interpret a software test as clinical approval.

`scripts/check-analyzer-profiles.sh` loads only these three types into the
pinned Bridge and exercises 20 synthetic result cases. It checks normal
and control results, GeneXpert/MALDI failed runs, FHIR absence-of-result markers,
and preservation of an unmapped MALDI score. For the GeneXpert it replays the
messages in `tests/fixtures/genexpert`: an HIV-1 VL below range (`<40`, the
call, the Ct, no flag) and one quantified at 144.66 copies/mL (log 2.16 apart,
Ct 36.1, IQS-H failed), each earlier code for the assay, and MTB/RIF Ultra,
MTB/XDR and HIV-1 Qual messages whose probe lines must not land on a declared
test. The fixtures follow the layout of the messages CPHL's instrument sent,
with made-up accessions; they are not captured vendor messages or instrument
certification.

## Changing a type

1. Copy the latest `<type>/<n>.json` to `<type>/<n+1>.json`, edit it and increment
   `catalog.revision`. Retain old revisions for saved connections.
2. Run `scripts/check-analyzer-profiles.sh` and extend the result fixtures for
   changes in how messages are read.
3. Restart the Bridge, inspect its catalog warnings and review the new type in
   OpenELIS. Existing connections adopt a new revision explicitly.

The initial PNG revision is still an unreleased candidate. The acceptance
boundary is a fresh installation; upgrading a site already using an earlier
copy of these profiles requires its own revision/adoption review.

### Moving a GeneXpert connection to revision 2

The connection keeps receiving on revision 1 until the last step. Until then,
on the pinned OpenELIS build the Analyzers list shows its type as "Analyzer
type unavailable" and Edit setup shows no type, because OpenELIS lists only the
latest revision of each type. Both are expected; reception is not affected.

1. Results held under revision 1 keep its reading (`HIV-1_VL 2 2 2` with
   `^144.66` and `^2.16` as two values). In Analyzers, open the connection's
   results and use Remove from review on each; enter or re-run those samples.
   Left in place, their values appear as answers to map in step 3.
2. In Analyzers > Analyzer Types, open Cepheid GeneXpert (PNG, ASTM results).
   Under "Analyzer using this type", choose Adopt revision 2 next to the
   GeneXpert connection.
3. Check `HIV-1_VL 2 2 2` on Xpert HIV-1 Viral Load XC: the call on PRIMARY,
   `&LOG` on VL_LOG and `HIV-1&Ct` on CT come pre-filled. Choose VL for the
   number (OpenELIS with OGC-1746). Set `HIV-1`, `HIV-1&EndPt` and
   `HIV-1&Delta Ct` to Do not receive unless the lab records them. Save as
   revision 2.

   The VL rows need the units `copies/mL` and `log10 copies/mL`. CPHL's
   catalog has them. A new site gets them from
   `configuration/backend/units-of-measure/` on OpenELIS builds that load
   that folder (OGC-1752); the pinned build does not, so on a fresh install of
   this candidate the six `HIV-1_VL 2 2 2` rows read "Not mapped" until the
   OpenELIS pin moves to such a build.
4. Confirm mapping, then Apply and retry held results. The connection now
   reads revision 2.
5. When `MTB-RIF_ULTRA`, `MTB-XDR` or `HIV-1_QUAL` probe lines arrive, set them
   to Do not receive.
