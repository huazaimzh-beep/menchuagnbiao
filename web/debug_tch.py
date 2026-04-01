# -*- coding: utf-8 -*-
import ezdxf
import re

filepath = "f:/AI project/menchuagnbiao/web/uploads/f79820415a0a446eb06da97e7a2171fb.dxf"
doc = ezdxf.readfile(filepath)
msp = doc.modelspace()

dw = re.compile(r'(M[IF]*\([ABC]\)[BP]?D\d{3,4}[\.\w]*|MD\d{3,4}[\.\w]*|TLQD\d{3,4}[\.\w]*|TLD\d{3,4}[\.\w]*|TAD\d{3,5}[\.\w]*|DAK\d{3,5}[\.\w]*|LBY\d{3,5}[\.\w]*|AD\d{3,5}[\.\w]*|W\d{3,5}[\.\w]*|PW[\-]?\w[\w\-]*)', re.I)

print("=== ALL TCH entity string tags ===")
all_strs = []
for e in msp:
    etype = e.dxftype()
    if not etype.startswith('TCH_'):
        continue
    try:
        tags = e.tags
        for tag in tags:
            if isinstance(tag.value, str) and tag.value.strip():
                val = tag.value.strip()
                all_strs.append({'type': etype, 'code': tag.code, 'value': val})
    except Exception as ex:
        print(f"  Error reading {etype}: {ex}")

print(f"Total string tags in TCH entities: {len(all_strs)}\n")

# Group by entity type and tag code
from collections import Counter
by_type_code = Counter()
for item in all_strs:
    by_type_code[(item['type'], item['code'])] += 1

print("Entity type + tag code distribution:")
for (t, c), n in by_type_code.most_common():
    print(f"  {t} tag({c}): {n}")

print("\n\n=== Unique string values ===")
seen = set()
for item in all_strs:
    v = item['value'][:80]
    key = f"{item['type']} tag({item['code']}): {v}"
    if key not in seen:
        seen.add(key)
        print(f"  {key}")
    if len(seen) > 100:
        print("  ... truncated")
        break

print("\n\n=== Door/window matches in TCH entities ===")
found = {}
for item in all_strs:
    raw = item['value'].replace(' ','').upper().replace('\uff08','(').replace('\uff09',')')
    for m in dw.findall(raw):
        key = f"{m} (from {item['type']} tag {item['code']})"
        found[key] = found.get(key, 0) + 1

if found:
    for k, v in sorted(found.items()):
        print(f"  {k}: {v}")
else:
    print("  No matches found")

print("\n\n=== Tag code 1 values (common text content tag) ===")
for item in all_strs:
    if item['code'] == 1:
        print(f"  [{item['type']}] {item['value'][:80]}")

print("\n\n=== Tag code 3 values ===")
for item in all_strs:
    if item['code'] == 3:
        print(f"  [{item['type']}] {item['value'][:80]}")
