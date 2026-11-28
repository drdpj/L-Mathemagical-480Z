#!/usr/bin/env python3
"""Preprocess readable source into RML Extended BASIC 5 (line-numbered, 2-character names).

Source rules:
  - '#' at the start of a line (after spaces) is a comment and is dropped.
  - 'name:' alone on a line labels the next statement line; '@name' elsewhere becomes its line number.
  - lower-case identifiers are variables. Each distinct (name, string?, array?) gets its own
    letter+digit name (A0..Z9), so no generated name can contain a BASIC keyword.
  - Upper case (keywords, FN names, HRG routine names) and anything inside "..." pass through.
  - Everything after REM or DATA passes through unchanged.
Writes OUT.BAS (CRLF) and OUT.map (BASIC line -> source lines, and the variable table).
"""
import re
import sys

IDENT = re.compile(r'[a-z][a-z0-9_]*\$?')
LABEL_DEF = re.compile(r'^\s*([a-z][a-z0-9_]*):\s*$')
LABEL_REF = re.compile(r'@([a-z][a-z0-9_]*)')


def split_strings(code):
    """Yield (is_string, text) pieces of one source line."""
    parts, i = [], 0
    while i < len(code):
        j = code.find('"', i)
        if j < 0:
            parts.append((False, code[i:]))
            break
        parts.append((False, code[i:j]))
        k = code.find('"', j + 1)
        if k < 0:
            raise SyntaxError('unterminated string: ' + code)
        parts.append((True, code[j:k + 1]))
        i = k + 1
    return parts


def build(src_path, out_path, compact=True, merge=True, limit=128):
    """Write OUT.BAS from SRC; returns (BASIC lines, variables).

    Statements are joined onto one line ("a:b") where that is safe: the second is not a jump target,
    the first has no IF (THEN would swallow the rest) and neither is REM or DATA. Lines are numbered
    1, 2, 3...: each line and each digit of a GOTO target costs memory in BASIC 5.
    """
    lines = open(src_path).read().splitlines()
    stmts, pending = [], []          # stmts: [source line, text, labels on it]
    for n, raw in enumerate(lines, 1):
        s = raw.rstrip()
        if not s.strip() or s.lstrip().startswith('#'):
            continue
        m = LABEL_DEF.match(s)
        if m:
            pending.append(m.group(1))
            continue
        stmts.append([n, s.strip(), pending])
        pending = []
    if pending:
        raise SyntaxError('label at end of file: ' + ', '.join(pending))
    known = {lab for _, _, labs in stmts for lab in labs}
    if len(known) != sum(len(labs) for _, _, labs in stmts):
        raise SyntaxError('a label is defined twice')

    names = {}
    pool = [f'{a}{d}' for a in 'ABCDEGHIJKLMNOPQRSUVWXYZ' for d in '0123456789']  # no F (FN), no T (TO/THEN)

    def var(name, after):
        key = (name, after.lstrip().startswith('('))
        if key not in names:
            code = pool.pop(0)
            names[key] = code + ('$' if name.endswith('$') else '')
        return names[key]

    # pass 1: translate each statement; label references become \x01name\x02 placeholders
    code = []        # (source line, text, has IF, is REM/DATA, labels)
    for n, s, labs in stmts:
        res, verbatim, has_if = [], False, False
        for is_str, text in split_strings(s):
            if is_str or verbatim:
                res.append(text)
                continue
            rest = ''
            kw = re.search(r'\b(REM|DATA)\b', text)
            if kw:   # everything after REM or DATA is kept as written
                text, rest, verbatim = text[:kw.end()], text[kw.end():], True
            buf, i = [], 0
            while i < len(text):
                if text[i] == '@':
                    m = IDENT.match(text, i + 1)
                    if not m or m.group(0) not in known:
                        raise SyntaxError(f'{src_path}:{n}: no label {text[i:i + 20]}')
                    buf.append('\x01' + m.group(0) + '\x02')
                    i = m.end()
                    continue
                m = IDENT.match(text, i)
                if m and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == '$')):
                    buf.append(var(m.group(0), text[m.end():]))
                    i = m.end()
                    continue
                buf.append(text[i])
                i += 1
            t = ''.join(buf)
            if compact:
                # drop spaces, but keep one between a number and a letter (so "1 ELSE" never reads as 1E..)
                t = re.sub(r'(?<=[0-9.\x02]) +(?=[A-Z])', '\x00', t).replace(' ', '').replace('\x00', ' ')
            has_if = has_if or bool(re.search(r'\bIF|IF', t))
            res.append(t + rest)
        code.append((n, ''.join(res), has_if, verbatim, labs))

    def est(t):   # length once placeholders become (at most 3-digit) line numbers
        return len(re.sub('\x01[^\x02]*\x02', '999', t))

    # pass 2: join statements into lines
    merged = []      # [text, has IF, verbatim, labels, source lines]
    for n, t, has_if, verb, labs in code:
        cur = merged[-1] if merged else None
        if (merge and cur and not labs and not cur[1] and not cur[2] and not verb
                and est(cur[0]) + 1 + est(t) + 5 <= limit):
            cur[0] += ':' + t
            cur[1] = has_if
            cur[4].append(n)
        else:
            merged.append([t, has_if, verb, labs, [n]])

    number = {lab: i for i, m in enumerate(merged, 1) for lab in m[3]}
    out, mp = [], []
    for i, (t, _, _, _, srcs) in enumerate(merged, 1):
        line = f'{i} ' + re.sub('\x01([^\x02]*)\x02', lambda m: str(number[m.group(1)]), t)
        if len(line) > limit:   # BASIC 5 reads program lines of up to 130 characters
            raise SyntaxError(f'{src_path}:{srcs[0]}: line too long ({len(line)})')
        out.append(line)
        mp.append(f'{i}\t' + ','.join(map(str, srcs)))
    with open(out_path, 'w', newline='') as f:
        f.write('\r\n'.join(out) + '\r\n')
    with open(out_path.rsplit('.', 1)[0] + '.map', 'w') as f:
        f.write('# BASIC line, then the source lines it came from\n' + '\n'.join(mp) + '\n\n')
        for (name, arr), c in sorted(names.items()):
            f.write(f'{c}\t{name}{"()" if arr else ""}\n')
    return len(out), len(names)


if __name__ == '__main__':
    print(build(sys.argv[1], sys.argv[2]))
