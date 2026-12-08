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
  servers=[]
  for i in (1,2,3):
   data['current_site']=i
   server=stack.enter_context(PeerServer(PeerConfig.from_dict(data),bind_address=('127.0.0.1',0),execution_handler=SQLHandler(Database(i),i)))
   servers.append(server)
   data['sites'][str(i)]['port']=server.server_address[1]
  data["_servers"]=servers
  yield data

@pytest.mark.parametrize('site',[1,2,3])
@pytest.mark.parametrize('sql,expected',[
 ('SELECT hotel_id FROM HOTEL',[[1],[2]]),
 ("SELECT b.booking_id,s.adults FROM BOOKING b INNER JOIN STAY_DETAILS s ON b.booking_id=s.booking_id WHERE b.adr>15 AND s.adults=2",[[2,2],[3,2],[4,2]]),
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


def test_join_bag_and_null_keys():
 node={'type':'JOIN','join_type':'INNER','condition':'a.id=b.id','children':[{'type':'TASK_RESULT','task_id':'a'},{'type':'TASK_RESULT','task_id':'b'}]}
 columns,rows=assemble(node,{'a':{'columns':['a.id'],'rows':[[1],[1],[None]]},'b':{'columns':['b.id'],'rows':[[1],[1],[None]]}})
 assert columns==['a.id','b.id'] and rows==[[1,1]]*4


@pytest.mark.parametrize('wrong', ['identity','shape'])
def test_bad_remote_result(cluster,wrong):
 from src.query_engine.execution_plan import create_sql_task
 from src.execution.distributed import ExecutionFailure
 from src.execution.result_serialization import SerializationError
 cluster['current_site']=2
 payload={'task_id':'wrong','site_id':2,'status':'SUCCESS','columns':['id'],'rows':[],'row_count':0,'execution_time_ms':0}
 if wrong=='shape':payload['rows']='bad'
 with PeerServer(PeerConfig.from_dict(cluster),bind_address=('127.0.0.1',0),execution_handler=lambda task:payload) as server:
  cluster['sites']['2']['port']=server.server_address[1];cluster['current_site']=1
  remote=RemoteExecutor(PeerClient(PeerConfig.from_dict(cluster)))
  task=create_sql_task('right',2,'SELECT booking_id FROM BOOKING_2',['BOOKING_2'],['id'])
  with pytest.raises((ExecutionFailure,SerializationError)) as caught:remote.execute(task)
  assert caught.value.metrics['network_bytes_received']>4


def test_exact_coordinator_bytes_match_actual_peer_observations(cluster):
 import time
 cluster['current_site']=3
 co=Coordinator(3,Database(3),RemoteExecutor(PeerClient(PeerConfig.from_dict(cluster))))
 r=co.execute(plan_query('SELECT booking_id FROM BOOKING',3)['baseline_plan'])
 assert r['status']=='SUCCESS'
 deadline=time.monotonic()+2
 while sum(len(s.metrics) for s in cluster['_servers'])<r['metrics']['remote_tasks']:
  assert time.monotonic()<deadline
  time.sleep(.005)
 observations=[m for s in cluster['_servers'] for m in s.metrics]
 assert r['metrics']['network_bytes_sent']==sum(m['network_bytes_received'] for m in observations)
 assert r['metrics']['network_bytes_received']==sum(m['network_bytes_sent'] for m in observations)


def test_oversized_response_explicit_error(cluster):
 from src.query_engine.execution_plan import create_sql_task
 from src.execution.distributed import ExecutionFailure
 cluster['current_site']=2;cluster['network']['max_message_bytes']=4096
 def huge(task):return dict(task_id=task['task_id'],site_id=2,status='SUCCESS',columns=['id'],rows=[[1]]*10000,row_count=10000,execution_time_ms=0)
 with PeerServer(PeerConfig.from_dict(cluster),bind_address=('127.0.0.1',0),execution_handler=huge) as server:
  cluster['sites']['2']['port']=server.server_address[1];cluster['current_site']=1
  remote=RemoteExecutor(PeerClient(PeerConfig.from_dict(cluster)))
  task=create_sql_task('large',2,'SELECT booking_id FROM BOOKING_2',['BOOKING_2'],['id'])
  with pytest.raises(ExecutionFailure) as caught:remote.execute(task)
  assert caught.value.code=='SERIALIZATION_ERROR'
  assert caught.value.metrics['network_bytes_received']>0


def test_failed_query_does_not_poison_next_query(cluster):
 cluster['current_site']=3
 original=cluster['sites']['2']['port']
 cluster['sites']['2']['port']=1
 plan=plan_query("SELECT booking_id FROM BOOKING WHERE country='GBR'",3)['optimized_plan']
 failing=Coordinator(3,Database(3),RemoteExecutor(PeerClient(PeerConfig.from_dict(cluster))))
 bad=failing.execute(plan)
 assert bad['status']=='ERROR' and 'rows' not in bad
 cluster['sites']['2']['port']=original
 failing.remote.client.config.sites[2]=replace(failing.remote.client.config.sites[2],port=original)
 recovered=failing.execute(plan)
 assert recovered['status']=='SUCCESS' and recovered['rows']==[[2]]
 assert recovered['metrics']['network_bytes_received']>0


def test_assembly_schema_failure_does_not_return_partial_rows():
 from src.execution.distributed import ExecutionFailure
 node={'type':'UNION_ALL','children':[{'type':'TASK_RESULT','task_id':'a'},{'type':'TASK_RESULT','task_id':'b'}]}
 with pytest.raises(ExecutionFailure):assemble(node,{'a':{'columns':['a'],'rows':[[1]]},'b':{'columns':['b'],'rows':[[2]]}})
