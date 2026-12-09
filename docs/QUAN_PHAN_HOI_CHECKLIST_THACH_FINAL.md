# Phản hồi checklist nghiệm thu Database Layer — bản cuối Q8

**Người gửi:** Quân · **Người nhận:** Thạch · **Cập nhật:** 09/12/2026  
**Commit nghiệm thu:** `aa138251faaf9b2075ec80542dde3e6fd130aaf4` (theo xác nhận Thạch)

| STT | Yêu cầu | Kết quả cuối và evidence |
|---:|---|---|
| 1 | Distributed Data Validation | **44/44 PASS** theo Quân xác nhận; gồm 33 correctness, 10 bảng vật lý, 1 total rows. Raw log tổng hợp chưa có trong bộ Q8. |
| 2 | Stored Procedures | **12/12 VALID, 12/12 functional PASS** theo nhóm; Site 3 có raw 4 VALID và smoke-test 2 procedure đọc, mất full functional log. |
| 3 | Rollback | **3/3 Site PASS** theo nhóm; Thạch có output chat đầy đủ với 5/5 post-rollback checks, Quân/Nguyên xác nhận. Site 3 không còn raw post-rollback output. |
| 4 | Database Links | **6/6 PASS** theo nhóm; kiểm tra dual và COUNT từ xa. |
| 5 | Global Views | **9/9 VALID, 48/48 PASS** theo nhóm; Site 2 có output chat 16/16, 5,47s cho checks; Site 1/3 xác nhận 16/16 mỗi Site. |
| 6 | Log cuối Site 3 | **Limitation đã chốt**: Nguyên xác nhận không tìm thấy full functional/rollback/post-rollback và Global Views MINUS logs. Đã đọc 11 file trong historical-site3.rar; có raw Q3–Q5, compilation/read-only smoke tests, không có hai raw logs cuối. Không chạy lại, không tạo evidence. |
| 7 | Independent Query Validation FT09-C | **6/6 PASS**, 131.732 dòng, missing = 0, extra = 0, full Bag Equivalence trên aa13825, manifest/checksum khớp theo Thạch. Reference ZIP còn nguyên, các SHA-256 đã kiểm tra; actual/final comparison file do Thạch giữ, chưa đính kèm ở đây. |
| 8 | Q8 và PR Database Layer | Q1–Q7 được Thạch xác nhận hoàn thành; Database PR đến #18 đã merge. Final regression **956/956 trong 32,73s** (947 automated + 9 Oracle live) theo Thạch. Nội dung Q8 hoàn tất; chờ đưa docs vào repo, PR tài liệu và review/merge. |

## Bổ sung: vertical fragment keys

`historical-site3/q4-data.log` test 15 và 16 đều 0, test 19 vertical JOIN = 32.401; `q5-csv.log` hai chiều missing = 0 và reconstruction values True; `q5-oracle.log` hai mảnh mỗi mảnh 32.401, invalid keys 0, identical data True. Raw lịch sử hỗ trợ tính nhất quán tập khóa; không chứng minh CLI bật vertical elimination. FT09-C dùng `vertical_keys_verified=False`.

## FT09-C — số dòng chính thức

| Case | Coordinator | Expected | Actual (Thạch xác nhận) | Bag |
|---|---:|---:|---:|---|
| C01 | 1 | 48,590 | 48,590 | PASS |
| C02 | 2 | 4,789 | 4,789 | PASS |
| C03 | 3 | 2,097 | 2,097 | PASS |
| C04 | 1 | 12,129 | 12,129 | PASS |
| C05 | 2 | 62,816 | 62,816 | PASS |
| C06 | 3 | 1,311 | 1,311 | PASS |
| **Tổng** | | **131.732** | **131.732** | **6/6 PASS** |

Hai file đi kèm: `QUAN_DATABASE_HANDOVER_FINAL.md` (Q1–Q8, schema, deployment, workload, timeline, limitations) và `QUAN_DATABASE_EVIDENCE_INDEX.md` (inventory, mức chứng cứ, SHA-256). Bộ reference expected đã gửi trước đó không đổi. Manifest reference cũ còn `NOT_RUN`; không tự cập nhật file đó thành PASS khi không có actual CSV.

**Đề nghị nghiệm thu:** review PR tài liệu cuối khi Quân đưa các file vào repository. Không cần chạy lại các test đã PASS, không thay implementation hoặc phát triển thêm tính năng. Q8 đã hoàn tất nội dung tài liệu, chưa tuyên bố PR cuối đã merge.
