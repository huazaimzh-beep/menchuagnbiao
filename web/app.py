# -*- coding: utf-8 -*-
"""
Door/Window Schedule Statistics – DXF Parser Backend
Parses raw DXF line-by-line to extract positioned text.
Works with Tianzheng (天正) custom entities.
Supports multi-floor DXF: auto-groups by floor labels.
"""

import io
import math
import os
import re
import uuid

from flask import Flask, render_template, request, jsonify, send_file
import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# ---------------------------------------------------------------------------
# Patterns
# ---------------------------------------------------------------------------

DW_RE = re.compile(
    r'(MIF\([AB]\)D\d{4}[\.\d]*'
    r'|MF\([ABC]\)[BP]?D\d{4}[\.\d]*'
    r'|MD\d{4}[\.\d]*'
    r'|TLQD\d{4}[\.\w]*'
    r'|TLD\d{4}[\.\d]*'
    r'|TAD\d{4}[\.\d]*'
    r'|DAK\d{4}[\.\d]*'
    r'|LBY\d{4}[\.\d]*'
    r'|W\d{4}[\.\d]*'
    r'|PW-\w{1,4}-\d{1,3})', re.I)

# Floor label: standalone "1F", "-1F", "B1F", "RF" or Chinese
FLOOR_LABEL_RE = re.compile(
    r'^(-?\d{1,2}F|B\dF|RF'
    r'|\u9996\u5c42|\u4e8c\u5c42|\u4e09\u5c42|\u56db\u5c42|\u4e94\u5c42'
    r'|\u516d\u5c42|\u4e03\u5c42|\u516b\u5c42|\u4e5d\u5c42|\u5341\u5c42'
    r'|\u5730\u4e0b[\u4e00\u4e8c\u4e09]?\u5c42'
    r'|\u5c4b\u9876\u5c42)$', re.I)

TCH_INTERNAL = re.compile(r'^(PWALL|PWINDOW|PDOOR|PCOLUMN|PBEAM)', re.I)

CHINESE_FLOOR_MAP = {
    '首层': '1F', '二层': '2F', '三层': '3F', '四层': '4F',
    '五层': '5F', '六层': '6F', '七层': '7F', '八层': '8F',
    '九层': '9F', '十层': '10F',
    '地下层': '-1F', '地下一层': '-1F', '地下二层': '-2F', '地下三层': '-3F',
    '屋顶层': 'RF',
}


def normalize_code(raw):
    c = raw.strip().upper()
    c = re.sub(r'\s+', '', c)
    c = c.replace('\uff08', '(').replace('\uff09', ')')
    return c


def normalize_floor(label):
    """Normalize floor label to standard form like 1F, 2F, -1F, RF."""
    label = label.strip()
    if label in CHINESE_FLOOR_MAP:
        return CHINESE_FLOOR_MAP[label]
    return label.upper()


def floor_sort_key(f):
    """Sort floors: -2F, -1F, 1F, 2F, ..., RF."""
    f = f.upper()
    if f == 'RF':
        return (999,)
    m = re.match(r'^(-?\d+)F$', f)
    if m:
        return (int(m.group(1)),)
    m = re.match(r'^B(\d+)F$', f)
    if m:
        return (-int(m.group(1)),)
    return (500,)


# ---------------------------------------------------------------------------
# DXF Raw Parser
# ---------------------------------------------------------------------------

def _read_dxf_lines(filepath):
    """Read DXF file trying multiple encodings."""
    for enc in ('utf-8', 'gbk', 'gb18030', 'latin-1'):
        try:
            with open(filepath, 'r', encoding=enc, errors='replace') as f:
                return f.readlines()
        except Exception:
            continue
    raise ValueError('无法读取 DXF 文件')


def _parse_blocks_section(lines):
    """
    Parse the BLOCKS section to build a mapping from block name to
    the list of door/window codes it contains (with local coordinates).

    Returns: dict  block_name -> [(code, local_x, local_y), ...]
    """
    block_dw = {}
    in_blocks = False
    in_block = False
    block_name = None
    cur_type = ''
    cur_x = None
    cur_y = None
    cur_strings = []

    def flush_block_entity():
        nonlocal cur_type, cur_x, cur_y, cur_strings
        if not cur_type or block_name is None:
            cur_type = ''
            cur_x = None
            cur_y = None
            cur_strings = []
            return
        for s in cur_strings:
            s_norm = s.strip().upper().replace(' ', '') \
                      .replace('\uff08', '(').replace('\uff09', ')')
            for m in DW_RE.finditer(s_norm):
                code = m.group(1)
                if not TCH_INTERNAL.match(code):
                    block_dw.setdefault(block_name, []).append(
                        (code, cur_x, cur_y))
        cur_type = ''
        cur_x = None
        cur_y = None
        cur_strings = []

    i = 0
    total = len(lines)
    while i < total - 1:
        code_str = lines[i].strip()
        val = lines[i + 1].strip()
        i += 2
        try:
            code = int(code_str)
        except ValueError:
            if in_blocks and in_block:
                cur_strings.append(val)
            continue

        if code == 2 and val == 'BLOCKS' and not in_blocks:
            in_blocks = True
            continue
        if code == 0 and val == 'ENDSEC' and in_blocks:
            flush_block_entity()
            in_blocks = False
            continue
        if not in_blocks:
            continue

        if code == 0 and val == 'BLOCK':
            flush_block_entity()
            in_block = True
            block_name = None
            continue
        if code == 0 and val == 'ENDBLK':
            flush_block_entity()
            in_block = False
            block_name = None
            continue

        if in_block and code == 2 and block_name is None:
            block_name = val
            continue

        if in_block and code == 0:
            flush_block_entity()
            cur_type = val
            continue

        if in_block:
            if code == 10 and cur_x is None:
                try:
                    cur_x = float(val)
                except ValueError:
                    pass
            elif code == 20 and cur_y is None:
                try:
                    cur_y = float(val)
                except ValueError:
                    pass
            if isinstance(val, str) and val.strip():
                cur_strings.append(val)

    return block_dw


def parse_dxf_entities(filepath):
    """
    Parse a DXF file line-by-line.

    1. BLOCKS section: find block definitions containing door/window codes.
    2. ENTITIES section: extract positioned DW codes and floor labels from
       direct entities (TCH_OPENING, TEXT, etc.) **and** from INSERT entities
       that reference blocks with DW codes.

    Returns:
        dw_items:     list of {code, x, y}
        floor_labels: list of {label, x, y}
    """
    lines = _read_dxf_lines(filepath)

    # --- Phase 1: parse BLOCKS ---
    block_dw = _parse_blocks_section(lines)

    # --- Phase 2: parse ENTITIES ---
    dw_items = []
    floor_labels = []
    in_entities = False
    cur_type = ''
    cur_x = None
    cur_y = None
    cur_strings = []
    cur_block_ref = None  # group-code 2 value for INSERT entities

    def flush_entity():
        nonlocal cur_type, cur_x, cur_y, cur_strings, cur_block_ref
        if not cur_type:
            return

        # Handle INSERT entities that reference blocks with DW codes.
        # Skip INSERTs at/near origin (0,0) – these are XREF base references
        # whose contents are already expanded as direct entities.
        if cur_type == 'INSERT' and cur_block_ref in block_dw:
            if (cur_x is not None and cur_y is not None
                    and (abs(cur_x) > 1000 or abs(cur_y) > 1000)):
                seen = {}
                for (code, _lx, _ly) in block_dw[cur_block_ref]:
                    seen[code] = seen.get(code, 0) + 1
                for code, cnt in seen.items():
                    for _ in range(cnt):
                        dw_items.append({'code': code, 'x': cur_x, 'y': cur_y})

        # Search for DW codes in entity strings (TCH_OPENING, TEXT, etc.)
        for s in cur_strings:
            s_norm = s.strip().upper().replace(' ', '') \
                      .replace('\uff08', '(').replace('\uff09', ')')
            for m in DW_RE.finditer(s_norm):
                code = m.group(1)
                if not TCH_INTERNAL.match(code):
                    dw_items.append({'code': code, 'x': cur_x, 'y': cur_y})

        # Search for floor labels
        if cur_x is not None:
            for s in cur_strings:
                s_clean = s.strip()
                if FLOOR_LABEL_RE.match(s_clean):
                    floor_labels.append({
                        'label': normalize_floor(s_clean),
                        'x': cur_x, 'y': cur_y,
                    })

        cur_type = ''
        cur_x = None
        cur_y = None
        cur_strings = []
        cur_block_ref = None

    i = 0
    total = len(lines)
    while i < total - 1:
        code_str = lines[i].strip()
        val = lines[i + 1].strip()
        i += 2

        try:
            code = int(code_str)
        except ValueError:
            if in_entities:
                cur_strings.append(val)
            continue

        if code == 2 and val == 'ENTITIES':
            in_entities = True
            continue
        if code == 0 and val == 'ENDSEC' and in_entities:
            flush_entity()
            in_entities = False
            continue

        if not in_entities:
            continue

        if code == 0:
            flush_entity()
            cur_type = val
            cur_x = None
            cur_y = None
            cur_strings = []
            cur_block_ref = None
            continue

        if code == 2:
            cur_block_ref = val

        if code == 10 and cur_x is None:
            try:
                cur_x = float(val)
            except ValueError:
                pass
        elif code == 20 and cur_y is None:
            try:
                cur_y = float(val)
            except ValueError:
                pass

        if isinstance(val, str) and val.strip():
            cur_strings.append(val)

    if in_entities:
        flush_entity()

    return dw_items, floor_labels


def deduplicate_floor_labels(floor_labels):
    """Merge nearby duplicate floor labels (same label within close range)."""
    merged = []
    for fl in floor_labels:
        dup = False
        for existing in merged:
            if existing['label'] == fl['label']:
                dx = existing['x'] - fl['x']
                dy = existing['y'] - fl['y']
                if math.sqrt(dx * dx + dy * dy) < 50000:
                    dup = True
                    break
        if not dup:
            merged.append(fl)
    return merged


def assign_floors(dw_items, floor_labels):
    """
    Assign each door/window item to the correct floor using axis-band slicing.

    Floor plans in CAD are typically arranged in a line (vertical or horizontal).
    We detect the primary layout axis, compute midpoint boundaries between
    adjacent floor centers, and assign items by which band they fall into.
    This avoids the problem where a wide floor plan causes items on its edge
    to be closer (in Euclidean distance) to a neighbouring floor's label.
    """
    if not floor_labels:
        codes = {}
        for item in dw_items:
            c = item['code']
            codes[c] = codes.get(c, 0) + 1
        return {'全部': codes} if codes else {}

    labels = deduplicate_floor_labels(floor_labels)

    floor_centers = {}
    for fl in labels:
        lbl = fl['label']
        if lbl not in floor_centers:
            floor_centers[lbl] = {'xs': [], 'ys': []}
        floor_centers[lbl]['xs'].append(fl['x'])
        floor_centers[lbl]['ys'].append(fl['y'])

    centers = {}
    for lbl, data in floor_centers.items():
        centers[lbl] = {
            'x': sum(data['xs']) / len(data['xs']),
            'y': sum(data['ys']) / len(data['ys']),
        }

    if len(centers) <= 1:
        lbl = list(centers.keys())[0] if centers else '全部'
        codes = {}
        for item in dw_items:
            c = item['code']
            codes[c] = codes.get(c, 0) + 1
        return {lbl: codes} if codes else {}

    # Detect primary layout axis (the one with greater spread)
    ys = [c['y'] for c in centers.values()]
    xs = [c['x'] for c in centers.values()]
    use_y = (max(ys) - min(ys)) >= (max(xs) - min(xs))
    axis_key = 'y' if use_y else 'x'

    sorted_floors = sorted(centers.keys(), key=lambda f: centers[f][axis_key])
    axis_vals = [centers[f][axis_key] for f in sorted_floors]

    # Midpoint boundaries between consecutive floor centers
    boundaries = [(axis_vals[i] + axis_vals[i + 1]) / 2
                  for i in range(len(axis_vals) - 1)]

    result = {lbl: {} for lbl in centers}

    for item in dw_items:
        if item['x'] is None or item['y'] is None:
            result.setdefault('未分类', {})
            c = item['code']
            result['未分类'][c] = result['未分类'].get(c, 0) + 1
            continue

        v = item['y'] if use_y else item['x']

        # Find the band this item belongs to
        floor_idx = len(sorted_floors) - 1
        for i, boundary in enumerate(boundaries):
            if v < boundary:
                floor_idx = i
                break

        assigned = sorted_floors[floor_idx]
        c = item['code']
        result[assigned][c] = result[assigned].get(c, 0) + 1

    return {k: v for k, v in result.items() if v}


# ---------------------------------------------------------------------------
# Classification helpers
# ---------------------------------------------------------------------------
CATEGORY_ORDER = [
    '普通门', '甲级防火门', '乙级防火门', '丙级防火门',
    '甲级隔热防火门', '乙级隔热防火门',
    '甲级隔声防火门', '乙级隔声防火门',
    '半玻甲级防火门', '半玻乙级防火门',
    '闸门', '木质门', '木质通风门', '木质气密半玻门',
    '门垛', '百叶', '外窗', '其他',
]


def classify_code(code):
    c = code.strip()
    if re.match(r'^MIF', c, re.I):
        return '甲级隔热防火门' if '(A)' in c else '乙级隔热防火门'
    if re.match(r'^MF', c, re.I):
        if 'BD' in c.upper():
            return '半玻甲级防火门' if '(A)' in c else '半玻乙级防火门'
        if 'PD' in c.upper():
            return '甲级隔声防火门' if '(A)' in c else '乙级隔声防火门'
        if '(A)' in c: return '甲级防火门'
        if '(B)' in c: return '乙级防火门'
        if '(C)' in c: return '丙级防火门'
        return '防火门'
    if re.match(r'^MD', c, re.I): return '普通门'
    if re.match(r'^TLQD', c, re.I): return '木质气密半玻门'
    if re.match(r'^TLD', c, re.I): return '木质通风门'
    if re.match(r'^TAD', c, re.I): return '木质门'
    if re.match(r'^DAK', c, re.I): return '门垛'
    if re.match(r'^LBY', c, re.I): return '百叶'
    if re.match(r'^W', c, re.I): return '外窗'
    if re.match(r'^PW', c, re.I): return '闸门'
    return '其他'


def parse_dimensions(code):
    m = re.search(r'D(\d{2})(\d{2})', code, re.I)
    if not m:
        m = re.search(r'[A-Z](\d{2})(\d{2})(?:[\.\d]*)$', code, re.I)
    if m:
        w, h = int(m.group(1)) * 100, int(m.group(2)) * 100
        return f'{w}x{h}', f'{w - 200}x{h - 100}'
    return '', ''


def parse_opening_type(code):
    if code.endswith('.1'): return '单开带闭门器'
    if code.endswith('.2'): return '双开'
    if 'LBY' in code.upper(): return '固定'
    if code[0].upper() == 'W' and not code.upper().startswith('WD'): return '固定'
    return '单开'


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/upload_dxf', methods=['POST'])
def upload_dxf():
    """Upload and parse a DXF file. Auto-detect floors and group codes."""
    f = request.files.get('file')
    if not f:
        return jsonify(error='未选择文件'), 400

    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in ('.dxf',):
        return jsonify(error='请上传 DXF 文件（在CAD中另存为DXF格式）'), 400

    name = uuid.uuid4().hex + ext
    path = os.path.join(app.config['UPLOAD_FOLDER'], name)
    f.save(path)

    try:
        dw_items, floor_labels = parse_dxf_entities(path)
    except ValueError as e:
        return jsonify(error=str(e)), 400

    floor_data = assign_floors(dw_items, floor_labels)

    # Build response
    floors = []
    for floor_name in sorted(floor_data.keys(), key=floor_sort_key):
        codes_map = floor_data[floor_name]
        code_details = []
        for code in sorted(codes_map.keys()):
            cnt = codes_map[code]
            cat = classify_code(code)
            opening, frame = parse_dimensions(code)
            otype = parse_opening_type(code)
            code_details.append({
                'code': code, 'count': cnt,
                'category': cat, 'opening_size': opening,
                'frame_size': frame, 'opening_type': otype,
            })
        floor_total = sum(c['count'] for c in code_details)
        floors.append({
            'name': floor_name,
            'codes': code_details,
            'total': floor_total,
        })

    grand_total = sum(fl['total'] for fl in floors)
    unique_labels = [fl['label'] for fl in deduplicate_floor_labels(floor_labels)]

    return jsonify(
        filename=f.filename,
        floors=floors,
        floor_labels_found=unique_labels,
        grand_total=grand_total,
        total_dw_items=len(dw_items),
    )


@app.route('/uploads/<filename>')
def serve_upload(filename):
    return send_file(os.path.join(app.config['UPLOAD_FOLDER'], filename))


# ---------------------------------------------------------------------------
# Export Excel
# ---------------------------------------------------------------------------

@app.route('/export', methods=['POST'])
def export_excel():
    data = request.json
    if not data:
        return jsonify(error='No data'), 400

    project_name = data.get('projectName', '门窗统计表')
    floors = data.get('floors', [])

    wb = openpyxl.Workbook()
    thin = Side(style='thin')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    header_font = Font(name='微软雅黑', size=11, bold=True)
    cell_font = Font(name='微软雅黑', size=10)
    title_font = Font(name='微软雅黑', size=14, bold=True)
    header_fill = PatternFill(start_color='D9E2F3', end_color='D9E2F3', fill_type='solid')
    center = Alignment(horizontal='center', vertical='center', wrap_text=True)

    floor_names = []
    for fi, floor in enumerate(floors):
        fname = floor.get('name', str(fi + 1))
        floor_names.append(fname)
        ws = wb.create_sheet(title=fname)
        codes_map = floor.get('data', {})

        row = 1
        for code in sorted(codes_map.keys()):
            ws.cell(row=row, column=1, value=code).font = cell_font
            ws.cell(row=row, column=2, value=codes_map[code]).font = cell_font
            ws.cell(row=row, column=1).border = border
            ws.cell(row=row, column=2).border = border
            row += 1

        ws.cell(row=row, column=3, value=f'=SUM(B1:B{max(row - 1, 1)})').font = cell_font
        ws.column_dimensions['A'].width = 22
        ws.column_dimensions['B'].width = 10

    ws_sum = wb.create_sheet(title='总表')
    wb.move_sheet('总表', offset=-len(floors))
    wb.active = wb.sheetnames.index('总表')

    all_codes = {}
    for floor in floors:
        for code, cnt in floor.get('data', {}).items():
            if code and code not in all_codes:
                cat = classify_code(code)
                opening, frame = parse_dimensions(code)
                otype = parse_opening_type(code)
                all_codes[code] = {
                    'category': cat, 'opening_size': opening,
                    'frame_size': frame, 'opening_type': otype,
                }

    def cat_sort_key(code):
        cat = all_codes[code]['category']
        try: idx = CATEGORY_ORDER.index(cat)
        except ValueError: idx = len(CATEGORY_ORDER)
        return (idx, code)

    sorted_codes = sorted(all_codes.keys(), key=cat_sort_key)
    num_floors = len(floors)
    floor_col_start = 6

    ws_sum.merge_cells(start_row=1, start_column=1,
                       end_row=1, end_column=floor_col_start + num_floors + 1)
    title_cell = ws_sum.cell(row=1, column=1, value=project_name)
    title_cell.font = title_font; title_cell.alignment = center

    headers = ['类别', '门窗编号', '洞口尺寸', '框尺寸', '开启形式']
    for ci, h in enumerate(headers, 1):
        c = ws_sum.cell(row=2, column=ci, value=h)
        c.font = header_font; c.fill = header_fill; c.alignment = center; c.border = border

    for fi, fname in enumerate(floor_names):
        c = ws_sum.cell(row=2, column=floor_col_start + fi, value=fname)
        c.font = header_font; c.fill = header_fill; c.alignment = center; c.border = border

    total_col = floor_col_start + num_floors
    c = ws_sum.cell(row=2, column=total_col, value='合计')
    c.font = header_font; c.fill = header_fill; c.alignment = center; c.border = border

    remark_col = total_col + 1
    c = ws_sum.cell(row=2, column=remark_col, value='备注')
    c.font = header_font; c.fill = header_fill; c.alignment = center; c.border = border

    row = 3
    prev_cat = None
    cat_start_row = row
    for code in sorted_codes:
        info = all_codes[code]
        cat = info['category']
        if cat != prev_cat:
            if prev_cat is not None and cat_start_row < row and row - cat_start_row > 1:
                ws_sum.merge_cells(start_row=cat_start_row, start_column=1,
                                   end_row=row - 1, end_column=1)
            cat_start_row = row
            prev_cat = cat

        for ci, val in enumerate([cat, code, info['opening_size'], info['frame_size'], info['opening_type']], 1):
            c = ws_sum.cell(row=row, column=ci, value=val)
            c.font = cell_font; c.alignment = center; c.border = border

        for fi in range(num_floors):
            col = floor_col_start + fi
            # IFERROR: no match on a floor sheet -> 0 instead of #N/A
            c = ws_sum.cell(row=row, column=col,
                            value=(
                                f"=IFERROR(VLOOKUP(B{row},'{floor_names[fi]}'!$A:$B,2,FALSE),0)"
                            ))
            c.font = cell_font; c.alignment = center; c.border = border

        tc, te = floor_col_start, floor_col_start + num_floors - 1
        c = ws_sum.cell(row=row, column=total_col,
                        value=f'=SUM({get_column_letter(tc)}{row}:{get_column_letter(te)}{row})')
        c.font = cell_font; c.alignment = center; c.border = border

        ws_sum.cell(row=row, column=remark_col).font = cell_font
        ws_sum.cell(row=row, column=remark_col).border = border
        row += 1

    if prev_cat is not None and cat_start_row < row and row - cat_start_row > 1:
        ws_sum.merge_cells(start_row=cat_start_row, start_column=1,
                           end_row=row - 1, end_column=1)

    for fi in range(num_floors):
        col = floor_col_start + fi
        rng = f'{get_column_letter(col)}3:{get_column_letter(col)}{row - 1}'
        c = ws_sum.cell(row=row, column=col, value=f'=SUM({rng})')
        c.font = header_font; c.alignment = center; c.border = border

    rng = f'{get_column_letter(total_col)}3:{get_column_letter(total_col)}{row - 1}'
    c = ws_sum.cell(row=row, column=total_col, value=f'=SUM({rng})')
    c.font = header_font; c.alignment = center; c.border = border

    ws_sum.column_dimensions['A'].width = 20
    ws_sum.column_dimensions['B'].width = 22
    ws_sum.column_dimensions['C'].width = 14
    ws_sum.column_dimensions['D'].width = 14
    ws_sum.column_dimensions['E'].width = 12
    for i in range(num_floors + 2):
        ws_sum.column_dimensions[get_column_letter(floor_col_start + i)].width = 10

    if 'Sheet' in wb.sheetnames:
        del wb['Sheet']

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    return send_file(
        buf,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f'{project_name}.xlsx',
    )


if __name__ == '__main__':
    port = int(os.environ.get('PORT', '5001'))
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    app.run(debug=debug, host='0.0.0.0', port=port)
