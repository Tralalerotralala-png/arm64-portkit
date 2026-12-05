# Android media packaging rules

Small startup media is stored as `ZIP_STORED` when the platform decoder needs
random access. The builder records the compression method, uncompressed size,
and content digest in its receipt; it never records device identifiers. A
missing or undecodable movie must call the one-shot skip callback and dismiss
the error UI instead of re-triggering playback in a loop.
