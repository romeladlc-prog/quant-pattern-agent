import sys,pathlib,sqlite3,tempfile,pandas as pd
sys.path.insert(0,'/tmp/qa/pr30/poc/ml_qlib')
import tracking
s=pathlib.Path(tempfile.mkdtemp())
i=tracking.record(s,{"engine":"native"},{"mse":1.},pd.Series([1.],name="score"))
c=sqlite3.connect(s/'mlflow.db')
for t in('runs','tags','params','experiments','experiment_tags'): print(t,c.execute(f'select * from {t}').fetchall())
print([str(p.relative_to(s)) for p in s.rglob('*') if p.is_file()])
