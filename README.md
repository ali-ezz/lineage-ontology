<div align="center">

<img src="docs/assets/banner.svg" alt="Lineage: an OWL 2 knowledge base for family trees" width="100%">

[![Validate](https://github.com/ali-ezz/lineage-ontology/actions/workflows/validate.yml/badge.svg)](https://github.com/ali-ezz/lineage-ontology/actions/workflows/validate.yml)
[![Documentation](https://img.shields.io/badge/docs-ali--ezz.github.io-1f6feb)](https://ali-ezz.github.io/lineage-ontology/lineage/)
![OWL 2 DL](https://img.shields.io/badge/OWL_2-DL-1f6feb)
![Reasoner: HermiT](https://img.shields.io/badge/reasoner-HermiT-0d9488)
![Protégé 5.6](https://img.shields.io/badge/Prot%C3%A9g%C3%A9-5.6-7c3aed)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)
[![License: MIT + CC BY 4.0](https://img.shields.io/badge/license-MIT_%2B_CC_BY_4.0-64748b)](#license)

[Documentation](https://ali-ezz.github.io/lineage-ontology/lineage/) · [Quick start](#quick-start) · [Model](#model) · [Kinship extension](#kinship-extension) · [Lineage Explorer](#lineage-explorer) · [Queries](#queries) · [Screenshots](#screenshots) · [Design note](docs/DESIGN.md)

</div>

---

**Lineage** is a genealogy ontology in OWL 2 DL. It describes four generations of the fictional Egyptian El-Masry family, and it stores very little about kinship: who each person's father and mother are, plus one direction of each marriage and sibling link. The HermiT reasoner works out the rest.

| Nobody typed this in | How the reasoner gets it |
|---|---|
| Mahmoud is an ancestor of Adam, his great-grandson | `ancestorOf` is **transitive** and includes every `hasChild` link |
| Fatma is married to Mahmoud, Sara is a sibling of Omar | `marriedTo` and `siblingOf` are **symmetric** |
| Omar has a grandparent called Mahmoud | **property chain** `hasParent ∘ hasParent` |
| Who is a `Grandparent`, a `ParentOfMany`, `EgyptianBorn` | **defined classes**, classified automatically |

<div align="center">
<img src="docs/screenshots/14-ontograf-family.png" alt="OntoGraf view in Protégé of four generations of the El-Masry family" width="85%">
<br><sub>Four generations of one family line, drawn by OntoGraf in Protégé.</sub>
</div>

## Highlights

- **18 classes** (8 primitive, 10 defined), **14 object properties**, **13 data properties**
- **46 individuals**, 20 of them people, with **314 property assertions** and English and Arabic labels
- **20 restrictions** using `some`, `only`, `value`, `min`, `max` and `exactly`
- **9 DL queries** and **8 SPARQL queries**, each with a checked expected result
- A [kinship extension](#kinship-extension) adds **cousins, aunts and uncles, nephews, nieces and in-laws** (12 object properties, 6 classes, **7 SWRL rules**) without changing the base file
- [Lineage Explorer](#lineage-explorer), a local web app, shows the family tree, **why** each fact was inferred, and what HermiT rejects (`make app`)
- **102 of 102 automated checks** pass in `make validate` and **44 API tests** in `make test-app`, including negative tests: a second father, a second birthplace or a female Adam each make the ontology inconsistent
- One Python source of truth that rebuilds the RDF/XML and Turtle files byte for byte

## The family

```mermaid
flowchart TD
  classDef male fill:#dbeafe,stroke:#1d4ed8,color:#111
  classDef female fill:#fce7f3,stroke:#be185d,color:#111
  classDef union fill:#fff,stroke:#999,color:#555

  mahmoud["Mahmoud El-Masry<br/>1928–2001 · Tanta · Farmer"]:::male
  fatma["Fatma Hassan<br/>1932–2010 · Tanta · Homemaker"]:::female
  ahmed["Ahmed El-Masry<br/>1952 · Tanta · Civil engineer"]:::male
  aisha["Aisha Farouk<br/>1956 · Alexandria · Physician"]:::female
  mona["Mona El-Masry<br/>1955 · Tanta · Teacher"]:::female
  khaled["Khaled Abdelrahman<br/>1950–2019 · Cairo · Accountant"]:::male
  youssef["Youssef El-Masry<br/>1960 · Cairo · Lawyer"]:::male
  nadia["Nadia Saleh<br/>1963 · Giza · Pharmacist"]:::female
  omar["Omar El-Masry<br/>1978 · Alexandria · Software engineer"]:::male
  laila["Laila Mostafa<br/>1981 · Mansoura · Teacher"]:::female
  sara["Sara El-Masry<br/>1982 · Alexandria · Architect"]:::female
  hana["Hana Abdelrahman<br/>1979 · Cairo · Physician"]:::female
  mostafa["Mostafa Ibrahim<br/>1976 · Giza · Civil engineer"]:::male
  tarek["Tarek Abdelrahman<br/>1985 · Cairo · Journalist"]:::male
  karim["Karim El-Masry<br/>1990 · Cairo · Data scientist"]:::male
  adam["Adam El-Masry<br/>2008 · Cairo · Student"]:::male
  mariam["Mariam El-Masry<br/>2011 · Cairo · Student"]:::female
  yasmin["Yasmin El-Masry<br/>2016 · London · Student"]:::female
  ziad["Ziad Ibrahim<br/>2010 · Cairo · Student"]:::male
  salma["Salma Ibrahim<br/>2013 · Giza · Student"]:::female

  m1(("⚭ 1950")):::union
  m2(("⚭ 1976")):::union
  m3(("⚭ 1977")):::union
  m4(("⚭ 1988")):::union
  m5(("⚭ 2006")):::union
  m6(("⚭ 2008")):::union

  mahmoud --- m1
  fatma --- m1
  m1 --> ahmed & mona & youssef
  ahmed --- m2
  aisha --- m2
  m2 --> omar & sara
  khaled --- m3
  mona --- m3
  m3 --> hana & tarek
  youssef --- m4
  nadia --- m4
  m4 --> karim
  omar --- m5
  laila --- m5
  m5 --> adam & mariam & yasmin
  mostafa --- m6
  hana --- m6
  m6 --> ziad & salma
```

## Model

### Classes

Solid arrows are subclass links, asserted or inferred. Classes marked *≡* are defined by a necessary and sufficient condition, so the reasoner fills them.

```mermaid
flowchart LR
  classDef defined fill:#ccfbf1,stroke:#0f766e,color:#111
  Thing["owl:Thing"]
  Thing --> Person
  Thing --> Place
  Thing --> Occupation
  Place --> Country
  Place --> Governorate
  Place --> City
  Person --> Male
  Person --> Female
  Person --> Parent["≡ Parent"]:::defined
  Person --> Grandchild["≡ Grandchild"]:::defined
  Person --> MarriedPerson["≡ MarriedPerson"]:::defined
  Person --> DeceasedPerson["≡ DeceasedPerson"]:::defined
  Person --> EgyptianBorn["≡ EgyptianBorn"]:::defined
  Parent --> Father["≡ Father"]:::defined
  Parent --> Mother["≡ Mother"]:::defined
  Parent --> ParentOfMany["≡ ParentOfMany"]:::defined
  Parent --> Grandparent["≡ Grandparent"]:::defined
  Grandparent --> GreatGrandparent["≡ GreatGrandparent"]:::defined
  Male --> Father
  Female --> Mother
```

`Male` and `Female` are disjoint and cover `Person`. `Person`, `Place` and `Occupation` are pairwise disjoint, and so are `Country`, `Governorate` and `City`.

### Object properties

| Property | Domain → Range | Characteristics | Inverse / super-property / chain |
|---|---|---|---|
| `hasParent` | Person → Person | Asymmetric | inverse of `hasChild`; ⊑ `descendantOf` |
| `hasChild` | Person → Person | — | inverse of `hasParent`; ⊑ `ancestorOf` |
| `hasFather` | Person → Male | **Functional** | ⊑ `hasParent` |
| `hasMother` | Person → Female | **Functional** | ⊑ `hasParent` |
| `ancestorOf` | Person → Person | **Transitive** | inverse of `descendantOf` |
| `descendantOf` | Person → Person | **Transitive** | inverse of `ancestorOf` |
| `hasGrandparent` | Person → Person | — | chain `hasParent ∘ hasParent`; ⊑ `descendantOf` |
| `hasGrandchild` | Person → Person | — | inverse of `hasGrandparent`; ⊑ `ancestorOf` |
| `marriedTo` | Person → Person | **Symmetric**, Irreflexive | — |
| `siblingOf` | Person → Person | **Symmetric**, Irreflexive | — |
| `bornIn` | Person → Place | **Functional** | — |
| `livesIn` | Person → Place | — | — |
| `hasOccupation` | Person → Occupation | — | — |
| `locatedIn` | Place → Place | **Transitive** | — |

The 13 data properties, all restrictions and the class definitions are listed in the [design note](docs/DESIGN.md).

## Kinship extension

[`ontology/lineage-kinship.owl`](ontology/lineage-kinship.owl) imports the base ontology and adds the wider family. The base file is unchanged, and [`catalog-v001.xml`](ontology/catalog-v001.xml) resolves the import to the local copy.

| Added | How it is inferred |
|---|---|
| `hasBloodSibling` | every `siblingOf` link, plus any two different people who share a parent (SWRL) |
| `hasAuntOrUncle`, `hasNephewOrNiece` | chain `hasParent ∘ hasBloodSibling` and its inverse |
| `hasFirstCousin`, `hasSecondCousin` | longer property chains |
| `hasParentInLaw`, `hasChildInLaw`, `hasSiblingInLaw` | chains through `marriedTo`, and an inverse |
| `hasUncle`, `hasAunt`, `hasNephew`, `hasNiece` | SWRL rules that filter by gender |
| `Uncle`, `Aunt`, `Cousin`, `LivingPerson` | defined classes |
| `Orphan`, `Widowed` | SWRL rules |

| DL query | Instances |
|---|---|
| `hasFirstCousin value Omar_ElMasry` | Hana, Karim, Tarek |
| `hasSecondCousin value Adam_ElMasry` | Salma, Ziad |
| `Aunt` | Mona, Sara |
| `Orphan` | Ahmed, Mona, Youssef |
| `Widowed` | Mona |
| `hasChildInLaw value Laila_Mostafa` | Ahmed, Aisha |

Six DL and three SPARQL queries are in [`queries/kinship/`](queries/kinship). In Protégé, open `ontology/lineage-kinship.owl` from a clone, start HermiT, and use **DL Query**; the rules are listed in the **SWRLTab**. The reasons behind the design are in the [design note](docs/DESIGN.md#kinship-extension).

## Lineage Explorer

A local web app over both ontology files. A small Flask server loads them with Owlready2 and reasons with HermiT; the front end is plain HTML, CSS, JavaScript and SVG, and works offline. Nothing is ever written to the ontology files.

```bash
make app    # then open http://127.0.0.1:8404/
```

<table>
<tr>
<td width="50%" align="center"><a href="docs/screenshots/app-tree.png"><img src="docs/screenshots/app-tree.png" alt="Lineage Explorer family tree with inferred class tags" width="100%"></a><br><sub>Family tree with inferred classes</sub></td>
<td width="50%" align="center"><a href="docs/screenshots/app-person-card.png"><img src="docs/screenshots/app-person-card.png" alt="Person card separating asserted and inferred facts" width="100%"></a><br><sub>Asserted (grey) and inferred (violet) facts</sub></td>
</tr>
<tr>
<td width="50%" align="center"><a href="docs/screenshots/app-why.png"><img src="docs/screenshots/app-why.png" alt="Explanation of why two people are second cousins" width="100%"></a><br><sub><b>Why?</b> the chain behind an inference</sub></td>
<td width="50%" align="center"><a href="docs/screenshots/app-break-it.png"><img src="docs/screenshots/app-break-it.png" alt="HermiT rejecting a second father as inconsistent" width="100%"></a><br><sub><b>Break it:</b> HermiT rejects a second father</sub></td>
</tr>
</table>

It also has a relationship finder, one-click DL and SPARQL queries, adding a person, and a birthplace map with a timeline. Features, API and a 5-minute demo script are in [`app/README.md`](app/README.md).

## Queries

### DL query: every ancestor of Adam

```text
ancestorOf value Adam_ElMasry
```

| Individual | How |
|---|---|
| Ahmed_ElMasry | inferred |
| Aisha_Farouk | inferred |
| Fatma_Hassan | inferred |
| Laila_Mostafa | inferred |
| Mahmoud_ElMasry | inferred |
| Omar_ElMasry | inferred |

### SPARQL: grandchildren of Mahmoud

```sparql
PREFIX lin:  <https://ali-ezz.github.io/lineage-ontology/lineage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?grandchild ?name ?birthDate
WHERE {
  ?grandchild (lin:hasFather|lin:hasMother)/(lin:hasFather|lin:hasMother) lin:Mahmoud_ElMasry ;
              rdfs:label ?name ;
              lin:birthDate ?birthDate .
  FILTER (lang(?name) = "en")
}
ORDER BY ?birthDate
```

| grandchild | name | birthDate |
|---|---|---|
| Omar_ElMasry | Omar El-Masry | 1978-04-18 |
| Hana_Abdelrahman | Hana Abdelrahman | 1979-06-09 |
| Sara_ElMasry | Sara El-Masry | 1982-11-05 |
| Tarek_Abdelrahman | Tarek Abdelrahman | 1985-03-22 |
| Karim_ElMasry | Karim El-Masry | 1990-10-01 |

This version walks the asserted links, so it also works without a reasoner. [`08-grandchildren-inferred.rq`](queries/sparql/08-grandchildren-inferred.rq) asks for `hasGrandparent` instead: it returns **0 rows** on the raw file and **5 rows** on HermiT's inferences.

All queries are in [`queries/`](queries), with generated results in [`results/`](results) and the full check list in [`results/validation-report.md`](results/validation-report.md).

## Quick start

### Browse online

The ontology IRI resolves to generated documentation: [ali-ezz.github.io/lineage-ontology/lineage](https://ali-ezz.github.io/lineage-ontology/lineage/), with an anchor for every class, property and individual (for example [`lin:Grandparent`](https://ali-ezz.github.io/lineage-ontology/lineage/#Grandparent)). The files are at stable URLs: [`lineage.owl`](https://ali-ezz.github.io/lineage-ontology/lineage.owl) and [`lineage.ttl`](https://ali-ezz.github.io/lineage-ontology/lineage.ttl). In Protégé, **File → Open from URL** accepts the `.owl` address. GitHub Pages serves static files only, so there is no content negotiation: the IRI always returns HTML.

### Explore in Protégé

```bash
git clone https://github.com/ali-ezz/lineage-ontology.git
```

1. Open [`ontology/lineage.owl`](ontology/lineage.owl) in [Protégé](https://protege.stanford.edu/) 5.6.
2. Choose **Reasoner → HermiT**, then **Reasoner → Start reasoner**.
3. In the **DL Query** tab, paste a query from [`queries/dl/`](queries/dl) and tick **Instances**.

> [!NOTE]
> In the stock Protégé 5.6.9 macOS download the **SPARQL Query** tab opens blank because of a packaging bug in a bundled plugin. The [screenshot notes](docs/screenshots/README.md#note-on-the-sparql-query-tab) describe a one-line fix. `make validate` runs the same SPARQL files without Protégé.

### Run the web app

With the same requirements as below, `make app` starts [Lineage Explorer](#lineage-explorer) on http://127.0.0.1:8404/. The first reasoning run takes a few seconds.

### Validate from the command line

You need Python 3.10+, Java 17+ on your `PATH`, and `make`.

```bash
make validate
```

The first run creates `.venv` and installs the pinned requirements. HermiT ships inside Owlready2, so there is nothing else to install. `make build` and `make kinship` regenerate the ontology files, `make test-app` runs the app's tests, `make docs` builds the documentation site into `site/`, and `make help` lists the targets.

## Screenshots

<details>
<summary><b>18 captures from Protégé 5.6.9</b> (click to expand, then click an image for full size)</summary>

<br>

<table>
<tr>
<td width="33%" align="center"><a href="docs/screenshots/01-class-hierarchy.png"><img src="docs/screenshots/01-class-hierarchy.png" alt="Class hierarchy, with Male disjoint with Female" width="100%"></a><br><sub>Class hierarchy, with Male disjoint with Female</sub></td>
<td width="33%" align="center"><a href="docs/screenshots/02-defined-class.png"><img src="docs/screenshots/02-defined-class.png" alt="Defined class Grandparent" width="100%"></a><br><sub>Defined class <code>Grandparent</code></sub></td>
<td width="33%" align="center"><a href="docs/screenshots/03-object-properties.png"><img src="docs/screenshots/03-object-properties.png" alt="Object properties: ancestorOf" width="100%"></a><br><sub>Object properties: <code>ancestorOf</code></sub></td>
</tr>
<tr>
<td width="33%" align="center"><a href="docs/screenshots/04a-symmetric.png"><img src="docs/screenshots/04a-symmetric.png" alt="Symmetric and irreflexive marriedTo" width="100%"></a><br><sub>Symmetric and irreflexive <code>marriedTo</code></sub></td>
<td width="33%" align="center"><a href="docs/screenshots/04b-functional.png"><img src="docs/screenshots/04b-functional.png" alt="Functional hasFather" width="100%"></a><br><sub>Functional <code>hasFather</code></sub></td>
<td width="33%" align="center"><a href="docs/screenshots/05-data-properties.png"><img src="docs/screenshots/05-data-properties.png" alt="Data property birthDate" width="100%"></a><br><sub>Data property <code>birthDate</code></sub></td>
</tr>
<tr>
<td width="33%" align="center"><a href="docs/screenshots/06-individuals.png"><img src="docs/screenshots/06-individuals.png" alt="An individual before reasoning" width="100%"></a><br><sub>An individual before reasoning</sub></td>
<td width="33%" align="center"><a href="docs/screenshots/07-inferred-assertions.png"><img src="docs/screenshots/07-inferred-assertions.png" alt="Inferred types and ancestors" width="100%"></a><br><sub>Inferred types and ancestors</sub></td>
<td width="33%" align="center"><a href="docs/screenshots/07b-inferred-symmetric.png"><img src="docs/screenshots/07b-inferred-symmetric.png" alt="Marriage inferred by symmetry" width="100%"></a><br><sub>Marriage inferred by symmetry</sub></td>
</tr>
<tr>
<td width="33%" align="center"><a href="docs/screenshots/08-reasoner-consistent.png"><img src="docs/screenshots/08-reasoner-consistent.png" alt="HermiT log: no inconsistency" width="100%"></a><br><sub>HermiT log: no inconsistency</sub></td>
<td width="33%" align="center"><a href="docs/screenshots/09-dl-query-ancestors.png"><img src="docs/screenshots/09-dl-query-ancestors.png" alt="DL query: ancestors of Adam" width="100%"></a><br><sub>DL query: ancestors of Adam</sub></td>
<td width="33%" align="center"><a href="docs/screenshots/10-dl-query-parents-of-many.png"><img src="docs/screenshots/10-dl-query-parents-of-many.png" alt="DL query: parents of many" width="100%"></a><br><sub>DL query: parents of many</sub></td>
</tr>
<tr>
<td width="33%" align="center"><a href="docs/screenshots/10b-dl-query-great-grandparents.png"><img src="docs/screenshots/10b-dl-query-great-grandparents.png" alt="DL query: great-grandparents" width="100%"></a><br><sub>DL query: great-grandparents</sub></td>
<td width="33%" align="center"><a href="docs/screenshots/11-sparql-grandchildren.png"><img src="docs/screenshots/11-sparql-grandchildren.png" alt="SPARQL: grandchildren" width="100%"></a><br><sub>SPARQL: grandchildren</sub></td>
<td width="33%" align="center"><a href="docs/screenshots/12-sparql-born-before-1980.png"><img src="docs/screenshots/12-sparql-born-before-1980.png" alt="SPARQL: born before 1980" width="100%"></a><br><sub>SPARQL: born before 1980</sub></td>
</tr>
<tr>
<td width="33%" align="center"><a href="docs/screenshots/12b-sparql-children-per-parent.png"><img src="docs/screenshots/12b-sparql-children-per-parent.png" alt="SPARQL: children per parent" width="100%"></a><br><sub>SPARQL: children per parent</sub></td>
<td width="33%" align="center"><a href="docs/screenshots/13-ontograf.png"><img src="docs/screenshots/13-ontograf.png" alt="OntoGraf: classes and arcs" width="100%"></a><br><sub>OntoGraf: classes and arcs</sub></td>
<td width="33%" align="center"><a href="docs/screenshots/14-ontograf-family.png"><img src="docs/screenshots/14-ontograf-family.png" alt="OntoGraf: four generations" width="100%"></a><br><sub>OntoGraf: four generations</sub></td>
</tr>
</table>

</details>

## Project structure

```text
lineage-ontology/
├── ontology/
│   ├── lineage.owl          RDF/XML, open this in Protégé
│   ├── lineage.ttl          Turtle, for reading and diffs
│   └── lineage-kinship.*    extension that imports the base
├── scripts/
│   ├── build_ontology.py    source of truth
│   ├── build_kinship.py     source of the extension
│   ├── validate.py          HermiT, DL, SPARQL and structural checks
│   └── build_docs.py        HTML documentation site (GitHub Pages)
├── queries/
│   ├── dl/                  9 DL queries (Manchester syntax)
│   ├── sparql/              8 SPARQL queries
│   └── kinship/             6 DL and 3 SPARQL queries
├── app/                     Lineage Explorer (Flask, static front end, tests)
├── results/                 generated by make validate
├── docs/
│   ├── DESIGN.md            model description
│   ├── screenshots/         Protégé and app captures
│   └── assets/              banner and social preview
├── report/                  project report (PDF and HTML source)
├── .github/workflows/       CI: validate, test, publish the docs site
└── Makefile
```

## Extending the family

1. Add a row to `PEOPLE` in [`scripts/build_ontology.py`](scripts/build_ontology.py), and if needed to `MARRIAGES` or `SIBLINGS`. Assert only the father and mother.
2. Run `make build`.
3. Run `make validate`. Queries record their expected answers, so a new relative will make some of them fail until you update the `Expected instances` or `expected-rows-*` lines in [`queries/`](queries).

See [CONTRIBUTING.md](CONTRIBUTING.md) for conventions.

## Course context

Built for **DSC404 Knowledgebase Management Systems** at Helwan National University (HNU), Fall 2026. This table maps the project requirements to the repository.

| # | Requirement | Where it is met | Screenshot |
|---|---|---|---|
| 1 | At least 7 classes, hierarchy, disjointness | 18 classes (8 primitive, 10 defined), 3 disjointness axioms | [01](docs/screenshots/01-class-hierarchy.png) |
| 2 | At least 5 object properties with domain and range, an inverse pair | 14 object properties, 3 inverse pairs | [03](docs/screenshots/03-object-properties.png) |
| 3 | At least 10 data properties with XSD ranges | 13 data properties over 5 XSD types | [05](docs/screenshots/05-data-properties.png) |
| 4 | At least 10 typed individuals with assertions | 46 individuals, 314 property assertions | [06](docs/screenshots/06-individuals.png) |
| 5 | Restrictions and defined classes | 20 restrictions, 10 defined classes | [02](docs/screenshots/02-defined-class.png) |
| 6 | Reasoner consistency and DL queries | HermiT consistent, 9 DL queries in [queries/dl](queries/dl) | [08](docs/screenshots/08-reasoner-consistent.png), [09](docs/screenshots/09-dl-query-ancestors.png), [10](docs/screenshots/10-dl-query-parents-of-many.png), [10b](docs/screenshots/10b-dl-query-great-grandparents.png) |
| 7 | SPARQL with FILTER or aggregate | 8 queries in [queries/sparql](queries/sparql) | [11](docs/screenshots/11-sparql-grandchildren.png), [12](docs/screenshots/12-sparql-born-before-1980.png), [12b](docs/screenshots/12b-sparql-children-per-parent.png) |
| 8 | Functional, Transitive and Symmetric properties | `hasFather`, `ancestorOf`, `marriedTo` and others | [04a](docs/screenshots/04a-symmetric.png), [04b](docs/screenshots/04b-functional.png), [07](docs/screenshots/07-inferred-assertions.png), [07b](docs/screenshots/07b-inferred-symmetric.png) |
| 9 | Visualization | OntoGraf views and Mermaid diagrams | [13](docs/screenshots/13-ontograf.png), [14](docs/screenshots/14-ontograf-family.png) |

## License

- **Code** (scripts, Makefile, workflows): [MIT](LICENSE)
- **Ontology and data** (`ontology/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), as declared in the ontology header

The family is fictional. Place figures are approximate and for illustration only. To cite the project, see [CITATION.cff](CITATION.cff).

## Acknowledgements

Thanks to the DSC404 Knowledgebase Management Systems course at Helwan National University, and to the teams behind [Protégé](https://protege.stanford.edu/), [HermiT](http://www.hermit-reasoner.com/), [Owlready2](https://owlready2.readthedocs.io/) and [RDFLib](https://rdflib.readthedocs.io/).

**Author:** [Ali Ezz](https://github.com/ali-ezz)
