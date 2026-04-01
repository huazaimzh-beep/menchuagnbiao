# -*- coding: utf-8 -*-
"""
Parse raw DXF line-by-line to extract entity types, positions, and text.
Goal: find floor labels (1F, 2F) and door/window codes with their XY positions.
"""
import re

filepath = "f:/AI project/menchuagnbiao/web/uploads/f79820415a0a446eb06da97e7a2171fb.dxf"

DW_RE = re.compile(
    r'(MIF\([AB]\)D\d{4}[\.\d]*|MF\([ABC]\)[BP]?D\d{4}[\.\d]*|MD\d{4}[\.\d]*'
    r'|TLQD\d{4}[\.\w]*|TLD\d{4}[\.\d]*|TAD\d{4}[\.\d]*|DAK\d{4}[\.\d]*'
    r'|LBY\d{4}[\.\d]*|W\d{4}[\.\d]*|PW-\w{1,4}-\d{1,3})', re.I)

FLOOR_RE = re.compile(r'^[-]?\d{0,2}[FB]$|^\d{1,2}F$|^[B]?\d[F]$|^RF$|^-?\d+F$', re.I)

with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
    lines = f.readlines()

print(f"Total lines: {len(lines)}")

# Parse group code / value pairs
entities = []
cur = {'type': '', 'codes': {}, 'strings': [], 'x': None, 'y': None}
in_entities = False

i = 0
while i < len(lines) - 1:
    code_line = lines[i].strip()
    val_line = lines[i + 1].strip()
    i += 2

    try:
        code = int(code_line)
    except ValueError:
        continue

    if code == 2 and val_line == 'ENTITIES':
        in_entities = True
        continue
    if code == 0 and val_line == 'ENDSEC':
        if in_entities and cur['type']:
            entities.append(cur)
        in_entities = False
        continue

    if not in_entities:
        continue

    if code == 0:
        if cur['type']:
            entities.append(cur)
        cur = {'type': val_line, 'codes': {}, 'strings': [], 'x': None, 'y': None}
        continue

    if code == 10:
        try: cur['x'] = float(val_line)
        except: pass
    elif code == 20:
        try: cur['y'] = float(val_line)
        except: pass
    elif code in (1, 3):
        cur['strings'].append(val_line)

    cur['codes'][code] = val_line

print(f"Total entities in ENTITIES section: {len(entities)}")

# Find floor labels
print("\n=== Floor labels (TEXT with 1F/2F/RF etc.) ===")
floor_labels = []
for e in entities:
    if e['type'] not in ('TEXT', 'MTEXT'):
        continue
    for s in e['strings']:
        s_clean = s.strip()
        if FLOOR_RE.match(s_clean) and e['x'] is not None:
            floor_labels.append({'label': s_clean, 'x': e['x'], 'y': e['y']})
            print(f"  {s_clean} at ({e['x']:.1f}, {e['y']:.1f})")

# Find door/window codes with positions
print("\n=== Door/window codes with positions ===")
dw_items = []
for e in entities:
    for s in e['strings']:
        s_norm = s.strip().upper().replace(' ', '').replace('\uff08','(').replace('\uff09',')')
        m = DW_RE.search(s_norm)
        if m and not s_norm.startswith('PWALL') and not s_norm.startswith('PWINDOW'):
            code = m.group(1).upper()
            dw_items.append({
                'code': code, 'x': e['x'], 'y': e['y'],
                'etype': e['type']
            })

print(f"Found {len(dw_items)} door/window items with entity type")
for item in dw_items[:30]:
    pos = f"({item['x']:.1f}, {item['y']:.1f})" if item['x'] is not None else "(no pos)"
    print(f"  {item['code']} {pos} [{item['etype']}]")

# Also look for TCH entities with door codes in their raw data
print("\n=== TCH entities summary ===")
from collections import Counter
tch_types = Counter()
tch_with_pos = 0
tch_with_dw = 0
for e in entities:
    if e['type'].startswith('TCH_'):
        tch_types[e['type']] += 1
        if e['x'] is not None:
            tch_with_pos += 1

print(f"TCH types: {dict(tch_types.most_common())}")
print(f"TCH with position: {tch_with_pos}")

# Check TCH_OPENING specifically
print("\n=== TCH_OPENING details ===")
for e in entities:
    if e['type'] == 'TCH_OPENING':
        pos = f"({e['x']:.1f}, {e['y']:.1f})" if e['x'] is not None else "(no pos)"
        strs = [s[:50] for s in e['strings'] if s.strip()]
        print(f"  pos={pos} strings={strs[:3]}")
