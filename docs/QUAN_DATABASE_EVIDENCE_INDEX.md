# Q8 — Danh mục evidence và giới hạn kiểm chứng

**Người tổng hợp:** Quân (Site 2) · **Ngày:** 09/12/2026 · **Baseline nghiệm thu:** `aa13825`

Quy ước: **Raw/historical** = file gốc do thành viên cung cấp, đọc được trong lần rà soát này; **Output chat** = kết quả terminal được dán vào trao đổi nhóm, không có file raw tương ứng trong bộ này; **Xác nhận nhóm** = thành viên báo kết quả, không nâng lên raw evidence; **Chưa đính kèm** = chưa có file để kiểm tra ở phiên này. Không chạy lại các test đã PASS. Checksum chỉ xác minh byte của file đang có, không chứng minh độc lập tính xác thực của quá trình chạy.

## 1. Archive Site 3 đã rà soát

- File: `historical-site3.rar` (Nguyên cung cấp, 11 file thực tế và một thư mục).
- SHA-256: `7b8c732934b0e9f877c01123d4fcef3a7b9b47de8d618ac54b25fadfced33e17`.
- Đã giải nén và đọc cả 11 file; không thay đổi archive nguồn. Raw lịch sử có dữ liệu và đường dẫn máy cá nhân, lưu nội bộ, không commit.

| File | Bytes | Nội dung hỗ trợ |
|---|---:|---|
| `revision.txt` | 74 | Revision `af4ef6c133203321d2cb59ae50ca925e37617fa8`, timestamp 08/12/2026 13:47:39.061569; không phải baseline aa13825. |
| `q3-schema.log` | 2,707,965 | Schema HOTEL_DDB/XEPDB1; 4 tables, 4 PK, 3 FK, 32 constraints, 0 invalid; 32.401 JOIN rows; có full result data, chỉ lưu nội bộ. |
| `q4-data.log` | 4,225 | 22 PASS + 1 INFO (NULL children = 0), 0 FAIL; 97.205 physical rows; test 15/16 missing hai chiều = 0, test 19 vertical JOIN = 32.401. |
| `q5-csv.log` | 4,017 | 33/33 PASS; missing keys A/B hai chiều 0; shared attribute booking_id; vertical reconstruction 32.401, values True; global reconstruction/replication/NULL PASS. |
| `q5-oracle.log` | 4,822 | 36/36 PASS, 0 FAIL; mỗi bảng giống nguồn; 3A/3B row count 32.401, invalid keys 0, missing/unexpected/mismatched 0; không sửa records. |
| `q6-status.json` | 114 | 4 procedures VALID; chỉ chứng minh trạng thái compile. |
| `q6-errors.json` | 2 | Mảng rỗng []; historical compile errors không có trong file. |
| `extra-local.json` | 822 | GetBooking/GetStayDetails PASS one row; chỉ smoke-test đọc; local join USA 2.097, 0 P2P bytes; NULL/Decimal codec PASS theo JSON. |
| `local-coordinator.json` | 3,937 | Kết quả local coordinator và direct_oracle_equivalent được lưu; không thay thế full 6-case FT09-C. |
| `smoke.log` | 112 | Connector status SUCCESS, Site 3, thin mode true, 109,6343 ms. |
| `live-tests.log` | 1,213 | 9 Oracle live tests PASS trong 2,15s; historical Site 3 Python 3.13.15, pytest 9.2.0; không phải final regression 956/956. |

### SHA-256 các file trong archive (bản gốc đã giải nén)

| File | SHA-256 |
|---|---|
| `revision.txt` | `365d5b6b05da6ea991fdcdb5dcb01e3d43ebdbf8c103892bef69cd276f46c6ba` |
| `q3-schema.log` | `f1e41ebf2404ebd0dabcdeafa31eada3347f46271964c9427b12ed55f0f7e7a5` |
| `q4-data.log` | `c36252effb5c3d936bd78cecf40a1c5efbb4500e14590214c24306b65d280abc` |
| `q5-csv.log` | `d903b0bf55aee16448fd8c57d6dfd7c5feabb93bb8f890ae430068ed86d819bb` |
| `q5-oracle.log` | `32d846abdc666bb25f7b415eff5e87e96c4c35c2dde1fcad1fa9fc58e5e62a38` |
| `q6-status.json` | `7c5e524519a7a1fd566bd5e304884e077a9a3d456e135ca3f2d2f91e86e4817f` |
| `q6-errors.json` | `4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945` |
| `extra-local.json` | `5f35309071e77059852214ca6a7abf8819dcfe34110762982d526239c370a50b` |
| `local-coordinator.json` | `e8de0d35597f33af31019a9343196127e6d81b123a0ee129b3c0623cbbb68517` |
| `smoke.log` | `50d863ff8f181b5d6ea5653a95ebd00e7b120fb5fa7b5a01abdbad38f5c35c4e` |
| `live-tests.log` | `f0ece1dc30830bef1676a508e62bad6a086ddf3ebafbd6d5479908766b080d9f` |

### 1.1. Hai log cuối không còn lưu

| Evidence mong đợi | Trạng thái | Cách ghi nhận |
|---|---|---|
| `05_verify_procedures.sql` full output, 4 chức năng, rollback, post-rollback checks | Nguyên xác nhận không tìm thấy log gốc; archive không chứa | Site 3 functional/rollback PASS theo xác nhận nhóm; chỉ có 4/4 VALID + smoke-test hai procedure đọc từ evidence lịch sử |
| `08_verify_global_views.sql` bản MINUS, 16/16 PASS và elapsed | Nguyên xác nhận không tìm thấy log gốc; archive không chứa | Site 3 16/16 PASS theo xác nhận nhóm; không cung cấp thời gian thực thi Site 3 vì không có log |

Đây là limitation đã được chốt, **không yêu cầu Nguyên gửi lại hoặc chạy lại**. Không dùng source SQL, file compile status hay log cũ để thay cho output thực thi cuối.

### 1.2. Evidence cho Vertical Fragment Reduction

- `q4-data.log`, test 15: BOOKING_3B without BOOKING_3A = 0 PASS; test 16: BOOKING_3A without BOOKING_3B = 0 PASS; test 19: vertical JOIN reconstruction = 32.401 PASS.
- `q5-csv.log`: hai kiểm tra missing keys 3A/3B = 0 PASS, shared attribute `booking_id`, reconstruction values = True.
- `q5-oracle.log`: hai mảnh mỗi mảnh 32.401; invalid keys 0, missing/unexpected/mismatched records 0, identical data True. Đây là bằng chứng dữ liệu Oracle lịch sử khớp nguồn logic.
- Snapshot `site3.json` có sẵn trong hồ sơ trước đó, SHA-256 `894459cd8f1027c39419094dd96c41f5b32826ee27225f5df13f3e471b9b34f1` (đối chiếu hash với bản checklist trước). Không chạy lại phép kiểm tra tập khóa trong lần rà soát Q8; có thể dùng các raw logs trên làm bằng chứng trực tiếp. Không commit snapshot.
- Điều kiện bằng nhau của tập khóa hỗ trợ phép loại mảnh dọc trên dữ liệu đã kiểm chứng; FT09-C chạy với `vertical_keys_verified=False`, không khẳng định vertical elimination đã được nghiệm thu trên workload đó.

## 2. Evidence Q1–Q7 ngoài archive

| Nội dung | Nguồn đang có / nơi lưu | Mức xác nhận |
|---|---|---|
| Q1 CSV logic | `HOTEL.csv`, `BOOKING.csv`, `STAY_DETAILS.csv`; handover trước | File nguồn logic có sẵn; không có file raw hotel_bookings.csv hoặc nguồn/license trong bộ hiện tại |
| Q2 schema và phân mảnh | Handover Quân, Thạch, Nguyên; Q3/Q5 logs | Thiết kế đã thống nhất; raw Site 3 hỗ trợ tính đúng |
| Q3–Q4 Site 1/2 | Kết quả nhóm báo trong chat/handover | Không có full raw log cả hai Site trong bộ Q8 |
| Q5 snapshot | `site1.json`, `site3.json` đã bàn giao trước; Site 2 và bộ đủ snapshot lưu nội bộ theo Quân | Hai file snapshot có sẵn; chưa có site2.json trong bộ hiện tại |
| Q5 distributed validation | `database/validation/distributed_validation.log` theo Quân đã lưu, 44/44 | Quân xác nhận; không có full log đính kèm ở đây |
| Q6 Site 1 procedures/rollback | Output SQL*Plus Thạch dán chat; ID 900000001; 5/5 post-rollback checks | Output chat có dữ liệu thử và rollback, không dựng lại file raw |
| Q6 Site 2 procedures/rollback | Quân xác nhận PASS | Xác nhận nhóm; không có raw output đầy đủ ở đây |
| Q6 Database Links / view compilation | Cả nhóm xác nhận 6/6 links PASS, 9/9 VALID | Xác nhận nhóm |
| Q6 Site 2 views | Output Quân dán chat; TOTAL PASS 16/16, 5,47s checks, 8,84s tổng elapsed in ra | Output chat đầy đủ |
| Q6 Site 1/3 views | Thạch/Nguyên xác nhận 16/16 mỗi Site | Xác nhận nhóm, raw Site 3 mất |
| Q7 FT08 | `THACH_PROJECT_HANDOVER.md`, `SITE3_EXECUTION_HANDOFF.md`, FT08 evidence do nhóm quản lý | Handover ghi 24 output, 6 ICMP báo cáo; không có toàn bộ raw metrics |
| Final regression | Thạch xác nhận `aa13825`, 956/956 in 32,73s | Xác nhận nhóm, không có raw regression output trong bộ Q8 |
| PR Database | Thạch xác nhận merge tới #18 | Xác nhận nhóm, chưa xác minh GitHub trực tiếp |

## 3. FT09-C — reference package và final confirmation

**Kết quả cuối:** Thạch xác nhận 6/6 full Bag Equivalence PASS, 131.732 dòng, missing = 0, extra = 0, manifest/checksum khớp trên `aa13825`. Full actual CSV và final comparison evidence chưa có trong bộ Q8 gửi Quân. Không cần chạy lại.

Bộ `FT09C_INDEPENDENT_REFERENCE.zip` (nội bộ) SHA-256: `00b5de52d5501d0521676c387ba929c074bee5954488f9dc88417021325c0a2c`.

Đã đối chiếu SHA-256 từ file thực tế với `expected/manifest.json` trong ZIP, không chạy verify script:

| File | SHA-256 | So với manifest |
|---|---|---|
| `BOOKING.csv` | `8304df179d4b0c299a9c0822112a976645a2357dc357f831a27622fb5cb2fab1` | Khớp |
| `STAY_DETAILS.csv` | `48562c700e5bea3faa63fea9b0ebb815196c74eb770b92f0ee96c11d666b7ac6` | Khớp |
| `expected/C01.csv` | `8119b79b81286bfecb08cabac768a5eaa1857e9f03fab0cf18fe0126b77d6cdf` | Khớp |
| `expected/C02.csv` | `73e1b16034bf4ad760289832fbde55c947a5af06da176d53e30e977524c3a2f5` | Khớp |
| `expected/C03.csv` | `346e6dcbbfca33600646056eee8b3dd433cd84ea19b6f3fafba5b31a0a7d7722` | Khớp |
| `expected/C04.csv` | `61763ef56b6e44ce5ca56a73a94ef13d26d3d16567bb29df6cc26b39e53b1eed` | Khớp |
| `expected/C05.csv` | `06144d5ac532c50a9f5fa535e22c9c4bde0c4a8897d516d5b64b275fb61f5b1b` | Khớp |
| `expected/C06.csv` | `3b8bc16791e55a9bb2af469fa5342127e0a44869510bf0368f8fdda6a8ce04a2` | Khớp |

Manifest trong ZIP là **reference manifest trước đối chiếu** (`actual_comparison: NOT_RUN`). Giữ nguyên file. Thạch giữ final comparison output/manifest, actual C01–C06 và `*_execution.json` nếu còn; kết quả nghiệm thu được ghi theo thông báo Thạch, không tự sinh lại final manifest. Script `export_actual.py` yêu cầu commit đầy đủ `aa138251faaf9b2075ec80542dde3e6fd130aaf4`, ghi optimized plan và full rows.

## 4. Quy tắc lưu trữ và bàn giao

- Public PR chỉ chứa Markdown tổng hợp đã redact, không chứa IP VPN thật, mật khẩu, raw logs, raw CSV, JSON snapshots, local config hoặc `.pytest_cache`.
- Giữ archive, expected ZIP và snapshots nội bộ nguyên bản, đối chiếu hash khi cần. Không sửa evidence để làm khớp báo cáo.
- Thạch có thể dẫn tài liệu này và handover cuối để viết report. Nếu cần raw cuối FT09-C, sử dụng bản do Thạch giữ. Hai log Site 3 không còn tìm thấy là limitation chốt, không phải công việc cần thực hiện lại.
- Q8 không chỉnh implementation, không phát sinh lần chạy Oracle/Query Engine/regression mới; chỉ rà soát nội dung và hash. PR tài liệu còn chờ Quân thực hiện và Thạch review.
