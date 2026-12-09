# Changelog

## Unreleased — 0.1.0

- Decompress: `gunzip`, `zcat`, `gzip -d`, `-c`, `-k` and `-t`, through a
  streaming inflate derived from den's and a CRC-32 written from RFC 1952.
  Members follow one another; the trailer's CRC-32 and length are checked
  and reported in GNU gzip's words. The option parser follows GNU's grammar
  for the options there are, and refuses the rest by name.

- Start the repository: the wolf 0.2.45 and GNU gzip 1.15 pins, continuous
  integration, a comparison harness with no cases, a probe that records GNU
  gzip's own behaviour, and den's deflate and inflate copied unchanged. The
  program prints its version and refuses everything else.
