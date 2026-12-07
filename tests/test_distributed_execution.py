from contextlib import ExitStack
from dataclasses import replace
from decimal import Decimal
import sqlite3
import pytest
from src.execution.distributed import Coordinator,RemoteExecutor,SQLHandler,assemble,value
from src.network.peer_server import PeerServer
from src.network.peer_client import PeerClient
from src.network.peer_config import PeerConfig
from src.query_engine import plan_query
from sqlglot import parse_one

from src.execution.demo import Database

@pytest.fixture
def cluster():
 data={'protocol_version':'1.0','current_site':1,'network':{'connection_timeout_seconds':1,'read_timeout_seconds':1,'max_message_bytes':1000000},'sites':{str(i):{'name':str(i),'host':'127.0.0.1','port':9000+i} for i in (1,2,3)}}
 with ExitStack() as stack:
  for i in (1,2,3):
   data['current_site']=i
   server=stack.enter_context(PeerServer(PeerConfig.from_dict(data),bind_address=('127.0.0.1',0),execution_handler=SQLHandler(Database(i),i)))
   data['sites'][str(i)]['port']=server.server_address[1]
  yield data

@pytest.mark.parametrize('site',[1,2,3])
@pytest.mark.parametrize('sql,expected',[
 ('SELECT hotel_id FROM HOTEL',[[1],[2]]),
 ('SELECT booking_id,adr FROM BOOKING',[[1,Decimal(10)],[2,Decimal(20)],[3,Decimal(30)],[4,Decimal(40)]]),
 ("SELECT booking_id FROM BOOKING WHERE country='USA'",[[3]]),
 ('SELECT booking_id FROM BOOKING WHERE country IS NULL',[[4]]),
 ("SELECT booking_id FROM BOOKING WHERE NOT(country='PRT')",[[2],[3]]),
 ("SELECT booking_id FROM BOOKING WHERE country='PRT' OR country='GBR'",[[1],[2]]),
 ("SELECT booking_id,booking_id FROM BOOKING WHERE country='USA'",[[3,3]]),
 ("SELECT booking_id FROM BOOKING WHERE country='ZZZ'",[]),
])
def test_real_loopback_planner(cluster,site,sql,expected):
 cluster['current_site']=site
 client=PeerClient(PeerConfig.from_dict(cluster))
 coordinator=Coordinator(site,Database(site),RemoteExecutor(client))
 for key,plan in plan_query(sql,site).items():
  if key not in ('baseline_plan','optimized_plan'):continue
  result=coordinator.execute(plan)
  assert result['status']=='SUCCESS',result
  assert sorted(result['rows'])==sorted(expected)
  m=result['metrics'];assert m['total_network_bytes']==m['network_bytes_sent']+m['network_bytes_received']
  if m['remote_tasks']:assert m['network_bytes_received']>4
  else:assert m['total_network_bytes']==0
 assert client.ping(1 if site!=1 else 2)['response']['message_type']=='PONG'

@pytest.mark.parametrize('expression,expected',[('NULL = 1',None),('NOT(NULL = 1)',None),('1=0 AND NULL=1',False),('1=1 OR NULL=1',True)])
def test_three_valued_logic(expression,expected):assert value(parse_one(expression),[],[]) is expected


def test_offline_peer_preserves_failure_metrics(cluster):
 cluster['current_site']=1
 cluster['sites']['2']['port']=1
 result=Coordinator(1,Database(1),RemoteExecutor(PeerClient(PeerConfig.from_dict(cluster)))).execute(plan_query("SELECT booking_id FROM BOOKING WHERE country='GBR'",1)['optimized_plan'])
 assert result['status']=='ERROR' and result['error_code'] in ('NETWORK_ERROR','TIMEOUT')
 assert 'rows' not in result
 assert result['metrics']['total_network_bytes']==0


def test_bad_plan_rejected(cluster):
 from src.execution.distributed import ExecutionFailure
 with pytest.raises(ExecutionFailure):Coordinator(1,Database(1),None).execute({})


def test_handler_rejects_unauthorized_and_cross_site():
 from src.query_engine.execution_plan import create_sql_task
 handler=SQLHandler(Database(3),3)
 for sql,fragments in [('DELETE FROM BOOKING_3A',['BOOKING_3A']),('SELECT * FROM SYS.BOOKING_3A',['BOOKING_3A']),('SELECT * FROM BOOKING_1',['BOOKING_1'])]:
  task=create_sql_task('bad',3,sql,fragments,['id'])
  assert handler(task)['status']=='ERROR'


def test_remote_failure_no_partial_success(cluster):
 from src.execution.distributed import ExecutionFailure
 class Broken:
  def execute(self,task):raise ExecutionFailure('SQL_EXECUTION_ERROR')
 result=Coordinator(1,Broken(),RemoteExecutor(PeerClient(PeerConfig.from_dict(cluster)))).execute(plan_query('SELECT booking_id FROM BOOKING',1)['baseline_plan'])
 assert result['status']=='ERROR' and 'rows' not in result
 assert result['metrics']['network_bytes_received']>0
