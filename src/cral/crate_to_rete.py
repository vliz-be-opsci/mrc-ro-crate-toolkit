"""Convert local RO-Crates into `.rete` files."""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit

import rete_graph as rete
from pyld import jsonld
from pyoxigraph import DefaultGraph, NamedNode, Quad, RdfFormat, Store, parse

from .contexts import ContextSource, JsonLdContextLoader

SCHEMA = "http://schema.org/"

_MEDIA_TYPES = {
    "application/ld+json": RdfFormat.JSON_LD,
    "application/json-ld": RdfFormat.JSON_LD,
    "application/n-quads": RdfFormat.N_QUADS,
    "application/n-triples": RdfFormat.N_TRIPLES,
    "application/trig": RdfFormat.TRIG,
    "text/trig": RdfFormat.TRIG,
    "application/rdf+xml": RdfFormat.RDF_XML,
    "application/xml+rdf": RdfFormat.RDF_XML,
    "text/turtle": RdfFormat.TURTLE,
    "application/x-turtle": RdfFormat.TURTLE,
}
_SUFFIX_FORMATS = {
    ".jsonld": RdfFormat.JSON_LD,
    ".nq": RdfFormat.N_QUADS,
    ".nquads": RdfFormat.N_QUADS,
    ".nt": RdfFormat.N_TRIPLES,
    ".trig": RdfFormat.TRIG,
    ".rdf": RdfFormat.RDF_XML,
    ".xml": RdfFormat.RDF_XML,
    ".ttl": RdfFormat.TURTLE,
}

_NAME_PREDICATES = "<http://schema.org/name> <https://schema.org/name>"

DEFAULT_CARD_QUERIES = {
    "title": f"""SELECT ?value WHERE {{
        GRAPH ?graph {{
            <urn:cral:crate-root> ?name ?value .
            VALUES ?name {{ {_NAME_PREDICATES} }}
        }}
    }} LIMIT 1""",
    "description": f"""SELECT ?value WHERE {{
        GRAPH ?graph {{
            <urn:cral:crate-root> ?description ?value .
            VALUES ?description {{ <{SCHEMA}description> <https://schema.org/description> }}
        }}
    }} LIMIT 1""",
    "license": f"""SELECT ?value WHERE {{
        GRAPH ?graph {{
            <urn:cral:crate-root> ?license ?value .
            VALUES ?license {{ <{SCHEMA}license> <https://schema.org/license> }}
        }}
    }} LIMIT 1""",
}


def _values(value: object) -> Iterator[object]:
    if isinstance(value, list):
        yield from value
    else:
        yield value


def _encoding_formats(value: object) -> Iterator[str]:
    for item in _values(value):
        if isinstance(item, str):
            yield item.split(";", maxsplit=1)[0].strip().lower()
        elif isinstance(item, Mapping):
            identifier = item.get("@id")
            if isinstance(identifier, str):
                yield identifier.split(";", maxsplit=1)[0].strip().lower()


def _declared_formats(entity: Mapping[str, object]) -> Iterator[str]:
    for field in (
        "encodingFormat",
        "dcterms:format",
        "http://purl.org/dc/terms/format",
        "http://schema.org/encodingFormat",
        "https://schema.org/encodingFormat",
    ):
        yield from _encoding_formats(entity.get(field))


def _iter_identifiers(value: object) -> Iterator[str]:
    if isinstance(value, Mapping):
        identifier = value.get("@id")
        if isinstance(identifier, str):
            yield identifier
        for key, child in value.items():
            if key not in {"@id", "@context"}:
                yield from _iter_identifiers(child)
    elif isinstance(value, list):
        for child in value:
            yield from _iter_identifiers(child)


def _crate_root_iri(metadata: dict, metadata_path: Path) -> str:
    graph = metadata["@graph"]
    for entity in graph:
        if (
            not isinstance(entity, Mapping)
            or entity.get("@id") != "ro-crate-metadata.json"
        ):
            continue
        about = entity.get("about")
        if isinstance(about, Mapping) and isinstance(about.get("@id"), str):
            return urljoin(metadata_path.as_uri(), about["@id"])

    for entity in graph:
        if isinstance(entity, Mapping) and entity.get("@id") == "./":
            return urljoin(metadata_path.as_uri(), "./")

    for entity in graph:
        if not isinstance(entity, Mapping):
            continue
        identifier = entity.get("@id")
        entity_types = entity.get("@type", [])
        if isinstance(entity_types, str):
            entity_types = [entity_types]
        if not isinstance(entity_types, list):
            continue
        dataset_types = {
            "Dataset",
            "http://schema.org/Dataset",
            "https://schema.org/Dataset",
        }
        if isinstance(identifier, str) and dataset_types.intersection(entity_types):
            return urljoin(metadata_path.as_uri(), identifier)

    return urljoin(metadata_path.as_uri(), "./")


def _source_graph(crate_root: Path, source: Path) -> NamedNode:
    relative_path = source.relative_to(crate_root).as_posix()
    return NamedNode(f"urn:cral:source:{quote(relative_path, safe='/')}")


def _rdf_format(media_types: list[str], path: Path) -> RdfFormat | None:
    if media_types:
        return next(
            (_MEDIA_TYPES[item] for item in media_types if item in _MEDIA_TYPES), None
        )
    return _SUFFIX_FORMATS.get(path.suffix.lower())


class CrateBuilder:
    """Build `.rete` datasets from an RO-Crate directory.

    Context document URLs can be mapped to local JSON files or context
    documents. Other context URLs are fetched by PyLD when needed. By default,
    source and input named graphs are merged into the default graph; set
    ``create_named_graphs`` to ``True`` to preserve them.
    """

    def __init__(
        self,
        *,
        contexts: Mapping[str, ContextSource] | None = None,
        card_queries: Mapping[str, str] | None = None,
        create_named_graphs: bool = False,
    ) -> None:
        self._context_loader = JsonLdContextLoader(contexts)
        self._uses_default_card_queries = card_queries is None
        self._card_queries = dict(
            DEFAULT_CARD_QUERIES if card_queries is None else card_queries
        )
        self._create_named_graphs = create_named_graphs

    def build(self, crate_root: Path, output_path: Path) -> Path:
        """Convert *crate_root* and write the resulting `.rete` file."""
        crate_root = Path(crate_root).resolve()
        output_path = Path(output_path)
        if not crate_root.is_dir():
            raise FileNotFoundError(f"RO-Crate directory not found: {crate_root}")

        metadata_path = crate_root / "ro-crate-metadata.json"
        if not metadata_path.is_file():
            raise FileNotFoundError(f"RO-Crate metadata not found: {metadata_path}")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if not isinstance(metadata, dict) or not isinstance(
            metadata.get("@graph"), list
        ):
            raise ValueError(f"Invalid RO-Crate metadata graph: {metadata_path}")

        store = Store()
        resources = self._discover_resources(crate_root, metadata_path, metadata)
        for source_path, rdf_format in resources:
            self._load_source(crate_root, source_path, rdf_format, store)

        crate_root_iri = _crate_root_iri(metadata, metadata_path)
        card = self._dataset_card(store, crate_root.name, crate_root_iri)
        output_store = store
        if not self._create_named_graphs:
            output_store = Store()
            for quad in store:
                output_store.add(
                    Quad(quad.subject, quad.predicate, quad.object, DefaultGraph())
                )
        nquads = output_store.dump(format=RdfFormat.N_QUADS).decode("utf-8")
        builder = rete.Builder().add(nquads, "nq").card(**card).derive_card()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        builder.export(str(output_path))
        self._verify_export(output_path, builder.stats["statements"], card)
        return output_path

    def _discover_resources(
        self, crate_root: Path, metadata_path: Path, metadata: dict
    ) -> list[tuple[Path, RdfFormat]]:
        resources: dict[Path, RdfFormat] = {}
        pending_metadata = [(metadata_path, metadata)]
        visited_metadata = {metadata_path}

        while pending_metadata:
            current_path, current_metadata = pending_metadata.pop()
            declared_formats: dict[str, list[str]] = {}
            for entity in current_metadata["@graph"]:
                if not isinstance(entity, Mapping) or not isinstance(
                    entity.get("@id"), str
                ):
                    continue
                declared_formats[entity["@id"]] = list(_declared_formats(entity))

            for identifier in _iter_identifiers(current_metadata["@graph"]):
                source_path = self._local_resource_path(
                    crate_root, current_path.parent, identifier
                )
                if source_path is None or source_path == current_path:
                    continue
                media_types = declared_formats.get(identifier, [])
                rdf_format = _rdf_format(media_types, source_path)
                if rdf_format is None and source_path.suffix.lower() == ".json":
                    rdf_format = self._json_format(source_path)
                if rdf_format is None:
                    continue

                resources.setdefault(source_path, rdf_format)
                if (
                    rdf_format == RdfFormat.JSON_LD
                    and source_path not in visited_metadata
                ):
                    visited_metadata.add(source_path)
                    try:
                        document = json.loads(source_path.read_text(encoding="utf-8"))
                    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                        continue
                    if isinstance(document, dict) and isinstance(
                        document.get("@graph"), list
                    ):
                        pending_metadata.append((source_path, document))

        return [(metadata_path, RdfFormat.JSON_LD), *sorted(resources.items())]

    @staticmethod
    def _local_resource_path(
        crate_root: Path, base_dir: Path, identifier: str
    ) -> Path | None:
        parsed = urlsplit(identifier)
        if parsed.scheme or parsed.netloc or not parsed.path:
            return None
        relative_path = unquote(parsed.path)
        candidate = (base_dir / relative_path).resolve()
        if not candidate.is_relative_to(crate_root) or not candidate.is_file():
            return None
        return candidate

    @staticmethod
    def _json_format(path: Path) -> RdfFormat | None:
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return None
        return (
            RdfFormat.JSON_LD
            if isinstance(document, dict) and "@context" in document
            else None
        )

    def _load_source(
        self,
        crate_root: Path,
        source_path: Path,
        rdf_format: RdfFormat,
        store: Store,
    ) -> None:
        try:
            if rdf_format == RdfFormat.JSON_LD:
                document = json.loads(source_path.read_text(encoding="utf-8"))
                nquads = jsonld.to_rdf(
                    document,
                    options={
                        "base": source_path.as_uri(),
                        "documentLoader": self._context_loader,
                        "format": "application/n-quads",
                    },
                )
                quads = parse(
                    input=nquads,
                    format=RdfFormat.N_QUADS,
                    base_iri=source_path.as_uri(),
                )
            else:
                quads = parse(
                    input=source_path.read_bytes(),
                    format=rdf_format,
                    base_iri=source_path.as_uri(),
                )

            source_graph = _source_graph(crate_root, source_path)
            for quad in quads:
                graph_name = (
                    source_graph
                    if isinstance(quad.graph_name, DefaultGraph)
                    else quad.graph_name
                )
                store.add(Quad(quad.subject, quad.predicate, quad.object, graph_name))
        except Exception as error:
            raise ValueError(
                f"Could not parse RDF resource {source_path} as {rdf_format}"
            ) from error

    def _dataset_card(
        self, store: Store, fallback_title: str, crate_root_iri: str
    ) -> dict[str, str]:
        card: dict[str, str] = {}
        for field, query in self._card_queries.items():
            if self._uses_default_card_queries:
                query = query.replace("<urn:cral:crate-root>", f"<{crate_root_iri}>")
            results = store.query(query)
            row = next(iter(results), None)
            if row is None:
                continue
            try:
                value = row["value"]
            except KeyError as error:
                raise ValueError(
                    f"Card query for {field!r} must select a ?value variable"
                ) from error
            if value is not None:
                card[field] = value.value

        if not card.get("title"):
            card["title"] = fallback_title
        return card

    @staticmethod
    def _verify_export(
        output_path: Path, expected_quads: int, expected_card: Mapping[str, str]
    ) -> None:
        graph = rete.open(str(output_path))
        if graph.quads != expected_quads:
            raise RuntimeError(
                "The exported .rete dataset has an unexpected quad count"
            )
        actual_card = graph.card()
        if any(actual_card.get(key) != value for key, value in expected_card.items()):
            raise RuntimeError(
                "The exported .rete dataset has an unexpected Dataset Card"
            )


def build_crate(
    crate_root: Path,
    output_path: Path,
    *,
    contexts: Mapping[str, ContextSource] | None = None,
    card_queries: Mapping[str, str] | None = None,
    create_named_graphs: bool = False,
) -> Path:
    """Convert an RO-Crate to a `.rete` file."""
    return CrateBuilder(
        contexts=contexts,
        card_queries=card_queries,
        create_named_graphs=create_named_graphs,
    ).build(crate_root, output_path)
