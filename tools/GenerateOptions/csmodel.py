"""Regex-based reader for the option model: types, base types, properties, enums."""
import re, os, sys

BACKSLASH = chr(92)


def strip_comments(src):
    out = []
    i = 0
    n = len(src)
    while i < n:
        if src.startswith('//', i):
            j = src.find('\n', i)
            i = n if j < 0 else j
            continue
        if src.startswith('/*', i):
            j = src.find('*/', i + 2)
            i = n if j < 0 else j + 2
            continue
        c = src[i]
        if c == '"':
            if src.startswith('"""', i):
                j = src.find('"""', i + 3)
                out.append('""')
                i = n if j < 0 else j + 3
                continue
            j = i + 1
            while j < n and src[j] != '"':
                if src[j] == BACKSLASH:
                    j += 1
                j += 1
            out.append(src[i:j + 1])
            i = j + 1
            continue
        if c == "'":
            j = i + 1
            while j < n and src[j] != "'":
                if src[j] == BACKSLASH:
                    j += 1
                j += 1
            out.append("''")
            i = j + 1
            continue
        out.append(c)
        i += 1
    return ''.join(out)


MODS = r'(?:(?:public|internal|private|protected|sealed|abstract|static|partial)\s+)+'
DECL = re.compile(MODS + r'((?:record|class|enum|interface|struct)\s+(\w+))(?:<[^>]*>)?\s*(?:\([^)]*\))?\s*(?::\s*([^{;]+?))?\s*\{')
PROP = re.compile(r'public\s+(?!(?:(?:override|virtual|required|new|partial)\s+)*(?:record|class|enum|interface|struct|event|delegate|namespace)\b)(?:override\s+|virtual\s+|required\s+|new\s+)*([\w<>\[\],\.\? ]+?)\s+(\w+)\s*\{([^}]*)\}')


def camel(name):
    """System.Text.Json JsonNamingPolicy.CamelCase, as measured on .NET 8.0.34 and 11.0.0:
    'XAxis'->'xAxis', 'ID'->'id', 'IDCard'->'idCard', 'IDs'->'iDs', 'X2Y'->'x2Y', 'UseUTC'->'useUTC'."""
    if not name or not name[0].isupper():
        return name
    if len(name) == 1 or not name[1].isupper():
        return name[0].lower() + name[1:]
    i = 1
    while i < len(name) and name[i].isupper():
        i += 1
    if i < len(name) and name[i].islower():      # the last capital letter starts the following word
        return ''.join(c.lower() for c in name[:i - 1]) + name[i - 1:]
    return ''.join(c.lower() for c in name[:i]) + name[i:]


def match_braces(text, open_idx):
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0:
                return i
    return len(text)


def load(root):
    types = {}
    for dp, _, fs in sorted(os.walk(root)):
        for f in sorted(fs):
            if not f.endswith('.cs'):
                continue
            path = os.path.join(dp, f)
            src = open(path, encoding='utf-8-sig', errors='replace').read()
            text = strip_comments(src)
            rel = os.path.relpath(path, root).replace(BACKSLASH, '/')
            decls = []
            for m in DECL.finditer(text):
                kind, name = m.group(1).split()
                bases = [b.strip() for b in (m.group(3) or '').split(',') if b.strip()]
                body_open = text.index('{', m.end(3) if m.group(3) else m.end(2))
                body_close = match_braces(text, body_open)
                decls.append(dict(s=m.start(), e=body_close, kind=kind, name=name, bases=bases))

            def enclosing(d):
                return [o for o in decls if o['s'] < d['s'] and o['e'] > d['e']]

            def full_name(d):
                return '.'.join([x['name'] for x in enclosing(d)] + [d['name']])

            for d in decls:
                types[full_name(d)] = dict(kind=d['kind'], name=d['name'], bases=d['bases'], props={}, enums=[], file=rel)
            for pm in PROP.finditer(text):
                owners = enclosing(dict(s=pm.start(), e=pm.end()))
                if not owners:
                    continue
                owner = min(owners, key=lambda d: d['e'] - d['s'])
                t = types[full_name(owner)]
                if t['kind'] == 'enum':
                    continue
                ptype, pname, acc = pm.group(1).strip(), pm.group(2), pm.group(3)
                # attributes belong to this property only: look back no further than the previous member's end
                prev_end = max(text.rfind('}', 0, pm.start()), text.rfind(';', 0, pm.start()))
                before = text[prev_end + 1:pm.start()]
                alias = re.findall(r'\[JsonPropertyName\("([^"]+)"\)\]', before)
                setter = bool(re.search(r'\bset\s*;', acc)) or 'init;' in acc
                t['props'][pname] = dict(type=ptype, json=alias[-1] if alias else camel(pname), acc=' '.join(acc.split()), setter=setter, file=rel)
            for d in decls:
                if d['kind'] != 'enum':
                    continue
                body = text[text.index('{', d['s']) + 1:d['e']]
                flat = [a or b for a, b in re.findall(r'([A-Za-z_]\w*)\s*(?:=[^,\n]+)?\s*,|([A-Za-z_]\w*)\s*$', body)]
                types[full_name(d)]['enums'] = flat
    return types


if __name__ == '__main__':
    types = load(sys.argv[1])
    nprops = sum(len(t['props']) for t in types.values())
    print(f"types={len(types)} props={nprops}")
    for k in ['Title', 'EChartsOption', 'SeriesBase', 'Series.Line.Line', 'Axis', 'XAxis', 'DataZoomSlider', 'Series.Map.Map', 'Enum.LabelPosition']:
        t = types.get(k)
        if t:
            print(f"  {k}: kind={t['kind']} bases={t['bases']} props={len(t['props'])} enums={t['enums'][:4]} e.g. {list(t['props'].items())[:2]}")
    getter_only = [(tn, p) for tn, t in types.items() for p, d in t['props'].items() if not d['setter']]
    print("getter-only props:", getter_only)
