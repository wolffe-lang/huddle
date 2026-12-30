# huddle

`gzip`, `gunzip` and `zcat` written in [wolf](https://github.com/wolffe-lang/wolf-lang),
compared byte for byte with GNU gzip 1.15 built from its signed release
tarball.

| Platform | Coverage |
| --- | --- |
| Linux x86-64 | Ubuntu 24.04 oracle container; native and release builds and the gate |
| macOS arm64 | Native and release builds, resource gates against a digest-checked local GNU build, and the checks that need no command oracle |

## Status

huddle decompresses: `gunzip FILE` in place (the mode and both times kept, a
partial output removed when the input is damaged, `-k` to keep the input),
`-c`, `zcat`, `gzip -d` from standard input and `-t`. Members are read one
after another through a streaming inflate that holds 64 KiB of input and
uses the 64 KiB output buffer for its 32 KiB history window. It never
holds the whole stream. The comparison corpus decompresses GNU
gzip 1.15's own members at levels 1, 6 and 9 seven ways each, with the
length error as GNU gzip reports it.

huddle compresses: `gzip FILE` in place (the mode and both times kept, `-k`
to keep the input, `-f` to overwrite), `-c`, standard input, levels `-1` to
`-9` with `--fast` and `--best`, and `-n`, `-N`, `-m` and `-M` for the name
and time in the header. The streaming deflate holds a 128 KiB ring (the
32 KiB window and what is read ahead), never the whole data; a 4 GiB member
is made and read back in a few MiB. Each level's match search comes from a
measured sweep: the fastest setting tried whose output on every sweep input
stays within the size bound below, and no larger in total than GNU gzip's
at the same level. The sweep's inputs were the comparison corpus, part of
the speed corpus, and the standard library sources and a slice of the
compiler binary from the pinned toolchain's macOS archive; its record is
`tools/sweep-record.jsonl`. GNU gzip reads every member huddle writes back
to the input, with header and trailer bytes equal to its own.

The command line is GNU gzip's: every long option and every prefix that
names one, the ambiguity and argument errors in its words (the option errors
start with the program's name as it was typed, the rest with its base
name), help and version acting where they stand, operands among options
unless `POSIXLY_CORRECT` is set, `--`, the hidden options (`-a`, `-b`, `-Z`,
`-H`, `---presume-input-tty`, `--synchronous`), and the `GZIP` variable,
from which only the levels, `--fast`, `--best` and `--synchronous` count.
Under any other name the program speaks as that name; as `gunzip` and
`zcat` it behaves as GNU gzip's installed scripts do.

Files are handled as GNU gzip handles them: the name and time in the header
(and `stdin` for standard input once a file has been read), times outside
the format's range written as 0 with its warning, the mode, both times to
the nanosecond and, as root, the owner kept on the output, `-N` and `-M`
restoring the stored name's last component and time, the suffixes
decompression removes and those it looks for, `-S`, `-r` in the host's own
directory order, symbolic links, hard links, directories, fifos, devices
and the set-ID and sticky bits left alone with GNU gzip's warnings, the
question before an output is replaced on a terminal, and one exit status
for all the operands. Names in messages are quoted as GNU gzip quotes them,
and the host's own words describe what it refused.

What follows a member is read as GNU gzip reads it: more members, zero
bytes (silent, or a warning under `-v`), anything else (the "trailing
garbage" warning), and under `-f` copied through unchanged when writing to
standard output or testing, as an input that is not gzip at all is. A
damaged member is reported in GNU gzip's words, its partial output removed
in place and its input kept; on standard output a member cut short writes
what GNU gzip writes before it stops, and an unexpected end, a format
violation, or a failed check while writing ends the run there, as GNU
gzip's does. `-l` lists every operand (`-lv` with the method, CRC and time,
`-lq` without the header), decoding each whole, with the totals row and GNU
gzip's percentages, and goes into directories under `-r`; `-v` reports each
file's percentage when compressing and decompressing, and `-t -v` says OK.

## What matching GNU gzip means here

One program answers to three names; the base name it is run by chooses
between `gzip`, `gunzip` (`gzip -d`) and `zcat` (`gzip -cd`).

Everything GNU gzip 1.15 writes is to be matched exactly, with one exception:
the deflate stream inside a member. That covers the decompressed bytes, every
header field (name, timestamp, flags, extra flags, operating system byte), the
CRC-32 and length trailer, where one member ends and the next begins, the
listings of `-l` and `-lv`, every message and prompt, the files left behind
(names, contents, modes, times to the nanosecond, owners when run as root)
and the exit status.

## Differences from GNU gzip

1. **The compressed bytes.** GNU gzip chooses its matches by its own
   program's rules, which no document describes, so huddle's deflate stream
   is its own. Instead, GNU gzip must read every member huddle writes to
   identical bytes, and huddle's deflate stream may be at most
   `ceil(1.03 × GNU's) + 16` bytes for each test input at each level 1 to 9.
   What follows from the stream differs with it: the percentage `gzip -v`
   prints when compressing, and `gzip -l` of a huddle-made file against
   `gzip -l` of GNU's file of the same data. Both programs list one and the
   same `.gz` file identically.
2. **Own help and version text.** `--help`, `--version` and `-L` print
   huddle's own words, on the stream and with the status GNU gzip uses.
   Every diagnostic, including `Try 'gzip --help'`, is GNU gzip's.
3. **`gzip -l` with trailing bytes.** GNU gzip 1.15 lists nothing and exits 0
   when a member is followed by zero bytes, and prints only the "trailing
   garbage ignored" warning (status 2) when it is followed by other bytes;
   among several files it prints a totals line where that file's row would
   be. huddle prints the file's row in both cases (every byte counted as
   compressed, as `gzip -v` counts them when decompressing such a file),
   with the warning and status 2 in the second, and the totals include it.
4. **A refused later header in place.** When decompressing a file in place
   whose second or later member's header is refused (an unknown compression
   method, the encrypted flag, a reserved flag, or a header checksum that
   does not match its header), GNU gzip keeps the output, removes the
   compressed file and exits 1. huddle keeps the compressed file and
   removes the partial output, as GNU gzip does for every other damaged
   member, and exits 1: an input is never removed unless it was decoded
   whole.

The `list-diverge-*` and `mem-diverge-*` rows hold items 3 and 4 to these
results.

Not yet supported, each refused by name with status 1, the input kept:

- The other formats GNU gzip can read (`compress`'s LZW and single-entry zip
  are planned; `pack` and LZH are not): `gzip: x.Z: compress (LZW) data --
  not supported yet`, and `pack`, `LZH` and `zip` data likewise.
- `--rsyncable`, on the command line or in `GZIP`: `gzip: option --rsyncable
  is not supported yet`.
- Shortening a name that would pass the file system's limit: the host's
  refusal of the long name (`File name too long`) where GNU gzip shortens it.
- File names that are not UTF-8, which wait on wolf-lang#687: an operand, an
  entry `-r` finds or a stored name `-N` would restore, each `gzip: NAME: file
  names that are not UTF-8 are not supported yet`. Nothing else is touched.

## Running a release archive

Release archives are named `huddle-0.1.2-x86_64-unknown-linux-gnu.tar.gz`
for Linux x86-64 and `huddle-0.1.2-aarch64-apple-darwin.tar.gz` for macOS
arm64, each with a `.sha256` sidecar. Download the archive and its sidecar
from the same release. Check the digest before unpacking; on Linux:

    sha256sum -c huddle-0.1.2-x86_64-unknown-linux-gnu.tar.gz.sha256
    tar -xzf huddle-0.1.2-x86_64-unknown-linux-gnu.tar.gz

On macOS:

    shasum -a 256 -c huddle-0.1.2-aarch64-apple-darwin.tar.gz.sha256
    tar -xzf huddle-0.1.2-aarch64-apple-darwin.tar.gz

The extracted directory contains one executable, `huddle`, plus `LICENSE`,
`LICENSE-TRAINING-DATA`, `THIRD-PARTY-NOTICES`, `README.md`, `CHANGELOG.md`,
`wolf-toolchain.toml` and `BUILD.json`. The build record identifies the
source commit, compiler and target. No compiler or source checkout is needed
to run it. From that directory:

    ./huddle --version
    ./huddle -k file             # compress, keeping file
    ./huddle -t file.gz          # validate the member
    ./huddle -d -c file.gz       # decompress to standard output

Archives contain no `gzip`, `gunzip` or `zcat` executable or link, so putting
an extracted directory on PATH does not replace those system commands.
If you want those names, make your own links in a separate directory:

    mkdir huddle-names
    ln -s /absolute/path/to/huddle huddle-names/gzip
    ln -s /absolute/path/to/huddle huddle-names/gunzip
    ln -s /absolute/path/to/huddle huddle-names/zcat
    ./huddle-names/gunzip -c file.gz

Replace `/absolute/path/to/huddle` with the extracted executable's full
path. Invoke these links by their path; do not put their directory ahead
of system programs on PATH or overwrite the system commands. The same
operations are available without links as `huddle`, `huddle -d` and
`huddle -dc`. The documented differences and unsupported options above
apply to every name.

## Building

    tools/fetch-toolchain        # the pinned wolf compiler, std and lupin
    tools/build --all            # target/native/huddle and target/release/huddle

## Testing

The oracle runs in the pinned Ubuntu container (`ci/oracle.Containerfile`,
dated package snapshot):

    tools/fetch-oracle           # build GNU gzip 1.15, check its digests
    tools/gate --host linux      # every acceptance leaf, one END line each

On macOS, run `python3 -I tools/fetch-local-oracle` before
`tools/gate --host macos`. It builds the same SHA-256-pinned GNU gzip 1.15
archive without reading its source, stages it under `.oracle-local/`, and
records and checks its installed binary digest. The hosted job caches that
stage by the source pin and build recipe; it is not the Linux container's
separately pinned build.

`tools/prefix-work` counts Huffman lookups, loads from the input page (at most
one for each literal or match of a text) and single-bit reads in a
separate build. Inflate takes its codes from a word of eight buffered bytes,
or from two near the end of a chunk or page. Longer codes and chunk
boundaries still use the bit reader. The probe checks the decoded bytes and the exact position left for
the trailer at every chunk size. The command oracle's `prefix-` cases
compare every cut of four small members with GNU gzip, including a pair
of 15-bit codes and a one-symbol tree with no distances.

It also counts what a small file pays before its first byte, over 300 texts
of 100 to 25,000 bytes: at most 0.75 stores for each cell of the lookup
tables, where four cells moved together are one store, at most 2.5 steps to
turn a code round, and at most one single-bit read for two code lengths.
Tables for 2,000 sets of code lengths, made one after the other in the same
memory, are held cell by cell to a reader that takes the codes bit by bit.

`tools/output-work` builds a separate copy of the codec with counters.
It checks that each match byte takes one store and no call to the literal
writer, that long matches and runs move by words, that a short match from
far back takes one word and stores at most 7 bytes past its end, and that
CRC-32 processes groups of eight bytes before the tail.
It also checks that a partial flush keeps the history and a format error
keeps only whole 32 KiB windows. The unit tests
compare every length from 0 to 4096 with the bit-by-bit CRC. The command
oracle's `window-` cases compare matches at distances 1, 2 and 32768 with
GNU gzip, including cuts near a window wrap or output flush.

`tools/setup-work` builds a separate copy of the command that reports its
setup: the match window, the symbol tables and the CRC-32 table must be
built at most once a run however many files it is given, by name, on
standard input or under `-r`, and one small file must not pay for a full
ring. One input page serves the whole run, whichever way it goes. Files
compressed in one run must give the bytes each gives alone.

`tools/match-work` counts the match search in a separate copy of the codec:
a match is compared eight bytes at a time. `tools/search-code` reads the
built Linux x86-64 binary for what the count cannot see: that the eight
bytes are one load.

`tools/bulk-work` counts, in another separate copy, how often the codec
goes round to move bytes that need no decision each: from a file into its
page, from there into the match ring, and in and out of stored blocks. Each
path must move words, not single bytes, and the last page of output must
be written without a copy of it first. It also counts how the symbols
of a block are written: hardly a call for each, and at most 0.6 stores for
each byte; and it holds blocks made by hand, at every bit and at the page's
end, to a writer that adds one bit at a time. A count cannot see what one round
costs, so on Linux `tools/copy-code` reads the release binary: each path
must hold a loop that loads eight or sixteen bytes and stores the same
register, with no call and no single-byte store inside it. The reader
of coded blocks must load its next eight bytes in one move, and their
writer must store them so. The lookup tables must be doubled four cells
at a time, and the reader's main loop must not ask whether a masked key is
negative.

`tools/file-memory` compares the peak for 500 small files with the peak
for one file that fills every buffer, compressing, decompressing, testing,
listing and under `-r`: the first may be at most 1 MiB higher, so memory
kept for each file fails.

`tools/speed` compares release huddle with GNU gzip on fixed, digest-checked
fixtures: `-dc` of a 77,359,205-byte corpus and `-1 -c`, `-6 -c`, `-9 -c`
of a 15,383,022-byte corpus. Release CPU is bounded at 12 times GNU's for
decompression and 6 times for compression. Each side contributes five
interleaved readings of its child's user plus system CPU; the ratio uses
the minimum on each side. Peak resident size is measured in separate
executions of the identical command under a small supervisor, so Python's
high-water mark is not inherited. The largest huddle peak must be at most
4 times the smallest GNU peak, chosen with at least twofold headroom over
the observed ratios when setting the bound. Every sample, spread, whole command and
binary digest is printed. These are fixture bounds, not a universal speed
or memory claim.

Both host gates enforce these release bounds and run the native binary
with `--report-only`: native CPU and peaks are observations, not resource
verdicts. On 2026-12-30 the release build took these multiples of GNU gzip
1.15's CPU time on those fixtures: on a Linux x86-64 machine 1.0 for
decompression and 1.5, 1.3 and 1.2 for compression at levels 1, 6 and 9; on
an Apple silicon one 0.8, and 1.6, 1.3 and 1.2.
`tools/speed-test.py` exercises the measurement and verdict failure paths.
`tools/memory` retains the separate 4 GiB plus one byte streaming check:
compressing zeros through a pipe, decompressing the member through another,
and holding huddle's peak resident size under 32 MiB each way. It runs in
the full Linux tier (`tools/gate --host linux --tier full`).
`tools/sweep check` (the gate's `sweep-table` leaf, on both hosts) rebuilds
the sweep's 21 inputs, refusing any whose SHA-256 differs from
`tools/sweep-inputs.json`, and requires the committed levels to stay within
the size bound on each input and no larger in total than GNU gzip's at each
level; on Linux GNU gzip's sizes are measured again and must equal the
record's. Two of the inputs come from the compiler's macOS release archive,
which `tools/sweep stage` fetches by its digest on every host and only
reads. `tools/sweep run` repeats the sweep on the host it runs on and
`tools/sweep select` applies the rule the levels were chosen by; the sweep
tier, dispatched by hand (`workflow_dispatch` with `tier: sweep`), runs both
after the Linux gate and prints where this host's choice differs from the
record's. CPU time is the host's own, so that difference is an observation,
never a verdict.
`tools/oracle --root` runs the rows that need root (owners kept); CI runs
them in their own step, as root in the oracle image with the checkout
read-only. Rows that wait on wolf-lang#687 print `BLOCKED` while huddle
refuses what GNU gzip does, and turn red once the two agree; where the host
will not make such a file name (macOS), they print `REFUSED`.
`tools/oracle --only NAME` (or `--prefix TEXT`) runs one comparison case (or
those whose names start so); compressed output is compared by rule, as
described above, and the size rows print each level's totals. Each program
is run by its name through PATH, as a shell runs it, so messages that print
the name as typed compare equal; `tools/oracle --self-test` (the gate's
`harness-self-test` leaf) runs GNU gzip against itself under a second set
of names, and against a gzip skewed on purpose so that each of the harness's
checks (variables, terminals, access times, links, stated results) is seen
to catch a difference. A case may also interrupt the program once an
output file has grown, by writing the interrupt character into the terminal
it runs on or by sending one signal to the program's own process, or close
its output pipe after a few bytes; the self-test holds both GNU gzip runs to
the same end and sees a gzip that ignores those signals differ. A case may
start with signals ignored, as `nohup` does, or with a limit on file size.
On Linux `tools/signal-sweep` sends a termination at every system call of a
run over three files, one run for each, and checks that no file is lost and
no unfinished output stays. It does so once more with a file that is passed
over, and it counts what each further small file costs: huddle looks for a
signal three times in every file, but prepares for signals once in a run, and
looks at each file once. An output's owner and mode are set through the open
file, not by its name.
`tools/probe` records GNU
gzip's own behaviour for review; its observations are not comparisons.

CI builds that image with no network: every package it installs is a file of
`ci/oracle-inputs.lock`, named by its size and SHA512 from Ubuntu's signed
package indexes. `ci/oracle-inputs` fetches the files first and takes each
from the first source that gives exactly those bytes: the Actions cache; the
archive's pool, which holds every version still current, is mirrored apart
from the others and says at once when it has a file no more; Launchpad's
librarian, which keeps every version ever published; and Ubuntu's snapshot
archive. The pool goes first because it stayed fast and whole through the
snapshot archive's outage of December 2026, when the librarian was slow too.
A source that fails two files in a row is asked last until it gives one
again; one that answers that it has no such file has not failed. A file no
source gives ends the step with `FETCH-FAILURE`, exit 75: a fetch failure,
not a verdict.

`ci/release-test.py --self-test` holds the program, package and changelog to
one version, checks the single-executable archive configuration and the
immutable workflow references, and exercises its negative controls.
`ci/release-smoke-test.py` checks the clean archive verifier's failure
paths. Both join the host gates. The release rehearsal builds and packs
both archives, runs their standalone smoke without a product checkout or
compiler, and compares exact roundtrip bytes with `tools/release-smoke`.
Its temporary alias links are never added to an archive. The tag workflow
runs the complete full gate before creating and checking a draft; it never
publishes. The public smoke checks anonymous downloads after publication.

## Sources

RFC 1950, 1951 and 1952; GNU gzip's manual and `--help`; POSIX.1-2024
`compress`; black-box runs of the pinned build. As design references only:
FreeBSD's `usr.bin/gzip` (BSD-2) and toybox's `gzip.c` and `lib/deflate.c`
(0BSD). No gzip, zlib, gnulib or busybox source is read; the release tarball
is a build input only. The codec in `src/zlib/` is den's, copied unchanged
at a pinned commit and checked by `tools/check-vendor`; it is the reference
the unit rows compare against. huddle's own streaming inflate and deflate in
`src/flate/` are derived from it, and the deflate's level settings come from
huddle's own measurements, not from another program's table.

## Licence

GPL-3.0 (`LICENSE`), with the training-data permission in
`LICENSE-TRAINING-DATA`.
