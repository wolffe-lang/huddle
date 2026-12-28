# Changelog

## Unreleased

- Release archives carry `THIRD-PARTY-NOTICES`: the licences of the code every program built with wolf contains.
- Many files in one run now share one set of buffers and tables. On a fixed
  Linux workload of 1,500 small files, compression takes 21 to 29% of 0.1.1's
  processor time and decompression 76%, and memory no longer grows with the
  number of files.
- Compression compares matches eight bytes at a time. With the change above,
  large text and source files take 80 to 91% of 0.1.1's processor time, and
  very repetitive data 45 to 68%. Random bytes gain about 5%, none of it from
  this change. The compressed bytes are the same at every level.
- Reading files, filling the match window, stored blocks, long matches and
  runs now move eight bytes at a time, and one input page serves a whole run.
  On the fixed Linux workloads this takes 69 to 75% off decompressing random
  bytes, 45 to 51% off decompressing very repetitive data, 23 to 31% off
  compressing it, and 1 to 13% off everything else but files of 2 KB. Peak
  memory is no higher, and up to 236 KiB lower when decompressing. The
  compressed bytes are the same at every level.
- Copying a match during decompression may store up to 7 bytes past its end,
  where the next bytes go anyway, so a short match takes one move. On the
  fixed Linux workloads this takes another 16 to 18% off decompressing,
  testing and listing text, source code and mixed data. Many small files,
  random bytes and compression are unchanged, and so are memory and output.
- Decompression reads coded blocks eight bytes at a time and finds codes of up
  to 11 bits, and distance codes of up to 9, in one lookup each. What is made
  is the same, also from a damaged stream or one cut short.
- Compression keeps the bits that wait in one word and writes them eight bytes
  at a time. The compressed bytes are the same at every level.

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
