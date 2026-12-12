# Grade 12 CSV data-quality report

Date: 2026-12-08

## Scope

Validated all CSV files under `Incoming Excel/Grade12` with the bulk converter's
production rules. The initial scan covered 148 files and 12,654 question rows.

## Blocking issues found and corrected

### Conflicting Chapter 3b identities — 207 rows

Economics Chapter 3b contained new questions, but reused identities from Chapter 3.
There was no prompt overlap between the two parts. Chapter 3b identities now continue
after the highest Chapter 3 identity:

| Mode | Chapter 3b identity range |
|---|---|
| MCQ | `S.No` 100–195 |
| Sudden Death | `sd_eco_c03_045`–`sd_eco_c03_094` |
| Sort It Out | `sio_eco_c03_054`–`sio_eco_c03_193` |
| Match the Following | `mtf_eco_c03_017`–`mtf_eco_c03_030` |

No question prompts or answers were changed for these identity corrections.

### Duplicate MCQ answer choices — 30 rows

Replaced one duplicated distractor in each affected row while retaining the original
correct option and correct-answer letter:

| File | Rows corrected |
|---|---:|
| `Grade12/m1/mcq/Ch4.csv` | 15 |
| `Grade12/m1/mcq/Ch8.csv` | 14 |
| `Grade12/m2/mcq/Ch8.csv` | 1 |

The Probability Distributions row at `S.No` 292 also had its explanation corrected
from “Option A” to “Option B” to agree with its unchanged correct option.

## Non-blocking warnings

The initial scan reported 1,313 blank hints. Hints are optional and import as NULL,
so no content was invented for those rows.

## Verification

After correction, rerun both:

```powershell
python tools/normalize_quiz_excel.py --source "Incoming Excel/Grade12" --output "<temporary output>" --report "<temporary report>"
go run ./cmd/db csv-import -source "<temporary output>" -report "<temporary import report>"
```

The PostgreSQL apply step is intentionally separate and requires an explicitly
selected local or staging database.
