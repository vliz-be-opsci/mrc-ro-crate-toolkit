## MRC RO-Crate Toolkit

MRC RO-Crate Toolkit converts an RO-Crate directory into an immutable `.rete`
RDF dataset. It always reads `ro-crate-metadata.json` first, then includes
referenced local RDF resources it recognizes by `encodingFormat`, `dcterms:format`, or file
extension, including from nested RO-Crate metadata. Non-RDF payloads such as
CSV files are ignored. By default, all source and input named graphs are merged
into the default graph. Set `create_named_graphs=True` to give each source a
deterministic named graph (`urn:cral:source:<crate-relative-path>`) and preserve
named graphs already present in TriG or N-Quads inputs:

```python
from pathlib import Path

from cral import build_crate

build_crate(
    Path("example-crate/deployment-20261010-usv-gobelijn-01"),
    Path("deployment.rete"),
    create_named_graphs=True,
)
```

`CrateBuilder` provides the same operation when context documents or Dataset
Card queries need customization:

```python
from pathlib import Path

from cral import CrateBuilder

builder = CrateBuilder(
    contexts={
        "https://example.org/context": Path("contexts/example.json"),
    },
    card_queries={
        "title": (
            "SELECT ?value WHERE { GRAPH ?g { "
            "?s <https://schema.org/name> ?value } } LIMIT 1"
        ),
    },
)
builder.build(Path("my-crate"), Path("my-crate.rete"))
```

`CrateBuilder` accepts the same `create_named_graphs` option as `build_crate`;
it defaults to `False`, placing all triples in the default graph, including
triples from named graphs in TriG or N-Quads resources. Set it to `True` to
preserve source and input named graphs.

Context mappings are used only to expand JSON-LD terms; context documents are
not copied into the graph. Unmapped context URLs are fetched by PyLD. Card
query mappings associate `.rete` Dataset Card fields with SPARQL `SELECT`
queries that return a `?value` binding. The defaults query the crate's Dataset
name, description, and license; the crate directory name is used as a title
fallback. The builder derives the card profile, exports the file, and reopens
it to verify its quad count and curated card values.

When a crate contains nested datasets, custom card queries should constrain
their subject to the intended dataset rather than matching every `schema:Dataset`.

Supported RDF formats include JSON-LD, Turtle, TriG, N-Triples, N-Quads, and
RDF/XML. The JSON-LD context defaults cover RO-Crate 1.3 and the MRC profile's
`hasClosureGraph` term; additional context URLs can be mapped to local files
or document dictionaries.