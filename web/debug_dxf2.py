# -*- coding: utf-8 -*-
import ezdxf
import re
from collections import Counter

filepath = "f:/AI project/menchuagnbiao/web/uploads/f79820415a0a446eb06da97e7a2171fb.dxf"
doc = ezdxf.readfile(filepath)

dw = re.compile(r'(M[IF]*\([ABC]\)[BP]?D\d{3,4}[\.\w]*|MD\d{3,4}[\.\w]*|TLQD\d{3,4}[\.\w]*|TLD\d{3,4}[\.\w]*|TAD\d{3,5}[\.\w]*|DAK\d{3,5}[\.\w]*|LBY\d{3,5}[\.\w]*|AD\d{3,5}[\.\w]*|W\d{3,5}[\.\w]*|PW[\-]?\w[\w\-]*)', re.I)

print("=== ALL block definitions ===")
total_dw = {}
block_count = 0
for block in doc.blocks:
    name = block.name
    block_count += 1
    try: is_anon = block.block.dxf.get('flags', 0) & 1
    except: is_anon = False
    texts_in_block = []
    dw_in_block = {}
    entity_count = 0
    for e in block:
        entity_count += 1
        t = None
        if e.dxftype() == 'TEXT': t = e.dxf.text.strip()
        elif e.dxftype() == 'MTEXT': t = e.plain_text().strip()
        elif e.dxftype() == 'ATTDEF': t = e.dxf.text.strip()
        if t:
            texts_in_block.append(t)
            raw = t.replace(' ','').upper().replace('\uff08','(').replace('\uff09',')')
            for m in dw.findall(raw):
                dw_in_block[m] = dw_in_block.get(m, 0) + 1
                total_dw[m] = total_dw.get(m, 0) + 1

    if dw_in_block or entity_count > 50:
        print(f"\nBlock: {name[:80]}  anon={is_anon}  entities={entity_count}  texts={len(texts_in_block)}")
        if dw_in_block:
            print(f"  DW codes: {dw_in_block}")

print(f"\nTotal blocks: {block_count}")
print(f"\n=== DW codes in block definitions: {total_dw} ===")

print("\n\n=== Entity types in modelspace ===")
types = Counter()
insert_names = Counter()
for e in doc.modelspace():
    types[e.dxftype()] += 1
    if e.dxftype() == 'INSERT':
        insert_names[e.dxf.name] += 1
print(f"Types: {dict(types.most_common())}")
print(f"\nINSERT block names (top 20): ")
for n, c in insert_names.most_common(20):
    print(f"  {n[:70]}: {c}")

print("\n\n=== Checking block_records for xrefs ===")
for br in doc.block_records:
    name = br.dxf.name
    if '$' in name or 'xref' in name.lower():
        print(f"  block_record: {name[:80]}")

print("\n\n=== Checking layers with DOOR in name ===")
for layer in doc.layers:
    if 'DOOR' in layer.dxf.name.upper() or 'IDEN' in layer.dxf.name.upper():
        print(f"  Layer: {layer.dxf.name}")
