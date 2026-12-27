import subprocess,shutil,sys
V='/home/user/venv/bin/python'
M=[
('pr29','src/data/alpaca_client.py','last = min(last, now - SIP_DELAY)','last = min(last, now)','tests/test_alpaca_access.py'),
('pr29','src/data/alpaca_client.py','text = redact_secrets(str(error))','text = str(error)','tests'),
('pr29','src/data/bar_contract.py','right + delay, ingested, flag))','right + delay - delay + pd.Timedelta(minutes=1), ingested, flag))','tests'),
('pr29','src/data/bar_contract.py','row.update(available_at=max(seen, row["available_at"]), availability_basis="observed")','row.update(availability_basis="observed")','tests'),
('pr29','src/data/corporate_actions.py','volume.loc[before] *= action.split_ratio','volume.loc[before] *= 1','tests'),
('pr29','src/data/raw_store.py','if _digest(data) != payload["sha256"]:','if False:','tests'),
('pr29','src/data/corporate_actions.py','start=start - PROCESS_LAG, end=end + PROCESS_LAG','start=start, end=end','tests'),
('pr29','src/data/corporate_actions.py','raise access_error(error, "No se pudieron descargar acciones corporativas") from None','raise','tests'),
('pr29','src/data/corporate_actions.py','if inside.duplicated(["type", "ex_date", "split_ratio", "cash"]).any():','if False:','tests'),
('pr29','src/patterns/evidence.py','left_on="decision_at", right_on="_available"','left_on="close_time", right_on=f"{prefix}_close_time"','tests'),
('pr31','src/validation/data_freeze.py','if digest(path.read_bytes()) != part["sha256"]:','if False:','tests'),
('pr31','src/validation/decision_snapshots.py','a[i] >= limit for i in part','a[i] > limit for i in part','tests'),
('pr31','src/validation/decision_snapshots.py','if when is not pd.NaT and when < as_of:','if when is not pd.NaT and when <= as_of:','tests'),
('pr31','src/validation/window_preprocessor.py','medians[f] = np.median(valid)','medians[f] = np.mean(valid)','tests'),
('pr31','src/validation/forecast_models.py','(float(target.mean()) if outside else value), outside','value, outside','tests'),
('pr31','validate_forecasts.py','print("FAIL: " + redact_secrets(traceback.format_exc()))','print("FAIL: " + traceback.format_exc())','tests'),
('pr31','src/validation/decision_snapshots.py','np.ceil(group.label_available_at.max().timestamp()*1000)','np.floor(group.label_available_at.max().timestamp()*1000)','tests'),
]
T={'pr29':['tests/test_alpaca_access.py','tests/test_bar_contract.py','tests/test_corporate_actions.py','tests/test_talyx_adapted.py','tests/test_security.py'],
'pr31':['tests/test_decision_snapshots.py','tests/test_forecast_evaluation.py','tests/test_talyx_validation_adapted.py','tests/test_security.py','tests/test_point_in_time_splits.py']}
from concurrent.futures import ThreadPoolExecutor
def go(k):
    pr,f,a,b,_=M[k]; d=f'/tmp/qa/m{k}'; shutil.copytree(f'/home/user/wt/{pr}',d,ignore=shutil.ignore_patterns('.git'))
    p=d+'/'+f; s=open(p).read(); n=s.count(a); 
    if n==0: return k,f,'NO MATCH',a
    open(p,'w').write(s.replace(a,b)); r=subprocess.run([V,'-m','pytest','-q','-x','-p','no:cacheprovider',*T[pr]],cwd=d,capture_output=True,text=True)
    l=[x for x in r.stdout.splitlines() if x.startswith('FAILED') or 'passed' in x]; shutil.rmtree(d)
    return k,pr,f,a[:60],'n=%d'%n,'KILLED' if r.returncode else 'SURVIVED',l[0][:110] if l else r.stdout[-200:]
with ThreadPoolExecutor(3) as e:
    for r in e.map(go,range(len(M))): print(*r,sep=' | ',flush=True)
