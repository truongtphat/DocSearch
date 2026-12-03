# Accuracy harness demo: baseline

Date: 2026-12-03

## Verdicts

| Measure | Value | Target | Result |
| --- | --- | --- | --- |
| Recall | 1 | >= 100% | ✅ |
| Page accuracy | 1 | >= 100% | ✅ |
| Must-not violations | 0 | = 0 | ✅ |
| Text CER (text) | 0 | <= 0.0% | ✅ |
| Silent skips | 0 | <= 0 | ✅ |

## Search

Queries: 93, seconds: 0.03

| Scope | Queries | Recall | Precision | Page accuracy | Must-not hits |
| --- | --- | --- | --- | --- | --- |
| overall | 93 | 1.0000 | 0.9839 | 1.0000 | 0 |

### By tag

| Scope | Queries | Recall | Precision | Page accuracy | Must-not hits |
| --- | --- | --- | --- | --- | --- |
| accents | 6 | 1.0000 | 0.8333 | 1.0000 | 0 |
| case | 6 | 1.0000 | 1.0000 | 1.0000 | 0 |
| code | 6 | 1.0000 | 1.0000 | 1.0000 | 0 |
| company_name | 6 | 1.0000 | 1.0000 | 1.0000 | 0 |
| d_letter | 6 | 1.0000 | 1.0000 | 1.0000 | 0 |
| date | 6 | 1.0000 | 1.0000 | 1.0000 | 0 |
| english | 6 | 1.0000 | 1.0000 | 1.0000 | 0 |
| header_footer | 6 | 1.0000 | 1.0000 | 1.0000 | 0 |
| line_break | 4 | 1.0000 | 1.0000 | 1.0000 | 0 |
| money | 6 | 1.0000 | 1.0000 | 1.0000 | 0 |
| negative | 5 | 1.0000 | 1.0000 | 1.0000 | 0 |
| no_accents | 6 | 1.0000 | 0.9167 | 1.0000 | 0 |
| number | 6 | 1.0000 | 1.0000 | 1.0000 | 0 |
| person_name | 6 | 1.0000 | 1.0000 | 1.0000 | 0 |
| phrase | 30 | 1.0000 | 0.9500 | 1.0000 | 0 |
| table | 6 | 1.0000 | 1.0000 | 1.0000 | 0 |
| word | 6 | 1.0000 | 1.0000 | 1.0000 | 0 |

### Failed queries

Failed: 0

| Id | Query | Missed locations | Must-not hits | Error |
| --- | --- | --- | --- | --- |

## Text

Units: 233
Mean CER: 0.0000
Mean CER without accents: 0.0000
Missing: 0

### Worst units

| File | Unit | CER | CER without accents | Missing |
| --- | --- | --- | --- | --- |
| 2021/Bao cao/BC_quy_002.pdf | 1 | 0.0000 | 0.0000 | no |
| 2021/Bao cao/HD_thue_nha_050.pdf | 1 | 0.0000 | 0.0000 | no |
| 2021/Bao cao/HD_thue_nha_050.pdf | 2 | 0.0000 | 0.0000 | no |
| 2021/Bao cao/Letter_EN_018.pdf | 1 | 0.0000 | 0.0000 | no |
| 2021/Bao cao/Letter_EN_018.pdf | 2 | 0.0000 | 0.0000 | no |
| 2021/Bao cao/Letter_EN_018.pdf | 3 | 0.0000 | 0.0000 | no |
| 2021/Bao cao/Letter_EN_018.pdf | 4 | 0.0000 | 0.0000 | no |
| 2021/Bao cao/a/b/c/d/e/f/Memo_mixed_034.pdf | 1 | 0.0000 | 0.0000 | no |
| 2021/Bao cao/a/b/c/d/e/f/Memo_mixed_034.pdf | 2 | 0.0000 | 0.0000 | no |
| 2021/Bao cao/a/b/c/d/e/f/Memo_mixed_034.pdf | 3 | 0.0000 | 0.0000 | no |

## Completeness

Files: 60
Indexed: 60
Recorded as failed: 0
Share indexed or recorded: 100.00%
Silent skips: 0

