import importlib.metadata as m,re
for d in sorted(m.distributions(),key=lambda d:d.metadata['Name'].lower()):
    md=d.metadata; l=md.get('License-Expression') or ' '.join(c.split('::')[-1].strip() for c in md.get_all('Classifier') or [] if 'License' in c) or (md.get('License') or '?')[:60]
    if not re.search(r'^(\s*(MIT|BSD|Apache|ISC|PSF|Python|3-Clause)[^G]*)$',l) or 'GPL' in l: print(md['Name'],d.version,'|',l.replace('\n',' '))
