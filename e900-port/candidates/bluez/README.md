# ATT MTU candidate promoted to source integration

Canonical implementation: `e900-port/patches/bluez/0001-opt-in-att-mtu23.patch`.
Canonical test: `e900-port/tests/check-bt-att-mtu.py`.

The old candidate copies were removed to keep one implementation. The decoder
installer now selects the patch and image service policy. Host checks do not
replace the pending ARM build and source-built hardware validation. The current
box still runs the separately archived temporary binary module.

`source.json` records the initial candidate provenance; current pinned Git fixture
is in `tests/source-fixtures.json` (BlueZ5.75, file verified byte-for-byte against
its release source).
