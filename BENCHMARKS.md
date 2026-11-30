# Benchmarks

All times are **emulated 480Z time** from MAME's `rm480z` driver (`machine.time` in the Lua harness), so
they should match a real 4 MHz LINK 480Z, not the speed of the PC running MAME. No real hardware has
been timed yet.

## Whole game: the walkthrough

`tools/playtest.py` plays `test/walkthrough.txt` (298 commands, after Darren Izzard's solution) to the
ending, typing each command only when the game is back at its prompt. The test build turns off the
random Drogo guard.

The response time for a command runs from the last key typed to the next prompt. It includes up to
about 1 s of harness overhead (the harness waits for the prompt to be steady for 0.6 s, polled each
frame), so treat it as an upper bound. The overhead is the same in every configuration, so the
configurations can be compared fairly.

| Configuration | Free at start¹ | First prompt² | Mean | Median | 90th pct | Slowest | Total responding |
|---|---|---|---|---|---|---|---|
| BASIC 5.3G (`BASICSG2 L`), files on A: | 4137 bytes | 50 s | 5.8 s | 5.4 s | 9.2 s | 51 s | 1715 s |
| BASIC 6.3B (`BASIC L`), files on A:, words on disc | 1621 bytes | 50 s | 8.7 s | 8.4 s | 12.8 s | 52 s | 2593 s |
| BASIC 5.3G from the silicon disc (`BASICSG2 L128`) | 4137 bytes | 152 s | 4.3 s | 3.7 s | 6.9 s | 48 s | 1284 s |
| BBC BASIC (Z80), RML-BBCBASIC `ececaa2` (`BBCBASIC L`), files on A:³ | not measured | about 41 s | 3.1 s | 2.6 s | 5.4 s | 22 s | 936 s |

¹ `FRE(0)` after the arrays are set up, printed by the test build (`MEM`).
² From typing the command at the CP/M prompt. For L128 this includes copying 38 files to M:.
³ The BBC BASIC edition (MODE 10 graphics), measured 2026-11-30 with `--marks 5F00-A200`. First prompt
  timed from the Return after `BBCBASIC L`. Its slowest command is also `PLAY EWQEWQ`. It finds
  messages and rooms with `PTR#` in single files, as ATM's original does, and BBC BASIC has no
  string garbage collection to slow it down.

- The slowest command in every configuration is `PLAY EWQEWQ` (about 50 s). It plays the whole tune
  (19 s of timed notes) and then moves the story on.
- BASIC 6 leaves about 7K less memory than BASIC 5, so the game keeps the vocabulary on disc and reads
  `WORDS.TXT` for each word it looks up. That, and its smaller string space (more garbage
  collections), probably explain V6's extra 3 s per command. The two causes have not been timed
  separately.
- Running from the silicon disc saves about 1.5 s per command (25%). File work on M: is at least 3 times
  faster (below), but most of each command's time is BASIC itself.

## Micro-benchmarks (BASIC 5.3G)

Measured with small test programs in MAME while porting.

| Operation | Time |
|---|---|
| `OPEN #10,f$` on A: (floppy) | about 0.4 s |
| `INPUT LINE #10,a$` (a line of up to 126 characters) | about 20 ms |
| String concatenation `a$=a$+b$` | about 10 ms |
| Opening and reading files on M: compared with A: | at least 3 times faster³ |

³ `T8.BAS`: 10 OPENs of `MA.TXT`, then 3 full reads of `MU.TXT`, on A: and then on M:, timed from the
screen changes.

## What made the difference

String garbage collection in BASIC 5 takes time quadratic in the number of live strings. A profile
(Lua read taps counting accesses per 64-byte block) showed most of the time in the collector
(1540h-15BBh in BASICSG2). The vocabulary was held as 271 strings, one per word. Holding it as 33
packed strings brought typical commands from **15-38 s to 3-8 s**, more than any other change.

Smaller wins:
- Room rules are now fixed-width tokens (letter + 6 digits) read with `VAL(MID$(...))`, instead of
  being parsed one character at a time.
- Room records are kept whole in a few strings, not one string per rule.
- The lamps are drawn solid instead of as about 80 separated-sixel rectangles each.

## Reproducing

```
TEST=1 python3 tools/build.py Disc999-LAMathemagicalAdventure.ssd SYSDISK BASICDISK build-test
python3 tools/playtest.py build-test/l-480z.imd test/walkthrough.txt out --seconds 7200
python3 tools/playtest.py build-test/l-480z.imd test/walkthrough.txt out128 --seconds 7200 --boot "BASICSG2 L128"
```

For BASIC 6, put the system disc's `BASIC.COM` (6.3B) on a copy of the disc and boot with
`--boot "BASIC LGAME"`. The transcript (`out/transcript.txt`) has a timestamped screen dump before every
command, and the response times above are computed from those timestamps.
