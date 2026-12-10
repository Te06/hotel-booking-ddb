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
5. Run **GetBooking** or **GetStayDetails** for a local booking ID. For a
   write demonstration, select a mutating procedure, choose a reserved ID,
   and opt in to the rollback-only transaction. Watch the completed call
   sequence and rollback status. Use Oracle tools for object deployment
   and committed cross-site demonstrations.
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
