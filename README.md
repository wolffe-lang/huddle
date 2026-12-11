# huddle

`gzip`, `gunzip` and `zcat` written in [wolf](https://github.com/wolffe-lang/wolf-lang),
compared byte for byte with GNU gzip 1.15 built from its signed release
tarball.

| Platform | Coverage |
| --- | --- |
| Linux x86-64 | Ubuntu 24.04 oracle container; native and release builds and the gate |
| macOS arm64 | Native and release builds and the checks that need no oracle |

## Status

huddle decompresses: `gunzip FILE` in place (the mode and both times kept, a
partial output removed when the input is damaged, `-k` to keep the input),
`-c`, `zcat`, `gzip -d` from standard input and `-t`. Members are read one
after another through a streaming inflate that holds 64 KiB of input and a
32 KiB window, never the whole data. The comparison corpus decompresses GNU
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

Listings (`-l`), `-v`'s report, `-r`, `-S` and the other options are not
there yet: each is refused by name, with status 1.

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
   garbage ignored" warning (status 2) when it is followed by other bytes.
   huddle prints the listing line in both cases, with the warning and status
   2 in the second.
4. **A damaged later member in place.** When decompressing a file in place
   whose second or later member names an unknown compression method, GNU
   gzip writes the output, removes the compressed file and exits 1. huddle
   removes the partial output and keeps the compressed file, as GNU gzip
   does for every other damaged member, and exits 1.

The rows that hold items 3 and 4 arrive with the listing and the in-place
decompression.

Not yet supported, each refused by name: the other formats GNU gzip can read
(`compress`'s LZW and single-entry zip are planned; `pack` and LZH are not),
`--rsyncable`, and the shortening of a name that would pass the file system's
limit. File names that are not UTF-8 wait on wolf-lang#687.

## Building

    tools/fetch-toolchain        # the pinned wolf compiler, std and lupin
    tools/build --all            # target/native/huddle and target/release/huddle

## Testing

The oracle runs in the pinned Ubuntu container (`ci/oracle.Containerfile`,
dated package snapshot):

    tools/fetch-oracle           # build GNU gzip 1.15, check its digests
    tools/gate --host linux      # every acceptance leaf, one END line each

`tools/gate --host macos` runs the leaves that need no oracle.
`tools/speed` compares huddle's CPU time with GNU gzip's on the same host
(`gzip -dc` of one large member, and compressing at levels 1, 6 and 9, the
least of five runs each) and prints each ratio; the gate allows at most 50
times GNU gzip's, a loose bound that catches a quadratic slowdown, not a
performance target. `tools/memory` compresses 4 GiB and one byte of zeros
through a pipe and decompresses the member through another, and holds
huddle's peak resident size under 32 MiB each way; it runs in the full tier
(`tools/gate --host linux --tier full`).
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
the same end and sees a gzip that ignores those signals differ.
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
