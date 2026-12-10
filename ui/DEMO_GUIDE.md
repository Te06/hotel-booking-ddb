# Demonstration guide

Start the application using the local deployment configuration on the
physical machine. On Overview, identify the coordinator, site owners,
global relations and physical fragment allocations.

## Thach · Site 1

1. In Query Engine, select D04 and load the sample. Analyze it.
2. Step through the initial general, optimized general, localized and reduced
   stages. Follow the country predicate and compare physical site colors.
3. Load D05 to show mixed vertical reconstruction on Site 3 and D11 to show
   projection, selection and join conditions in a distributed query.
4. Switch between baseline and optimized physical plans. Point out task
   allocation, bound SQL and the independent coordinator assembly tree.
5. With Oracle and peers available, execute either plan. Use the node
   detail table to inspect long expressions and the camera icon to export SVG.
   D06 demonstrates the conditions for vertical optimization. Key-dependent
   elimination stays gated pending verification.

## Quan · Site 2

1. In Database, use the ERD and attribute table to explain the two foreign keys.
2. Select HOTEL, BOOKING and STAY_DETAILS to explain replication, the
   horizontal and vertical split, and derived horizontal allocation.
3. Compare recorded import counts with the current site's live counts.
   BOOKING_3A and BOOKING_3B each store the Site 3 booking keys.
4. Open repository procedure and view source. Request the Oracle catalog
   and verify links and views with the fixed SELECT checks.
5. Open Calculate Total Revenue. A deployed candidate shows its source when
   accessible. Run Function becomes available only after the official source
   and signature clear the verification gate. Use Oracle tools outside the
   dashboard for any write demonstrations.

## Nguyen · Site 3

1. In Network & Execution, request PING/PONG and Oracle health. Call out the
   actual coordinator, peer round-trip times and failures.
2. In Distributed execution, use D01 for local HOTEL access, D03 or D04 for
   a remote access from Site 3, D08 for multi-site reconstruction, and D11
   for a distributed join. Review the site assignments and assembly tree.
3. Run B01, B02 or B03 in Live benchmark. Start with one repetition to confirm
   availability, then use more pairs to show the medians and timing chart.
4. Switch to Historical benchmark for FT08 evidence. Explain the distinction
   between historical medians, last-run traffic and the newly measured data.
