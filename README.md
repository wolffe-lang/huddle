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

Compression, listings (`-l`), `-v`, `-r`, `-S`, `-N` and the other options
are not there yet: each is refused by name, with status 1.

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
(`gzip -dc` of one large member, the least of five runs each) and prints the
ratio; the gate allows at most 50 times GNU gzip's, a loose bound that
catches a quadratic slowdown, not a performance target.
`tools/oracle --only NAME` runs one comparison case. `tools/probe` records GNU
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
at a pinned commit and checked by `tools/check-vendor`.

## Licence

GPL-3.0 (`LICENSE`), with the training-data permission in
`LICENSE-TRAINING-DATA`.
