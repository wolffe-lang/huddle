# Changelog

## Unreleased

- Release archives carry `THIRD-PARTY-NOTICES`: the licences of the code every program built with wolf contains.
- huddle is faster everywhere it was measured, with the same compressed bytes
  at every level. Processor time as a share of 0.1.1's, on 42 fixed workloads
  on Linux x86-64, measured before the changes to lookup tables and signals
  below:

  | Input | Compress, level 1 | Levels 6 and 9 | Decompress, test, list |
  |---|---|---|---|
  | Text, 8 MiB | 71% | 73 to 76% | 36 to 38% |
  | Source code, 8 MiB | 72% | 74 to 76% | 43% |
  | Mixed, 64 MiB | 73% | 74 to 75% | 37 to 39% |
  | Random bytes, 8 MiB | 88% | 90% | 26 to 31% |
  | Repeats, 16 MiB | 46% | 34 to 46% | 43 to 50% |
  | 1,500 small files | 18% | 24 to 26% | 50 to 57% |
  | One file of 2 KB | | 79% (level 6) | 97% |

- The aim for decompression was half of 0.1.1's time. When this was measured,
  two of its 17 workloads were still above that, both with 1,500 small files:
  decompressing them took 57% and listing them 51%. The change to lookup
  tables below is for these.
- Memory no longer grows with the number of files: compressing those 1,500
  files peaks at 3.8 MB where 0.1.1 took 1.3 GB, and decompressing them at
  3.1 MB where it took 65 MB.
- Many files in one run share one set of buffers and tables.
- Compression compares matches eight bytes at a time.
- Reading files, filling the match window, stored blocks, long matches and
  runs move eight bytes at a time, and one input page serves a whole run.
- Copying a match during decompression may store up to 7 bytes past its end,
  where the next bytes go anyway, so a short match takes one move.
- Decompression reads coded blocks eight bytes at a time and finds codes of up
  to 11 bits, and distance codes of up to 9, in one lookup each. What is made
  is the same, also from a damaged stream or one cut short.
- Compression keeps the bits that wait in one word and writes them eight bytes
  at a time.
- Decompression makes a block's lookup tables by doubling them, reads its code
  lengths by lookup, and keeps the tables' memory for the whole run. This
  matters most for small files.
- A hang-up, interrupt or termination that was ignored when huddle started, as
  `nohup` ignores a hang-up, stays ignored. Before, it ended the run and the
  output was removed.
- A closed pipe, the limit on file size (`ulimit -f`) and the limit on
  processor time now remove an unfinished output, as GNU gzip does.
- A signal that comes just as an output is created no longer leaves an empty
  file.
- A run over many files prepares for signals once and no longer for each file.
  A signal between two files ends the run and leaves the finished file alone.
- Each file is looked up once, where it was twice or three times. An output's
  owner and mode are set through the open file, so another file that takes its
  name cannot get them.

## 0.1.1 — 2026-12-18

- Decompression copies output from matches in spans and checks CRC-32 eight
  bytes at a time. Short Huffman codes use one lookup when enough bits are
  buffered; longer codes and input boundaries still use the bit reader.
- Add work-count checks and compare truncated members and chunk boundaries
  with GNU gzip. On the fixed Linux decompression corpus, the buffered
  lookup brought the release build from 4.07 to 2.95 times GNU gzip 1.15's
  child CPU. The earlier v0.1.0 hosted release check measured 7.278 times GNU
  on that corpus in a separate run. Compression and the release bounds are
  unchanged.
- Inflate now shares its output page with the history ring, so matches use
  one store per output byte. In two paired Linux decompression runs, this
  used 11% less child CPU, moving from 2.94 to 2.62 times GNU gzip 1.15 on
  the fixed corpus. Output, truncation behavior and release bounds are
  unchanged.


## 0.1.0 — 2026-12-12

- Release resource gates on Linux and macOS: at most 12 times GNU gzip's
  CPU for decompression, 6 times for compression at levels 1, 6 and 9, and
  4 times its peak resident memory on fixed fixtures. Five interleaved
  readings print their spreads; native builds are measured report-only.
  macOS stages and caches a digest-checked local GNU gzip 1.15 build.

- Members and damage as GNU gzip reads them: trailing zero bytes and
  garbage, a lone trailing byte, `-f` copying what is not a member through,
  every header, trailer and block error in GNU gzip's words, a cut-short
  member writing what GNU gzip writes, and the errors that end the run (a
  walk under `-r` included). `-l`, `-lv` and `-lq` list every operand with
  totals, `-r` going into directories; `-v` reports percentages and `-t -v`
  says OK, every name quoted as GNU gzip quotes it. An interrupt,
  termination or hang-up while working in place removes the partial output.
  Two differences are published: a listing shows a file with trailing
  bytes, and a refused later header in place keeps the input.

- The comparison harness can interrupt a run through its terminal or with
  one signal to its process once an output file has grown, and close a
  run's output pipe after a few bytes; its self-test sees a gzip that
  ignores those signals differ.

- The command: every GNU gzip option and abbreviation with its errors,
  `POSIXLY_CORRECT`, `--`, the hidden options, the `GZIP` variable and the
  program's names; headers, output names, modes, times and owners; `-N` and
  `-M` when decompressing; the suffixes, `-S` and finding a file by its
  suffix; `-r`; links, directories, fifos, devices and special bits left
  alone; the overwrite question on a terminal; the exit status over many
  operands. Other formats, `--rsyncable`, name shortening and byte file
  names are refused by name. About 700 comparison rows hold all of it.

- The comparison harness runs each program by its name through PATH, as a
  shell does, and its cases may set variables, link a program into their
  directory, run on a terminal and answer its prompt, compare access times
  and owners, compare help and version text only for being there, and hold
  huddle to a stated result where GNU gzip cannot decide. Its self-test
  checks each of these against a deliberately skewed gzip.

- The level sweep in the repository: `tools/sweep` rebuilds its inputs from
  pinned bytes, checks the committed levels against its record in every
  gate (`sweep-table`), and repeats the sweep in a tier dispatched by hand.

- Compress: `gzip FILE`, `-c`, `-k`, `-f`, standard input, `-1` to `-9`,
  `--fast`, `--best`, `-n`, `-N`, `-m` and `-M`, through a streaming deflate
  derived from den's, with each level's search set by a measured sweep.
  Members carry GNU gzip's header and trailer bytes and GNU gzip reads them
  back; each deflate stream is within ceil(1.03 × GNU gzip's) + 16 bytes on
  the test corpus at every level. Speed rows for compressing at levels 1, 6
  and 9 and 4 GiB memory rows for both directions join the gate.

- Decompress: `gunzip`, `zcat`, `gzip -d`, `-c`, `-k` and `-t`, through a
  streaming inflate derived from den's and a CRC-32 written from RFC 1952.
  Members follow one another; the trailer's CRC-32 and length are checked
  and reported in GNU gzip's words. The option parser follows GNU's grammar
  for the options there are, and refuses the rest by name.

- Start the repository: the wolf 0.2.45 and GNU gzip 1.15 pins, continuous
  integration, a comparison harness with no cases, a probe that records GNU
  gzip's own behaviour, and den's deflate and inflate copied unchanged. The
  program prints its version and refuses everything else.
