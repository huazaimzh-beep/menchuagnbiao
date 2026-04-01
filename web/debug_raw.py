# -*- coding: utf-8 -*-
import re

filepath = "f:/AI project/menchuagnbiao/web/uploads/f79820415a0a446eb06da97e7a2171fb.dxf"

dw = re.compile(
    r'(M[IF]*\([ABC]\)[BP]?D\d{3,4}[\.\w]*'
    r'|MD\d{3,4}[\.\w]*'
    r'|TLQD\d{3,4}[\.\w]*'
    r'|TLD\d{3,4}[\.\w]*'
    r'|TAD\d{3,5}[\.\w]*'
    r'|DAK\d{3,5}[\.\w]*'
    r'|LBY\d{3,5}[\.\w]*'
    r'|AD\d{3,5}[\.\w]*'
    r'|W\d{3,5}[\.\w]*'
    r'|PW[\-]?\w[\w\-]*)',
    re.I
)

# Try different encodings
for enc in ['utf-8', 'gbk', 'gb2312', 'gb18030', 'latin-1']:
    try:
        with open(filepath, 'r', encoding=enc) as f:
            content = f.read()
        print(f"Encoding {enc}: read {len(content)} chars OK")

        matches = dw.findall(content)
        codes = {}
        for m in matches:
            m = m.upper().replace(' ', '')
            codes[m] = codes.get(m, 0) + 1

        print(f"  Door/window codes found: {len(codes)} unique, {sum(codes.values())} total")
        for c, n in sorted(codes.items()):
            print(f"    {c}: {n}")

        if codes:
            break
    except Exception as e:
        print(f"Encoding {enc}: failed - {e}")
