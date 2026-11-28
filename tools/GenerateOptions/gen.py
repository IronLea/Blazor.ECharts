# -*- coding: utf-8 -*-
"""依据 ECharts 官方文档的选项数据，生成 Blazor.ECharts 选项模型中缺失的部分（Blazor.ECharts/Options/Generated）。

用法：python gen.py [<Blazor.ECharts 项目目录>] [--doc-dir DIR] [--work-dir DIR]
  项目目录：默认是仓库里的 Blazor.ECharts。读取其中的手写类型（Options/Generated 除外），写入 Options/Generated，
            给被扩展的类型加上 partial，给缺少文档取值的枚举补成员。重复运行，结果不变。
  --doc-dir：文档数据的缓存目录，默认是本脚本旁的 doc-data。首次运行时从 echarts.apache.org 下载，约 55 个文件、28 MB。
  --work-dir：诊断信息 diag.txt 和清单 manifest.json 的输出目录，默认是系统临时目录下的 echarts-generate。
"""
import argparse, json, os, re, sys, io, collections, html, tempfile, time, urllib.error, urllib.request

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import csmodel, model2

DOC_INDEX = 'https://echarts.apache.org/zh/documents/option-parts/option.json'
DOC_URL = "https://echarts.apache.org/zh/option.html#"
OPT_NS = 'Blazor.ECharts.Options'
SERIES_NS = OPT_NS + '.Series'
ENUM_NS = OPT_NS + '.Enum'
CRLF = '\r\n'
BOM = b'\xef\xbb\xbf'


def parse_args():
    ap = argparse.ArgumentParser(description='依据 ECharts 文档的选项数据，生成选项模型中缺失的部分')
    ap.add_argument('lib', nargs='?', default=os.path.normpath(os.path.join(TOOLS, '..', '..', 'Blazor.ECharts')),
                    help='Blazor.ECharts 项目目录（默认：仓库里的 Blazor.ECharts）')
    ap.add_argument('--doc-dir', default=os.path.join(TOOLS, 'doc-data'), help='文档数据的缓存目录')
    ap.add_argument('--work-dir', default=None, help='diag.txt 和 manifest.json 的输出目录')
    return ap.parse_args()


def download(url, path):
    """下载一个文件，校验是 JSON 后再缓存。文档站偶尔很慢或者断开，超时后重试。"""
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=90) as response:
                data = response.read()
            break
        except urllib.error.HTTPError:
            raise                                    # 404 之类不是网络问题，交给调用方处理
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt == 3:
                raise
            print('  第 %d 次下载失败，重试：%s' % (attempt, url), file=sys.stderr, flush=True)
            time.sleep(3 * attempt)
    json.loads(data.decode('utf-8'))                 # validate before caching
    open(path, 'wb').write(data)


def ensure_doc(doc_dir):
    """返回顶层 option.json 的内容；缺的文件从文档站下载。"""
    parts_dir = os.path.join(doc_dir, 'parts')
    os.makedirs(parts_dir, exist_ok=True)
    top_path = os.path.join(doc_dir, 'option.json')
    if not os.path.exists(top_path):
        download(DOC_INDEX, top_path)
    with open(top_path, encoding='utf-8') as fh:
        top = json.load(fh)
    # 标量配置项（color、animation 这类）没有分片文件，文档站返回 404；把名单记下来，以后不再请求
    without_part_path = os.path.join(doc_dir, 'without-part.json')
    without_part = set()
    if os.path.exists(without_part_path):
        without_part = set(json.load(open(without_part_path, encoding='utf-8')))
    missing = [key for key in top
               if key not in without_part and not os.path.exists(os.path.join(parts_dir, 'option.%s.json' % key))]
    for index, key in enumerate(missing, 1):
        print('下载 option.%s.json（第 %d 个，共 %d 个）' % (key, index, len(missing)), file=sys.stderr, flush=True)
        try:
            download(DOC_INDEX.replace('option.json', 'option.%s.json' % key),
                     os.path.join(parts_dir, 'option.%s.json' % key))
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            without_part.add(key)
    if without_part:
        with open(without_part_path, 'w', encoding='utf-8') as fh:
            json.dump(sorted(without_part), fh)
    return top


args = parse_args()
BASE_LIB = OUT_LIB = os.path.abspath(args.lib)
WORK = args.work_dir or os.path.join(tempfile.gettempdir(), 'echarts-generate')
os.makedirs(WORK, exist_ok=True)
DIAG, MANIFEST = os.path.join(WORK, 'diag.txt'), os.path.join(WORK, 'manifest.json')
PARTS = os.path.join(args.doc_dir, 'parts')

diag = io.open(DIAG, 'w', encoding='utf-8')


def log(*a):
    diag.write(' '.join(str(x) for x in a) + '\n')


# ============================================================================= doc tree
class Node:
    __slots__ = ('name', 'entry', 'children')

    def __init__(self, name, entry=None):
        self.name, self.entry, self.children = name, entry, collections.OrderedDict()

    def ui(self):
        return (self.entry or {}).get('uiControl') or {}

    def raw(self):
        return (self.entry or {}).get('desc') or ''

    def real_kids(self):
        return [c for c in self.children.values() if not c.name.startswith('<') and not c.name.isdigit()]


def build_tree(entries):
    root = Node('')
    for p, e in entries.items():
        cur = root
        for s in p.split('.'):
            if s not in cur.children:
                cur.children[s] = Node(s)
            cur = cur.children[s]
        cur.entry = e
    return root


# ============================================================================= text
def plain(h):
    """HTML -> plain text; <code class="codespan"> spans are kept as \\x01..\\x02 tokens."""
    if not h:
        return ''
    s = re.sub(r'<div\s+class="doc-partial-version"\s*>([\s\S]*?)</div>',
               lambda m: '（' + ' '.join(re.sub(r'<[^>]+>', '', m.group(1)).split()) + '）', h)
    s = re.sub(r'<(pre|iframe)[^>]*>[\s\S]*?</\1>', '', s)
    s = re.sub(r'<img[^>]*>', '', s)
    s = re.sub(r'<code\s+class="codespan"\s*>([\s\S]*?)</code>', lambda m: '\x01' + m.group(1) + '\x02', s)
    s = re.sub(r'</li>|<br\s*/?>', '；', s)
    s = re.sub(r'<[^>]+>', ' ', s)
    return ' '.join(html.unescape(s).split())


def xml_text(s):
    out = []
    for i, part in enumerate(re.split('\x01([\s\S]*?)\x02', s)):
        esc = part.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        out.append('<c>' + esc + '</c>' if i % 2 else esc)
    return ''.join(out)


def clip(s, soft=380, hard=560):
    if len(s) <= hard:
        return s
    cut = s.find('。', soft)
    if cut < 0 or cut > hard:
        cut = hard
    return s[:cut + 1].rstrip() + '……'


def wrap(s, width):
    lines, cur = [], ''
    for word in s.split(' '):
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = (cur + ' ' + word).strip()
    if cur:
        lines.append(cur)
    return lines


def pascal(name):
    return ''.join(p[:1].upper() + p[1:] for p in re.split(r'[^0-9A-Za-z]+', name.lstrip('$')) if p)


def singular(name):
    if name.endswith('ies') and len(name) > 3:
        return name[:-3] + 'y'
    if name.endswith('s') and not name.endswith(('ss', 'us', 'is', 'as')) and len(name) > 3:
        return name[:-1]
    return name


IDENT = re.compile(r'^[A-Za-z][A-Za-z0-9]*$')
NOT_ENUM = {'true', 'false', 'null'}


# ============================================================================= plan
model = model2.Model(BASE_LIB)
used_names = set(model.simple.keys())


class Prop:
    def __init__(self, cname, json, kind, target, anchor, desc, values=None, alias=None):
        self.cname, self.json, self.kind, self.target = cname, json, kind, target
        self.anchor, self.desc, self.values, self.alias = anchor, desc, values or [], alias
        self.depth = 0

    def cs(self):
        simple = self.target.rsplit('.', 1)[-1] if self.target else ''
        simple = {'String': 'string', 'Object': 'object'}.get(simple, simple)
        return {'bool': 'bool?', 'int': 'int?', 'double': 'double?', 'string': 'string', 'object': 'object', 'strlist': 'string[]',
                'enum': simple + '?', 'class': simple, 'list': 'List<%s>' % simple, 'jfunc': 'JFunc',
                'dict': 'Dictionary<string, %s>' % simple}[self.kind]


class ClassSpec:
    def __init__(self, full, base=None, ctor_type=None, root='Shared', desc='', anchor=''):
        self.full, self.base, self.ctor_type, self.root = full, base, ctor_type, root
        self.ns, self.name = full.rsplit('.', 1)
        self.props = collections.OrderedDict()
        self.desc, self.anchor = desc, anchor


new_classes = collections.OrderedDict()      # full -> ClassSpec
additions = collections.OrderedDict()        # existing full -> OrderedDict(cname -> Prop)
new_enums = collections.OrderedDict()        # simple -> [values]
enum_extend = collections.OrderedDict()      # existing simple -> OrderedDict(value -> member)
manifest = []
skipped = []
warnings = []
CUR = {}


def ns_of(full):
    return new_classes[full].ns if full in new_classes else model.types[full]['ns']


def chain_any(full):
    out, cur, guard = [], full, 0
    while cur and guard < 12:
        out.append(cur)
        guard += 1
        if cur in new_classes:
            cur = new_classes[cur].base
        elif cur in model.types:
            cur = next((r['full'] for b in model.types[cur]['bases']
                        for r in [model.resolve(b, model.types[cur]['ns'])] if r['kind'] == 'class' and r['full'] != cur), None)
        else:
            cur = None
    return out


def find_prop_any(full, json_name):
    for c in chain_any(full):
        if c in new_classes:
            for p in new_classes[c].props.values():
                if p.json == json_name:
                    return c, p
        else:
            for p in additions.get(c, {}).values():
                if p.json == json_name:
                    return c, p
            hit = model.find_prop(c, json_name)
            if hit:
                return hit[0], hit[2]
    return None


def member_names(full):
    names = set()
    for c in chain_any(full):
        if c in new_classes:
            names.update(p.cname.lower() for p in new_classes[c].props.values())
        else:
            names.update(n.lower() for n in model.types[c]['props'].keys())
            names.update(p.cname.lower() for p in additions.get(c, {}).values())
    return names


def unique_name(prefix, base):
    cand = prefix + pascal(base)
    if cand not in used_names:
        return cand
    for suf in ('Option', 'Config', 'Style', 'Info', '2', '3', '4'):
        if cand + suf not in used_names:
            return cand + suf
    raise RuntimeError(cand)


def ensure_class(prefix, base, ns, root, desc='', anchor=''):
    """Get or create the helper class <prefix><Base>; stable for a given (prefix, base)."""
    key = (prefix, base.lower())
    cache = CUR.setdefault('class_cache', {})
    if key in cache:
        return cache[key]
    name = unique_name(prefix, base)
    full = ns + '.' + name
    used_names.add(name)
    new_classes[full] = ClassSpec(full, root=root, desc=desc, anchor=anchor)
    cache[key] = full
    return full


def add_prop(owner_full, node, opath, kind, target=None, values=None, ctx=None, chain=None):
    ctx = ctx or CUR['ctx']
    json = node.name
    cname = pascal(json)
    if cname.lower() in member_names(owner_full):
        warnings.append(('member-name-collision', owner_full, cname))
        return None
    alias = json if (json.startswith('$') or csmodel.camel(cname) != json) else None
    chain = chain if chain is not None else opath
    anchor = '.'.join([x for x in [ctx['anchor_prefix']] + list(chain) if x])
    prop = Prop(cname, json, kind, target, anchor, plain(node.raw()), values, alias)
    prop.depth = len(chain)
    prop.opath = list(opath)
    (new_classes[owner_full].props if owner_full in new_classes else additions.setdefault(owner_full, collections.OrderedDict()))[cname] = prop
    manifest.append(dict(owner=owner_full, prop=cname, json=json, opath=list(opath), kind=kind, target=target, anchor=anchor, values=values or [], ui=node.ui().get('type'), desc=plain(node.raw())[:230]))
    return prop


# ============================================================================= enums
def enum_members(simple):
    if simple in new_enums:
        return list(new_enums[simple])
    full = ENUM_NS + '.' + simple
    if full in model.types:
        return [csmodel.camel(m) for m in model.types[full]['enums']] + list(enum_extend.get(simple, {}).keys())
    return None


def use_enum(simple, values=(), extend=False):
    if enum_members(simple) is None:
        raise RuntimeError('unknown enum ' + simple)
    if extend:
        for v in values:
            if v not in enum_members(simple):
                enum_extend.setdefault(simple, collections.OrderedDict())[v] = pascal(v)
    return ENUM_NS + '.' + simple


LABEL_POS = {'top', 'left', 'right', 'bottom', 'inside', 'insideLeft', 'insideRight', 'insideTop', 'insideBottom', 'insideTopLeft', 'insideTopRight',
             'insideBottomLeft', 'insideBottomRight', 'outside', 'inner', 'center'}
GENERIC_ENUM = {'type', 'position', 'layout', 'align', 'sort', 'trigger', 'mode', 'status', 'order', 'shape', 'symbol', 'color', 'cursor', 'cap', 'join',
                'origin', 'step', 'event', 'direction', 'repeat', 'size', 'value', 'name', 'text', 'show', 'easing', 'triggerOn', 'roam', 'map', 'target',
                'source', 'link', 'fill', 'stroke', 'icon', 'data', 'animation', 'nodeClick'}
ENUM_BY_OPTIONS = {   # curated names, keyed by the documented value list
    'series,data': 'ColorBy', 'data,box': 'CoordinateSystemUsage', 'butt,round,square': 'LineCap', 'bevel,round,miter': 'LineJoin',
    'selfRect,global': 'RoamTrigger', 'justify,left,right': 'NodeAlign', 'index,value,id': 'ColorMappingBy',
    'samesign,all,positive,negative': 'StackStrategy', 'png,jpg': 'ImageType', 'split,clone': 'DivideShape',
    'container,coordinate': 'RelativeTo', 'column,row': 'SeriesLayoutBy', 'none,circular': 'InitLayout', 'x,y,none': 'SmoothMonotone',
    'left,right,top,bottom': 'VisualMapTextPosition', 'stroke,fill': 'RippleBrushType', 'show,hide': 'AxisPointerStatus',
    'start,end': 'Location', 'sum,average,max,min': 'MapValueCalculation',
    'linear,quadraticIn,quadraticOut,quadraticInOut,cubicIn,cubicOut,cubicInOut,quarticIn,quarticOut,quarticInOut,quinticIn,quinticOut,quinticInOut,'
    'sinusoidalIn,sinusoidalOut,sinusoidalInOut,exponentialIn,exponentialOut,exponentialInOut,circularIn,circularOut,circularInOut,elasticIn,'
    'elasticOut,elasticInOut,backIn,backOut,backInOut,bounceIn,bounceOut,bounceInOut': 'AnimationEasing',
}
enum_by_set = {}
enum_by_key = {}


def enum_roundtrip_ok(values):
    """True when every value survives member name -> camelCase unchanged ('selfRect' yes; 'LR' becomes "lr", no)."""
    return all(IDENT.match(v) and v not in NOT_ENUM and csmodel.camel(pascal(v)) == v for v in values)


def leading_capitals(values):
    """Identifiers whose only problem is the round trip ('LR', 'EN', 'ZH')."""
    return (all(IDENT.match(v) and v not in NOT_ENUM for v in values)
            and any(csmodel.camel(pascal(v)) != v for v in values))


def enum_for(values, name, prefix, label_like):
    vals = [v for v in values if IDENT.match(v) and v not in NOT_ENUM]
    if len(vals) < 2 or len(vals) != len(values) or not enum_roundtrip_ok(vals):
        return None
    if name == 'coordinateSystem':
        return use_enum('CoordinateSystem', vals, extend=True)
    if name == 'sampling':
        return use_enum('Sampling', vals, extend=True)
    if name == 'position' and label_like and set(vals) <= LABEL_POS:
        return use_enum('LabelPosition', vals, extend=True)
    key = frozenset(vals)
    if key in enum_by_set:
        return ENUM_NS + '.' + enum_by_set[key]
    curated = ENUM_BY_OPTIONS.get(','.join(values))
    if curated and ENUM_NS + '.' + curated in model.types:
        enum_by_set[key] = curated                 # a curated reference to an enum that already exists
        return use_enum(curated)
    if curated is None:          # otherwise an existing enum that already contains all documented values (smallest surplus first)
        have, best, best_size = set(vals), None, None
        for simple in sorted(n for n in model.simple if ENUM_NS + '.' + n in model.types):
            members = set(enum_members(simple))
            if have <= members and (best_size is None or len(members) < best_size):
                best, best_size = simple, len(members)
        if best is not None and best_size - len(have) <= 2:
            enum_by_set[key] = best
            return ENUM_NS + '.' + best
    kkey = (prefix, name.lower())
    cand = curated or enum_by_key.get(kkey)
    if cand is None:
        cand = pascal(name) if name not in GENERIC_ENUM else prefix + pascal(name)
    if cand in used_names and cand not in new_enums:
        cand = unique_name(prefix, name)
    for v in vals:
        if v not in new_enums.setdefault(cand, []):
            new_enums[cand].append(v)
    used_names.add(cand)
    enum_by_set[key] = cand
    enum_by_key[kkey] = cand
    return ENUM_NS + '.' + cand


# ============================================================================= mapping tables
def find_in_options(simple):
    cands = [c for c in model.simple.get(simple, []) if c.startswith(OPT_NS + '.')]
    return min(cands, key=len) if cands else None


SHARED = {   # option name -> class used for it wherever it is documented
    'label': 'Label', 'endLabel': 'Label', 'upperLabel': 'Label', 'edgeLabel': 'Label',
    'itemStyle': 'ItemStyle', 'lineStyle': 'LineStyle', 'areaStyle': 'AreaStyle',
    'textStyle': 'TextStyle', 'subtextStyle': 'TextStyle', 'pageTextStyle': 'TextStyle',
    'emphasis': 'Emphasis', 'blur': 'Emphasis', 'select': 'Emphasis', 'selectorLabel': 'SelectorLabel',
    'tooltip': 'Tooltip', 'labelLine': 'LabelLine', 'labelLayout': 'LabelLayout', 'encode': 'Encode',
    'markPoint': 'MarkPoint', 'markLine': 'MarkLine', 'markArea': 'MarkArea',
    'axisLabel': 'AxisLabel', 'axisLine': 'AxisLine', 'axisTick': 'AxisTick', 'splitLine': 'SplitLine', 'splitArea': 'SplitArea',
    'nameTextStyle': 'NameTextStyle', 'dataBackground': 'DataBackground', 'selectedDataBackground': 'DataBackground',
    'leaves': 'Leaves', 'force': 'GraphForce', 'scaleLimit': 'ScaleLimit', 'outOfRange': 'OutOfRange', 'effect': 'Effect', 'detail': 'Detail',
    'shadowStyle': 'AreaStyle', 'crossStyle': 'LineStyle', 'parallelAxisDefault': 'ParallelAxis', 'axisPointer': 'AxisPointer',
    'iconStyle': 'ItemStyle', 'moveHandleStyle': 'ItemStyle', 'brushStyle': 'ItemStyle', 'indicatorStyle': 'ItemStyle',
    'backgroundStyle': 'ItemStyle', 'windowStyle': 'ItemStyle', 'emptyCircleStyle': 'ItemStyle', 'dividerLineStyle': 'LineStyle',
    'minorTick': 'MinorTick', 'minorSplitLine': 'MinorSplitLine', 'nameTruncate': 'NameTruncate', 'universalTransition': 'UniversalTransition',
    'decal': 'Decal', 'inRange': 'InRange', 'stateAnimation': 'StateAnimation', 'handleStyle': 'HandleStyle',
    'handleLabel': 'DataZoomHandleLabel', 'controller': 'VisualMapController',
    'enterAnimation': 'GraphicAnimation', 'updateAnimation': 'GraphicAnimation', 'leaveAnimation': 'GraphicAnimation',
    'textConfig': 'GraphicTextConfig', 'handle': 'AxisPointerHandle', 'circular': 'GraphCircular', 'rippleEffect': 'RippleEffect',
    'inBrush': 'InRange', 'outOfBrush': 'OutOfRange',
}
SHARED_NS = {s: find_in_options(s).rsplit('.', 1)[0] for s in SHARED.values() if find_in_options(s)}
BASE_SERIES = find_in_options('SeriesBase')
ARRAY_NAMES = {'regions', 'levels', 'categories', 'links', 'nodes', 'edges', 'breaks', 'keyframeAnimation', 'pieces'}
OPAQUE = {'renderItem', 'transform-filter', 'transform-sort', 'transform-xxx:xxx'}
JFUNC_OPAQUE = {'renderItem'}     # of those, the ones that are callback options: emitted as JFunc, children (the function API) are not options
NAME_PREFIX = {'xAxis': 'Axis', 'yAxis': 'Axis', 'radiusAxis': 'Axis', 'angleAxis': 'Axis', 'singleAxis': 'Axis', 'parallelAxis': 'Axis'}
LEAF_KIND = {   # options documented without a control type: decided by reading every description (see leaf_review.txt)
    'richInheritPlainLabel': 'bool', 'symbolKeepAspect': 'bool', 'showAbove': 'bool', 'roundCap': 'bool', 'clip': 'bool', 'valueAnimation': 'bool',
    'ignoreForceLayout': 'bool', 'loop': 'bool', 'roundTrip': 'bool', 'large': 'bool', 'showLegendSymbol': 'bool', 'silent': 'bool', 'ignore': 'bool',
    'invisible': 'bool', 'clockwise': 'bool', 'isExpanded': 'bool', 'show': 'bool', 'expandOnClick': 'bool', 'transformable': 'bool',
    'removeOnClick': 'bool', 'brushSelect': 'bool', 'hoverLink': 'bool', 'jitterOverlap': 'bool', 'unboundedRange': 'bool', 'selected': 'bool',
    'diffChildrenByName': 'bool', 'inside': 'bool', 'local': 'bool', 'enabled': 'bool', 'triggerLineEvent': 'bool', 'realtimeSort': 'bool',
    'progressive': 'int', 'progressiveThreshold': 'int', 'z': 'int', 'zlevel': 'int', 'z2': 'int', 'animationThreshold': 'int', 'precision': 'int',
    'largeThreshold': 'int', 'maxCount': 'int', 'zigzagZ': 'int', 'dim': 'int', 'visualDimension': 'int',
    'textMargin': 'double', 'minMargin': 'double', 'maxTileWidth': 'double', 'maxTileHeight': 'double', 'dx': 'double', 'dy': 'double', 'rotate': 'double',
    'pointSize': 'double', 'blurSize': 'double', 'minOpacity': 'double', 'maxOpacity': 'double', 'aspectScale': 'double', 'minTurnAngle': 'double',
    'maxSurfaceAngle': 'double', 'period': 'double', 'scaleX': 'double', 'scaleY': 'double', 'originX': 'double', 'originY': 'double', 'duration': 'double',
    'lineWidth': 'double', 'lineDashOffset': 'double', 'miterLimit': 'double', 'shadowBlur': 'double', 'shadowOffsetX': 'double', 'shadowOffsetY': 'double',
    'cx': 'double', 'cy': 'double', 'percent': 'double', 'x1': 'double', 'y1': 'double', 'x2': 'double', 'y2': 'double', 'cpx1': 'double', 'cpy1': 'double',
    'cpx2': 'double', 'cpy2': 'double', 'inactiveWidth': 'double', 'margin': 'double', 'borderWidth': 'double', 'maxWidth': 'double', 'jitterMargin': 'double',
    'zigzagAmplitude': 'double', 'zigzagMinSpan': 'double', 'zigzagMaxSpan': 'double', 'minAspectRatio': 'double', 'minWidth': 'double', 'maxHeight': 'double',
    'startAngle': 'double', 'endAngle': 'double', 'zoom': 'double', 'barMinHeight': 'double',
    'id': 'string', 'name': 'string', 'text': 'string', 'map': 'string', 'title': 'string', 'description': 'string', 'withTitle': 'string',
    'withoutTitle': 'string', 'withName': 'string', 'withoutName': 'string', 'prefix': 'string', 'allData': 'string', 'partialData': 'string',
    'font': 'string', 'drillDownIcon': 'string', 'nameProperty': 'string', 'itemSymbol': 'string', 'lang': 'strlist',
    'orient': ('enum', 'Orient'), 'filterMode': ('enum', 'FilterMode'), 'textAlign': ('enum', 'Align2'), 'textVerticalAlign': ('enum', 'VerticalAlign'),
    'seriesLayoutBy': ('enum', ['column', 'row']), 'relativeTo': ('enum', ['container', 'coordinate']), 'initLayout': ('enum', ['none', 'circular']),
    'smoothMonotone': ('enum', ['x', 'y', 'none']), 'textPosition': ('enum', ['left', 'right', 'top', 'bottom']),
    'lineCap': ('enum', ['butt', 'round', 'square']), 'lineJoin': ('enum', ['bevel', 'round', 'miter']),
}
EASINGS = ['linear', 'quadraticIn', 'quadraticOut', 'quadraticInOut', 'cubicIn', 'cubicOut', 'cubicInOut', 'quarticIn', 'quarticOut', 'quarticInOut',
           'quinticIn', 'quinticOut', 'quinticInOut', 'sinusoidalIn', 'sinusoidalOut', 'sinusoidalInOut', 'exponentialIn', 'exponentialOut',
           'exponentialInOut', 'circularIn', 'circularOut', 'circularInOut', 'elasticIn', 'elasticOut', 'elasticInOut', 'backIn', 'backOut', 'backInOut',
           'bounceIn', 'bounceOut', 'bounceInOut']
LEAF_KIND['easing'] = ('enum', EASINGS)
LEAF_KIND['position'] = ('enum', 'LabelPosition')      # only graphic textConfig reaches the leaf rules; all of its values are label positions
VISUAL_CHANNELS = ['symbol', 'symbolSize', 'color', 'colorAlpha', 'colorSaturation', 'colorHue', 'colorLightness', 'opacity']
EXTRA_PROPS = {   # class -> options the documentation describes in prose only (no child keys)
    'InRange': VISUAL_CHANNELS, 'OutOfRange': VISUAL_CHANNELS,
}
COMPONENTS = {
    'title': 'Title', 'legend': 'Legend', 'grid': 'Grid', 'xAxis': 'XAxis', 'yAxis': 'YAxis', 'polar': 'Polar', 'radiusAxis': 'RadiusAxis',
    'angleAxis': 'AngleAxis', 'radar': 'Radar', 'dataZoom-inside': 'DataZoomInside', 'dataZoom-slider': 'DataZoomSlider',
    'visualMap-piecewise': 'VisualMapPiecewise', 'tooltip': 'Tooltip', 'axisPointer': 'AxisPointer', 'toolbox': 'Toolbox', 'brush': 'Brush',
    'timeline': 'Timeline', 'dataset': 'DataSet', 'textStyle': 'TextStyle',
    'geo': 'Geo', 'parallel': 'Parallel', 'parallelAxis': 'ParallelAxis', 'singleAxis': 'SingleAxis', 'calendar': 'Calendar', 'aria': 'Aria',
    'matrix': 'Matrix', 'thumbnail': 'Thumbnail', 'visualMap-continuous': 'VisualMapContinuous', 'stateAnimation': 'StateAnimation', 'media': 'Media',
}
TYPED_DATA = {   # owner class simple name -> meaning of a documented `data` node there (elsewhere data stays `object`)
    'AriaLabel': 'class', 'MatrixX': 'list', 'MatrixY': 'list', 'MatrixBody': 'list', 'MatrixCorner': 'list',
}
LEAF_OVERRIDE = {('EChartsOption', 'richInheritPlainLabel'): ('bool', None), ('Aria', 'decal.decals'): ('object', None),
                 ('VisualMapContinuous', 'text'): ('strlist', None)}      # 两端的文本，如 ['High', 'Low']
LI = re.compile(r'<li>\s*(?:<p>)?\s*<code\s+class="codespan"\s*>&#39;(.*?)&#39;</code>')


def shared_full(simple):
    for f in new_classes:
        if f.rsplit('.', 1)[1] == simple:
            return f
    if simple in SHARED_NS:
        return SHARED_NS[simple] + '.' + simple
    return ensure_class('', simple, OPT_NS, 'Shared')


AXIS_COMPS = {'xAxis', 'yAxis', 'radiusAxis', 'angleAxis', 'singleAxis', 'parallelAxis'}


def forced_object(ctx, chain, name):
    """Options whose documented control type is number/boolean but that also take arrays, 'auto', callbacks..."""
    comp, rel = ctx['comp'], '.'.join(chain)
    return ((comp in AXIS_COMPS and name in ('min', 'max', 'boundaryGap'))
            or (comp, rel) in {('calendar', 'cellSize'), ('series-graph', 'force.edgeLength')}
            or (comp.startswith('series-') and rel.split('.')[0] in ('markPoint', 'markLine', 'markArea')
                and name in ('symbolSize', 'symbolRotate', 'animationDuration', 'animationDurationUpdate'))
            or name == 'smooth' or rel.endswith('emphasis.scale'))


def infer(node, owner_full, chain, ctx):
    name, ui = node.name, node.ui()
    t = ui.get('type')
    owner_simple = owner_full.rsplit('.', 1)[1]
    prefix = NAME_PREFIX.get(ctx['comp'], owner_simple) if owner_full == ctx['root_full'] else owner_simple
    label_like = owner_simple in ('Label', 'Emphasis', 'MarkLineDataLabel')
    enum_prefix = NAME_PREFIX.get(ctx['comp'], ctx['root'])      # enums are named after the component, not the nested type
    ov = LEAF_OVERRIDE.get((ctx['root'], '.'.join(chain)))
    if ov:
        return ov
    if t in ('boolean', 'number', 'angle'):
        # the control type says boolean/number although the description allows other forms (number_review.txt, bool_review.txt)
        if forced_object(ctx, chain, name) or (t != 'boolean' and re.search(r'回调函数|Function', plain(node.raw()))):
            return 'object', None
        if t == 'boolean':
            return 'bool', None
        if t == 'number':
            return ('int' if str(ui.get('step')) == '1' else 'double'), None
        return 'double', None
    if t in ('percent', 'percentvector', 'vector', 'color'):
        return 'object', None
    if t in ('icon', 'text', 'string'):
        return 'string', None
    if t == 'enum':
        if name.startswith('cursor') or name.endswith(('Index', 'Id')) or name == 'nameMap':
            return ('string' if name.startswith('cursor') else 'object'), None
        opts = str(ui.get('options', '')).split(',')
        full = enum_for(opts, name, enum_prefix, label_like)
        if full:
            return 'enum', full, opts
        return ('string', None, opts) if leading_capitals(opts) else ('object', None)
    kids = list(node.children.values())
    real = [c for c in kids if not c.name.startswith('<') and not c.name.isdigit()]
    if name == 'icon':
        return 'dict', 'System.String'                     # icons keyed by tool / mode name
    if kids and not real:
        return ('dict', OPT_NS + '.TextStyle') if name == 'rich' else ('dict', 'System.Object')
    if name == 'rich':
        return 'object', None
    if name in SHARED and not (ctx['root'] == 'Aria' and name in ('label', 'data', 'series')):
        return 'class', shared_full(SHARED[name])
    if real:
        base = singular(name) if name in ARRAY_NAMES else name
        cls = ensure_class(prefix, base, ns_of(owner_full), ctx['root'], plain(node.raw()), '.'.join([x for x in [ctx['anchor_prefix']] + chain if x]))
        return ('list' if name in ARRAY_NAMES else 'class'), cls
    # ---- leaf documented without a control type
    if owner_simple.endswith('Separator'):            # aria separators are template strings
        return 'string', None
    if name == 'cursor' or name.startswith('cursor'):   # a CSS cursor
        return 'string', None
    if name.endswith(('Index', 'Id')) or name in ('source', 'target', 'value'):
        return 'object', None
    spec = LEAF_KIND.get(name)
    if spec:
        if isinstance(spec, str):
            return spec, None
        if isinstance(spec[1], str):
            full = use_enum(spec[1])
            return 'enum', full, enum_members(spec[1])
        full = enum_for(spec[1], name, enum_prefix, label_like)
        return (('enum', full, spec[1]) if full else ('object', None))
    quoted = LI.findall(node.raw())
    if len(quoted) >= 2 and all(IDENT.match(v) and v not in NOT_ENUM for v in quoted):
        full = enum_for(quoted, name, enum_prefix, label_like)
        if full:
            return 'enum', full, quoted
        if leading_capitals(quoted):
            return 'string', None, quoted
    return 'object', None


def visit(node, owner_full, chain, ctx, opath=None):
    name = node.name
    opath = list(opath) if opath is not None else list(chain)
    rest = [None]
    if name in OPAQUE or name.isdigit():
        if name in JFUNC_OPAQUE and not find_prop_any(owner_full, name):
            # the documentation describes the function's arguments and return value under the option itself
            add_prop(owner_full, node, opath, 'jfunc', OPT_NS + '.JFunc', ctx=ctx, chain=chain)
            return
        skipped.append((name, owner_full.rsplit('.', 1)[1], ctx['anchor_prefix'] + '.' + '.'.join(chain)))
        return
    hit = find_prop_any(owner_full, name)
    if hit is None and name == 'data':
        how = TYPED_DATA.get(owner_full.rsplit('.', 1)[1])
        if how is None:
            # data items keep their own shapes: expose the option as `object`, do not model what is inside it
            skipped.append((name, owner_full.rsplit('.', 1)[1], ctx['anchor_prefix'] + '.' + '.'.join(chain)))
            add_prop(owner_full, node, opath, 'object', None, ctx=ctx, chain=chain)
            return
        simple = owner_full.rsplit('.', 1)[1]
        kind, target = (('list' if how == 'list' else 'class'),
                        ensure_class(simple, 'data', ns_of(owner_full), ctx['root'], plain(node.raw()), ctx['anchor_prefix'] + '.' + '.'.join(chain)))
    elif hit is None:
        kind, target, *rest = list(infer(node, owner_full, chain, ctx)) + [None]
    else:
        _, p = hit
        if isinstance(p, Prop):
            kind, target = p.kind, p.target
        else:
            r = model.resolve(p['type'], model.types[hit[0]]['ns'])
            kind = {'class': 'class', 'enum': 'enum'}.get(r['kind'], 'object')
            target = r.get('full')
            if r['kind'] == 'collection':
                r2 = model.resolve(r['elem'], model.types[hit[0]]['ns'])
                kind, target = ('list', r2['full']) if r2['kind'] == 'class' else ('object', None)
    if hit is None and add_prop(owner_full, node, opath, kind, target, values=rest[0], ctx=ctx, chain=chain) is None:
        return
    if node.real_kids() and kind in ('class', 'list'):
        for c in node.real_kids():
            visit(c, target, chain + [c.name], ctx, [c.name])        # path restarts inside the nested type


def run_component(component, entries, ns, root):
    full = ns + '.' + root
    ctx = dict(ns=ns, root=root, comp=component, root_full=full, anchor_prefix=component)
    CUR['ctx'] = ctx
    tree = build_tree(entries)
    for child in tree.children.values():
        visit(child, full, [child.name], ctx)


def top_desc(component):
    return plain((json_top.get(component) or {}).get('desc'))


# ============================================================================= run
json_top = ensure_doc(args.doc_dir)
parts = {c: json.load(open(os.path.join(PARTS, f'option.{c}.json'), encoding='utf-8'))
         for c in json_top if os.path.exists(os.path.join(PARTS, f'option.{c}.json'))}

SERIES_EXISTING = {'line': 'Line', 'bar': 'Bar', 'pie': 'Pie', 'scatter': 'Scatter', 'radar': 'Radar', 'tree': 'Tree', 'treemap': 'Treemap',
                   'sunburst': 'Sunburst', 'boxplot': 'Boxplot', 'candlestick': 'Candlestick', 'map': 'Map', 'lines': 'Lines', 'graph': 'Graph',
                   'sankey': 'Sankey', 'funnel': 'Funnel', 'gauge': 'Gauge'}
series_comps = sorted(c for c in parts if c.startswith('series-'))
series_full = {}
for c in series_comps:
    t = c[len('series-'):]
    root = SERIES_EXISTING.get(t) or pascal(t)
    ns, full = SERIES_NS + '.' + root, SERIES_NS + '.' + root + '.' + root
    series_full[c] = full
    if full not in model.types:
        used_names.add(root)
        new_classes[full] = ClassSpec(full, BASE_SERIES, ctor_type=t, root=root, desc=top_desc(c), anchor=c)
    run_component(c, parts[c], ns, root)

# common series options: documented for most series types and declared nowhere -> SeriesBase
by_name = collections.defaultdict(dict)
for c, full in series_full.items():
    for p in (list(new_classes[full].props.values()) if full in new_classes else []) + list(additions.get(full, {}).values()):
        if p.depth == 1:
            by_name[p.json][full] = p
moved = []
for name, owners in by_name.items():
    if len(owners) < 12 or len({(p.kind, p.target) for p in owners.values()}) != 1:
        continue
    if any(model.find_prop(f, name) for f in list(series_full.values()) + [BASE_SERIES] if f in model.types):
        continue
    p0 = next(iter(owners.values()))
    for full, p in owners.items():
        (new_classes[full].props if full in new_classes else additions[full]).pop(p.cname, None)
        if full in additions and not additions[full]:
            del additions[full]
    additions.setdefault(BASE_SERIES, collections.OrderedDict())[p0.cname] = p0
    for m in manifest:
        if m['owner'] in owners and m['json'] == name:
            m['owner'] = BASE_SERIES
    moved.append(name)
log('moved to SeriesBase (%d): %s' % (len(moved), sorted(moved)))

# graphic elements: common options on Graphic, shape per element type
GRAPHIC = ['group', 'image', 'text', 'rect', 'circle', 'ring', 'sector', 'arc', 'polygon', 'polyline', 'line', 'compoundPath', 'bezierCurve']
G_EXISTING = {'group': 'GraphicGroup', 'image': 'GraphicImage', 'circle': 'GraphicCircle'}
GRAPHIC_BASE = OPT_NS + '.Graphic'
element_fulls = []
for t in GRAPHIC:
    root = G_EXISTING.get(t, 'Graphic' + pascal(t))
    full = OPT_NS + '.' + root
    element_fulls.append(full)
    if full not in model.types:
        used_names.add(root)
        new_classes[full] = ClassSpec(full, GRAPHIC_BASE, ctor_type=t, root='Graphic',
                                      desc=plain((parts['graphic'].get('elements-' + t) or {}).get('desc')), anchor='graphic.elements-' + t)
for t, full in zip(GRAPHIC, element_fulls):
    pre = 'elements-' + t + '.'
    entries = collections.OrderedDict((p[len(pre):], e) for p, e in parts['graphic'].items() if p.startswith(pre))
    ctx = dict(ns=OPT_NS, root='Graphic', comp='graphic', root_full=GRAPHIC_BASE, anchor_prefix='graphic.elements-' + t)
    CUR['ctx'] = ctx
    for child in build_tree(entries).children.values():
        if child.name in ('shape', 'children', 'style'):
            visit(child, full, [child.name], ctx)
        elif find_prop_any(GRAPHIC_BASE, child.name) or not any(find_prop_any(f, child.name) for f in element_fulls):
            visit(child, GRAPHIC_BASE, [child.name], ctx)      # common option: one declaration on the base class
        else:
            visit(child, full, [child.name], ctx)              # an element class already declares it: never duplicate it on the base

# single components
for c, root in COMPONENTS.items():
    if c not in parts:
        continue
    full = OPT_NS + '.' + root
    if full not in model.types:
        if full in new_classes:            # created earlier through a shared mapping (parallelAxisDefault -> ParallelAxis)
            new_classes[full].root, new_classes[full].desc, new_classes[full].anchor = root, top_desc(c), c
        else:
            used_names.add(root)
            new_classes[full] = ClassSpec(full, root=root, desc=top_desc(c), anchor=c)
    run_component(c, parts[c], OPT_NS, root)

# top-level scalar options and the component slots on EChartsOption
opt_full = OPT_NS + '.EChartsOption'
ctx = dict(ns=OPT_NS, root='EChartsOption', comp='<option>', root_full=opt_full, anchor_prefix='')
CUR['ctx'] = ctx
for k, e in json_top.items():
    if k not in parts:
        visit(Node(k, e), opt_full, [k], ctx)
for key, kind in {'geo': 'list', 'parallel': 'list', 'parallelAxis': 'list', 'singleAxis': 'list', 'calendar': 'list', 'aria': 'class', 'matrix': 'list',
                  'thumbnail': 'class', 'stateAnimation': 'class', 'media': 'list'}.items():
    if not find_prop_any(opt_full, key):
        add_prop(opt_full, Node(key, json_top.get(key)), [key], kind, OPT_NS + '.' + COMPONENTS[key], ctx=ctx)

# existing enums that do not contain every value the documentation lists for the options using them (see enumcheck.txt)
ENUM_EXTRA = {
    'LabelPosition': ['auto', 'outside', 'left', 'bottom', 'insideTop', 'insideBottom', 'insideLeft', 'insideRight',
                      'insideTopLeft', 'insideTopRight', 'insideBottomLeft', 'insideBottomRight'],
    'SelectorPosition': ['auto'],
    'VerticalAlign': ['auto'],
}
for simple, vals in ENUM_EXTRA.items():
    use_enum(simple, vals, extend=True)

# options the documentation describes in prose only
for simple, names in EXTRA_PROPS.items():
    full = next((f for f in new_classes if f.rsplit('.', 1)[1] == simple), None) or find_in_options(simple)
    ctx = dict(ns=full.rsplit('.', 1)[0], root=simple, comp=simple, root_full=full, anchor_prefix='visualMap-continuous' if simple == 'InRange' else 'visualMap-piecewise')
    for n in names:
        if not find_prop_any(full, n):
            desc = '视觉映射的通道之一，可设置单一值，也可设置成视觉映射的范围（数组）。可选的通道有：<code class="codespan">symbol</code>、<code class="codespan">symbolSize</code>、<code class="codespan">color</code>、<code class="codespan">colorAlpha</code>、<code class="codespan">colorSaturation</code>、<code class="codespan">colorHue</code>、<code class="codespan">colorLightness</code>、<code class="codespan">opacity</code>。'
            add_prop(full, Node(n, {'desc': desc}), [n], 'object', None, ctx=ctx, chain=[simple == 'InRange' and 'inRange' or 'outOfRange', n])

# ============================================================================= emit
OUT_BASE = os.path.join(OUT_LIB, 'Options', 'Generated')
HEADER = ['// <auto-generated>',
          '//   本文件由脚本依据 ECharts 官方文档的选项数据生成，补全文档中有、而原有类型中缺失的配置项。',
          '//   文档：' + DOC_URL.rstrip('#'),
          '//   请勿手工修改；如需调整请修改生成脚本后重新生成。',
          '// </auto-generated>']
I2 = '        '


def summary_lines(I, desc, anchor, extra=''):
    L = [I + '/// <summary>']
    for line in wrap(xml_text(clip(desc)), 96) or ['']:
        if line:
            L.append(I + '/// ' + line)
    if extra:
        L.append(I + '/// ' + extra)
    if anchor:
        L.append(I + '/// <para>点击<see href="%s%s">此处</see>查看详细设置</para>' % (DOC_URL, anchor))
    L.append(I + '/// </summary>')
    return L


def render_type(ns, name, kind, props, partial=False, base=None, ctor_type=None, type_params='', desc='', anchor=''):
    I = '    '
    L = ['namespace ' + ns, '{']
    head = 'public ' + ('partial ' if partial else '') + kind + ' ' + name + type_params
    if base and not partial:
        head += ' : ' + base.rsplit('.', 1)[1]
    if not partial:
        L += summary_lines(I, desc or name, anchor)
    L.append(I + head)
    L.append(I + '{')
    if ctor_type:
        L += summary_lines(I2, '', '', '初始化 ' + name + '，<c>type</c> 为 <c>' + ctor_type + '</c>。')
        L.append(I2 + 'public %s() : base("%s") { }' % (name, ctor_type))
        L.append('')
    for p in props:
        L += summary_lines(I2, p.desc or p.json, p.anchor)
        if p.alias:
            L.append(I2 + '[JsonPropertyName("%s")]' % p.alias)
        L.append(I2 + 'public %s %s { get; set; }' % (p.cs(), p.cname))
        L.append('')
    while L and L[-1] == '':
        L.pop()
    L += [I + '}', '}']
    return L


def file_header(ns_file, props, extra=()):
    L = list(HEADER)
    need = {r for r in extra if not (r == ns_file or ns_file.startswith(r + '.'))}
    for p in props:
        if p.kind in ('class', 'list', 'dict', 'enum', 'jfunc') and p.target and not p.target.startswith('System.'):
            r = p.target.rsplit('.', 1)[0]
            if not (r == ns_file or ns_file.startswith(r + '.')):
                need.add(r)
    for u in sorted(need):
        L.append('using ' + u + ';')
    if any(p.kind in ('list', 'dict') for p in props):
        L.append('using System.Collections.Generic;')
    if any(p.alias for p in props):
        L.append('using System.Text.Json.Serialization;')
    L.append('')
    return L


def segs(ns):
    return [s for s in ns[len(OPT_NS):].strip('.').split('.') if s]


def write(path, L):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'wb').write(BOM + (CRLF.join(L) + CRLF).encode('utf-8'))


written = []
# remove what an earlier run generated, so that renamed types never leave stale files behind
if os.path.isdir(OUT_BASE):
    for dp, _, fs in os.walk(OUT_BASE):
        for f in fs:
            if f.endswith('.g.cs'):
                os.remove(os.path.join(dp, f))

for full, props in additions.items():
    if props:
        ns, name = full.rsplit('.', 1)
        L = file_header(ns, list(props.values()))
        L += render_type(ns, name, model.types[full]['kind'], list(props.values()), partial=True,
                         type_params='<T>' if name == 'EChartsOption' else '')
        path = os.path.join(OUT_BASE, *segs(ns), name + '.g.cs')
        write(path, L)
        written.append(path)

groups = collections.OrderedDict()
for full, spec in new_classes.items():
    groups.setdefault((spec.ns, spec.root), []).append(spec)
for (ns, root), specs in groups.items():
    props_all = [p for s in specs for p in s.props.values()]
    L = file_header(ns, props_all, extra=[s.base.rsplit('.', 1)[0] for s in specs if s.base])
    for s in specs:
        L += render_type(ns, s.name, 'record', list(s.props.values()), base=s.base, ctor_type=s.ctor_type, desc=s.desc, anchor=s.anchor) + ['']
    while L and L[-1] == '':
        L.pop()
    path = os.path.join(OUT_BASE, *segs(ns), root + '.Types.g.cs')
    write(path, L)
    written.append(path)

if new_enums:
    L = list(HEADER) + ['', 'namespace ' + ENUM_NS, '{']
    for name, values in new_enums.items():
        L += ['    /// <summary>', '    /// ' + name + '。各成员对应的文档取值见成员说明。', '    /// </summary>',
              '    public enum ' + name, '    {']
        for i, v in enumerate(values):
            L += ['        /// <summary>', '        /// 取值 <c>' + v + '</c>', '        /// </summary>',
                  '        %s%s' % (pascal(v), ',' if i < len(values) - 1 else '')]
        L += ['    }', '']
    while L and L[-1] == '':
        L.pop()
    L.append('}')
    path = os.path.join(OUT_BASE, 'Enum', 'GeneratedEnums.g.cs')
    write(path, L)
    written.append(path)

# mark the extended existing types partial (bytes preserved; idempotent)
patched = []
for full in additions:
    if not additions[full]:
        continue
    path = os.path.join(OUT_LIB, model.types[full]['file'].replace('/', os.sep))
    if not os.path.exists(path):          # staging run: only the generated folder is materialised
        continue
    data = open(path, 'rb').read()
    name = full.rsplit('.', 1)[1].encode()
    decl = re.compile(rb'(?<![A-Za-z_])public\s+(partial\s+)?(record|class)\s+(?=' + re.escape(name) + rb'[^A-Za-z0-9])')
    m = decl.search(data)
    if not m:
        warnings.append(('partial-target-not-found', full))
        continue
    if m.group(1):
        continue                      # already marked by an earlier run
    data = data[:m.start()] + b'public partial ' + m.group(2) + b' ' + data[m.end():]
    open(path, 'wb').write(data)
    patched.append(full)

# enum extensions: insert the missing members into Enum.cs (bytes preserved; idempotent)
enum_cs = os.path.join(OUT_LIB, 'Options', 'Enum.cs')
if enum_extend and os.path.exists(enum_cs):
    data = open(enum_cs, 'rb').read()
    for simple, members in enum_extend.items():
        m = re.search(rb'public enum ' + simple.encode() + rb'\s*\r?\n\s*\{', data)
        if not m:
            warnings.append(('enum-not-found', simple))
            continue
        start, depth, i = m.end(), 1, m.end()
        while i < len(data) and depth:
            depth += (data[i:i + 1] == b'{') - (data[i:i + 1] == b'}')
            i += 1
        body = data[start:i - 1]
        add = b''
        for v, member in members.items():
            if re.search(rb'\b' + member.encode() + rb'\b', body):
                continue
            add += (b'\r\n\r\n        /// <summary>\r\n        /// ' + v.encode() + b'\r\n        /// </summary>\r\n        '
                    + member.encode() + b',')
        if add:
            stripped = body.rstrip()
            tail = body[len(stripped):]                  # the original line break and indentation before the closing brace
            data = data[:start] + stripped + (b'' if stripped.endswith(b',') else b',') + add + tail + data[i - 1:]
    open(enum_cs, 'wb').write(data)

# ============================================================================= report
json.dump(manifest, io.open(MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False)
log('additions: %d types / %d props' % (len(additions), sum(len(v) for v in additions.values())))
log('new classes: %d / %d props' % (len(new_classes), sum(len(c.props) for c in new_classes.values())))
log('new enums: %d %s' % (len(new_enums), dict(new_enums)))
log('enum extensions: %s' % {k: list(v) for k, v in enum_extend.items()})
log('patched partial: %d' % len(patched))
log('warnings: %s' % warnings)
log('skipped (unique): %s' % sorted(set(skipped)))
log('prop kinds: %s' % collections.Counter(m['kind'] for m in manifest))
log('additions per type: %s' % [(k.rsplit('.', 1)[1], len(v)) for k, v in additions.items()])
log('new classes: %s' % [(c.rsplit('.', 1)[1], len(new_classes[c].props)) for c in new_classes])
diag.close()

print('文档取自 %s' % DOC_INDEX)
print('写入 %d 个文件到 %s' % (len(written), os.path.join(OUT_LIB, 'Options', 'Generated')))
print('补全 %d 个现有类型的 %d 个属性；新建 %d 个类型、%d 个枚举；给 %d 个枚举补了取值'
      % (len(additions), sum(len(v) for v in additions.values()), len(new_classes), len(new_enums), len(enum_extend)))
if warnings:
    print('需要人工检查的告警：')
    for warning in warnings:
        print('  ', warning)
print('诊断信息：%s\n清单（供 verify 使用）：%s' % (DIAG, MANIFEST))
