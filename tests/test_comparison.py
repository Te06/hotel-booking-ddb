from decimal import Decimal
import pytest
from src.execution.comparison import equivalent,reduction,compare
from test_distributed_execution import cluster,Database
from src.execution.distributed import Coordinator,RemoteExecutor
from src.network.peer_client import PeerClient
from src.network.peer_config import PeerConfig

@pytest.mark.parametrize('b,o,expected',[(0,0,None),(100,50,50),(100,120,-20)])
def test_reduction(b,o,expected):assert reduction(b,o)==expected

def test_bag_equivalence():
 a={'columns':['x'],'rows':[[None],[Decimal('1.00')],[Decimal('1.00')]],'row_count':3}
 b={**a,'rows':list(reversed(a['rows']))}
 assert equivalent(a,b)
 assert not equivalent(a,{**b,'rows':[[None],[Decimal(1)]],'row_count':2})

@pytest.mark.parametrize('sql',["SELECT hotel_id FROM HOTEL","SELECT booking_id FROM BOOKING WHERE country='USA'","SELECT booking_id,adr FROM BOOKING", "SELECT booking_id FROM BOOKING WHERE NOT(country='PRT')"])
def test_real_comparisons(cluster,sql):
 cluster['current_site']=1
 coordinator=Coordinator(1,Database(1),RemoteExecutor(PeerClient(PeerConfig.from_dict(cluster))))
 report=compare(sql,coordinator,repeats=2)
 assert report['status']=='SUCCESS' and report['equivalent']
 assert len(report['runs'])==2
 for b,o in report['runs']:
  assert b['metrics']['total_network_bytes']==b['metrics']['network_bytes_sent']+b['metrics']['network_bytes_received']


def test_verified_vertical_reduction(cluster):
 cluster['current_site']=3
 co=Coordinator(3,Database(3),RemoteExecutor(PeerClient(PeerConfig.from_dict(cluster))))
 r=compare('SELECT booking_id,adr FROM BOOKING',co,vertical_keys_verified=True)
 assert r['status']=='SUCCESS' and r['equivalent']


def test_failed_plan_never_claims_benefits():
 class Failed:
  site=1
  def execute(self,plan):return {'status':'ERROR'}
 assert compare('SELECT hotel_id FROM HOTEL',Failed())=={'status':'ERROR','stage':'baseline','execution':{'status':'ERROR'}}
