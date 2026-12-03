# Accuracy harness demo: lossy

Date: 2026-12-03

## Verdicts

| Measure | Value | Target | Result |
| --- | --- | --- | --- |
| Recall | 0.688172 | >= 100% | ❌ |
| Page accuracy | 1 | >= 100% | ✅ |
| Must-not violations | 0 | = 0 | ✅ |
| Text CER (text) | 0 | <= 0.0% | ✅ |
| Silent skips | 0 | <= 0 | ✅ |

## Search

Queries: 93, seconds: 0.03

| Scope | Queries | Recall | Precision | Page accuracy | Must-not hits |
| --- | --- | --- | --- | --- | --- |
| overall | 93 | 0.6882 | 0.9892 | 1.0000 | 0 |

### By tag

| Scope | Queries | Recall | Precision | Page accuracy | Must-not hits |
| --- | --- | --- | --- | --- | --- |
| accents | 6 | 0.6667 | 0.9167 | 1.0000 | 0 |
| case | 6 | 0.6667 | 1.0000 | 1.0000 | 0 |
| code | 6 | 0.6667 | 1.0000 | 1.0000 | 0 |
| company_name | 6 | 0.6667 | 1.0000 | 1.0000 | 0 |
| d_letter | 6 | 0.6667 | 1.0000 | 1.0000 | 0 |
| date | 6 | 0.6667 | 1.0000 | 1.0000 | 0 |
| english | 6 | 0.6667 | 1.0000 | 1.0000 | 0 |
| header_footer | 6 | 0.6667 | 1.0000 | 1.0000 | 0 |
| line_break | 4 | 0.7500 | 1.0000 | 1.0000 | 0 |
| money | 6 | 0.6667 | 1.0000 | 1.0000 | 0 |
| negative | 5 | 1.0000 | 1.0000 | 1.0000 | 0 |
| no_accents | 6 | 0.6667 | 0.9167 | 1.0000 | 0 |
| number | 6 | 0.6667 | 1.0000 | 1.0000 | 0 |
| person_name | 6 | 0.6667 | 1.0000 | 1.0000 | 0 |
| phrase | 30 | 0.6667 | 0.9667 | 1.0000 | 0 |
| table | 6 | 0.6667 | 1.0000 | 1.0000 | 0 |
| word | 6 | 0.6667 | 1.0000 | 1.0000 | 0 |

### Failed queries

Failed: 29

| Id | Query | Missed locations | Must-not hits | Error |
| --- | --- | --- | --- | --- |
| gen-accents-003 | ngày 2023-03-26. Thank | 2023/Thu tu/Biên bản ghi nhớ 59.pdf page 8 | 0 |  |
| gen-accents-006 | trước ngày 23-06-2022 | 2021/Thu tu/Biên bản ghi nhớ 19.pdf page 12 | 0 |  |
| gen-no-accents-003 | ty tnhh bien | 2021/Hop dong/HD_thue_nha_000.pdf page 2; 2021/Hóa đơn/Biên bản ghi nhớ 49.pdf page 2; 2021/Thu tu/Hóa đơn 51.pdf page 1; 2022/Bao cao/Letter_EN_038.pdf page 1; 2022/Bao cao/Letter_EN_038.pdf page 2; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 1; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 2; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 3; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 4; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 5; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 3; 2024/Bao cao/HD_thue_nha_030.pdf page 4; 2024/Bao cao/Memo_mixed_014.pdf page 4 | 0 |  |
| gen-no-accents-006 | gui: tran huu | 2024/Hóa đơn/Biên bản ghi nhớ 29.pdf page 12 | 0 |  |
| gen-d-letter-003 | dồng ý cho | 2021/Bao cao/HD_thue_nha_050.pdf page 1; 2021/Bao cao/HD_thue_nha_050.pdf page 2; 2021/Hop dong/HD_thue_nha_000.pdf page 1; 2021/Hop dong/HD_thue_nha_000.pdf page 2; 2021/Thu tu/Hợp đồng mua bán 35.pdf page 1; 2021/Thu tu/Hợp đồng mua bán 35.pdf page 2; 2022/Hop dong/a/b/c/d/e/f/HD_thue_nha_020.pdf page 1; 2022/Hop dong/a/b/c/d/e/f/HD_thue_nha_020.pdf page 2; 2022/Hop dong/a/b/c/d/e/f/HD_thue_nha_020.pdf page 3; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 1; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 2; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 3; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 4; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 1; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 2; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 3; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 4; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 5; 2023/Bao cao/HD_thue_nha_010.pdf page 1; 2023/Bao cao/HD_thue_nha_010.pdf page 2; 2023/Bao cao/HD_thue_nha_010.pdf page 3; 2023/Hop dong/HD_thue_nha_040.pdf page 1; 2023/Hop dong/HD_thue_nha_040.pdf page 2; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 1; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 2; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 3; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 4; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 5; 2024/Bao cao/HD_thue_nha_030.pdf page 1; 2024/Bao cao/HD_thue_nha_030.pdf page 2; 2024/Bao cao/HD_thue_nha_030.pdf page 3; 2024/Bao cao/HD_thue_nha_030.pdf page 4; 2024/Bao cao/HD_thue_nha_030.pdf page 5; 2024/Hóa đơn/Hợp đồng mua bán 45.pdf page 1; 2024/Hóa đơn/Hợp đồng mua bán 45.pdf page 2; 2024/Hóa đơn/Hợp đồng mua bán 45.pdf page 3; 2024/Thu tu/Hợp đồng mua bán 15.pdf page 1 | 0 |  |
| gen-d-letter-006 | Số 10 Dường | 2023/Hóa đơn/Báo cáo quý 57.pdf page 3; 2023/Thu tu/a/b/c/d/e/f/Báo cáo quý 27.pdf page 2 | 0 |  |
| gen-case-003 | SỞ: SỐ 184 | 2021/Hop dong/BC_quy_032.pdf page 2 | 0 |  |
| gen-case-006 | DIỆN: BÙI NGỌC | 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 4; 2024/Bao cao/HD_thue_nha_030.pdf page 4 | 0 |  |
| gen-word-003 | Partners | 2021/Bao cao/Letter_EN_018.pdf page 1; 2021/Hóa đơn/Thư tiếng Anh 33.pdf page 4; 2022/Bao cao/Letter_EN_038.pdf page 2; 2022/Thu tu/Thư tiếng Anh 23.pdf page 1; 2022/Thu tu/Thư tiếng Anh 23.pdf page 4; 2023/Bao cao/Letter_EN_058.pdf page 1; 2024/Hóa đơn/a/b/c/d/e/f/Thư tiếng Anh 13.pdf page 4 | 0 |  |
| gen-word-006 | Trading | 2021/Hóa đơn/Thư tiếng Anh 33.pdf page 2; 2021/Hóa đơn/Thư tiếng Anh 33.pdf page 3; 2021/Hóa đơn/Thư tiếng Anh 33.pdf page 5; 2022/Bao cao/Letter_EN_038.pdf page 1; 2022/Hóa đơn/Thư tiếng Anh 53.pdf page 2; 2023/Bao cao/Letter_EN_058.pdf page 3; 2023/Thu tu/Thư tiếng Anh 43.pdf page 3 | 0 |  |
| gen-company-name-003 | Công ty TNHH Đại Bàng Thử | 2021/Hop dong/HD_mua_ban_016.pdf page 1; 2022/Hóa đơn/Báo cáo quý 37.pdf page 3; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 1; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 2; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 3; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 4; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 5; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 6; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 7; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 8; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 9; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 10; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 11; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 12; 2023/Hop dong/HD_thue_nha_040.pdf page 2; 2023/Thu tu/Hóa đơn 11.pdf page 2; 2024/Bao cao/HD_thue_nha_030.pdf page 1; 2024/Hóa đơn/Hợp đồng mua bán 45.pdf page 2 | 0 |  |
| gen-company-name-006 | Công ty TNHH MTV Ánh Dương Demo | 2021/Hóa đơn/Biên bản ghi nhớ 49.pdf page 5; 2021/Hóa đơn/Hóa đơn 01.pdf page 4; 2021/Thu tu/Thư tiếng Anh 03.pdf page 1; 2022/Hop dong/Memo_mixed_004.pdf page 2; 2022/Hóa đơn/Hóa đơn 21.pdf page 1; 2023/Hop dong/HD_mua_ban_056.pdf page 1; 2023/Hop dong/HD_mua_ban_056.pdf page 2; 2023/Hop dong/HD_mua_ban_056.pdf page 3; 2023/Hop dong/HD_mua_ban_056.pdf page 4; 2023/Hop dong/HD_mua_ban_056.pdf page 5; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 3; 2023/Thu tu/Thư tiếng Anh 43.pdf page 1; 2023/Thu tu/Thư tiếng Anh 43.pdf page 2; 2023/Thu tu/Thư tiếng Anh 43.pdf page 3; 2024/Thu tu/Báo cáo quý 47.pdf page 4; 2024/Thu tu/Hóa đơn 31.pdf page 1 | 0 |  |
| gen-person-name-003 | Dương Thanh Đức | 2024/Hop dong/BC_quy_012.pdf page 2 | 0 |  |
| gen-person-name-006 | Phan Thị Ánh | 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 1 | 0 |  |
| gen-english-003 | Each party keeps one | 2021/Bao cao/HD_thue_nha_050.pdf page 1; 2021/Bao cao/HD_thue_nha_050.pdf page 2; 2021/Hop dong/HD_thue_nha_000.pdf page 1; 2021/Hop dong/HD_thue_nha_000.pdf page 2; 2021/Thu tu/Hợp đồng mua bán 35.pdf page 1; 2021/Thu tu/Hợp đồng mua bán 35.pdf page 2; 2022/Hop dong/a/b/c/d/e/f/HD_thue_nha_020.pdf page 1; 2022/Hop dong/a/b/c/d/e/f/HD_thue_nha_020.pdf page 2; 2022/Hop dong/a/b/c/d/e/f/HD_thue_nha_020.pdf page 3; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 1; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 2; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 3; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 4; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 1; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 2; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 3; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 4; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 5; 2023/Bao cao/HD_thue_nha_010.pdf page 1; 2023/Bao cao/HD_thue_nha_010.pdf page 2; 2023/Bao cao/HD_thue_nha_010.pdf page 3; 2023/Hop dong/HD_thue_nha_040.pdf page 1; 2023/Hop dong/HD_thue_nha_040.pdf page 2; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 1; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 2; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 3; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 4; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 5; 2024/Bao cao/HD_thue_nha_030.pdf page 1; 2024/Bao cao/HD_thue_nha_030.pdf page 2; 2024/Bao cao/HD_thue_nha_030.pdf page 3; 2024/Bao cao/HD_thue_nha_030.pdf page 4; 2024/Bao cao/HD_thue_nha_030.pdf page 5; 2024/Hóa đơn/Hợp đồng mua bán 45.pdf page 1; 2024/Hóa đơn/Hợp đồng mua bán 45.pdf page 2; 2024/Hóa đơn/Hợp đồng mua bán 45.pdf page 3; 2024/Thu tu/Hợp đồng mua bán 15.pdf page 1 | 0 |  |
| gen-english-006 | Dear Sir or Madam | 2021/Bao cao/Letter_EN_018.pdf page 1; 2021/Bao cao/Letter_EN_018.pdf page 2; 2021/Bao cao/Letter_EN_018.pdf page 3; 2021/Bao cao/Letter_EN_018.pdf page 4; 2021/Hop dong/a/b/c/d/e/f/Letter_EN_048.pdf page 1; 2021/Hop dong/a/b/c/d/e/f/Letter_EN_048.pdf page 2; 2021/Hop dong/a/b/c/d/e/f/Letter_EN_048.pdf page 3; 2021/Hóa đơn/Thư tiếng Anh 33.pdf page 1; 2021/Hóa đơn/Thư tiếng Anh 33.pdf page 2; 2021/Hóa đơn/Thư tiếng Anh 33.pdf page 3; 2021/Hóa đơn/Thư tiếng Anh 33.pdf page 4; 2021/Hóa đơn/Thư tiếng Anh 33.pdf page 5; 2021/Thu tu/Thư tiếng Anh 03.pdf page 1; 2022/Bao cao/Letter_EN_038.pdf page 1; 2022/Bao cao/Letter_EN_038.pdf page 2; 2022/Hóa đơn/Thư tiếng Anh 53.pdf page 1; 2022/Hóa đơn/Thư tiếng Anh 53.pdf page 2; 2022/Thu tu/Thư tiếng Anh 23.pdf page 1; 2022/Thu tu/Thư tiếng Anh 23.pdf page 2; 2022/Thu tu/Thư tiếng Anh 23.pdf page 3; 2022/Thu tu/Thư tiếng Anh 23.pdf page 4; 2022/Thu tu/Thư tiếng Anh 23.pdf page 5; 2023/Bao cao/Letter_EN_058.pdf page 1; 2023/Bao cao/Letter_EN_058.pdf page 2; 2023/Bao cao/Letter_EN_058.pdf page 3; 2023/Hop dong/Letter_EN_008.pdf page 1; 2023/Hop dong/Letter_EN_008.pdf page 2; 2023/Hop dong/Letter_EN_008.pdf page 3; 2023/Hop dong/Letter_EN_008.pdf page 4; 2023/Thu tu/Thư tiếng Anh 43.pdf page 1; 2023/Thu tu/Thư tiếng Anh 43.pdf page 2; 2023/Thu tu/Thư tiếng Anh 43.pdf page 3; 2024/Hop dong/Letter_EN_028.pdf page 1; 2024/Hop dong/Letter_EN_028.pdf page 2; 2024/Hop dong/Letter_EN_028.pdf page 3; 2024/Hóa đơn/a/b/c/d/e/f/Thư tiếng Anh 13.pdf page 1; 2024/Hóa đơn/a/b/c/d/e/f/Thư tiếng Anh 13.pdf page 2; 2024/Hóa đơn/a/b/c/d/e/f/Thư tiếng Anh 13.pdf page 3; 2024/Hóa đơn/a/b/c/d/e/f/Thư tiếng Anh 13.pdf page 4 | 0 |  |
| gen-money-003 | 15,161,000 | 2023/Thu tu/a/b/c/d/e/f/Báo cáo quý 27.pdf page 4 | 0 |  |
| gen-money-006 | 70705000 | 2024/Bao cao/HD_thue_nha_030.pdf page 1 | 0 |  |
| gen-date-003 | 27/03/2022 | 2022/Hóa đơn/Hóa đơn 21.pdf page 4 | 0 |  |
| gen-date-006 | 12/12/2022 | 2022/Bao cao/BC_quy_022.pdf page 1 | 0 |  |
| gen-number-003 | 0009839 | 2024/Hóa đơn/Biên bản ghi nhớ 29.pdf page 6 | 0 |  |
| gen-number-006 | 0003978 | 2023/Bao cao/HD_mua_ban_026.pdf page 1 | 0 |  |
| gen-code-003 | HĐ2021/862 | 2021/Hóa đơn/Biên bản ghi nhớ 49.pdf page 8 | 0 |  |
| gen-code-006 | HĐ2022/201 | 2021/Thu tu/Biên bản ghi nhớ 19.pdf page 5 | 0 |  |
| gen-line-break-003 | the attached | 2021/Bao cao/HD_thue_nha_050.pdf page 1; 2021/Bao cao/Letter_EN_018.pdf page 4; 2021/Bao cao/a/b/c/d/e/f/Memo_mixed_034.pdf page 4; 2021/Bao cao/a/b/c/d/e/f/Memo_mixed_034.pdf page 5; 2021/Hop dong/BC_quy_032.pdf page 3; 2021/Hop dong/HD_thue_nha_000.pdf page 2; 2021/Hop dong/a/b/c/d/e/f/Letter_EN_048.pdf page 1; 2021/Hóa đơn/Biên bản ghi nhớ 49.pdf page 5; 2021/Hóa đơn/Biên bản ghi nhớ 49.pdf page 7; 2021/Hóa đơn/Thư tiếng Anh 33.pdf page 1; 2021/Thu tu/Biên bản ghi nhớ 19.pdf page 5; 2021/Thu tu/Biên bản ghi nhớ 19.pdf page 7; 2021/Thu tu/Biên bản ghi nhớ 19.pdf page 10; 2021/Thu tu/Hóa đơn 51.pdf page 1; 2022/Bao cao/BC_quy_022.pdf page 1; 2022/Bao cao/Letter_EN_038.pdf page 1; 2022/Bao cao/Memo_mixed_054.pdf page 1; 2022/Bao cao/a/b/c/d/e/f/HD_mua_ban_006.pdf page 1; 2022/Bao cao/a/b/c/d/e/f/HD_mua_ban_006.pdf page 3; 2022/Hop dong/BC_quy_052.pdf page 1; 2022/Hop dong/BC_quy_052.pdf page 2; 2022/Hop dong/a/b/c/d/e/f/HD_thue_nha_020.pdf page 1; 2022/Hop dong/a/b/c/d/e/f/HD_thue_nha_020.pdf page 2; 2022/Hóa đơn/Hóa đơn 21.pdf page 2; 2022/Hóa đơn/Hóa đơn 21.pdf page 4; 2022/Hóa đơn/Hóa đơn 21.pdf page 5; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 3; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 4; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 8; 2022/Thu tu/Biên bản ghi nhớ 39.pdf page 10; 2022/Thu tu/Báo cáo quý 07.pdf page 2; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 2; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 3; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 4; 2023/Bao cao/HD_thue_nha_010.pdf page 2; 2023/Hop dong/HD_mua_ban_056.pdf page 3; 2023/Hop dong/HD_mua_ban_056.pdf page 5; 2023/Hop dong/Letter_EN_008.pdf page 2; 2023/Hóa đơn/Biên bản ghi nhớ 09.pdf page 2; 2023/Hóa đơn/Biên bản ghi nhớ 09.pdf page 9; 2023/Hóa đơn/Biên bản ghi nhớ 09.pdf page 10; 2023/Hóa đơn/Biên bản ghi nhớ 09.pdf page 11; 2023/Hóa đơn/Báo cáo quý 57.pdf page 3; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 1; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 5; 2023/Hóa đơn/a/b/c/d/e/f/Hóa đơn 41.pdf page 2; 2023/Hóa đơn/a/b/c/d/e/f/Hóa đơn 41.pdf page 3; 2023/Thu tu/Biên bản ghi nhớ 59.pdf page 1; 2023/Thu tu/Biên bản ghi nhớ 59.pdf page 2; 2023/Thu tu/Biên bản ghi nhớ 59.pdf page 4; 2023/Thu tu/Biên bản ghi nhớ 59.pdf page 7; 2023/Thu tu/Biên bản ghi nhớ 59.pdf page 11; 2023/Thu tu/Biên bản ghi nhớ 59.pdf page 12; 2023/Thu tu/Hóa đơn 11.pdf page 1; 2023/Thu tu/Hóa đơn 11.pdf page 3; 2024/Bao cao/HD_thue_nha_030.pdf page 1; 2024/Bao cao/Memo_mixed_014.pdf page 2; 2024/Bao cao/Memo_mixed_014.pdf page 5; 2024/Hop dong/BC_quy_012.pdf page 2; 2024/Hop dong/Letter_EN_028.pdf page 2; 2024/Hóa đơn/Biên bản ghi nhớ 29.pdf page 5; 2024/Hóa đơn/Biên bản ghi nhớ 29.pdf page 11; 2024/Hóa đơn/Hợp đồng mua bán 45.pdf page 2; 2024/Thu tu/Báo cáo quý 47.pdf page 2; 2024/Thu tu/Báo cáo quý 47.pdf page 4; 2024/Thu tu/Hóa đơn 31.pdf page 1 | 0 |  |
| gen-table-002 | Số hóa đơn: 0004032 | 2022/Bao cao/a/b/c/d/e/f/HD_mua_ban_006.pdf page 1 | 0 |  |
| gen-table-005 | 85.363.000 đ | 2022/Hóa đơn/Hóa đơn 21.pdf page 2 | 0 |  |
| gen-header-footer-002 | Công ty Cổ phần Suối Ngọc Giả Lập | 2021/Bao cao/a/b/c/d/e/f/Memo_mixed_034.pdf page 1; 2021/Bao cao/a/b/c/d/e/f/Memo_mixed_034.pdf page 2; 2021/Bao cao/a/b/c/d/e/f/Memo_mixed_034.pdf page 3; 2021/Bao cao/a/b/c/d/e/f/Memo_mixed_034.pdf page 4; 2021/Bao cao/a/b/c/d/e/f/Memo_mixed_034.pdf page 5; 2022/Hóa đơn/Hóa đơn 21.pdf page 5; 2023/Bao cao/HD_thue_nha_010.pdf page 2; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 2; 2023/Hóa đơn/a/b/c/d/e/f/Hóa đơn 41.pdf page 1; 2023/Hóa đơn/a/b/c/d/e/f/Hóa đơn 41.pdf page 2; 2023/Hóa đơn/a/b/c/d/e/f/Hóa đơn 41.pdf page 3; 2024/Hóa đơn/Biên bản ghi nhớ 29.pdf page 3 | 0 |  |
| gen-header-footer-005 | Công ty TNHH Biển Xanh Mẫu | 2021/Hop dong/HD_thue_nha_000.pdf page 2; 2021/Hóa đơn/Biên bản ghi nhớ 49.pdf page 2; 2021/Thu tu/Hóa đơn 51.pdf page 1; 2022/Bao cao/Letter_EN_038.pdf page 1; 2022/Bao cao/Letter_EN_038.pdf page 2; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 1; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 2; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 3; 2022/Hóa đơn/Hợp đồng mua bán 05.pdf page 4; 2022/Thu tu/a/b/c/d/e/f/Hợp đồng mua bán 55.pdf page 5; 2023/Hóa đơn/Hợp đồng mua bán 25.pdf page 3; 2024/Bao cao/HD_thue_nha_030.pdf page 4; 2024/Bao cao/Memo_mixed_014.pdf page 4 | 0 |  |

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

