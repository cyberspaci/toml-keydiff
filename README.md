# toml-keydiff

A small, offline Python CLI for comparing two TOML configuration files by flattened key path. It reports added, removed, and changed paths in stable order. **Values are hidden by default**, which makes ordinary diffs safer to paste into issues or CI logs.

## Requirements

- Python 3.11 or newer (uses the standard-library `tomllib` parser)
- No third-party dependencies and no network access

## Use

```sh
python toml_keydiff.py old.toml new.toml
python toml_keydiff.py old.toml new.toml --show-values
python -m unittest discover -s tests -v
```

Example default output:

```text
CHANGED /service/port
ADDED   /service/feature_flag
REMOVED /logging/format
```

Exit status is `0` when files match, `1` when differences are found, and `2` for invalid TOML or unreadable input. Errors do not echo document contents. `--show-values` deliberately prints Python representations of old/new values; do not use it with secrets in captured output.

## Path and comparison rules

- TOML tables are recursively flattened. Paths start with `/`; each key segment uses JSON Pointer escaping (`~` becomes `~0`, `/` becomes `~1`) so quoted TOML keys remain unambiguous.
- Scalars, dates/times, and arrays are leaves. Arrays (including arrays of tables) are compared as one value; the tool does not produce element-index diffs. Inline tables are parsed as tables and flattened.
- Empty nested tables are retained as leaves. An empty root document produces no paths.
- Type differences count as differences, including `true` versus `1`; comments, whitespace, key order, and formatting do not.

## Privacy and limits

Both files are read locally and no data is uploaded or written. In the default mode, value contents are omitted from output; filenames and key paths remain visible. TOML parser diagnostics are reduced to a generic invalid-file message to avoid leaking input snippets. This is a structural key/value diff, not a semantic application-config validator: it does not resolve environment variables, merge overlays, apply defaults, or infer whether a change is safe. Review `--show-values` output before sharing it.

## Sample

The synthetic files under `samples/` demonstrate changed, added, and removed settings. Their values are placeholders, not credentials.

## License

MIT; see [LICENSE](LICENSE).
