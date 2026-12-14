"""Build docs/EXAMPLES_INDEX.md from the first comment line of every .kenga example.

Run: python scripts/gen_examples_index.py
"""
import io, os

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exdir = os.path.join(root, 'examples')
out = []

for dirpath, dirnames, filenames in os.walk(exdir):
    dirnames.sort()
    for fn in sorted(filenames):
        if not fn.endswith('.kenga'):
            continue
        full = os.path.join(dirpath, fn)
        rel = os.path.relpath(full, root).replace('\\', '/')
        with io.open(full, encoding='utf-8', errors='replace') as f:
            lines = f.readlines()
        desc = ''
        for line in lines[:12]:
            t = line.strip()
            if t.startswith('//'):
                cand = t[2:].strip()
                if cand:
                    desc = cand
                    break
        if not desc:
            desc = fn[:-len('.kenga')].replace('_', ' ').replace('-', ' ')
        desc = desc.replace('|', '\\|')
        out.append((rel, desc, len(lines)))

out.sort()
doc = [
    '# Индекс примеров',
    '',
    'Сгенерировано: `python scripts/gen_examples_index.py` — не редактируйте вручную.',
    '',
    '| Пример | Что показывает | Строк |',
    '|---|---|---:|',
]
for rel, desc, n in out:
    doc.append('| [`%s`](../%s) | %s | %d |' % (rel, rel, desc, n))
doc += [
    '',
    'Все примеры запускаются из корня клона:',
    '',
    '```bash',
    'bootstrap\\bin\\kenga-lite.exe run examples\\hello.kenga',
    '```',
    '',
]

path = os.path.join(root, 'docs', 'EXAMPLES_INDEX.md')
with io.open(path, 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(doc))
print('wrote docs/EXAMPLES_INDEX.md: %d examples' % len(out))
