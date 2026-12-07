"""Terminal UI; all query decisions belong to the actual Query Engine."""
import argparse
from contextlib import contextmanager
import json
from rich.console import Console
from rich.table import Table
from rich.pretty import Pretty
from src.query_engine import plan_query
from src.execution.comparison import compare
from src.execution.result_serialization import encode_value

@contextmanager
def runtime(args):
 if args.mode=='demo':
  from src.execution.demo import demo_cluster
  with demo_cluster(args.site) as coordinator:yield coordinator
 else:
  from src.network.peer_config import load_config
  from src.network.peer_client import PeerClient
  from src.db_connector.oracle_config import load_oracle_config
  from src.db_connector.oracle_connector import OracleConnector
  from src.execution.local_executor import LocalQueryExecutor
  from src.execution.distributed import Coordinator,RemoteExecutor
  config=load_config(args.config)
  coordinator=Coordinator(config.current_site,LocalQueryExecutor(OracleConnector(load_oracle_config(args.config))),RemoteExecutor(PeerClient(config)))
  coordinator.config=config
  yield coordinator

def display(result,console,limit):
 if result['status']!='SUCCESS':
  console.print('ERROR',result.get('error_code','EXECUTION_ERROR'));return
 if 'equivalent' in result:
  console.print('Equivalent:',result['equivalent'])
  table=Table('Metric','Baseline','Optimized','Reduction %')
  for name,m in result['metrics'].items():table.add_row(name,str(m['baseline']),str(m['optimized']),'N/A' if m['reduction_percent'] is None else f"{m['reduction_percent']:.2f}")
  console.print(table)
  result=result['runs'][-1][1]
 table=Table(*result['columns'])
 for row in result['rows'][:limit]:table.add_row(*('NULL' if value is None else str(value) for value in row))
 console.print(table)
 console.print(f"Displayed {min(limit,result['row_count'])} / {result['row_count']} rows")
 console.print(Pretty(result['metrics']))

def main(argv=None):
 parser=argparse.ArgumentParser(description='Distributed Hotel Booking SELECT terminal')
 parser.add_argument('--mode',choices=['demo','oracle'],default='oracle')
 parser.add_argument('--site',type=int,choices=[1,2,3],default=3)
 parser.add_argument('--config',default='config/sites.local.json')
 parser.add_argument('--sql')
 parser.add_argument('--compare',action='store_true')
 parser.add_argument('--stages',action='store_true')
 parser.add_argument('--json',action='store_true')
 parser.add_argument('--limit',type=int,default=50)
 parser.add_argument('--repeats',type=int,default=1)
 args=parser.parse_args(argv)
 if args.limit<0:parser.error('Display limit must be nonnegative')
 console=Console()
 try:
  with runtime(args) as coordinator:
   def execute(sql):
    planned=plan_query(sql,coordinator.site)
    if args.stages and not args.json:
     console.print('Planner outputs (initial_tree is decomposition output):',Pretty(planned))
    result=compare(sql,coordinator,repeats=args.repeats) if args.compare else coordinator.execute(planned['optimized_plan'])
    if args.json:print(json.dumps({'mode':args.mode,'site':coordinator.site,'result':encode_value(result)},ensure_ascii=False,allow_nan=False))
    else:
     console.print(f'Mode: {args.mode}; coordinator site {coordinator.site}')
     display(result,console,args.limit)
    return 0 if result['status']=='SUCCESS' else 1
   if args.sql:return execute(args.sql)
   console.print(f'Mode {args.mode}; site {coordinator.site}. SELECT only. :exit to quit; :site to identify coordinator.')
   while True:
    try:sql=input('SQL> ').strip()
    except (EOFError,KeyboardInterrupt):return 0
    if sql.lower() in (':exit','exit','quit'):return 0
    if sql==':config':
     config=getattr(coordinator,'config',None)
     console.print({i:(peer.host,peer.port) for i,peer in config.sites.items()} if config else 'Demo: isolated TCP loopback peers; no Oracle')
     continue
    if sql==':site':console.print('Coordinator site',coordinator.site);continue
    if not sql:continue
    try:execute(sql)
    except Exception:console.print('ERROR: invalid, unsupported or failed query')
 except Exception:
  console.print('ERROR: configuration, SQL validation or execution failed; no mock fallback')
  return 1

if __name__=='__main__':raise SystemExit(main())
