import json,subprocess,re,os
R=json.load(open('/home/user/wt/v37/poc/chart_patterns/repos.json')); R=R['repos']; R['talib-core']=["TA-Lib/ta-lib","38e2d860"]
def g(d,*a):
    r=subprocess.run(['git','-C',d,*a],capture_output=True,text=True,errors='replace',timeout=250); return r.returncode,r.stdout,r.stderr
for n,(repo,sha) in R.items():
    d='/home/user/extsrc/'+n
    if not os.path.isdir(d):
        os.mkdir(d); g(d,'init','-q'); g(d,'remote','add','origin','https://github.com/'+repo)
        if len(sha)<40: subprocess.run(['git','clone','-q','--no-checkout','--filter=blob:none','https://github.com/'+repo,d+'x'],capture_output=True); os.rmdir if 0 else None; d=d+'x'
        else:
            c,o,e=g(d,'fetch','-q','--depth','1','--filter=blob:none','origin',sha)
            if c: print(n,'FETCH',e[-150:]); continue
    c,o,e=g(d,'log','-1','--format=%ad %H',"--date=format:%d/%m/%Y",sha); 
    f=g(d,'ls-tree','-r','--name-only',sha)[1].splitlines()
    L=[x for x in f if re.search(r'(^|/)(licen[sc]e|copying|notice)[^/]*$',x,re.I)]
    print('##',n,o.strip()[:19],'| archivos',len(f),'| lic:',L[:5])
    for x in L[:2]:
        t=g(d,'show',sha+':'+x)[1]; print('   ',' '.join(t.split())[:230])
    M=[x for x in f if x in('setup.py','pyproject.toml','setup.cfg','README.md','readme.md')]
    for x in M:
        for l in g(d,'show',sha+':'+x)[1].splitlines():
            if re.search('licen[sc]e',l,re.I): print('    ',x,':',l.strip()[:140])
