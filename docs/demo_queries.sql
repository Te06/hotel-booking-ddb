
-- D01: Full Replication
SELECT * FROM HOTEL;

-- D02: Global Relation Reconstruction
SELECT * FROM BOOKING;

-- D03: Local Horizontal Fragment Access
SELECT booking_id, country, adr
FROM BOOKING
WHERE country = 'PRT';

-- D04: Remote Horizontal Fragment Access
SELECT booking_id, country, adr
FROM BOOKING
WHERE country = 'GBR';

-- D05: Mixed Fragmentation Reconstruction
SELECT booking_id, country, adr
FROM BOOKING
WHERE country = 'USA';

-- D06: Vertical Fragment Reduction A
SELECT booking_id, country, customer_type
FROM BOOKING
WHERE country = 'USA';

-- D07: Vertical Fragment Reduction B
SELECT booking_id, adr
FROM BOOKING;

-- D08: Multiple Horizontal Fragments
SELECT booking_id, country
FROM BOOKING
WHERE country = 'PRT'
   OR country = 'GBR';

-- D09: Boolean Negation
SELECT booking_id, country
FROM BOOKING
WHERE NOT (country = 'PRT');

-- D10: Contradictory Predicate
SELECT booking_id
FROM BOOKING
WHERE country = 'PRT'
  AND country = 'USA';

-- D11: Distributed Join
SELECT b.booking_id, b.country, s.adults
FROM BOOKING b
INNER JOIN STAY_DETAILS s
    ON b.booking_id = s.booking_id
WHERE b.country = 'GBR'
  AND s.adults > 2;

-- D12: Complex Distributed Query
SELECT b.booking_id,
       h.hotel_name,
       b.country,
       b.adr,
       s.adults
FROM BOOKING b
INNER JOIN HOTEL h
    ON b.hotel_id = h.hotel_id
INNER JOIN STAY_DETAILS s
    ON b.booking_id = s.booking_id
WHERE b.country = 'USA'
  AND b.adr > 100
  AND s.adults >= 2;
