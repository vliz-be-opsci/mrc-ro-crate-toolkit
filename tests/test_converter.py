"""Integration tests for RO-Crate to `.rete` conversion."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urljoin

import pytest
import rete_graph as rete

from cral import CrateBuilder, build_crate


def test_build_example_crate(example_crate: Path, tmp_path: Path) -> None:
    crate_root = example_crate
    output_path = build_crate(crate_root, tmp_path / "deployment.rete")

    graph = rete.open(str(output_path))
    card = graph.card()
    assert card["title"] == "Deployment example: Example deployment 01: USV Gobelijn"
    assert card["description"].startswith(
        "Example crate packaging an observation collection"
    )
    assert card["license"] == "https://creativecommons.org/licenses/by/4.0/"
    assert graph.query("ASK { ?s ?p ?o }")
    assert not graph.query("ASK { GRAPH ?g { ?s ?p ?o } }")
    assert graph.quads > 0


def test_build_crate_defaults_to_one_graph(example_crate: Path, tmp_path: Path) -> None:
    output_path = build_crate(example_crate, tmp_path / "merged.rete")

    graph = rete.open(str(output_path))
    assert (
        graph.card()["title"]
        == "Deployment example: Example deployment 01: USV Gobelijn"
    )
    assert graph.query("ASK { ?s ?p ?o }")
    assert not graph.query("ASK { GRAPH ?g { ?s ?p ?o } }")


def test_merged_graphs_keep_schema_from_multiple_sources(tmp_path: Path) -> None:
    crate_root = tmp_path / "multi-source-crate"
    crate_root.mkdir()
    (crate_root / "ro-crate-metadata.json").write_text(
        json.dumps(
            {
                "@context": {"@vocab": "http://schema.org/"},
                "@graph": [
                    {
                        "@id": "./",
                        "@type": "Dataset",
                        "name": "Multiple RDF sources",
                        "hasPart": [
                            {"@id": "first.ttl"},
                            {"@id": "second.ttl"},
                        ],
                    },
                    {"@id": "first.ttl", "encodingFormat": "text/turtle"},
                    {"@id": "second.ttl", "encodingFormat": "text/turtle"},
                ],
            }
        )
    )
    (crate_root / "first.ttl").write_text(
        "<https://example.test/first> a <https://example.test/ClassOne> .\n"
    )
    (crate_root / "second.ttl").write_text(
        "<https://example.test/second> a <https://example.test/ClassTwo> .\n"
    )

    merged_path = build_crate(crate_root, tmp_path / "merged.rete")
    merged_graph = rete.open(str(merged_path))
    merged_schema = merged_graph.schema()

    assert {class_iri for class_iri, _ in merged_schema["classes"]} >= {
        "https://example.test/ClassOne",
        "https://example.test/ClassTwo",
    }
    assert len(merged_graph.graph_names()) <= 1

    named_path = build_crate(
        crate_root, tmp_path / "named.rete", create_named_graphs=True
    )
    named_graph = rete.open(str(named_path))

    assert len(named_graph.graph_names()) > 1


@pytest.mark.parametrize(
    ("profile", "expected_title"),
    [
        ("crate/1.3", "RO-Crate specification 1.3"),
        ("mrc-ro-profile/0.1", "VLIZ MRC RO Crate Profile"),
    ],
)
def test_reference_profile_crates(
    profile: str, expected_title: str, tmp_path: Path
) -> None:
    crate_root = Path(__file__).parent.parent / "reference-profiles" / profile
    output_path = build_crate(crate_root, tmp_path / "profile.rete")

    graph = rete.open(str(output_path))
    assert graph.card()["title"] == expected_title
    assert graph.quads > 0


def test_configured_context_and_card_query(tmp_path: Path) -> None:
    crate_root = tmp_path / "crate"
    crate_root.mkdir()
    context_url = "https://example.test/ro-context"
    metadata = {
        "@context": [context_url],
        "@graph": [
            {
                "@id": "./",
                "@type": "Dataset",
                "name": "Context-mapped crate",
                "hasPart": [
                    {"@id": "closure.rdfdata"},
                    {"@id": "subcrate/ro-crate-metadata.json"},
                ],
            },
            {"@id": "closure.rdfdata", "dcterms:format": "application/trig"},
            {
                "@id": "subcrate/ro-crate-metadata.json",
                "encodingFormat": "application/ld+json",
            },
        ],
    }
    (crate_root / "ro-crate-metadata.json").write_text(json.dumps(metadata))
    (crate_root / "closure.rdfdata").write_text(
        "<https://example.test/subject> <https://example.test/predicate> "
        "<https://example.test/object> .\n"
        "<https://example.test/source-graph> {\n"
        "  <https://example.test/named-subject> "
        "<https://example.test/predicate> <https://example.test/named-object> .\n"
        "}\n"
    )
    nested_root = crate_root / "subcrate"
    nested_root.mkdir()
    (nested_root / "ro-crate-metadata.json").write_text(
        json.dumps(
            {
                "@context": [context_url],
                "@graph": [
                    {
                        "@id": "./",
                        "@type": "Dataset",
                        "name": "Nested crate",
                        "hasPart": {"@id": "nested.ttl"},
                    },
                    {"@id": "nested.ttl", "encodingFormat": "text/turtle"},
                ],
            }
        )
    )
    (nested_root / "nested.ttl").write_text(
        "<https://example.test/nested-subject> "
        "<https://example.test/predicate> <https://example.test/nested-object> .\n"
    )
    context_file = tmp_path / "context.json"
    context_file.write_text(
        json.dumps(
            {
                "@context": {
                    "Dataset": "http://schema.org/Dataset",
                    "name": "http://schema.org/name",
                    "hasPart": "http://schema.org/hasPart",
                    "encodingFormat": "http://schema.org/encodingFormat",
                    "dcterms": "http://purl.org/dc/terms/",
                }
            }
        )
    )

    crate_root_iri = urljoin((crate_root / "ro-crate-metadata.json").as_uri(), "./")
    builder = CrateBuilder(
        contexts={context_url: context_file},
        card_queries={
            "title": f"SELECT ?value WHERE {{ GRAPH ?g {{ "
            f"<{crate_root_iri}> <http://schema.org/name> ?value }} }} LIMIT 1"
        },
        create_named_graphs=True,
    )
    output_path = builder.build(crate_root, tmp_path / "custom.rete")
    graph = rete.open(str(output_path))

    assert graph.card()["title"] == "Context-mapped crate"
    assert graph.query(
        "ASK { GRAPH <urn:cral:source:closure.rdfdata> { "
        "<https://example.test/subject> <https://example.test/predicate> "
        "<https://example.test/object> } }"
    )
    assert graph.query(
        "ASK { GRAPH <https://example.test/source-graph> { "
        "<https://example.test/named-subject> <https://example.test/predicate> "
        "<https://example.test/named-object> } }"
    )
    assert graph.query(
        "ASK { GRAPH <urn:cral:source:subcrate/nested.ttl> { "
        "<https://example.test/nested-subject> <https://example.test/predicate> "
        "<https://example.test/nested-object> } }"
    )

    merged_output_path = CrateBuilder(
        contexts={context_url: context_file},
        card_queries={
            "title": f"SELECT ?value WHERE {{ GRAPH ?g {{ "
            f"<{crate_root_iri}> <http://schema.org/name> ?value }} }} LIMIT 1"
        },
        create_named_graphs=False,
    ).build(crate_root, tmp_path / "merged.rete")
    merged_graph = rete.open(str(merged_output_path))

    assert merged_graph.card()["title"] == "Context-mapped crate"
    assert merged_graph.query(
        "ASK { <https://example.test/subject> <https://example.test/predicate> "
        "<https://example.test/object> }"
    )
    assert merged_graph.query(
        "ASK { <https://example.test/named-subject> "
        "<https://example.test/predicate> <https://example.test/named-object> }"
    )
    assert merged_graph.query(
        "ASK { <https://example.test/nested-subject> "
        "<https://example.test/predicate> <https://example.test/nested-object> }"
    )
    assert not merged_graph.query("ASK { GRAPH ?g { ?s ?p ?o } }")


def test_missing_metadata_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="metadata"):
        build_crate(tmp_path, tmp_path / "missing.rete")
