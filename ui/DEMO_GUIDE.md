# Demonstration guide

Start the application using the local deployment configuration on the
physical machine. On Overview, identify the coordinator, site owners,
global relations and physical fragment allocations.

## Thach · Site 1

1. In Query Engine, select D04 to populate the SQL editor. Analyze it.
2. Step through the initial general, optimized general, localized and reduced
   stages. Follow the country predicate and compare physical site colors.
3. Load D05 to show mixed vertical reconstruction on Site 3 and D11 to show
   projection, selection and join conditions in a distributed query.
4. Compare the baseline and optimized physical plans side by side. Point out task
   allocation, bound SQL and the independent coordinator assembly tree.
5. With Oracle and peers available, select **Run Baseline**, **Run Optimized**,
   or **Compare Both**. Use the node
   detail table to inspect long expressions and the camera icon to export SVG.
   D06 demonstrates the conditions for vertical optimization. Key-dependent
   elimination stays gated pending verification.

## Quan · Site 2

1. In Database, use the ERD and attribute table to explain the two foreign keys.
2. Use the Data distribution selector to show Horizontal Fragmentation,
   Vertical Fragmentation, Derived Horizontal Fragmentation and Data Replication.
3. Compare recorded import counts with the current site's live counts.
   BOOKING_3A and BOOKING_3B each store the Site 3 booking keys.
4. Select a repository source site and inspect the eight booking and stay
   details CRUD procedures. Compare UpdateBooking on Sites 2 and 3 to see
   how Site 3 updates both vertical fragments. Request the Oracle catalog
   for the coordinator's deployed procedure signatures and validity.
5. Run **GetBooking** or **GetStayDetails** for a local booking ID. For
   persistent writes, use the cross-site workflow below.
6. Open **Revenue Functions** and switch between the current site's local
   revenue and global revenue. Choose City Hotel (1) or Resort Hotel (2).
   **Run Function** becomes available after catalog verification.

## Nguyen · Site 3

1. In Network & Execution, request PING/PONG and Oracle health. Call out the
   actual coordinator, peer round-trip times and failures.
2. In Distributed execution, use D01 for local HOTEL access, D03 or D04 for
   a remote access from Site 3, D08 for multi-site reconstruction, and D11
   for a distributed join. Review the site assignments and assembly tree.
3. Run B01, B02 or B03 in Live benchmark. Start with one repetition to confirm
   availability, then use more pairs to show progress per execution,
   result equivalence, medians and the timing chart.
4. Switch to Historical benchmark for FT08 evidence. Explain the distinction
   between historical medians, last-run traffic and the newly measured data.

## Persistent CRUD across sites

1. On Site 1 set **View Source Code by Site** to Site 1 and inspect the
   Oracle catalog. Choose a free ID in the Site 1 range, such as 900001001.
   Run **InsertBooking** with country `PRT`. When the UI shows pending
   changes, select **Commit**.
2. Run **InsertStayDetails** for that booking ID, then select **Commit**.
   Use **GetBooking** and **GetStayDetails** on Site 1 to show the rows.
3. On Site 2 run the local **GetStayDetails** for the same ID. The expected
   result is zero rows. In Query Engine analyze the following SELECT with
   the actual ID and select **Run Optimized**. Repeat the distributed
   query on Site 3. With reachable peers it should find the Site 1 row.

   ```sql
   SELECT * FROM STAY_DETAILS WHERE booking_id = 900001001;
   ```

4. On Site 1 update a stay attribute with **UpdateStayDetails** and commit.
   Sites 2 and 3 repeat the distributed query to see the new value. To
   demonstrate **UpdateBooking**, change a booking attribute and use an
   equivalent global SELECT over BOOKING.
5. On Site 1 open **Demo Data Management**, refresh, select the exact
   booking, and confirm **Clean Up Demo Data**. Check the removed count and
   repeat the distributed SELECT on Sites 2 and 3. The demo row should no
   longer appear. All sites clean their own demo records before benchmarks.

The app also supports **DeleteStayDetails** and **DeleteBooking** with
separate Commit controls. Cleanup verifies both rows and uses DeleteBooking
for dependency-ordered removal. Use a different reserved ID when repeating a
completed demonstration.
