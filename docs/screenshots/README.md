# Screenshots

## Protégé evidence

Captured from Protégé 5.6.9 (HermiT 1.4.3.456) with `ontology/lineage.owl` loaded.
Entities are shown by their IRI short name, so they match the queries in `queries/`.
The images are 2x renderings of the Protégé window contents (no operating-system title bar).

| Image | What it shows | Rubric evidence |
|---|---|---|
| `01-class-hierarchy.png` | Expanded class hierarchy; `Male` disjoint with `Female` | Classes, hierarchy, disjointness |
| `02-defined-class.png` | `Grandparent` with its EquivalentTo expression | Defined class / restrictions |
| `03-object-properties.png` | Object property tree; `ancestorOf`: Transitive, inverse, domain, range | Object properties |
| `04a-symmetric.png` | `marriedTo`: Symmetric, Irreflexive | Property characteristics |
| `04b-functional.png` | `hasFather`: Functional | Property characteristics |
| `05-data-properties.png` | `birthDate`: Functional, domain `Person`, range `xsd:dateTime` | Data properties |
| `06-individuals.png` | `Mahmoud_ElMasry` asserted types and property assertions (before reasoning) | Individuals |
| `07-inferred-assertions.png` | Inferred types and transitive `ancestorOf` (yellow) after HermiT | Reasoning |
| `07b-inferred-symmetric.png` | Inferred `marriedTo` on `Fatma_Hassan` (symmetry) | Reasoning |
| `08-reasoner-consistent.png` | Log of the HermiT run: inferences computed, no inconsistency | Consistency |
| `09-dl-query-ancestors.png` | `ancestorOf value Adam_ElMasry`: 6 instances | DL query |
| `10-dl-query-parents-of-many.png` | `hasChild min 2 Person`: 10 instances | DL query |
| `10b-dl-query-great-grandparents.png` | Nested `hasChild some` expression | DL query |
| `11-sparql-grandchildren.png` | `queries/sparql/01-*.rq`: 5 rows | SPARQL |
| `12-sparql-born-before-1980.png` | `queries/sparql/02-*.rq`: 11 rows | SPARQL with FILTER |
| `12b-sparql-children-per-parent.png` | `queries/sparql/03-*.rq`: 12 rows | SPARQL with COUNT / GROUP BY |
| `13-ontograf.png` | OntoGraf: classes, property arcs and sample individuals | Visualization |
| `14-ontograf-family.png` | OntoGraf: four generations of one family line | Visualization |

### Note on the SPARQL Query tab

In the stock Protégé 5.6.9 macOS download the SPARQL Query tab opens blank: the bundled RDF
library fails with `NoClassDefFoundError: com/google/common/base/Optional`. Screenshots 11–12b
were taken with a local copy of Protégé in which the line
`DynamicImport-Package: com.google.common.base` was added to the manifest of
`plugins/rdf-library-3.0.1.jar`. The ontology and queries are unchanged, and `make validate`
runs the same SPARQL files without Protégé.

The OntoGraf node positions were arranged by hand-picked coordinates for readability.

## Lineage Explorer

The web app in [`app/`](../../app/README.md), captured at a 1280×800 viewport.

| Image | What it shows |
|---|---|
| `app-tree.png` | Family tree of four generations with inferred class tags |
| `app-tree-arabic.png` | The same tree with Arabic labels |
| `app-person-card.png` | Person card: asserted facts in grey, inferred in violet |
| `app-why.png` | Why two people are second cousins, with the axiom |
| `app-relationship.png` | Relationship finder |
| `app-queries.png` | Saved DL and SPARQL queries with results |
| `app-add-person.png` | A person added in memory, with the new inferences |
| `app-break-it.png` | HermiT rejecting a contradicting fact |
| `app-map.png` | Birthplaces on the bundled map |
| `app-timeline.png` | Births, marriages and deaths |
