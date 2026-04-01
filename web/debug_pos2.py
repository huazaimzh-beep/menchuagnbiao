# -*- coding: utf-8 -*-
"""
Parse entities section of DXF, capture ALL text within each entity boundary,
and pair door/window codes with positions. Also find floor labels.
"""
import re

filepath = "f:/AI project/menchuagnbiao/web/uploads/f79820415a0a446eb06da97e7a2171fb.dxf"

DW_RE = re.compile(
    r'(MIF\([AB]\)D\d{4}[\.\d]*|MF\([ABC]\)[BP]?D\d{4}[\.\d]*|MD\d{4}[\.\d]*'
    r'|TLQD\d{4}[\.\w]*|TLD\d{4}[\.\d]*|TAD\d{4}[\.\d]*|DAK\d{4}[\.\d]*'
    r'|LBY\d{4}[\.\d]*|W\d{4}[\.\d]*|PW-\w{1,4}-\d{1,3})', re.I)

FLOOR_RE = re.compile(
    r'^([-]?\d{1,2}F|[B]?\dF|RF|\u9996\u5c42|\u4e8c\u5c42|\u4e09\u5c42|\u56db\u5c42|\u4e94\u5c42'
    r'|\u516d\u5c42|\u4e03\u5c42|\u5730\u4e0b[\u4e00\u4e8c\u4e09]?\u5c42'
    r'|\d+\u5c42\u5e73\u9762|\d+F\u5e73\u9762)$', re.I)

TCH_INTERNAL = re.compile(r'^(PWALL|PWINDOW|PDOOR|PCOLUMN)', re.I)

with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
    lines = f.readlines()

# Parse into entities within ENTITIES section
entities = []
cur_entity = None
in_entities = False
section_name = ''

i = 0
while i < len(lines) - 1:
    code_str = lines[i].strip()
    val = lines[i + 1].strip()
    i += 2
    try:
        code = int(code_str)
    except ValueError:
        if cur_entity is not None:
            cur_entity['raw_lines'].append(val)
        continue

    # Track section
    if code == 2 and not in_entities:
        section_name = val
        if val == 'ENTITIES':
            in_entities = True
        continue
    if code == 0 and val == 'ENDSEC':
        if in_entities and cur_entity:
            entities.append(cur_entity)
        in_entities = False
        cur_entity = None
        continue

    if not in_entities:
        continue

    # New entity
    if code == 0:
        if cur_entity:
            entities.append(cur_entity)
        cur_entity = {'type': val, 'x': None, 'y': None, 'raw_lines': []}
        continue

    if cur_entity is None:
        continue

    # Collect position (first 10/20 pair only)
    if code == 10 and cur_entity['x'] is None:
        try: cur_entity['x'] = float(val)
        except: pass
    elif code == 20 and cur_entity['y'] is None:
        try: cur_entity['y'] = float(val)
        except: pass

    # Collect ALL string values for text search
    if isinstance(val, str) and val.strip():
        cur_entity['raw_lines'].append(val)

# Now search each entity for DW codes and floor labels
dw_items = []  # {code, x, y, etype}
floor_items = []  # {label, x, y}

for e in entities:
    x, y = e['x'], e['y']
    full_text = '\n'.join(e['raw_lines'])

    # Search for door/window codes in entity text
    for m in DW_RE.finditer(full_text):
        code = m.group(1).upper()
        if not TCH_INTERNAL.match(code):
            dw_items.append({'code': code, 'x': x, 'y': y, 'etype': e['type']})

    # Search for floor labels
    for line in e['raw_lines']:
        line_clean = line.strip()
        if FLOOR_RE.match(line_clean) and x is not None:
            floor_items.append({'label': line_clean, 'x': x, 'y': y})

print(f"=== Entities in ENTITIES section: {len(entities)} ===")
print(f"=== Door/window items (from entities only): {len(dw_items)} ===")

codes_count = {}
for item in dw_items:
    codes_count[item['code']] = codes_count.get(item['code'], 0) + 1
for c, n in sorted(codes_count.items()):
    print(f"  {c}: {n}")
print(f"Unique: {len(codes_count)}, Total: {sum(codes_count.values())}")

# Show positioned vs not
with_pos = sum(1 for i in dw_items if i['x'] is not None)
print(f"\nWith position: {with_pos}, Without: {len(dw_items) - with_pos}")

print(f"\n=== Floor labels: {len(floor_items)} ===")
for f in floor_items:
    print(f"  {f['label']} at ({f['x']:.1f}, {f['y']:.1f})")

# Show ALL text content that matches broader floor patterns
print("\n=== Broader floor text search ===")
broad_floor = re.compile(r'(\d+F|\d+\u5c42|\u9996\u5c42|RF|B\dF|-\dF)', re.I)
for e in entities:
    if e['type'] in ('TEXT', 'TCH_TEXT', 'MTEXT', 'TCH_MTEXT'):
        for line in e['raw_lines']:
            if broad_floor.search(line) and e['x'] is not None:
                print(f"  [{e['type']}] ({e['x']:.0f}, {e['y']:.0f}): {line[:60]}")
