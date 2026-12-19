import re, json, markdown, os, html

src = open('/home/claude/thesis_v74.md', encoding='utf-8').read()
lines = src.split('\n')

# drop doc title + byline + intro note (kept separately)
title = lines[0].lstrip('# ').strip()
body_start = next(i for i, l in enumerate(lines) if l.startswith('## '))
intro_note = ' '.join(l for l in lines[1:body_start] if l.strip() and not l.startswith('Dec ') and '@' not in l)

figs = {os.path.basename(f)[3:-5] for f in os.listdir('/home/claude/book/figs')}
md = markdown.Markdown(extensions=['tables', 'sane_lists'])

def inline(s):
    out = md.convert(s)
    md.reset()
    return re.sub(r'^<p>|</p>$', '', out.strip())

# split chapters
chapters = []
cur = None
for l in lines[body_start:]:
    if l.startswith('## '):
        cur = {'title': l[3:].strip(), 'lines': []}
        chapters.append(cur)
    else:
        cur['lines'].append(l)

figlist = []   # {id, cap, ch}
tablist = []
heads = []     # for toc/search

def slug(s):
    return re.sub(r'[^0-9A-Za-z\u3040-\u30ff\u4e00-\u9fff]+', '-', s).strip('-')

out_ch = []
for ci, ch in enumerate(chapters):
    L = ch['lines']
    buf = []
    i = 0
    while i < len(L):
        l = L[i]
        m = re.match(r'^&#91;image: Fig\.(\d+-\d+-\d+)\\\]\s*$', l.strip())
        if m:
            fid = m.group(1)
            # find caption line
            j = i + 1
            while j < len(L) and not L[j].strip():
                j += 1
            cap = ''
            if j < len(L) and L[j].startswith('**Fig.'):
                cap = L[j]
                i = j
            capc = inline(cap) if cap else 'Fig.' + fid
            src_ok = fid in figs
            buf.append(f'<figure class="fig" id="fig-{fid}">' +
                       (f'<img loading="lazy" data-f="{fid}" alt="Fig.{fid}" data-fig="{fid}">' if src_ok else '') +
                       f'<figcaption>{capc}</figcaption></figure>')
            plain = re.sub(r'<[^>]+>', '', capc)
            figlist.append({'id': fid, 'cap': html.unescape(plain), 'ch': ci})
            i += 1
            continue
        mt = re.match(r'^\*\*Table[ .](\d+-\d+-\d+)', l)
        if mt:
            tid = mt.group(1)
            buf.append(f'<a class="anchor" id="tab-{tid}"></a>')
            tablist.append({'id': tid, 'cap': html.unescape(re.sub(r'[*]', '', l)), 'ch': ci})
        buf.append(l)
        i += 1
    h = md.convert('\n'.join(buf)); md.reset()
    # headings ids
    def hid(mm):
        lvl, txt = mm.group(1), mm.group(2)
        t = re.sub(r'<[^>]+>', '', txt)
        k = f'c{ci}-h{len([x for x in heads if x["ch"]==ci])}'
        heads.append({'ch': ci, 'lvl': int(lvl), 't': html.unescape(t), 'id': k})
        return f'<h{lvl} id="{k}">{txt}</h{lvl}>'
    h = re.sub(r'<h([3-6])>(.*?)</h\1>', hid, h)
    # figure / table references -> links (not inside figcaption ids)
    def fref(mm):
        fid = mm.group(1)
        if fid in figs:
            return f'<a class="fref" data-fig="{fid}" href="#fig-{fid}">Fig.{fid}</a>'
        return mm.group(0)
    parts = re.split(r'(<figure.*?</figure>)', h, flags=re.S)
    for k in range(0, len(parts), 2):
        parts[k] = re.sub(r'(?<![\w-])Fig\.(\d+-\d+-\d+)', fref, parts[k])
        parts[k] = re.sub(r'(?<![\w-])Table[ .](\d+-\d+-\d+)', lambda mm: f'<a class="tref" href="#tab-{mm.group(1)}">{mm.group(0)}</a>', parts[k])
    h = ''.join(parts)
    text = html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'</(p|h[1-6]|li|td|th|figcaption|blockquote)>', ' ', h)))
    text = re.sub(r'\s+', ' ', text)
    out_ch.append({'title': ch['title'], 'html': h, 'text': text})

data = {'title': title, 'note': intro_note, 'ch': out_ch, 'heads': heads, 'figs': figlist, 'tabs': tablist}
tpl = open('/home/claude/book/template.html', encoding='utf-8').read()
js = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
open('/home/claude/book/index.html', 'w', encoding='utf-8').write(tpl.replace('/*__DATA__*/null', js))
print(len(out_ch), 'chapters', len(figlist), 'figs', len(tablist), 'tables', len(heads), 'heads', os.path.getsize('/home/claude/book/index.html') // 1024, 'KB')
missing = [f['id'] for f in figlist if f['id'] not in figs]
print('missing img', missing[:5], len(missing), 'unused', len(figs - {f["id"] for f in figlist}))
