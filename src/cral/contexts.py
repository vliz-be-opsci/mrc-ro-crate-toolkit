"""Local and remote JSON-LD context loading."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from pyld import jsonld

RO_CRATE_CONTEXT = "https://w3id.org/ro/crate/1.3/context"
RO_CRATE_PROFILE = "https://w3id.org/ro/crate/1.3/"
MRC_CONTEXT = "https://w3id.org/vliz-be-opsci/crate-profiles/mrc-ro-profile/0.1/context"
MRC_PROFILE = "https://w3id.org/vliz-be-opsci/crate-profiles/mrc-ro-profile/0.1"
MRC_HAS_CLOSURE_GRAPH = (
    "https://w3id.org/vliz-be-opsci/crate-profiles/mrc-ro-profile/vocab#hasClosureGraph"
)

ContextSource = Path | Mapping[str, Any]


def _default_context_sources() -> dict[str, ContextSource]:
    project_root = Path(__file__).resolve().parents[2]
    ro_crate_context = (
        project_root / "reference-profiles" / "crate" / "1.3" / "context.json"
    )
    mrc_context = {
        "@context": {
            "madeBySensor": "http://www.w3.org/ns/sosa/madeBySensor",
            "madeBySystem": "http://www.w3.org/ns/sosa/madeBySystem",
            "ObservationCollection": "http://www.w3.org/ns/sosa/ObservationCollection",
            "RdfDataset": "http://rdfs.org/ns/void#Dataset",
            "hasClosureGraph": MRC_HAS_CLOSURE_GRAPH,
        }
    }
    return {
        RO_CRATE_CONTEXT: ro_crate_context,
        RO_CRATE_PROFILE: ro_crate_context,
        MRC_CONTEXT: mrc_context,
        MRC_PROFILE: mrc_context,
    }


class JsonLdContextLoader:
    """Resolve configured contexts locally and fetch other contexts remotely."""

    def __init__(self, contexts: Mapping[str, ContextSource] | None = None) -> None:
        self.contexts = _default_context_sources()
        if contexts:
            self.contexts.update(contexts)
        self._remote_loader = jsonld.requests_document_loader(timeout=10)

    def __call__(self, url: str, options: dict[str, Any]) -> dict[str, Any]:
        source = self.contexts.get(url)
        if source is None or (isinstance(source, Path) and not source.is_file()):
            return self._remote_loader(url, options)

        if isinstance(source, Path):
            document = json.loads(source.read_text(encoding="utf-8"))
        else:
            document = dict(source)

        return {"contextUrl": None, "documentUrl": url, "document": document}
