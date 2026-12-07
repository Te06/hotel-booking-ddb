"""Small deterministic demo data; never used as a fallback for Oracle errors."""
import sqlite3
from decimal import Decimal
from contextlib import contextmanager,ExitStack
from src.network.peer_server import PeerServer
from src.network.peer_client import PeerClient
from src.network.peer_config import PeerConfig
from src.execution.distributed import SQLHandler,Coordinator,RemoteExecutor
class Database:
 def __init__(self,site):self.site=site
 def execute(self,task):
  assert task['site_id']==self.site
  db=sqlite3.connect(':memory:')
  try:
   db.executescript("CREATE TABLE HOTEL(hotel_id,hotel_name); INSERT INTO HOTEL VALUES(1,'City'),(2,'Resort');")
   columns='booking_id,hotel_id,arrival_year,country,customer_type,market_segment,lead_time,adr,is_canceled'
   records={1:[(1,1,2026,'PRT','A','Direct',1,10,0)],2:[(2,2,2026,'GBR','A','Direct',2,20,0)],3:[(3,1,2026,'USA','A','Direct',3,30,0),(4,2,2026,None,'A','Direct',4,40,0)]}
   if self.site==3:
    db.execute('CREATE TABLE BOOKING_3A(booking_id,hotel_id,arrival_year,country,customer_type)')
    db.execute('CREATE TABLE BOOKING_3B(booking_id,market_segment,lead_time,adr,is_canceled)')
    db.executemany('INSERT INTO BOOKING_3A VALUES(?,?,?,?,?)',[r[:5] for r in records[3]])
    db.executemany('INSERT INTO BOOKING_3B VALUES(?,?,?,?,?)',[(r[0],*r[5:]) for r in records[3]])
   else:
    db.execute(f'CREATE TABLE BOOKING_{self.site}({columns})')
    db.executemany(f'INSERT INTO BOOKING_{self.site} VALUES(?,?,?,?,?,?,?,?,?)',records[self.site])
   db.execute(f'CREATE TABLE STAY_DETAILS_{self.site}(booking_id,arrival_month,arrival_day,adults,children,babies,weekend_nights,week_nights,reserved_room_type,meal)')
   db.executemany(f'INSERT INTO STAY_DETAILS_{self.site} VALUES(?,?,?,?,?,?,?,?,?,?)',[(r[0],'January',1,2,None,0,1,1,'A','BB') for r in records[self.site]])
   cur=db.execute(task['sql'],task['parameters'])
   rows=[list(r) for r in cur.fetchall()]
   for row in rows:
    for i,col in enumerate(task['output_columns']):
     if col.endswith('.adr') and row[i] is not None:row[i]=Decimal(str(row[i]))
   return dict(task_id=task['task_id'],site_id=self.site,status='SUCCESS',columns=task['output_columns'],rows=rows,row_count=len(rows),execution_time_ms=0)
  finally:db.close()


@contextmanager
def demo_cluster(site=1):
 data={'protocol_version':'1.0','current_site':site,'network':{'connection_timeout_seconds':2,'read_timeout_seconds':2,'max_message_bytes':1000000},'sites':{str(i):{'name':str(i),'host':'127.0.0.1','port':9000+i} for i in (1,2,3)}}
 with ExitStack() as stack:
  for i in (1,2,3):
   data['current_site']=i
   server=stack.enter_context(PeerServer(PeerConfig.from_dict(data),bind_address=('127.0.0.1',0),execution_handler=SQLHandler(Database(i),i)))
   data['sites'][str(i)]['port']=server.server_address[1]
  data['current_site']=site
  yield Coordinator(site,Database(site),RemoteExecutor(PeerClient(PeerConfig.from_dict(data))))
