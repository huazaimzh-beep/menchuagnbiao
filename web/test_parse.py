# -*- coding: utf-8 -*-
import json
import sys
sys.path.insert(0, "f:/AI project/menchuagnbiao/web")
from app import parse_dxf_raw, parse_dxf_ezdxf, classify_code, parse_dimensions, parse_opening_type

filepath = "f:/AI project/menchuagnbiao/web/uploads/f79820415a0a446eb06da97e7a2171fb.dxf"

print("=== Testing parse_dxf_raw ===")
try:
    raw_codes, file_size = parse_dxf_raw(filepath)
    print(f"File size: {file_size // 1024} KB")
    print(f"Codes found: {len(raw_codes)} unique")
    for code, cnt in sorted(raw_codes.items()):
        print(f"  {code}: {cnt}")
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

print("\n=== Testing parse_dxf_ezdxf ===")
try:
    ez_codes = parse_dxf_ezdxf(filepath)
    print(f"Codes found: {len(ez_codes)} unique")
    for code, cnt in sorted(ez_codes.items()):
        print(f"  {code}: {cnt}")
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()

print("\n=== Simulating API response ===")
codes = dict(raw_codes)
for code, cnt in ez_codes.items():
    if code not in codes:
        codes[code] = cnt

result = []
for code, count in sorted(codes.items()):
    cat = classify_code(code)
    opening, frame = parse_dimensions(code)
    otype = parse_opening_type(code)
    result.append({
        'code': code, 'count': count,
        'category': cat, 'opening_size': opening,
        'frame_size': frame, 'opening_type': otype,
    })

total = sum(item['count'] for item in result)
response = {
    'filename': 'test.dxf',
    'file_size_kb': file_size // 1024,
    'total_codes': total,
    'unique_codes': len(result),
    'codes': result,
    'method': 'raw_text_search',
}
print(json.dumps(response, indent=2, ensure_ascii=False))
