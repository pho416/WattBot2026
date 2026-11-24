"""Bounded offline regression using the disclosed Windows test selection."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'outputs/research/semantic_evidence_program/step6/diagnosis_20261118'


def main():
    partition = json.loads((ROOT/'outputs/research/semantic_evidence_program/step5/local_resolution_20261118/windows_partition.json').read_text())
    runner = ROOT/'outputs/research/semantic_evidence_program/step5/local_resolution_20261118/local_runner.py'
    targets = list(dict.fromkeys(partition['windows_files'] + ['tests/test_local_offline_adapter.py',
        'tests/test_credential_security.py','tests/test_post_smoke_diagnosis.py']))
    command = [sys.executable,'-B',str(runner),'worker',*targets,
        *['--deselect='+node for node in partition['linux_only_nodes']],
        '--junitxml='+str(OUT/'offline_regression.xml'),'--basetemp='+str(ROOT.parent/'s6diagreg')]
    env = dict(os.environ,PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    env.pop('OPENROUTER_API_KEY',None)
    env.pop('OPENAI_API_KEY',None)
    start = time.monotonic()
    try:
        result = subprocess.run(command,cwd=ROOT,env=env,capture_output=True,timeout=240)
        code,stdout,stderr = result.returncode,result.stdout,result.stderr
    except subprocess.TimeoutExpired as error:
        code,stdout,stderr = 124,error.stdout or b'',error.stderr or b''
    (OUT/'offline_regression.stdout.log').write_bytes(stdout)
    (OUT/'offline_regression.stderr.log').write_bytes(stderr)
    receipt = {'argv':command,'cwd':str(ROOT),'exit_code':code,'seconds':time.monotonic()-start,
        'mandatory_linux_full_status':'BLOCKED_BY_TEST_INFRASTRUCTURE','provider_calls':0}
    (OUT/'REGRESSION_COMMAND.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    print(json.dumps(receipt,indent=2))
    print(stdout.decode(errors='replace')[-3000:])
    return code


if __name__ == '__main__':
    raise SystemExit(main())
