# Contributing

Issues and pull requests are welcome.

## Ground rules

- Edit `scripts/build_ontology.py`, never the files in `ontology/` or `results/`. Both are generated.
- Run `make build` and `make validate` before opening a pull request, and commit the regenerated files. CI fails if they are out of date.
- A new class or property needs an English `rdfs:label` and `rdfs:comment`. A new person needs English and Arabic labels.
- Stay within OWL 2 DL: no cardinality or characteristic restrictions on transitive or chain properties, and use `xsd:dateTime` for dates.
- Keep the data fictional. Do not add real people's personal details.
- Use [Conventional Commits](https://www.conventionalcommits.org/), for example `feat(ontology): add cousinOf`.

## Changing a query

Each query file records its expected answer (`Expected instances` for DL, `expected-rows-*` for SPARQL). Update it together with the query.
