# Q8 — Bàn giao cuối Database Layer (Quân, Site 2)

**Dự án:** Hotel Booking Distributed Database  
**Cập nhật:** 09/12/2026  
**Repository:** [Te06/hotel-booking-ddb](https://github.com/Te06/hotel-booking-ddb)  
**Nhánh phát triển phần Database:** `feat/database`  
**Trạng thái:** Q1–Q7 hoàn thành; FT09-C nghiệm thu PASS 6/6; bộ tài liệu Q8 đã hoàn thiện nội dung, chờ Quân đưa vào repository và Thạch review/merge PR tài liệu.
**Baseline nghiệm thu:** `aa138251faaf9b2075ec80542dde3e6fd130aaf4` (`aa13825`), theo xác nhận của Thạch.

> Tài liệu này tổng hợp công việc Quân phụ trách và kết quả phối hợp trên ba máy. Mục đích là giúp Thạch, Nguyên và các thành viên khác hiểu cấu trúc dữ liệu, cách kết nối, cách sử dụng và kiểm tra phần Database mà không cần đọc toàn bộ source code ngay từ đầu.

## 1. Tóm tắt công việc đã thực hiện

| Mục | Công việc | Kết quả | Trạng thái |
|---|---|---|---|
| Q1 | Phân tích dataset | Xác định schema, kiểu dữ liệu, NULL, miền giá trị, PK/FK và chất lượng CSV | Hoàn thành |
| Q2 | Thiết kế phân mảnh và phân bổ | Phân mảnh ngang theo country, phân mảnh dọc tại Site 3, phân mảnh dẫn xuất và nhân bản HOTEL | Hoàn thành |
| Q3 | Khởi tạo Oracle Database | 3 schema triển khai trên 3 máy, 10 bảng vật lý, 10 PK, 7 FK | Hoàn thành |
| Q4 | Import dữ liệu | Import 271.187 dòng vật lý trên 3 Site, kiểm tra số lượng và ràng buộc | Hoàn thành |
| Q5 | Kiểm chứng tính đúng đắn | 33 kiểm tra phân mảnh; 44/44 kiểm tra phân tán tổng hợp PASS | Hoàn thành |
| Q6 | PL/SQL, Database Links và Global Views | 12 procedures VALID, 12/12 chức năng PASS, 6 links PASS, 9 views VALID, 48/48 kiểm tra views PASS | Hoàn thành |
| Q7 | Phối hợp tích hợp hệ thống | Kết nối Oracle thật, truy vấn phân tán, kiểm thử tương đương và đo network traffic | Hoàn thành theo phạm vi tích hợp FT08 |
| Q8 | Tài liệu và bàn giao | Handover cuối, checklist, danh mục evidence, deployment, timeline, limitations và FT09-C | Nội dung hoàn tất; chờ PR/review |

**FT09-C:** PASS 6/6 trên `aa13825`, 131.732 dòng đối chiếu, missing = 0, extra = 0, full Bag Equivalence. Không chạy lại các bài kiểm thử đã PASS. Kết quả do nhóm trưởng xác nhận; xem mục 13 và `QUAN_DATABASE_EVIDENCE_INDEX.md`.

## 2. Phân công và kiến trúc chung

| Thành viên | Site | Phần phụ trách chính |
|---|---|---|
| Thạch | Site 1 | Query Engine: phân rã, định vị dữ liệu, tối ưu và điều phối truy vấn |
| Quân | Site 2 | Dataset, schema, phân mảnh, DDL, import, validation, PL/SQL, database links, global views, tài liệu Database |
| Nguyên | Site 3 | Network, Execution, Oracle Connector và CLI |

Hệ thống chạy trên ba máy Oracle qua Radmin VPN theo mô hình peer-to-peer. Mỗi Site có dữ liệu vật lý riêng và có thể làm điểm khởi tạo truy vấn. Có hai cơ chế truy cập phân tán cần phân biệt:

- **Oracle Database Links và Global Views:** cơ chế truy cập dữ liệu từ xa trực tiếp trong Oracle; hữu ích để kiểm tra tái thiết dữ liệu và truy vấn toàn cục.
- **Query Engine + Network/Execution:** cơ chế thực thi truy vấn phân tán bằng ứng dụng Python của nhóm; hỗ trợ phân rã, định vị, tối ưu, truyền dữ liệu và đo chi phí mạng theo phạm vi đồ án. Global Views không thay thế Query Engine này.

## 3. Q1 — Phân tích dataset và schema toàn cục

Dataset nguồn: `hotel_bookings.csv`. Quân đã chuẩn hóa dữ liệu thành ba quan hệ logic:

| Quan hệ | Số dòng | Khóa chính | Khóa ngoại |
|---|---:|---|---|
| HOTEL | 2 | hotel_id | — |
| BOOKING | 119.390 | booking_id | hotel_id → HOTEL |
| STAY_DETAILS | 119.390 | booking_id | booking_id → BOOKING |
| **Tổng** | **238.782** | | |

### Schema toàn cục (logic)

```text
HOTEL(
    hotel_id PK, hotel_name
)

BOOKING(
    booking_id PK, hotel_id FK, arrival_year, country,
    customer_type, market_segment, lead_time, adr, is_canceled
)

STAY_DETAILS(
    booking_id PK/FK, arrival_month, arrival_day,
    adults, children, babies, weekend_nights, week_nights,
    reserved_room_type, meal
)
```

Quan hệ: HOTEL 1–N BOOKING; BOOKING 1–1 STAY_DETAILS trong dataset hiện tại. Hai hotel có ID 1 (City Hotel) và ID 2 (Resort Hotel).

### Các quyết định xử lý dữ liệu

- `booking_id` dùng làm định danh xuyên suốt các mảnh và để tái thiết dữ liệu.
- `country` có 488 giá trị NULL; giữ nguyên NULL, không tự gán quốc gia. Có 177 giá trị country khác nhau không tính NULL; giữ nguyên cả `CN` và `CHN` theo nguồn.
- `children` có 4 giá trị NULL; giữ nguyên thay vì tự đổi thành 0.
- `adr` lưu `NUMBER(10,2)`; có giá trị âm trong dữ liệu nguồn nên không áp đặt CHECK adr >= 0.
- Không giới hạn `arrival_year` cứng trong ba năm 2015–2017 để schema không bị khóa theo khoảng năm của dataset hiện tại.
- CSV chuẩn hóa theo UTF-8, dấu phẩy, header đúng thứ tự cột; kiểm tra khóa, kiểu dữ liệu, độ dài chuỗi, NULL và miền giá trị trước khi import.

Mã phân tích: `database/analyze_dataset.py`, thư mục `database/analysis/`. Ba CSV logic nằm trong `database/data/`: `HOTEL.csv`, `BOOKING.csv`, `STAY_DETAILS.csv`. Chi tiết kiểu dữ liệu xem `docs/data_dictionary.md`.

### 3.1. Data dictionary rút gọn (kiểu Oracle)

| Quan hệ | Cột | Kiểu / quy tắc |
|---|---|---|
| HOTEL | hotel_id | NUMBER(5), PK |
| HOTEL | hotel_name | VARCHAR2(50 CHAR), NOT NULL |
| BOOKING | booking_id; hotel_id | NUMBER(10) PK; NUMBER(5) FK, NOT NULL |
| BOOKING | arrival_year; country | NUMBER(4) NOT NULL; VARCHAR2(3 CHAR), nullable ở Site 3 |
| BOOKING | customer_type; market_segment | VARCHAR2(20 CHAR); VARCHAR2(30 CHAR), NOT NULL |
| BOOKING | lead_time; adr; is_canceled | NUMBER(5) >= 0; NUMBER(10,2); NUMBER(1) IN (0,1), NOT NULL |
| STAY_DETAILS | booking_id | NUMBER(10), PK/FK |
| STAY_DETAILS | arrival_month; arrival_day | VARCHAR2(10 CHAR); NUMBER(2) 1–31, NOT NULL |
| STAY_DETAILS | adults; children; babies; weekend_nights; week_nights | NUMBER(3) >= 0; chỉ children được NULL |
| STAY_DETAILS | reserved_room_type; meal | CHAR(1); VARCHAR2(15 CHAR), NOT NULL |

Kiểu và nullability trên theo thiết kế đã thống nhất, đồng thời đối chiếu được với phần TABLE STRUCTURES trong `q3-schema.log` Site 3. File `hotel_bookings.csv` thô và URL nguồn/giấy phép dataset chưa được cung cấp trong bộ Q8 hiện tại; nhóm cần ghi nguồn gốc chính xác từ tài liệu dataset ban đầu khi đưa vào references, không tự gán URL hoặc license.

## 4. Q2 — Thiết kế phân mảnh và phân bổ

### 4.1. Phân mảnh ngang BOOKING

| Site | Điều kiện | Số Booking |
|---|---|---:|
| Site 1 | `country = 'PRT'` | 48.590 |
| Site 2 | `country IN ('GBR','FRA','ESP','DEU')` | 38.399 |
| Site 3 | `country NOT IN ('PRT','GBR','FRA','ESP','DEU') OR country IS NULL` | 32.401 |
| **Tổng** | | **119.390** |

Site 2 gồm GBR 12.129, FRA 10.415, ESP 8.568, DEU 7.287 dòng. Toàn bộ 488 country NULL được phân vào Site 3; toàn bộ 4 children NULL thuộc Site 1.

Lựa chọn country giúp chia dữ liệu thành ba nhóm có số lượng tương đối lớn, thay vì dựa vào arrival_year chỉ có ba năm trong dataset. Điều kiện Site 3 phải có `OR country IS NULL` để không bỏ mất dữ liệu.

### 4.2. Phân mảnh dọc tại Site 3

Mảnh ngang logic BOOKING_3 được tiếp tục chia theo cột:

```text
BOOKING_3A(booking_id, hotel_id, arrival_year, country, customer_type)
BOOKING_3B(booking_id, market_segment, lead_time, adr, is_canceled)
```

Cả hai giữ `booking_id` làm PK; `BOOKING_3B.booking_id` là FK đến `BOOKING_3A.booking_id`. Tái thiết BOOKING_3 bằng JOIN theo booking_id. Không có bảng vật lý tên `BOOKING_3`.

### 4.3. Phân mảnh dẫn xuất và nhân bản

- STAY_DETAILS_i được phân bổ theo booking_id của BOOKING ở Site tương ứng; không cần lưu thêm country trong STAY_DETAILS.
- `STAY_DETAILS_1` tham chiếu `BOOKING_1`; `STAY_DETAILS_2` tham chiếu `BOOKING_2`; `STAY_DETAILS_3` tham chiếu `BOOKING_3A`.
- HOTEL có hai bản ghi, được nhân bản toàn bộ ở cả ba Site để hỗ trợ JOIN cục bộ.

### 4.4. Sơ đồ phân bổ vật lý

```mermaid
flowchart TD
    H[HOTEL: 2 dòng] --> H1[Site 1: HOTEL]
    H --> H2[Site 2: HOTEL]
    H --> H3[Site 3: HOTEL]
    B[BOOKING: 119390] -->|PRT| B1[BOOKING_1: 48590]
    B -->|GBR FRA ESP DEU| B2[BOOKING_2: 38399]
    B -->|Khác hoặc NULL| B3[BOOKING_3 logic: 32401]
    B3 --> A[BOOKING_3A: 32401]
    B3 --> C[BOOKING_3B: 32401]
    S[STAY_DETAILS: 119390] --> S1[STAY_DETAILS_1: 48590]
    S --> S2[STAY_DETAILS_2: 38399]
    S --> S3[STAY_DETAILS_3: 32401]
    S1 -. FK .-> B1
    S2 -. FK .-> B2
    S3 -. FK .-> A
    C -. FK .-> A
    B1 -. FK .-> H1
    B2 -. FK .-> H2
    A -. FK .-> H3
```

| Site | Bảng vật lý | Số bảng | Tổng dòng vật lý |
|---|---|---:|---:|
| 1 | HOTEL, BOOKING_1, STAY_DETAILS_1 | 3 | 97.182 |
| 2 | HOTEL, BOOKING_2, STAY_DETAILS_2 | 3 | 76.800 |
| 3 | HOTEL, BOOKING_3A, BOOKING_3B, STAY_DETAILS_3 | 4 | 97.205 |
| **Tổng** | | **10** | **271.187** |

Số dòng vật lý lớn hơn số dòng logic do HOTEL được nhân bản và BOOKING tại Site 3 được chia dọc. Không được cộng thẳng số dòng BOOKING_3A và BOOKING_3B để tính số booking logic.

## 5. Q3 — Khởi tạo Oracle và ràng buộc dữ liệu

Quân chuẩn bị script khởi tạo schema `HOTEL_DDB`, DDL riêng cho từng Site và script kiểm tra cấu trúc. Thạch và Nguyên triển khai trên máy của mình.

Schema sử dụng tablespace USERS, quota 500M, TEMP; các quyền cần thiết: CREATE SESSION, CREATE TABLE, CREATE VIEW, CREATE PROCEDURE, CREATE SEQUENCE và CREATE DATABASE LINK. Quyền database link đã được cấp trên ba máy. Chưa kiểm tra trực tiếp phiên bản hiện tại của `00_create_schema.sql`; hướng dẫn triển khai mới bên dưới có bước kiểm tra và cấp quyền nếu thiếu, không sửa implementation trong Q8.

| Kiểm tra | Site 1 | Site 2 | Site 3 | Tổng |
|---|---:|---:|---:|---:|
| Tables | 3 | 3 | 4 | 10 |
| PK | 3 | 3 | 4 | 10 |
| FK | 2 | 2 | 3 | 7 |
| Constraints (kiểm tra DDL) | 31 | 31 | 32 | 94 |

Các ràng buộc bao gồm NOT NULL phù hợp, CHECK điều kiện phân mảnh, số người/số đêm/lead_time không âm, arrival_day từ 1 đến 31 và is_canceled thuộc 0 hoặc 1. PK và FK giúp bảo đảm liên kết giữa các bảng cục bộ; tính toàn vẹn trên toàn bộ dữ liệu phân tán được kiểm tra bổ sung ở Q5 và Q6.

## 6. Q4 — Import dữ liệu vào Oracle

Quân xây dựng importer Python dùng `python-oracledb` để đọc CSV, phân bổ dữ liệu đúng Site và insert vào các bảng Oracle.

- Có chế độ `--dry-run` để kiểm tra phân mảnh mà chưa ghi dữ liệu.
- Insert theo batch 5.000 dòng, khai báo thứ tự cột rõ ràng, chuyển NULL đúng cách và dùng Decimal cho adr.
- Kiểm tra bảng đích trống trước khi import; nhập bảng cha trước bảng con; xác nhận số dòng trước commit; rollback nếu xảy ra lỗi.
- Dữ liệu đã import trên cả ba máy theo số lượng tại mục 4.4.

Các file chính: `database/import_data.py`, `database/importer/fragmentation.py`, `oracle_connection.py`, `data_importer.py`, `import_validation.py`.

Ví dụ triển khai mới, chạy trong PowerShell tại thư mục gốc repository (thay N bằng Site 1, 2 hoặc 3; chuẩn bị cấu hình Oracle theo tài liệu):

```powershell
python database/import_data.py --site N --dry-run
python database/import_data.py --site N
```

**Không chạy lại import trên database đang dùng để demo** nếu dữ liệu đã đầy đủ. Import không phải thao tác cần thực hiện mỗi lần mở hệ thống.

Script SQL `03_verify_data.sql` kiểm tra dữ liệu sau import. Các log ban đầu ghi nhận Site 1: 18 PASS + 1 INFO; Site 2 và Site 3: 22 PASS + 1 INFO. INFO là kiểm tra quan sát NULL children, không được tính là PASS. Các số Site 1/2 là kết quả lịch sử theo báo cáo; log Site 3 trong archive xác nhận 22 PASS + 1 INFO, 0 FAIL (dòng OVERALL là tổng kết, không tính thành một test). Không giả định script bản mới đã thay INFO thành PASS.

## 7. Q5 — Kiểm chứng tính đúng đắn của phân mảnh

### 7.1. Các nhóm kiểm tra logic

| Nhóm kiểm tra | Số test |
|---|---:|
| Completeness — không mất dữ liệu | 3 |
| Disjointness — mảnh ngang không chồng lặp | 3 |
| Fragmentation predicates — đúng điều kiện | 3 |
| Reconstruction — tái thiết dữ liệu | 7 |
| Derived fragmentation — STAY_DETAILS đúng Site | 8 |
| Replication — HOTEL đồng nhất | 3 |
| NULL preservation — bảo toàn NULL | 6 |
| **Tổng** | **33** |

Phép tái thiết so sánh quan hệ theo PK và nội dung, không chỉ dựa vào COUNT.

### 7.2. So sánh dữ liệu Oracle và dữ liệu nguồn

| Site | Kết quả |
|---|---:|
| Site 1 | 27/27 PASS |
| Site 2 | 27/27 PASS |
| Site 3 | 36/36 PASS |
| Tổng kiểm tra bảng vật lý | 90/90 PASS |

Cơ chế so sánh dùng truy vấn chỉ đọc, fetch theo batch, chuẩn hóa kiểu số và NULL để đối chiếu với dữ liệu kỳ vọng.

### 7.3. Kiểm chứng toàn bộ ba Site

Xuất snapshot JSON của dữ liệu Oracle từng Site để kiểm tra chung. Kết quả Quân xác nhận: **44/44 PASS**, gồm 33 kiểm tra logic, 10 kiểm tra bảng vật lý và 1 kiểm tra tổng dòng vật lý.

Các module: `database/validation/fragmentation_correctness.py`, `oracle_data_comparison.py`, `export_site_snapshot.py`, `distributed_validation.py`.

Ví dụ chạy tổng hợp khi đã có đủ snapshot đúng phiên bản:

```powershell
cd database
python -m validation.distributed_validation
```

Không đưa snapshot dữ liệu thô lên Git nếu đang được loại trừ bởi `.gitignore`. Các số test ở mục 7.1, 7.2 và 7.3 có phạm vi chồng nhau, không cộng thành một tổng số test độc lập.

## 8. Q6 — Stored Procedures, Database Links và Global Views

### 8.1. Stored Procedures

Mỗi Site có bốn procedure giống giao diện nhau để thành viên khác gọi mà không cần biết cấu trúc vật lý bên trong.

| Procedure | Mục đích |
|---|---|
| `InsertBooking` | Thêm Booking vào đúng mảnh tại Site hiện tại |
| `GetBooking` | Đọc Booking theo booking_id, trả SYS_REFCURSOR |
| `InsertStayDetails` | Thêm thông tin lưu trú theo booking_id |
| `GetStayDetails` | Đọc thông tin lưu trú, trả SYS_REFCURSOR |

Giao diện tham số theo thứ tự:

```text
InsertBooking(booking_id, hotel_id, arrival_year, country,
              customer_type, market_segment, lead_time, adr, is_canceled)
GetBooking(booking_id, OUT result SYS_REFCURSOR)
InsertStayDetails(booking_id, arrival_month, arrival_day, adults,
                  children, babies, weekend_nights, week_nights,
                  reserved_room_type, meal)
GetStayDetails(booking_id, OUT result SYS_REFCURSOR)
```

Tên tham số thực tế có tiền tố `p_`; xem `04_create_procedures.sql` hoặc `docs/database_procedures.md` để gọi theo tên.

Site 1 chỉ chấp nhận PRT; Site 2 chỉ chấp nhận GBR/FRA/ESP/DEU; Site 3 chấp nhận các country còn lại hoặc NULL. Tại Site 3, InsertBooking ghi cả hai mảnh A/B, dùng savepoint và rollback đến savepoint khi gặp lỗi; GetBooking JOIN A/B để trả dữ liệu đầy đủ theo thứ tự cột của schema logic.

Các procedure không tự COMMIT. Bên gọi chịu trách nhiệm transaction, cấp ID duy nhất toàn cục và định tuyến đến đúng Site. Procedure không phải cơ chế phân phối INSERT tự động giữa ba máy; PK cục bộ cũng không tự bảo đảm ID duy nhất trên toàn hệ thống.

**Kết quả:** 12/12 procedures VALID; kiểm thử cơ bản 4 chức năng/Site PASS theo kết quả của ba thành viên. Script test dùng ID 900000001, đọc lại dữ liệu đã thêm và rollback. Log Thạch xác nhận 5/5 kiểm tra số dòng và ID sau rollback PASS; Quân và Nguyên đã báo kiểm thử thành công. Nguyên xác nhận không còn full output 4 chức năng, rollback và post-rollback checks tại Site 3; không tạo lại log lịch sử. Log `q6-status.json` chỉ chứng minh biên dịch VALID; `extra-local.json` chỉ ghi nhận hai procedure đọc đã smoke-test. Chưa coi đây là kiểm thử đầy đủ mọi trường hợp lỗi hoặc giao dịch đồng thời.

### 8.2. Database Links

Quân chuẩn bị script tạo private database links và phối hợp với cả hai thành viên để cấp quyền, tạo và kiểm tra kết nối từ xa. Mỗi Site có hai link đến hai Site còn lại.

| Site nguồn | Link thứ nhất | Link thứ hai |
|---|---|---|
| Site 1 | SITE2_LINK | SITE3_LINK |
| Site 2 | SITE1_LINK | SITE3_LINK |
| Site 3 | SITE1_LINK | SITE2_LINK |

Đã kiểm tra **6/6 hướng kết nối PASS** bằng `SELECT 1 FROM dual@...` và COUNT bảng BOOKING từ xa. Tên link có thể hiển thị thêm hậu tố domain trong Oracle.

Ví dụ từ Site 2:

```sql
SELECT 1 FROM dual@SITE1_LINK;
SELECT 1 FROM dual@SITE3_LINK;
SELECT COUNT(*) FROM BOOKING_1@SITE1_LINK;
SELECT COUNT(*) FROM BOOKING_3A@SITE3_LINK;
```

Kết quả hai COUNT lần lượt là 48590 và 32401. Link dùng tài khoản HOTEL_DDB của máy đích. Mật khẩu được nhập khi chạy script, không ghi vào tài liệu hoặc commit Git. Cấu hình hiện tại sử dụng `GLOBAL_NAMES = FALSE` để dùng tên link quy ước; cần kiểm tra lại nếu triển khai Oracle mới.

### 8.3. Global Views

Mỗi Site có ba view chỉ đọc (`WITH READ ONLY`):

| View | Cách tái thiết | Số dòng logic |
|---|---|---:|
| HOTEL_GLOBAL | Đọc HOTEL replica cục bộ, không UNION ba bản sao | 2 |
| BOOKING_GLOBAL | UNION ALL BOOKING_1, BOOKING_2 và kết quả JOIN BOOKING_3A/3B | 119.390 |
| STAY_DETAILS_GLOBAL | UNION ALL ba mảnh STAY_DETAILS | 119.390 |

Bảng ở Site hiện tại được truy cập cục bộ; bảng ở Site khác được truy cập qua database link tương ứng. Tất cả ba Site có cùng giao diện view để truy vấn dữ liệu toàn cục.

Ví dụ truy vấn từ bất kỳ Site nào:

```sql
SELECT COUNT(*) FROM BOOKING_GLOBAL;

SELECT booking_id, country, adr
FROM BOOKING_GLOBAL
WHERE country = 'GBR' AND adr > 100;

SELECT b.booking_id, h.hotel_name, s.adults
FROM BOOKING_GLOBAL b
JOIN HOTEL_GLOBAL h ON h.hotel_id = b.hotel_id
JOIN STAY_DETAILS_GLOBAL s ON s.booking_id = b.booking_id
WHERE b.country = 'PRT'
FETCH FIRST 10 ROWS ONLY;
```

Ví dụ cuối minh họa truy vấn SQL trực tiếp qua Oracle Views; không mặc định rằng CLI Query Engine hỗ trợ toàn bộ cú pháp Oracle này hoặc view vật lý này.

**Kết quả nhóm xác nhận:** 9/9 views VALID và 48/48 bài kiểm tra Global Views PASS (16/Site). Có output đầy đủ được Quân gửi trong chat ở Site 2; Site 1 xác nhận PASS; Site 3 xác nhận PASS nhưng không còn raw output bản MINUS. Các kiểm tra bao gồm kết nối, số dòng, ID duy nhất, phân bố country, NULL, tính toàn vẹn tham chiếu và trạng thái VALID.

### 8.4. Xử lý vấn đề hiệu năng kiểm thử

Trong lần chạy đầu, cả ba máy đứng sau hai câu kiểm tra kết nối. Quân khoanh vùng trên Site 2: các câu COUNT thông thường chạy được, nhưng câu NOT EXISTS giữa hai Global Views chạy lâu và phải hủy.

Giải pháp: thay ba phép kiểm tra anti-join bằng MINUS trên các tập khóa, cập nhật đồng bộ `08_verify_global_views.sql` của cả ba Site và bổ sung `SET TIMING ON`. Ví dụ:

```sql
SELECT COUNT(*)
FROM (
    SELECT booking_id FROM BOOKING_GLOBAL
    MINUS
    SELECT booking_id FROM STAY_DETAILS_GLOBAL
);
```

Kết quả 0 xác nhận không thiếu khóa tương ứng. Với hotel_id, phép MINUS đếm số mã hotel không hợp lệ khác nhau, không phải số booking vi phạm; điều kiện PASS = 0 vẫn tương đương. Giữ nguyên 16 bài kiểm thử/Site, không thay đổi schema, dữ liệu hoặc Global Views.

Kết quả thực tế Site 2 sau sửa:

| Hạng mục | Elapsed |
|---|---:|
| Kết nối Site 1 | 0,05 s |
| Kết nối Site 3 | 0,03 s |
| 16 bài kiểm thử | 5,47 s |
| Dữ liệu mẫu HOTEL | 0,00 s |
| Dữ liệu mẫu BOOKING | 1,87 s |
| Dữ liệu mẫu STAY_DETAILS | 1,42 s |
| **Tổng các thời gian được in ra** | **8,84 s** |

Không tính tỷ lệ cải thiện so với script cũ vì lần chạy cũ bị hủy, không có thời gian hoàn tất. Chưa có execution plan để kết luận chính xác Oracle đã dùng cơ chế nào gây chậm. Nguyên từng chạy nhầm phiên bản cũ do pull bị chặn bởi thay đổi cục bộ; sau khi nhận đúng phiên bản mới, cả ba Site báo PASS. Đây là thay đổi tối ưu script validation, không phải kết quả benchmark của Query Engine.

## 9. Q7 — Phối hợp tích hợp Query Engine và Network/Execution

Quân chuẩn bị và kiểm tra dữ liệu Oracle thật trên Site 2, cấu hình Oracle Connector và phối hợp với Thạch/Nguyên để kiểm tra truy vấn phân tán qua mạng.

Theo kết quả nhóm báo cáo cho FT08:

| Hạng mục | Kết quả |
|---|---:|
| Radmin connectivity | 6/6 |
| TCP/IP PING/PONG | 6/6 |
| Remote SQL | 3/3 |
| Distributed query | 3/3 |
| Coordinator rotation | 3/3 |
| Baseline/optimized equivalence | 6/6 |
| Repeat benchmark | 3/3 |
| **Tổng** | **30/30** |

Ví dụ benchmark ứng dụng thực tế tại Site 2, truy vấn điều kiện OR (PRT/GBR/USA), 5 lần lặp:

| Chỉ số | Baseline | Optimized | Cải thiện |
|---|---:|---:|---:|
| Remote traffic (bytes) | 19.571.100 | 4.051.847 | 79,30% giảm |
| Remote rows | 80.991 | 50.687 | 37,42% giảm |
| Median execution time (ms) | 14.300,62 | 4.121,90 | 71,18% giảm |

Ví dụ này minh họa hiệu quả định vị và tối ưu dữ liệu phân tán của hệ thống nhóm, không phải toàn bộ phần code do Quân viết. Các số liệu là kết quả lần benchmark đã ghi nhận, không bảo đảm mọi lần chạy đều giống nhau. FT09-C đã hoàn thành sau FT08; xem mục 13. Không đồng nhất kết quả FT08/FT09-C với nghiệm thu toàn bộ đồ án. 30/30 bao gồm 6 kiểm tra ICMP do nhóm báo cáo; 24 recorded outputs trong FT08 evidence không bao gồm 6 ICMP. Không cộng thêm từng repetition.

## 10. Hướng dẫn triển khai và vận hành (Windows)

### 10.1. Cấu hình đã dùng

| Site | Radmin host (placeholder) | Oracle port | Service/PDB | Peer port |
|---|---|---:|---|---:|
| 1 – Thạch | `SITE_1_VPN_IP` | 1521 | `orclpdb` / ORCLPDB | 9001 |
| 2 – Quân | `SITE_2_VPN_IP` | 1522 | `XEPDB1` | 9002 |
| 3 – Nguyên | `SITE_3_VPN_IP` | 1521 | `xepdb1` / XEPDB1 | 9003 |

Oracle Database 21c; các Site dùng schema `HOTEL_DDB`, mật khẩu riêng. Kiểm tra endpoint thực tế qua Radmin và listener trước khi sử dụng. IP thật không đưa lên repository public. Peer port Python khác Oracle listener port. Máy Quân dùng Python 3.11.9 trong quá trình phát triển; `live-tests.log` lịch sử của Site 3 ghi Python 3.13.15, pytest 9.2.0. Dùng môi trường tương thích requirements của commit đang triển khai; không tuyên bố tất cả máy dùng cùng Python version nếu chưa kiểm tra.

### 10.2. Môi trường đang hoạt động — không cần import hoặc chạy test lại

1. Bật Oracle service/listener và Radmin VPN; giữ các máy liên quan online. Mở PowerShell trong thư mục gốc repo. Xác nhận commit đang dùng và working tree trước khi demo.
2. Kết nối Oracle từ SQL*Plus (ví dụ Site 2, thay placeholder bằng VPN IP thật; không nhập dấu `<`/`>`):

   ```powershell
   sqlplus HOTEL_DDB@//SITE_2_VPN_IP:1522/XEPDB1
   ```

   Nhập mật khẩu tại prompt; khi thấy `SQL>` mới nhập lệnh SQL. Có thể dùng `SHOW USER` và `SHOW CON_NAME` để kiểm tra đúng user/PDB khi cần. Không chạy lại các bài test đã PASS theo yêu cầu nghiệm thu hiện tại.
3. Với đường Oracle-native, giữ Oracle và Radmin hoạt động; không cần Python peer server. `HOTEL_GLOBAL`, `BOOKING_GLOBAL`, `STAY_DETAILS_GLOBAL` là các view chỉ đọc.
4. Với đường Query Engine P2P, activate venv và chuẩn bị `config/sites.local.json` theo mẫu cấu hình của repo, đúng `current_site`, Oracle endpoint, peer endpoints, tên biến môi trường và service. Config local không đưa lên Git. Timeout đã dùng trong FT08: connect 10s, read 120s, message max 64 MiB.

   ```powershell
   .\.venv\Scripts\Activate.ps1
   $env:DDB_ORACLE_SITE_2_USER = "HOTEL_DDB"
   $securePassword = Read-Host "Nhap mat khau Oracle Site 2" -AsSecureString
   $env:DDB_ORACLE_SITE_2_PASSWORD = [System.Net.NetworkCredential]::new("", $securePassword).Password
   Remove-Variable securePassword
   python -m src.network.peer_server --config config/sites.local.json --oracle
   ```

   Ví dụ cho Site 2; Site 1/3 dùng tên biến đúng config của mình. Giữ terminal server listening. Nếu dùng CLI để demo, mở terminal thứ hai, activate venv và thiết lập lại credential. Ví dụ cú pháp vận hành, **không phải yêu cầu chạy lại FT09-C**:

   ```powershell
   python -m src.cli --mode oracle --config config/sites.local.json --sql "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'GBR'" --limit 10
   ```

   `--limit` chỉ giới hạn hiển thị. Không dùng preview làm full actual results.

### 10.3. Triển khai mới khi cần (tham khảo, không thực hiện trong Q8)

| Thứ tự | Công cụ / tài khoản | Thao tác |
|---|---|---|
| 1 | Oracle SQL*Plus hoặc SQL Developer (Run Script), admin đúng PDB | Tạo user bằng `database/sql/common/00_create_schema.sql` nếu chưa tồn tại; USER tablespace USERS quota 500M, TEMP; kiểm tra `CREATE SESSION`, `CREATE TABLE`, `CREATE VIEW`, `CREATE PROCEDURE`, `CREATE SEQUENCE`, `CREATE DATABASE LINK`. Nếu user tồn tại và thiếu quyền cuối, admin chạy `GRANT CREATE DATABASE LINK TO HOTEL_DDB;` thay vì tạo lại user. Kiểm tra `GLOBAL_NAMES` phù hợp tên link quy ước (`FALSE`). |
| 2 | SQL*Plus, HOTEL_DDB | Từ repo root, `@database/sql/siteN/01_create_tables.sql`, sau đó `02_verify_schema.sql`. Thay N bằng Site của mình. |
| 3 | PowerShell, venv | Cài dependencies theo requirements hiện có; chuẩn bị Oracle config/credentials theo importer. Chạy `python database/import_data.py --site N --dry-run` rồi `python database/import_data.py --site N` **chỉ khi bảng đích trống** và đúng PDB. |
| 4 | SQL*Plus, HOTEL_DDB | `@database/sql/siteN/03_verify_data.sql`; xem số lượng, PK/FK, NULL và tổng kết. |
| 5 | SQL*Plus, HOTEL_DDB | `@database/sql/siteN/04_create_procedures.sql`; `05_verify_procedures.sql` dùng session sạch, kiểm tra ID thử chưa tồn tại, rollback; không có giao dịch khác chưa commit. |
| 6 | SQL*Plus, HOTEL_DDB, cả ba Oracle online | `@database/sql/siteN/06_create_database_links.sql`; nhập host, port, service và mật khẩu của hai Site đích theo prompt. Kiểm tra kết nối thực tế qua `dual@...`; link tạo được chưa chứng minh kết nối thành công. Không chạy lại tạo link nếu link đã tồn tại. |
| 7 | SQL*Plus, HOTEL_DDB | `@database/sql/siteN/07_create_global_views.sql`; sau đó `08_verify_global_views.sql` bản MINUS. Khi triển khai mới, chạy kiểm tra theo từng máy, mong đợi 16/16 mỗi Site. |
| 8 | PowerShell, Python | Theo hướng dẫn Q5: kiểm tra fragmentation, so sánh Oracle với nguồn, export snapshot từng Site rồi tổng hợp distributed validation. Lưu log và snapshot nội bộ; không đẩy raw evidence lên GitHub. |

Không chạy những bước tạo schema, DDL, import hay test ghi thử trên database đang nghiệm thu. Không tự ý sửa schema, xóa bảng, reset mật khẩu hoặc tắt firewall để xử lý lỗi. Khi có lỗi, xác định đúng lớp (Oracle, VPN, config, peer, SQL) trước khi can thiệp. Những lệnh ở đây là hướng dẫn tái triển khai, không phải một lần chạy mới.

## 11. Bản đồ source code và tài liệu

```text
hotel-booking-ddb/
├── database/
│   ├── analyze_dataset.py
│   ├── analysis/                   # Phân tích và kiểm tra dataset
│   ├── data/                       # 3 CSV logic
│   ├── import_data.py
│   ├── importer/                   # Phân mảnh, kết nối, import, validation
│   ├── validation/                 # So sánh và kiểm chứng phân mảnh
│   ├── requirements.txt
│   └── sql/
│       ├── common/
│       │   └── 00_create_schema.sql
│       ├── site1/
│       ├── site2/
│       └── site3/
├── docs/
│   ├── data_dictionary.md
│   ├── database_deployment.md
│   └── database_procedures.md
└── README.md
```

Trong mỗi thư mục `database/sql/siteN/`:

| File | Mục đích |
|---|---|
| `01_create_tables.sql` | Tạo bảng và ràng buộc vật lý của Site |
| `02_verify_schema.sql` | Kiểm tra schema |
| `03_verify_data.sql` | Kiểm tra dữ liệu đã import |
| `04_create_procedures.sql` | Tạo bốn procedures |
| `05_verify_procedures.sql` | Kiểm thử insert, get và rollback |
| `06_create_database_links.sql` | Tạo hai private links |
| `07_create_global_views.sql` | Tạo ba global views chỉ đọc |
| `08_verify_global_views.sql` | Kiểm thử 16 điều kiện; dùng MINUS cho kiểm tra toàn vẹn |

Nếu triển khai từ đầu, thực hiện đúng thứ tự ở mục 10.3. Ba tài liệu module hiện có (`data_dictionary.md`, `database_deployment.md`, `database_procedures.md`) là tài liệu tham chiếu; bộ bàn giao này bổ sung số liệu cuối, đính chính và hướng dẫn cập nhật, chưa ghi đè các file trong repo vì working tree thực tế không có trong phiên soạn thảo.

## 12. Những điều thành viên khác cần nhớ khi tích hợp

- Khi định vị BOOKING theo country: PRT → Site 1; GBR/FRA/ESP/DEU → Site 2; còn lại hoặc NULL → Site 3. Với truy vấn OR, NOT hoặc điều kiện không đủ để loại trừ Site, Query Engine phải bảo toàn ngữ nghĩa SQL và không loại bỏ mảnh tùy tiện.
- Tại Site 3, JOIN BOOKING_3A và BOOKING_3B theo booking_id để tái thiết; chỉ loại mảnh dọc không cần thiết khi planner đã được phép dựa vào tính nhất quán tập khóa đã xác minh. CLI mặc định `vertical_keys_verified=False`; FT09-C cũng dùng cờ này. Không truy vấn bảng vật lý BOOKING_3 vì bảng này không tồn tại.
- STAY_DETAILS đi cùng BOOKING theo booking_id. HOTEL nhân bản; khi đếm HOTEL toàn cục chỉ lấy một replica để tránh đếm trùng.
- NULL country thuộc Site 3 nhưng điều đó không có nghĩa NULL thỏa điều kiện SQL `country NOT IN (...)`; cần xử lý ngữ nghĩa NULL đúng theo truy vấn.
- Global Views chỉ đọc; thao tác ghi dùng procedure hoặc cơ chế ứng dụng được thiết kế phù hợp. Procedure hiện tại chỉ thao tác cục bộ, không tự cấp ID toàn cục hay đồng bộ HOTEL replicas.
- Database Links dùng tài khoản HOTEL_DDB có quyền ghi trên bảng đích; việc view chỉ đọc không biến toàn bộ kết nối từ xa thành read-only. Đây là giới hạn của cấu hình đồ án, cần cơ chế phân quyền riêng nếu triển khai sản xuất.
- Các số đếm kỳ vọng trong script validation dựa trên dataset ban đầu. Khi dữ liệu thật thay đổi có chủ đích, cần cập nhật baseline kiểm thử.

## 13. FT09-C — Independent Query Validation (nghiệm thu cuối)

Thạch xác nhận FT09-C chính thức PASS trên commit `aa13825` sau khi chạy script kiểm chứng của Quân với toàn bộ sáu actual CSV do Query Engine xuất. **6/6 PASS, 131.732 dòng, missing = 0, extra = 0, full Bag Equivalence; manifest và checksum khớp.** Không chạy lại.

| Case | Coordinator | Expected rows | Actual rows (nhóm xác nhận) | Full bag |
|---|---:|---:|---:|---|
| C01 – PRT local | 1 | 48.590 | 48.590 | PASS |
| C02 – GBR AND adr > 100 | 2 | 4.789 | 4.789 | PASS |
| C03 – USA local / mixed fragmentation | 3 | 2.097 | 2.097 | PASS |
| C04 – GBR remote | 1 | 12.129 | 12.129 | PASS |
| C05 – PRT OR GBR OR USA | 2 | 62.816 | 62.816 | PASS |
| C06 – Distributed JOIN | 3 | 1.311 | 1.311 | PASS |
| **Tổng** | | **131.732** | **131.732** | **6/6** |

### 13.1. SQL chính thức

```sql
-- C01
SELECT booking_id, country, adr
FROM BOOKING
WHERE country = 'PRT';

-- C02
SELECT booking_id, adr
FROM BOOKING
WHERE country = 'GBR' AND adr > 100;

-- C03
SELECT booking_id, country, adr
FROM BOOKING
WHERE country = 'USA';

-- C04
SELECT booking_id, country, adr
FROM BOOKING
WHERE country = 'GBR';

-- C05
SELECT booking_id, country, adr
FROM BOOKING
WHERE country = 'PRT'
   OR country = 'GBR'
   OR country = 'USA';

-- C06
SELECT b.booking_id, b.country, s.adults
FROM BOOKING b
INNER JOIN STAY_DETAILS s
    ON b.booking_id = s.booking_id
WHERE b.country = 'PRT'
    AND s.adults > 2;
```

### 13.2. Phương pháp độc lập và quản lý evidence

- Expected results được sinh từ `BOOKING.csv` và `STAY_DETAILS.csv` logic (sau preprocessing), không thông qua Query Engine. Script Python dùng `csv`, `Decimal`, lọc theo predicate, JOIN bằng booking_id sau khi xác minh khóa duy nhất; kết quả xuất đúng cột SELECT.
- Actual results được xuất bằng `export_actual.py` của Thạch trên code tích hợp `aa13825`, chạy optimized plan với `vertical_keys_verified=False`, không giới hạn row count; file CSV chứa toàn bộ kết quả và file `*_execution.json` chứa SQL, commit, coordinator, physical plan và metrics.
- So sánh header/cột và multiset các tuple đã chuẩn hóa (Counter), không dựa vào thứ tự dòng; giữ multiplicity của duplicate, dùng Decimal cho ADR. 131.732 là tổng dòng qua 6 kết quả, có thể lặp giữa các query, không phải số booking duy nhất.
- `FT09C_INDEPENDENT_REFERENCE.zip` đã có full expected CSV, SQL, script và manifest. Trong lần rà soát Q8 này, chỉ kiểm tra tính toàn vẹn file bằng SHA-256: hai CSV input và cả sáu expected CSV khớp manifest lưu sẵn. **Manifest trong ZIP là bản trước đối chiếu, còn ghi `actual_comparison: NOT_RUN`; không sửa nó thành PASS.** Kết quả PASS cuối là xác nhận mới nhất của Thạch; full actual CSV, final comparison output/manifest và execution JSON của cả sáu case do Thạch quản lý, chưa được gửi trong bộ Q8 hiện tại.
- FT09-C xác nhận correctness của sáu optimized queries đã kiểm thử, không chứng minh mọi truy vấn, mọi trạng thái dữ liệu hay vertical elimination. FT08 xác nhận baseline/optimized equivalence trong workload riêng, không thay thế FT09-C.

## 14. Evidence, timeline và trạng thái nghiệm thu

### 14.1. Kết quả cuối và mức bằng chứng

| Hạng mục | Kết quả | Nguồn xác nhận / giới hạn |
|---|---|---|
| Q3 schema | 10 bảng, 10 PK, 7 FK, 94 constraints; 0 invalid | Nhóm xác nhận; raw Site 3 `q3-schema.log` chứng minh 4/4/3/32/0 |
| Q4 data | 271.187 physical rows | Nhóm xác nhận; Site 3 raw 97.205 rows, 22 PASS + 1 INFO |
| Q5 logic | 33/33 PASS | `q5-csv.log` có đầy đủ 33 kiểm tra |
| Q5 Oracle comparison | Site 1: 27/27, Site 2: 27/27, Site 3: 36/36 | Site 3 raw `q5-oracle.log`; Site 1/2 theo xác nhận lịch sử |
| Q5 distributed validation | 44/44 PASS | Quân xác nhận; bản log tổng hợp đầy đủ chưa được đính kèm |
| Q5 vertical keys | A/B mỗi mảnh 32.401, thiếu hai chiều = 0 | `q4-data.log` test 15, 16, 19 + `q5-csv.log`; `q5-oracle.log` xác nhận dữ liệu mỗi mảnh giống nguồn. Evidence lịch sử hỗ trợ vertical reduction, không phải bật cờ planner |
| Q6 compilation | 12/12 VALID | Nhóm xác nhận; raw `q6-status.json` Site 3 có 4 VALID, `q6-errors.json` rỗng |
| Q6 functional tests | 12/12 PASS | Site 1 có output chat đầy đủ; Quân và Nguyên xác nhận; Site 3 không còn full raw output |
| Q6 rollback | 3/3 Site PASS | Site 1 có output chat 5/5 post-rollback checks; Site 2/3 xác nhận; không còn log gốc Site 3 |
| Q6 DB Links | 6/6 PASS | Nhóm xác nhận kiểm tra hướng kết nối và COUNT bảng từ xa |
| Q6 global views | 9/9 VALID, 48/48 PASS | Site 2 có full output chat; Site 1/3 xác nhận; Site 3 không còn raw log bản MINUS |
| Q7 FT08 | 30/30 theo cách đếm nhóm, gồm 24 recorded outputs + 6 ICMP | Handover Thạch/Nguyên, số liệu historical; không coi là raw log toàn bộ |
| Final regression | 956/956 PASS trong 32,73s (947 automated + 9 Oracle live) | Thạch xác nhận trên `aa13825`; không nhầm với live-tests.log lịch sử 9/9 trong 2,15s |
| FT09-C | 6/6 full bag PASS; 131.732 rows; missing/extra = 0 | Thạch xác nhận trên `aa13825`; expected files và checksum đã rà soát; full final actual/manifest chưa đính kèm |

Xem `QUAN_DATABASE_EVIDENCE_INDEX.md` để biết file nào thực sự có, nội dung hỗ trợ và checksum. Kết quả nhóm xác nhận được giữ nguyên, không biến thành raw log do Quân tạo. Các nhóm kiểm thử có phạm vi chồng nhau, không cộng thành một tổng PASS chung.

### 14.2. Timeline

| Thời điểm / giai đoạn | Hoạt động |
|---|---|
| 26/11/2026 (trao đổi thiết kế ban đầu) | Phân tích quan hệ, chọn country thay arrival_year, chuẩn bị thiết kế phân mảnh. |
| Trước và đến 08/12/2026 | Q1–Q5: phân tích CSV, schema, DDL, import, kiểm chứng từng Site, snapshot và distributed validation; không có ngày/giờ chính xác cho từng PR trong hồ sơ hiện tại. |
| 08/12/2026, 13:47:39 (timestamp ghi trong `revision.txt`) | Site 3 lưu revision lịch sử `af4ef6c133203321d2cb59ae50ca925e37617fa8`; evidence Q3–Q6 compilation và local integration. Timestamp không có timezone, không gán cho toàn bộ mọi log. |
| 08/12/2026 (handover FT08) | Nhóm tích hợp Oracle thật, P2P, rotation và benchmark; tiếp tục tạo DB Links/Global Views, xử lý script NOT EXISTS chậm bằng MINUS, smoke-test procedures và rollback trong các trao đổi tiếp theo. |
| 09/12/2026 (xác nhận nhóm) | Thạch xác nhận Q1–Q7, PR Database đến #18 merge, final regression 956/956 trên `aa13825`; chuẩn bị FT09-C. |
| 09/12/2026 (FT09-C) | Xuất full actual từ ba Site và đối chiếu với expected độc lập; Thạch xác nhận PASS 6/6. |
| Chốt Q8 | Nguyên cung cấp `historical-site3.rar`, xác nhận không còn hai raw log cuối; lập handover, checklist và evidence index; chờ review PR tài liệu. |

Timeline ở mức mốc đã có căn cứ; không điền ngày/giờ triển khai từng script hoặc commit chưa được xác nhận.

## 15. Known limitations và điều kiện sử dụng

- **Evidence Site 3:** không còn output SQL*Plus cuối của `05_verify_procedures.sql` (4 functional tests, rollback, post-rollback checks) và `08_verify_global_views.sql` (MINUS 16/16). Nguyên xác nhận không tìm thấy; raw lịch sử chỉ hỗ trợ Q3–Q5, compilation và read-only smoke tests. Không dựng log, không chạy lại để giả làm log cũ. Hạn chế đã ghi rõ, không hạ kết quả nhóm xác nhận xuống FAIL.
- **Oracle và transaction:** các procedure ghi cục bộ, không tự commit, không distributed transaction, không bảo đảm ID toàn cục giữa ba Site. FK B→A không tự bảo đảm A có B; kiểm chứng tập khóa hai chiều là điều kiện dữ liệu hiện tại. View read-only không biến user đích DB Link thành tài khoản read-only. Không có cơ chế đồng bộ replica HOTEL hoặc distributed snapshot isolation.
- **Scope SQL / planner:** SELECT/FROM/WHERE, comparison, AND/OR/NOT, IS NULL, alias và INNER equijoin trong phạm vi contract; chưa hỗ trợ aggregation tổng quát, GROUP BY, HAVING, ORDER BY, DISTINCT, subquery hoặc distributed writes. Không mở rộng scope ở Q8. Chưa có join-aware STAY_DETAILS pruning; vertical elimination phụ thuộc xác minh khóa và cờ, FT09-C dùng `False`.
- **Network / execution:** message limit 64 MiB, intermediate results trong RAM, không automatic retry/failover, không application TLS; IP allowlisting không phải xác thực mật mã. Failure recovery qua query mới sau khi xử lý nguyên nhân. Không tuyên bố đã hoàn thành mọi FT09 milestone chỉ dựa vào FT09-C.
- **Benchmark:** application-level bytes tại coordinator, không phải toàn bộ VPN traffic; cache, thứ tự baseline-first, phần cứng và mạng có thể ảnh hưởng. B01 thiếu invocation gốc; không suy rộng speedup/traffic reduction cho mọi query. Không dùng thời gian script SQL MINUS làm benchmark Python.
- **Baseline:** số dòng, country và NULL theo dataset hiện tại; thay đổi dữ liệu có chủ đích cần cập nhật baseline. Expected độc lập xuất từ CSV logic, không kiểm chứng lại bước preprocessing từ raw dataset trong FT09-C. Nguồn/giấy phép dataset thô chưa có trong bộ hồ sơ được rà soát.
- **Repo/evidence:** GitHub public; không push IP thật, credentials, raw snapshots, raw CSV kết quả nội bộ, archive lịch sử, config local hoặc `.pytest_cache`. Các tài liệu Q8 không thay implementation. Chưa có working tree repo trong môi trường soạn thảo; chưa kiểm tra trực tiếp nội dung mới nhất của các file docs module hay trạng thái GitHub.

## 16. Q8 — Chốt nội dung và PR tài liệu

| Đầu mục | Trạng thái |
|---|---|
| Tổng hợp Q1–Q7, schema, preprocessing, fragmentation, allocation | Hoàn tất trong handover này |
| Kiểm chứng correctness, vertical keys, procedures, rollback, links/views | Hoàn tất tổng hợp; ghi mức bằng chứng và limitation |
| Evidence archive lịch sử | Đã đọc 11 file, lập danh mục và SHA-256; không tạo lại raw output |
| FT09-C | Đã cập nhật kết quả nghiệm thu 6/6 theo Thạch |
| Deployment instructions, timeline, known limitations | Hoàn tất nội dung |
| Phản hồi checklist 8 mục | Hoàn tất nội dung trong `QUAN_PHAN_HOI_CHECKLIST_THACH_FINAL.md` |
| Đối chiếu và cập nhật các docs cũ trên working tree | Quân thực hiện khi đưa tài liệu vào repo; không ghi đè file chưa kiểm tra |
| Commit, PR tài liệu cuối và nghiệm thu | Chờ Quân thực hiện, Thạch review/merge |

**Đề xuất cách đưa bộ Q8 vào repo:** đặt ba file Markdown vào `docs/` (handover, evidence index, checklist); thêm link trong README nếu nhóm muốn. Không copy archive hoặc ZIP expected/actual lên public repo. Đối chiếu `docs/data_dictionary.md`, `docs/database_deployment.md`, `docs/database_procedures.md` với nội dung chốt: sửa PASS/INFO, quyền DB Link trong hướng dẫn, MINUS và evidence Site 3, kết quả FT09-C, timeline/limitations; không sửa SQL/Python implementation. Nếu các file cũ đã đúng, chỉ bổ sung các tài liệu Q8 này. PR chỉ gồm documentation.

**Trạng thái Git theo Thạch:** PR Database đến #18 đã merge vào `main`; `aa13825` đã regression PASS. Không tuyên bố PR tài liệu cuối đã tồn tại/merge. Sau khi copy tài liệu, dùng Git diff để kiểm tra, rồi gửi PR review. Nếu `main` đã tiến thêm commit, không reset để ép quay về baseline; ghi rõ commit nghiệm thu khác commit docs.

**Kết luận:** Database Layer Q1–Q7 và FT09-C đã đạt yêu cầu kiểm thử theo nhóm. Q8 đã hoàn tất bộ nội dung bàn giao và ghi rõ limitation. Chỉ còn thao tác đưa tài liệu vào repository và review/merge để nhóm trưởng nghiệm thu Database Layer. Không phát triển thêm tính năng, không sửa implementation, không chạy lại test đã PASS.
