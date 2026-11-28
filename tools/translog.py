#!/usr/bin/env python3
"""Turn a playtest transcript (a 24-line screen dump at each prompt) into one scrolling log.

usage: translog.py TRANSCRIPT [--times]
Each dump is matched against the previous one by its longest scroll overlap; only new lines are kept.
With --times, a "[t s]" line marks where each dump starts.
"""
import re
import sys


def merge(text, times=False):
    log, prev = [], []
    for block in text.split('==== ')[1:]:
        head, *rest = block.split('\n')
        if head.startswith('('):          # harness notes such as "(answering the square root 8)"
            log.append('[' + head + ']')
            continue
        lines = rest[:24]
        best = 0
        # the previous dump ended with the prompt, which has since had the command typed after it
        for k in range(min(len(prev), len(lines)), 0, -1):
            old, new = prev[len(prev) - k:], lines[:k]
            if old[:-1] == new[:-1] and new[-1].startswith(old[-1]):
                best = k
                break
        if best:
            log[-1] = lines[best - 1]
        if times:
            log.append('[' + head.split(',')[0] + ']')
        log += lines[best:]
        prev = lines
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(log))


if __name__ == '__main__':
    print(merge(open(sys.argv[1]).read(), '--times' in sys.argv))
