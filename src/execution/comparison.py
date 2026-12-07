"""Execute the real planner's two plans and verify bag equivalence first."""
from collections import Counter
from statistics import median
from src.query_engine import plan_query
from src.execution.distributed import ExecutionFailure

def freeze(value):
    if isinstance(value,list):return tuple(freeze(v) for v in value)
    if isinstance(value,dict):return tuple(sorted((k,freeze(v)) for k,v in value.items()))
    return value

def equivalent(a,b):
    return a['columns']==b['columns'] and a['row_count']==b['row_count'] and Counter(freeze(r) for r in a['rows'])==Counter(freeze(r) for r in b['rows'])

def reduction(baseline,optimized):return None if baseline==0 else (baseline-optimized)/baseline*100

def compare(sql,coordinator,*,repeats=1,vertical_keys_verified=False):
    if type(repeats)is not int or not 1<=repeats<=100:raise ValueError('Invalid repeats')
    plans=plan_query(sql,coordinator.site,vertical_keys_verified=vertical_keys_verified)
    runs=[]
    for _ in range(repeats):
        baseline=coordinator.execute(plans['baseline_plan'])
        if baseline['status']!='SUCCESS':return {'status':'ERROR','stage':'baseline','execution':baseline}
        optimized=coordinator.execute(plans['optimized_plan'])
        if optimized['status']!='SUCCESS':return {'status':'ERROR','stage':'optimized','execution':optimized}
        if not equivalent(baseline,optimized):return {'status':'ERROR','error_code':'SQL_EXECUTION_ERROR','equivalent':False}
        runs.append((baseline,optimized))
    metrics={}
    for name in baseline['metrics']:
        if name in ('involved_sites','accessed_fragments'):
            b,o=len(baseline['metrics'][name]),len(optimized['metrics'][name])
        elif name=='execution_time_ms':
            b,o=(median(r[i]['metrics'][name] for r in runs) for i in (0,1))
        else:b,o=baseline['metrics'][name],optimized['metrics'][name]
        metrics[name]={'baseline':b,'optimized':o,'reduction_percent':reduction(b,o)}
    return {'status':'SUCCESS','equivalent':True,'metrics':metrics,'runs':runs,'plans':plans}
