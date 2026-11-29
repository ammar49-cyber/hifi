hifi.core — primitives layer.

Everything below hifi.core is dependency-free (stdlib only) and mirrors
the layers of Git's own architecture:

    hifi.core.hash      object id computation (SHA-1 / SHA-256)
    hifi.core.zlib       compression/decompression of stored objects
    hifi.core.objects   the four object types + the object database
    hifi.core.repo      repository discovery and .git layout
    hifi.core.fs        safe filesystem primitives (atomic writes, locking)
    hifi.core.time      timestamp encoding/decoding (unix ts + tz offset)

No module in hifi.core may import from hifi.commands or hifi.cli.
