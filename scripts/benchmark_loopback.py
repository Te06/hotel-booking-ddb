"""Reproducible four-booking SQLite fixture benchmarks over real loopback TCP."""
import json
from src.execution.demo import demo_cluster
from src.execution.comparison import compare

QUERIES=[
 'SELECT hotel_id FROM HOTEL',
 "SELECT booking_id FROM BOOKING WHERE country='USA'",
 'SELECT booking_id,adr FROM BOOKING',
 "SELECT booking_id FROM BOOKING WHERE country='PRT' OR country='GBR'",
 "SELECT booking_id FROM BOOKING WHERE NOT(country='PRT')",
 "SELECT booking_id FROM BOOKING WHERE country='USA' AND adr>15",
 'SELECT b.booking_id,s.adults FROM BOOKING b INNER JOIN STAY_DETAILS s ON b.booking_id=s.booking_id',
]

def main():
 reports=[]
 for site in (1,2,3):
  with demo_cluster(site) as coordinator:
   for sql in QUERIES:
    report=compare(sql,coordinator,repeats=2,vertical_keys_verified=True)
    if report['status']!='SUCCESS':raise RuntimeError('Benchmark correctness failure')
    reports.append({'site':site,'sql':sql,'equivalent':report['equivalent'],'metrics':report['metrics']})
 print(json.dumps({'environment':'mock SQLite fixtures, real TCP loopback; four bookings, no Oracle or physical VPN','reports':reports},indent=2))

if __name__=='__main__':main()
