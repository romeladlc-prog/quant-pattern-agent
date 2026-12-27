import re,subprocess,pathlib,collections
W='/home/user/wt/'
base={'pr28':'origin/main','pr29':'origin/main','pr30':'b6f79a3','pr31':'5f89ac6','pr32':'3b3d2eb'}
def lines(t):
    out=[]
    for l in t.splitlines():
        l=re.sub(r'\s+','',l.split('#')[0] if not l.strip().startswith('//') else '')
        if len(l)>=18 and not l.startswith(('import','from')): out.append(l)
    return out
idx=collections.defaultdict(set)
for r in('talyx','otui','qlib'):
    for p in pathlib.Path('/tmp/up/'+r).rglob('*'):
        if p.suffix in('.py','.ts','.tsx','.js','.mjs') and p.is_file() and '.git/' not in str(p):
            for l in set(lines(p.read_text(errors='ignore'))): idx[l].add(str(p.relative_to('/tmp/up')))
for pr,b in base.items():
    for f in subprocess.run(['git','-C',W+pr,'diff','--name-only','--diff-filter=AM',b+'...HEAD'],capture_output=True,text=True).stdout.split():
        if not f.endswith(('.py','.js','.ts','.mjs')) or 'vendor' in f: continue
        L=lines(open(W+pr+'/'+f).read()); c=collections.Counter(); hit=[]
        for l in L:
            if l in idx and len(idx[l])<6:
                hit.append(l)
                for s in idx[l]: c[s]+=1
        print(pr,f,len(L),'hits',len(hit),c.most_common(2)); 
        for h in hit[:12]: print('      ',h[:110])
