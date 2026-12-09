---
name: rete
description: Build and verify this project's binary `.rete` RDF graph artifacts with the `rete` CLI or `rete-graph` Python bindings, including Dataset Cards and named-graph preservation. Use when preparing or publishing `.rete` files from RDF data.
---

# Build a `.rete` RDF graph with the CLI or Python

For a file-to-file build, start with the standalone `rete` CLI: it is usually the shortest path from RDF files to a `.rete` artifact and exposes build options such as `--label-index`. Use the `rete-graph` Python package (`import rete_graph as rete`) when the graph is already in memory or the build needs to be integrated into Python code. Both routes produce an immutable `.rete` file.

## Project and upstream resources

- [CLI reference](https://caviri.github.io/rete/docs/cli.html): build, validation, and inspection commands, including `--label-index` and other CLI options.
- [CLI installation](https://caviri.github.io/rete/docs/install.html): supported installation methods and version compatibility.
- [Python API](https://caviri.github.io/rete/docs/python.html): exact Python interfaces, accepted graph objects, and current capabilities.
- [Python build tutorial](https://caviri.github.io/rete/docs/python-build-tutorial.html): the authoritative `Builder` walkthrough, card construction, verification, and scaling guidance.
- [Dataset Cards guide](https://caviri.github.io/rete/docs/dataset-cards.html) and [Dataset Card reference](https://caviri.github.io/rete/docs/dataset-card-reference.html): card fields, validation rules, and derived profile details.
- [Build tutorial](https://caviri.github.io/rete/docs/build-tutorial.html): worked build, output inspection, and cost comparison.
- [Rete source repository](https://github.com/caviri/rete): release notes and implementation when published docs need clarification. Rete is pre-1.0; check docs for the installed package version before relying on newer APIs or file-format compatibility.
- [Project dependency declaration](../../../pyproject.toml): this project declares `rete-graph>=0.7.0` and uses `pyoxigraph` for RDF handling.
- [Project build specification](../../../BUILDSPEC.md): the design requires provenance for triples via named graphs.
- [`CrateStore`](../../../src/cral/store/crate_store.py) and [`HarvestResult`](../../../src/cral/harvester/base.py): project RDF is represented as quads and source-specific named graphs. Preserve those graph names when exporting; do not flatten quads into an RDF graph that discards their contexts.

The current `pyproject.toml` declares `rete-graph`, but `uv.lock` does not yet list it as a resolved project dependency. Check/synchronize the lockfile before relying on locked `uv` installs.

## Build from files with the CLI

Install the CLI separately; installing Python's `rete-graph` package does not install the native `rete` command. The upstream installation guide documents `cargo install rete-cli --locked` and other options. Rete is pre-1.0, so pin a CLI release when reproducibility or compatibility with downstream readers matters, and check the format compatibility guidance before publishing.

For example, build an N-Quads dataset with an embedded Dataset Card and a label index:

```sh
rete build input.nq -o output.rete --card --label-index \
  --title "Actual dataset title" \
  --description "Describe the dataset and relevant caveats." \
  --license "Actual-SPDX-License" \
  --source "https://example.org/source-dataset"
```

Replace the example metadata with verified values. `--card` adds a Dataset Card with a derived profile; the title, description, license, source, and other card fields can be supplied as flags. Omit optional features such as `--label-index` when they are not needed. Check `rete build --help` for the installed version's exact flags.

The CLI detects RDF syntax from file extensions; use `--format` for a non-standard extension. N-Quads and TriG inputs retain their named graphs. For a folder of plain RDF files, the CLI creates a named graph per file; use `--graph-per-file` for a list of files when each file needs its own provenance graph. Avoid graph-collapsing options when source graph provenance must be retained. Use `rete validate input.nq` to check supported RDF syntax before a costly build, then `rete verify output.rete` and a representative `rete sparql` query to validate the artifact.

This CLI route is especially useful for large inputs and for CLI-only build features. The CLI supports streaming and memory-bounded builds; Python's in-memory builder is intended for small-to-medium graphs (the upstream tutorial suggests up to a few million triples). Keep the original RDF sources so the `.rete` file can be rebuilt.

## Build from an RDF graph with Python

Install the package in a standalone environment with `uv pip install 'rete-graph[rdflib]'` (or `python -m pip install 'rete-graph[rdflib]'`). In this project, use its declared dependency and synchronize the lockfile as needed. RDFLib is only needed if RDFLib objects are your input; `rete-graph` accepts any graph-like object that implements `.serialize()`.

Load the source with the correct RDF syntax, then pass the graph or dataset to the builder. Use an RDFLib `Dataset` for TriG/N-Quads or any input with named graphs; a plain `Graph` represents triples in the default graph.

```python
import rdflib
import rete_graph as rete

source = rdflib.Dataset()
source.parse("input.trig", format="trig")

builder = (
    rete.Builder()
    .add(source)
    .card(
        title="Replace with the real dataset title",
        description="Describe the dataset and relevant caveats.",
        license="Replace with the actual SPDX license identifier or license URL",
        source="https://example.org/source-dataset",
        created="2026-01-01",
    )
    .derive_card()
    .pyramid(algo="louvain")
)

builder.run()
print(builder.stats)

graph = builder.graph()
assert graph.quads == builder.stats["statements"]
assert graph.card()["title"] == "Replace with the real dataset title"

builder.export("output.rete")
```

Replace every example card value with verified metadata; do not claim a license or provenance that does not apply. `.card()` supplies curated metadata, while `.derive_card()` opts in to computed counts, classes, predicates, vocabularies, and other profile information. Build derivation costs extra graph passes. Counts and format metadata are generated automatically. `Builder.run()` creates the file image in memory, and `export()` writes it to disk.

For files rather than an in-memory graph, use `.add_file("input.ttl")`; the format is inferred from the suffix. `.add()` also accepts RDF text or a serializable graph object. Multiple sources can be added to one builder and are merged; N-Quads and RDFLib `Dataset` sources retain named graphs. Queries over named-graph data may need `GRAPH ?g { ... }` rather than a default-graph pattern.

Keep the pyramid enabled when its overview and `prefix_search()` features are needed. `.text_index()` is a separate, optional full-text index for literal search and `CONTAINS`; it increases artifact size.

## Python label-index limitation

The current upstream Python builder documentation exposes `.pyramid()`, `.text_index()`, and `.type_predicate()`, but does not document a Python `Builder` equivalent to the CLI's `--label-index`. Do not invent or call an undocumented `.label_index()` method. The Python pyramid supports its own label-prefix search, but it is not a guarantee that the standalone label-index section requested by `--label-index` is present.

If the source is already an in-memory Python dataset and a standalone label index is mandatory, serialize it to RDF text while preserving named graphs, then use the CLI workflow above:

```python
source.serialize(destination="input.nq", format="nquads")
```

The CLI indexes labels that are present in the RDF; it cannot create useful label entries if the graph has no label values.

## Verify and publish

Before publishing, open the exported file again with `rete.open("output.rete")` and check `quads`, `card()`, and a representative query against the expected data. When applicable, check `prefix_search()` for labels and `text_search()` only when a text index was built. The file is an immutable snapshot: changes to RDF or curated card metadata require a rebuild (or a deliberate card-only update using the documented CLI).

If hosting the artifact remotely, use a host that supports HTTP byte-range requests; browser readers also require suitable CORS headers. See the upstream [hosting guide](https://caviri.github.io/rete/docs/hosting.html).
