# RO-Crate Uniform RDF Access Layer

## 1. Purpose

Build a **profile-agnostic** component that takes an RO-Crate and exposes all RDF data found in it (across multiple serializations) through one queryable store.

Entrypoint: 
* ro-crate-metadata.json
* each metadata file adheres to a certain profile (all building on each other)
* a profile defines how to read any crate that adheres to it as well as potentially some resources that can be used to understand the content of the crate.

## 2. Components

* in-memory graph store: 
    * uses oxigraph
    * should allow for ability to retrace the origin within the crate of each graph
    * should enable ability to indicate that a certain sourcs contains one or more shacl shapes. This will facilitate extracting all shacl shapes from the graph.
* Harvester: Multiple implementations of the same abstract harvester class for different serializations: json-ld, turtle, trig, rdf+xml, n-quads
* Crate explorer:
    * Creates a harvesting plan according to a configuration file
    * Explores the crates and adds those resources to the harvesting plan based on content negotation.
    * use dcterms:format and schema:encodingFormat, or dcterms:conformsTo
    * add ability to recursively explore crate. For example one ro-crate-metadata.json might contain a reference to a nested ro-crate-metadata.json. This should then also be explored and its contents added to the harvesting plan if any harvestable resources are found.
* configuration:
    * specifies which paths the crate explorer should take
    * e.g. "dcterms:format": "application/ld+json".
    * There can be multiple routes/formats to be followed.

* query engine: sends queries to the store. Queries can contain a reference to the original file/identifier of the harvested graph. In that case we only need to query that part of the graph.


## 3. Design principles

- **Provenance everywhere.** Every triple can be traced to a source resource, via its named graph.
- **Deterministic and reproducible.** Same crate + same config produces the same graphs (modulo timestamps), including blank node skolemisation.
- **Fail loudly, harvest tolerantly.** A single unparsable resource must not abort the harvest, but must be recorded as an issue (section 6.3) and surfaced in the result.
- **separation of concerns**: make architecture modular with clear interfaces between components
- **Implement in steps**: First decide on the different modules. THen the big classes required in each. Then the interfaces between them. THen define the required methods. The actual code/implementation of these methods is the last step that should be done. After each step, hand back over to the user for review.


## 4. Entry point

- Input: path to a crate directory (and optionally a zipped crate).
- Always start by parsing `ro-crate-metadata.json` (JSON-LD) as the first source. This file is the seed and is always harvested regardless of config.
- The ro-crate-metadata.json will list resources using `"hasPart"`, which is context-based shorthand for "http://schema.org/hasPart". These links can be followed to then determine which of the listed resources have the required content-specifications. 
