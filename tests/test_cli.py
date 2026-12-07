import json
import subprocess
import sys
import pytest

def run(*args,stdin=None):return subprocess.run([sys.executable,'-m','src.cli',*args],input=stdin,text=True,capture_output=True,timeout=15)

def test_help():assert run('--help').returncode==0

@pytest.mark.parametrize('site',['1','2','3'])
@pytest.mark.parametrize('sql',["SELECT hotel_id FROM HOTEL","SELECT booking_id,adr FROM BOOKING","SELECT booking_id FROM BOOKING WHERE country IS NULL"])
def test_cli_distributed(site,sql):
 result=run('--mode','demo','--site',site,'--sql',sql,'--json')
 assert result.returncode==0,result.stdout
 assert json.loads(result.stdout)['result']['status']=='SUCCESS'


def test_comparison_and_stages():
 result=run('--mode','demo','--sql',"SELECT booking_id FROM BOOKING WHERE country='USA'",'--compare','--stages','--limit','1')
 assert result.returncode==0
 assert 'Equivalent' in result.stdout and 'Displayed 1 / 1' in result.stdout
 assert 'initial_tree' in result.stdout

@pytest.mark.parametrize('sql',['DELETE FROM HOTEL','SELECT unknown FROM HOTEL','SELECT COUNT(*) FROM HOTEL'])
def test_bad_sql(sql):assert run('--mode','demo','--sql',sql).returncode==1


def test_clean_exit():assert run('--mode','demo',stdin=':site\n:exit\n').returncode==0


def test_missing_config_no_fallback():assert run('--config','nonexistent.json','--sql','SELECT hotel_id FROM HOTEL').returncode==1
