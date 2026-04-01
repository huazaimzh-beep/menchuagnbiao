# -*- coding: utf-8 -*-
import ezdxf
import re
from collections import Counter

filepath = "f:/AI project/menchuagnbiao/web/uploads/f79820415a0a446eb06da97e7a2171fb.dxf"
doc = ezdxf.readfile(filepath)
msp = doc.modelspace()
all_texts = []

def scan(block, prefix, depth=0):
    if depth > 5: return
    for e in block:
        t = None
        etype = e.dxftype()
        layer = e.dxf.layer if e.dxf.hasattr('layer') else ''
        if etype == 'TEXT':
            t = e.dxf.text.strip()
        elif etype == 'MTEXT':
            t = e.plain_text().strip()
        elif etype == 'ATTRIB':
            t = e.dxf.text.strip()
        elif etype == 'ATTDEF':
            t = e.dxf.text.strip()
        elif etype == 'INSERT':
            bname = e.dxf.name
            if hasattr(e, 'attribs'):
                for att in e.attribs:
                    at = att.dxf.text.strip()
                    if at:
                        tag = att.dxf.tag if att.dxf.hasattr('tag') else ''
                        all_texts.append({'type':'ATTRIB_INS','text':at,'layer':att.dxf.layer,'src':prefix+'>'+bname,'tag':tag})
            try:
                blk = doc.blocks.get(bname)
                if blk: scan(blk, prefix+'>'+bname, depth+1)
            except: pass
        if t:
            all_texts.append({'type':etype,'text':t,'layer':layer,'src':prefix})

scan(msp, "M")

print(f"Total text entities: {len(all_texts)}")
print(f"\nEntity types: {Counter(i['type'] for i in all_texts).most_common()}")
print(f"\nTop layers: {Counter(i['layer'] for i in all_texts).most_common(15)}")

dw = re.compile(r'(M[IF]*\([ABC]\)[BP]?D\d{3,4}[\.\w]*|MD\d{3,4}[\.\w]*|TLQD\d{3,4}[\.\w]*|TLD\d{3,4}[\.\w]*|TAD\d{3,5}[\.\w]*|DAK\d{3,5}[\.\w]*|LBY\d{3,5}[\.\w]*|AD\d{3,5}[\.\w]*|W\d{3,5}[\.\w]*|PW[\-]?\w[\w\-]*)', re.I)

found = {}
for item in all_texts:
    raw = item['text'].replace(' ','').upper().replace('\uff08','(').replace('\uff09',')')
    for m in dw.findall(raw):
        found[m] = found.get(m, 0) + 1

print(f"\n=== Matched door/window codes ===")
for c, n in sorted(found.items()):
    print(f"  {c}: {n}")
print(f"Unique: {len(found)}, Total: {sum(found.values())}")

print(f"\n=== Sample texts (first 80 unique) ===")
seen = set()
for item in all_texts:
    t = item['text']
    if t not in seen:
        seen.add(t)
        if len(seen) <= 80:
            print(f"  [{item['type']}] L:{item['layer']} S:{item['src'][:30]} -> {t[:60]}")
