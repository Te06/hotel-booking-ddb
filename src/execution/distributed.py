"""Bounded task dispatch and SQL bag-semantic result assembly."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from time import perf_counter
import sqlglot
from sqlglot import exp
from src.query_engine.execution_plan_validator import validate_execution_plan
from src.network.protocol import create_request
from src.network.peer_client import PeerCommunicationError
from src.execution.result_serialization import encode_parameters,decode_parameters,encode_result,decode_result
from src.execution.error_codes import wire_error_code
from src.execution.sql_safety import validate_local_task

class ExecutionFailure(ValueError):
    def __init__(self,code,message="Distributed execution failed"):
        self.code=wire_error_code(code)
        super().__init__(message)

def checked(result,task):
    decode_result(encode_result(result))
    if result['task_id']!=task['task_id'] or result['site_id']!=task['site_id']:
        raise ExecutionFailure('PROTOCOL_ERROR')
    if result['status']=='ERROR':raise ExecutionFailure(result['error_code'])
    if result['columns']!=task['output_columns']:raise ExecutionFailure('PROTOCOL_ERROR')
    return result

class SQLHandler:
    def __init__(self,executor,site):self.executor,self.site=executor,site
    def __call__(self,task):
        try:
            if task['site_id']!=self.site:raise ExecutionFailure('INVALID_TASK')
            validate_local_task(task,self.site,getattr(getattr(self.executor,'config',None),'username','HOTEL_DDB'))
            native={**task,'parameters':decode_parameters(task['parameters'])}
            result=self.executor.execute(native)
            if result['task_id']!=task['task_id'] or result['site_id']!=self.site:raise ExecutionFailure('INTERNAL_ERROR')
            return encode_result(result)
        except Exception as exc:
            code=getattr(exc,'error_code',getattr(exc,'code','INTERNAL_ERROR'))
            return {'task_id':task['task_id'],'site_id':self.site,'status':'ERROR','error_code':wire_error_code(code),'error_message':'SQL task failed'}

class RemoteExecutor:
    def __init__(self,client):self.client=client
    def execute(self,task):
        request=create_request('EXECUTE_SQL',self.client.config.current_site,task['site_id'],{**task,'parameters':encode_parameters(task['parameters'])})
        result=self.client.request(request)
        try:
            response=result['response']
            if response['message_type']=='ERROR':raise ExecutionFailure(response['payload'].get('error_code','PROTOCOL_ERROR'))
            native=decode_result(response['payload'])
            checked(native,task)
            return native,result['metrics']
        except Exception as exc:
            exc.metrics=result['metrics']
            raise

def value(node,columns,row):
    if isinstance(node,exp.Column):
        key=(node.table+'.' if node.table else '')+node.name
        matches=[i for i,c in enumerate(columns) if c==key or (not node.table and c.rsplit('.',1)[-1]==key)]
        if len(matches)!=1:raise ExecutionFailure('SQL_EXECUTION_ERROR','Ambiguous assembly column')
        return row[matches[0]]
    if isinstance(node,exp.Null):return None
    if isinstance(node,exp.Literal):return node.this if node.is_string else Decimal(node.this)
    if isinstance(node,exp.Neg):
        x=value(node.this,columns,row);return None if x is None else -x
    if isinstance(node,exp.Paren):return value(node.this,columns,row)
    if isinstance(node,exp.Not):
        x=value(node.this,columns,row);return None if x is None else not x
    if isinstance(node,(exp.And,exp.Or)):
        a,b=value(node.this,columns,row),value(node.expression,columns,row)
        if isinstance(node,exp.And):return False if a is False or b is False else None if a is None or b is None else True
        return True if a is True or b is True else None if a is None or b is None else False
    if isinstance(node,exp.Is) and isinstance(node.expression,exp.Null):return value(node.this,columns,row) is None
    operators={exp.EQ:lambda a,b:a==b,exp.NEQ:lambda a,b:a!=b,exp.GT:lambda a,b:a>b,exp.GTE:lambda a,b:a>=b,exp.LT:lambda a,b:a<b,exp.LTE:lambda a,b:a<=b}
    if type(node) in operators:
        a,b=value(node.this,columns,row),value(node.expression,columns,row)
        return None if a is None or b is None else operators[type(node)](a,b)
    raise ExecutionFailure('UNSUPPORTED_SQL','Unsupported assembly expression')

def assemble(node,results):
    kind=node['type']
    if kind=='TASK_RESULT':
        r=results[node['task_id']];return r['columns'],r['rows']
    if kind=='EMPTY':return node['columns'],[]
    children=[assemble(n,results) for n in node['children']]
    if kind=='UNION_ALL':
        if any(c!=children[0][0] for c,r in children):raise ExecutionFailure('SQL_EXECUTION_ERROR')
        return children[0][0],[r for c,rows in children for r in rows]
    columns,rows=children[0]
    if kind=='PROJECTION':
        indices=[columns.index(a) for a in node['attributes']]
        return node['attributes'],[[r[i] for i in indices] for r in rows]
    if kind=='JOIN':
        if node['join_type']!='INNER':raise ExecutionFailure('UNSUPPORTED_SQL')
        right,other=children[1]
        if set(columns)&set(right):raise ExecutionFailure('SQL_EXECUTION_ERROR')
        columns=columns+right
        predicate=sqlglot.parse_one(node['condition'],read='oracle')
        terms=[]
        def keys(expression):
            if isinstance(expression,exp.Paren):return keys(expression.this)
            if isinstance(expression,exp.And):return keys(expression.this) and keys(expression.expression)
            if not isinstance(expression,exp.EQ) or not isinstance(expression.this,exp.Column) or not isinstance(expression.expression,exp.Column):return False
            a,b=expression.this.sql(),expression.expression.sql()
            if a in right and b in columns[:len(columns)-len(right)]:a,b=b,a
            if a not in columns[:len(columns)-len(right)] or b not in right:return False
            terms.append((columns.index(a),right.index(b)));return True
        if keys(predicate):
            buckets={}
            for row in other:
                key=tuple(row[j] for i,j in terms)
                if all(x is not None for x in key):buckets.setdefault(key,[]).append(row)
            joined=[]
            for row in rows:
                key=tuple(row[i] for i,j in terms)
                if all(x is not None for x in key):joined.extend(list(row)+list(b) for b in buckets.get(key,[]))
            rows=joined
        else:
            raise ExecutionFailure('UNSUPPORTED_SQL','Only column equijoins are supported')
    if kind in ('JOIN','SELECTION'):
        predicate=sqlglot.parse_one(node['condition'],read='oracle')
        return columns,[r for r in rows if value(predicate,columns,r) is True]
    raise ExecutionFailure('UNSUPPORTED_SQL')

class Coordinator:
    def __init__(self,site,local,remote,workers=4):
        if type(workers)is not int or not 1<=workers<=32:raise ValueError('Invalid workers')
        self.site,self.local,self.remote,self.workers=site,local,remote,workers
    def execute(self,plan):
        start=perf_counter()
        if validate_execution_plan(plan) or plan['coordinator_site']!=self.site:raise ExecutionFailure('INVALID_TASK')
        tasks=plan['tasks']
        metrics=dict(total_tasks=len(tasks),local_tasks=sum(t['site_id']==self.site for t in tasks),remote_tasks=sum(t['site_id']!=self.site for t in tasks),involved_sites=sorted({t['site_id'] for t in tasks}),accessed_fragments=sorted({f for t in tasks for f in t['fragments']}),remote_rows_received=0,network_bytes_sent=0,network_bytes_received=0,total_network_bytes=0,execution_time_ms=0)
        def run(task):
            traffic={}
            try:
                if task['site_id']==self.site:r=self.local.execute(task)
                else:r,traffic=self.remote.execute(task)
                return checked(r,task),traffic,None
            except Exception as exc:
                if isinstance(exc,PeerCommunicationError):
                    cause=exc.__cause__
                    exc.code='TIMEOUT' if isinstance(cause,TimeoutError) else 'PROTOCOL_ERROR' if isinstance(cause,ValueError) else 'NETWORK_ERROR'
                return None,getattr(exc,'metrics',traffic),exc
        with ThreadPoolExecutor(max_workers=self.workers) as pool:out=list(pool.map(run,tasks))
        results={};errors=[]
        for task,(r,traffic,error) in zip(tasks,out):
            for key in ('network_bytes_sent','network_bytes_received'):metrics[key]+=traffic.get(key,0)
            if error:errors.append(getattr(error,'code',getattr(error,'error_code','NETWORK_ERROR' if isinstance(error,PeerCommunicationError) else 'INTERNAL_ERROR')))
            else:
                results[task['task_id']]=r
                if task['site_id']!=self.site:metrics['remote_rows_received']+=r['row_count']
        try:
            if errors:raise ExecutionFailure(errors[0])
            columns,rows=assemble(plan['result_tree'],results)
            output={'status':'SUCCESS','columns':columns,'rows':rows,'row_count':len(rows)}
        except Exception as exc:output={'status':'ERROR','error_code':getattr(exc,'code','SQL_EXECUTION_ERROR'),'error_message':'Distributed query failed'}
        metrics['total_network_bytes']=metrics['network_bytes_sent']+metrics['network_bytes_received']
        metrics['execution_time_ms']=(perf_counter()-start)*1000
        return {**output,'metrics':metrics}
