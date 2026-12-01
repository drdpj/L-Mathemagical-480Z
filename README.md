# L - A Mathemagical Adventure for the LINK 480Z

A port of *L - A Mathemagical Adventure* (Association of Teachers of Mathematics, 1984) from the BBC
Micro to the Research Machines LINK 480Z, in **RML Extended BASIC 5.3 or later with the HRG colour
graphics board**. It is all BASIC: no machine code.

- Extended BASIC 5.3G with HRG Level 2 (`BASICSG2.COM`): plays the whole game (tested in MAME).
- Extended BASIC 6.3B with HRG Level 2 (`BASIC.COM` on the CP/M 2.2F system disc): about 7K less
  memory is left, so the game notices and looks words up on disc instead of holding the vocabulary;
  commands take a little longer. Also plays the whole game (tested in MAME). Run it with `BASIC L`.
- BBC BASIC (Z80) for the 480Z ([RML-BBCBASIC](https://github.com/drdpj/RML-BBCBASIC)): ATM's own program
  with full-colour MODE 10 pictures, on a 128K or 256K 480Z. See
  [BBC BASIC edition](#bbc-basic-edition-mode-10-full-colour).

To play, boot the disc and type

```
A>BASICSG2 L
```

`L.BAS` draws the title (the maze "L") with the HRG and then loads the game, `LGAME.BAS`.

On a 128K 480Z, type `BASICSG2 L128` (or `BASIC L128`) instead. It copies the data files to the
silicon disc (drive M:) and leaves a flag file, `SD.FLG`, on A:, then runs `L`. When the game starts it
sees the flag, deletes it and reads its messages, rooms, words and pictures from M:, which is several
times faster than the floppy. Saved games still go to A:. Only run `L128` on a machine that has a
silicon disc: BASIC hangs if it looks for a file on a drive that is not there.

## Getting the BBC disc

ATM no longer sell L, and point to a free copy on bbcmicro.co.uk:
<https://atm.org.uk/L---Game>, <http://bbcmicro.co.uk/game.php?id=2147>. The build reads everything
it needs (program, text, vocabulary and pictures) from that disc image
(`Disc999-LAMathemagicalAdventure.ssd`), so none of it is in this repository.

Response times for each BASIC version and for the silicon disc are in [BENCHMARKS.md](BENCHMARKS.md).

## Building

```
python3 tools/build.py Disc999-LAMathemagicalAdventure.ssd SYSDISK BASICDISK build
```

- `SYSDISK`: an RM CP/M 2.2F system disc image (IMD). It is copied, never changed. Some utilities
  are left off the copy to make room (BASIC.COM, MOVCPM, DDT, TURNKEY, SYSGEN and others).
- `BASICDISK`: any disc image holding `BASICSG2.COM` (for example the 480Z welcome disc).
- Output: `build/l-480z.imd`, plus the files that go on it.

It needs Python 3 and [cpmdw](https://github.com/drdpj/DiskWranglerCore). Everything the game uses is
generated from the BBC disc:

| File | What it holds |
|---|---|
| `L.BAS` | the title page (from `$.L`) |
| `LGAME.BAS` | the game (from `L.L`), preprocessed from `src/game.src` |
| `L128.BAS` | 128K start-up: copies the data files to the silicon disc, from `src/l128.src` |
| `MA.TXT`-`MW.TXT` | the messages (`L.ONE`), 20 message numbers per file |
| `RA.TXT`-`RI.TXT` | the room rules (`L.THREE`), 10 rooms per file |
| `WORDS.TXT` | the vocabulary (`L.FOUR`) |
| `PICS.TXT`, `P1.TXT`-`P4.TXT` | the keyhole picture and the four lamps, as HRG rectangles |

## How the BBC version maps onto BASIC 5

Extended BASIC 5 is a much smaller language than BBC BASIC, so the port is shaped by what it lacks:

- **Names.** Only two characters of a variable name count, and a name may not contain a keyword. The
  sources in `src/` use readable lower-case names and `@labels`; `tools/rmbasic.py` turns them into
  `A0`..`Z9` names and line numbers, and drops spaces (they cost memory). `build/LGAME.map` lists the
  names and which source line each BASIC line came from.
- **No procedures, multi-line functions, MOD, INSTR, EVAL or EOR.** Each BBC `PROC`/`FN` is a
  `GOSUB` block with its arguments in variables; the broken calculator has its own small expression
  evaluator in BASIC.
- **No random-access files.** The BBC version kept its text in `L.ONE` and found it with `PTR#`.
  Here the text is split into small sequential files. Each line of a file is a packed record (the
  message or room number, then items prefixed by a length character), so finding a message takes a
  few `INPUT LINE`s rather than dozens. Room rules are stored as fixed-width tokens (`E000001...`) so
  the interpreter does two string operations per token rather than one per character.
- **Memory.** About 30K is free once BASIC is loaded. Spaces and `DATA` cost memory, so the
  generated BASIC has no spaces and the pictures are read from files. BASIC 5 reads program and file
  lines of up to 130 characters, so no line is longer than that.
- **Speed.** BASIC's string garbage collection takes time proportional to the square of the number of
  strings, so the vocabulary is kept in 33 strings (not 271) and a room's rules in the few records
  they were read in. A command takes about 3 to 8 seconds (emulated time in MAME).

### Pictures

The Mode 7 pictures are redrawn with the HRG in medium resolution (160x96, 16 colours; logical
colours 0-7 are set to the eight teletext colours). The HRG picture lies under the text, as on the
real machine, and does not scroll with it, so each picture is cleared when you leave its room.
`tools/teletext.py` interprets the Mode 7 rows and `tools/hrgpic.py` turns them into `FILL`
rectangles. A 480Z text row is 5 MR pixels tall (the HRG has 192 lines, the text screen 240).

- **Title**: the maze-built "L" and the title in a blue band.
- **Lamps** (the electrician): four coloured lamps, redrawn as the switches swap them. The BBC drew
  them in separated graphics; they are solid here, which takes a fifth of the `FILL`s.
- **Keyholes** (the oak door): the plate with four keyholes, and the key blank, which is redrawn cell
  by cell as you file it. In the room itself the file position flashes while you type.
- **Orchard** (the gardener): a 5x5 plot of trees with a blue cursor.
- **Calculator** keys and display, which were coloured blocks in the text, are shown as `[4]` etc.
- The BBC version coloured the text for each level of reality in the micro room; here a coloured
  border around the screen does that job.

Sound is the 480Z beeper (`ESC @ freq,duration A`, then `CTRL/G`): the musical keys in the music
room, the tune, and the noise of the file.

## A map of the game

```
python3 tools/map.py Disc999-LAMathemagicalAdventure.ssd L-map.png
```

draws a map of all 78 rooms (a PNG about 4000 x 1600) from ATM's room rules in `L.THREE`: an exit is a
rule with a direction word and a jump to another room, drawn dashed when it only opens once something
has happened. The rooms are placed by hand on a compass grid in five areas (ground floor and garden,
upper floor, domed wing, cellars, attic). Tags with room numbers join the areas, and the rooms with
puzzles or characters are marked. It needs pycairo.

## Testing in MAME

```
TEST=1 python3 tools/build.py ... build-test
python3 tools/playtest.py build-test/l-480z.imd test/walkthrough.txt out
python3 tools/translog.py out/transcript.txt
```

A `TEST=1` build turns off the random Drogo guard (unless `TEST_GUARD=1`) and puts a marker in the
input loop.
`tools/playtest.lua` watches for the marker so it only types a command when the game is waiting,
answers square-number challenges itself (they are random), and dumps the 480Z text screen at every
prompt. `test/walkthrough.txt` follows Darren Izzard's solution
(<https://www.solutionarchive.com/file/id%2C9595/>) to the end of the game. `test/jail.txt` plays as
far as the attic, then the jail and pig chase, `SAVE` and `LOAD`; run it on a `TEST_GUARD=1` build so
that guards appear as well.

`tools/mame480z.py` runs a disc with typed commands and snapshots, for quick experiments.

`tools/mame480z.py` and `tools/playtest.py` find MAME through `RM480Z_MAME` and its ROMs through
`RM480Z_ROMS`, from the environment or a `local.env` file (KEY=value lines).

## BBC BASIC edition (MODE 10, full colour)

There is also an edition for the 480Z version of R. T. Russell's BBC BASIC (Z80),
[RML-BBCBASIC](https://github.com/drdpj/RML-BBCBASIC). It runs ATM's own program, with the Mode 7
parts rewritten for the 480Z's **MODE 10** (40 columns of text over 160x96 graphics in 16 colours),
so the pictures are in full colour rather than MODE 7's four at a time.

```
python3 tools/build_bbc.py Disc999-LAMathemagicalAdventure.ssd SYSDISK ../RML-BBCBASIC build-bbc
```

This writes `build-bbc/l-bbc-480z.imd`: the system disc cut down to PIP and STAT, with
`BBCBASIC.COM`, `L.BBC` (the title page), `LGAME.BBC` and the data files. To play, type `BBCBASIC L`.
It needs the full `BBCBASIC.COM`, so a 128K or 256K 480Z: the game and its data do not fit in the lite
build's 23K. Use RML-BBCBASIC from commit `ececaa2` or later, which fixes three bugs the game found:
`VDU 28` moving the cursor, keys typed during output being lost, and a hang when a file is read while a
note plays.

- `src/bbc/lgame.txt` is `L.L` detokenised by `tools/detok.py`, then changed: MODE 10 instead of
  MODE 7, CP/M file names, 24 text rows, and pictures drawn with `PLOT 101` rectangles under the text
  (the four lamps, the keyhole plate and key blank, the orchard, and a border in the colour of each
  level of reality, which the BBC showed by colouring the text). The 480Z's text is always white.
  The BBC's key-release loop in the input routine is gone: on the 480Z it swallowed other keys.
- The data files are rewritten in Z80 BBC BASIC's `PRINT#` format, which is not the BBC Micro's:
  strings end in CR, numbers are 4 bytes and an exponent. `LONE.DAT`, `LTHREE.DAT`, `LFOUR.DAT`
  and `LFIVE.DAT` are `L.ONE`, `L.THREE`, `L.FOUR` and `L.FIVE`; the game still finds messages
  and rooms with `PTR#`. `LPICS.DAT` holds the pictures as bytes for `BGET#`.
- There is no tokeniser outside BBC BASIC, so the build types the programs into BBC BASIC in MAME
  with `*EXEC` and saves them (about 4 minutes).

Test it with `TEST=1` (as above) and

```
python3 tools/playtest.py build-bbc-test/l-bbc-480z.imd test/walkthrough.txt out --boot "BBCBASIC L" --marks 5F00-A200
```

`--marks` limits the harness to the markers in the program itself: BBC BASIC copies every string
through its string accumulator, so a copy of the marker there would look like the input loop.
The whole walkthrough plays to the end. Commands answer in about half the time of the Extended
BASIC version: see [BENCHMARKS.md](BENCHMARKS.md).

## References

The RML manuals used for the port are at <https://vt100.net/rm/docs/>, chiefly PN11006, *Extended
BASIC Versions 5 & 6 Reference Manual*.

## Credits and licence

*L - A Mathemagical Adventure* is by the Association of Teachers of Mathematics, first published in
1984. `src/game.src` is a translation of ATM's BBC BASIC program, and the game's text, rules and
pictures come from their disc at build time; ATM's rights in the original are theirs.

The tools, the build and the rest of the port are GPL-3.0-or-later: see `LICENSE`.

The test walkthrough follows Darren Izzard's solution.

