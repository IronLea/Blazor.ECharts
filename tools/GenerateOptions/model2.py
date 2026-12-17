"""Namespace-aware reader for the C# option model: types, base types, properties, enums."""
import re, os, sys, collections
import csmodel

BACKSLASH = chr(92)


def load(root, skip_dirs=('Generated',)):
    """Return dict: full name 'Ns.Name' -> spec, plus a simple-name index."""
    types = {}
    simple = collections.defaultdict(list)
    for dp, _, fs in sorted(os.walk(root)):
        if any(part in skip_dirs for part in os.path.relpath(dp, root).replace(BACKSLASH, '/').split(os.sep) + os.path.relpath(dp, root).replace(BACKSLASH, '/').split('/')):
            continue
        for f in sorted(fs):
            if not f.endswith('.cs'):
                continue
            path = os.path.join(dp, f)
            src = open(path, encoding='utf-8-sig', errors='replace').read()
            text = csmodel.strip_comments(src)
            m = re.search(r'\bnamespace\s+([\w\.]+)', text)
            ns = m.group(1) if m else ''
            rel = os.path.relpath(path, root).replace(BACKSLASH, '/')
            decls = []
            for m in csmodel.DECL.finditer(text):
                kind, name = m.group(1).split()
                bases = [b.strip() for b in (m.group(3) or '').split(',') if b.strip()]
                body_open = text.index('{', m.end(3) if m.group(3) else m.end(2))
                decls.append(dict(s=m.start(), e=csmodel.match_braces(text, body_open), kind=kind, name=name, bases=bases))

            def enclosing(d):
                return [o for o in decls if o['s'] < d['s'] and o['e'] > d['e']]

            def full_name(d):
                return ns + '.' + '.'.join([x['name'] for x in enclosing(d)] + [d['name']]) if ns else '.'.join([x['name'] for x in enclosing(d)] + [d['name']])

            for d in decls:
                full = full_name(d)
                types[full] = dict(kind=d['kind'], name=d['name'], ns=ns, bases=d['bases'], props={}, enums=[], file=rel, decl=d)
                simple[d['name']].append(full)
            for pm in csmodel.PROP.finditer(text):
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
                t['props'][pname] = dict(type=ptype, json=alias[-1] if alias else csmodel.camel(pname), acc=' '.join(acc.split()),
                                         setter=bool(re.search(r'\bset\s*;', acc)) or 'init;' in acc, file=rel)
            for d in decls:
                if d['kind'] != 'enum':
                    continue
                body = text[text.index('{', d['s']) + 1:d['e']]
                types[full_name(d)]['enums'] = [a or b for a, b in re.findall(r'([A-Za-z_]\w*)\s*(?:=[^,\n]+)?\s*,|([A-Za-z_]\w*)\s*$', body)]
    return types, simple


ENUM_NS = 'Blazor.ECharts.Options.Enum'


class Model:
    def __init__(self, root):
        self.types, self.simple = load(root)

    def lookup(self, name, ctx_ns=''):
        """Resolve a simple type name from a namespace context (nearest declaration wins)."""
        cands = self.simple.get(name, [])
        if not cands:
            return None
        if len(cands) == 1:
            return cands[0]
        best, best_len = None, -1
        for c in cands:
            ns = self.types[c]['ns']
            if ctx_ns == ns or ctx_ns.startswith(ns + '.') and ns:
                if len(ns) > best_len:
                    best, best_len = c, len(ns)
        if best:
            return best
        e = f'{ENUM_NS}.{name}'
        return e if e in cands else None

    def chain(self, full):
        out = []
        cur = full
        guard = 0
        while cur and cur in self.types and guard < 10:
            out.append(cur)
            guard += 1
            t = self.types[cur]
            cur = None
            for b in t['bases']:
                r = self.resolve(b, t['ns'])
                if r['kind'] == 'class':
                    cur = r['full']
                    break
        return out

    def resolve(self, tname, ctx_ns=''):
        """-> dict(kind, full?, elem?) for a C# type expression."""
        t = tname.strip()
        core = t.rstrip('?')
        m = re.match(r'^(?:List|IEnumerable|IList|ICollection|HashSet|IReadOnlyList)<(.+)>$', core)
        if m:
            return dict(kind='collection', elem=m.group(1).strip())
        if core.endswith('[]'):
            return dict(kind='collection', elem=core[:-2].strip())
        if core in ('object', 'dynamic'):
            return dict(kind='dynamic')
        if core in csmodel.__dict__ and False:
            pass
        if core in ('string', 'bool', 'int', 'double', 'float', 'long', 'decimal', 'JsonElement', 'char', 'byte', 'short', 'uint', 'ulong', 'ushort', 'sbyte'):
            return dict(kind='primitive', name=core)
        full = self.lookup(core, ctx_ns)
        if not full:
            return dict(kind='unknown', name=core)
        return dict(kind='enum' if self.types[full]['kind'] == 'enum' else 'class', full=full, name=core)

    def find_prop(self, cls_full, json_name):
        for c in self.chain(cls_full):
            for pname, p in self.types[c]['props'].items():
                if p['json'] == json_name:
                    return c, pname, p
        return None
