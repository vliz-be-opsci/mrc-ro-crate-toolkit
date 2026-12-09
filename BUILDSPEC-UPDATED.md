# RO-Crate Uniform RDF Access Layer using .rete format

## 1. Goal

Build a **profile-agnostic** component that takes an RO-Crate and exposes all RDF data found in it (across multiple serializations) as a .rete binary file format. See `.agents/skills/rete/SKILL.md` for info on the .rete format.

Entrypoint: 
* ro-crate-metadata.json
* each metadata file adheres to a certain profile (all building on each other)
* a profile defines how to read any crate that adheres to it as well as potentially some resources that can be used to understand the content of the crate.

Here I have added two reference-profiles: crate/1.3, and mrc-ro-profile/0.1, for both the point of departure is ro-crate-metadata.json. These two are the starting point for what we want to achieve. We want to build this library such that the core components can be extended in the future to make something more general. But now we want to focus on the needs for the mrc-ro-profile.

An example RO-Crate conforming to the mrc-ro-profile/0.1 can be found at `example-crate/deployment-20261010-usv-gobelijn-01`. For each crate, we want to add the ro-crate-metadata.json to the final .rete format. In this example, we also want to add the resource pointed to by `https://w3id.org/vliz-be-opsci/crate-profiles/mrc-ro-profile/vocab#hasClosureGraph`.


## 2. Load context:
Configure which contexts can be found where. In this case we have the context for `https://w3id.org/ro/crate/1.3/` as well as for `https://w3id.org/vliz-be-opsci/crate-profiles/mrc-ro-profile/0.1`. In case we need others we might have to fetch those. Only use the context to resolve the identifiers of abbreviated json-ld terms. Not all terms/concepts in the context itself have to be added to the final graph.


## .rete format

### Data card
** Configure data card
* define which query results in what metadata on the data card 

## In summary
This should simplify the code in this repo massively. So be critical about what is already there and only keep what is truely useful.