# Lineage ontology — design note

| | |
|---|---|
| Ontology IRI | `https://ali-ezz.github.io/lineage-ontology/lineage` |
| Namespace | `https://ali-ezz.github.io/lineage-ontology/lineage#` (prefix `lin:`) |
| Version | 1.0.0 (`owl:versionIRI …/lineage/1.0.0`) |
| Profile | OWL 2 DL, checked with HermiT 1.4 (Protégé 5.6) |
| Licence | Ontology CC BY 4.0 · code MIT |
| Size | 18 classes · 14 object properties · 13 data properties · 46 individuals · 998 triples |

## Source of truth

`scripts/build_ontology.py` is the **only** place the ontology is edited. `make build` writes the same graph twice:

* `ontology/lineage.owl`: RDF/XML. This is the graded file you open in Protégé. It is written through Owlready2, which lays out restrictions and lists the same way Protégé does.
* `ontology/lineage.ttl`: Turtle, for reading and diffs.

Blank-node ids are fixed, so rebuilding gives byte-identical files. `make validate` fails if the two files differ from each other or from the builder.

### Why dates are `xsd:dateTime`

`xsd:date` is **not** in the OWL 2 datatype map. HermiT rejects it with `UnsupportedDatatypeException`, so an ontology that uses it can't be reasoned over in Protégé. All dates (`birthDate`, `deathDate`, `marriageDate`) are therefore `xsd:dateTime` at midnight, for example `"1928-03-14T00:00:00"^^xsd:dateTime`. SPARQL still compares them correctly, for example `FILTER(?birthDate < "1980-01-01T00:00:00"^^xsd:dateTime)`.

## Class hierarchy

Asserted (primitive) classes, plus defined classes that HermiT places in the hierarchy itself:

```
owl:Thing
├── Person                      ⊑ Male ⊔ Female   (covering axiom)
│   ├── Male    ┐ disjoint
│   ├── Female  ┘
│   ├── Parent            ≡ Person ⊓ ∃hasChild.Person
│   │   ├── Father        ≡ Male ⊓ Parent              (inferred ⊑ Male, Parent)
│   │   ├── Mother        ≡ Female ⊓ Parent            (inferred ⊑ Female, Parent)
│   │   ├── ParentOfMany  ≡ Person ⊓ ≥2 hasChild.Person (inferred ⊑ Parent)
│   │   └── Grandparent   ≡ Person ⊓ ∃hasChild.(∃hasChild.Person)
│   │       └── GreatGrandparent ≡ Person ⊓ ∃hasChild.∃hasChild.∃hasChild.Person
│   ├── Grandchild        ≡ Person ⊓ ∃hasParent.(∃hasParent.Person)
│   ├── MarriedPerson     ≡ Person ⊓ ∃marriedTo.Person
│   ├── DeceasedPerson    ≡ Person ⊓ ∃deathDate.xsd:dateTime
│   └── EgyptianBorn      ≡ Person ⊓ ∃bornIn.(∃locatedIn.{Egypt})
├── Place
│   ├── Country      ┐
│   ├── Governorate  ├ pairwise disjoint
│   └── City         ┘
└── Occupation
```

`Person`, `Place` and `Occupation` are pairwise disjoint. The disjointness axioms are `Male ⊓ Female ⊑ ⊥`, `AllDisjointClasses(Person, Place, Occupation)` and `AllDisjointClasses(Country, Governorate, City)`.

## Object properties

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

Inverse pairs: `hasParent ⇄ hasChild`, `ancestorOf ⇄ descendantOf`, `hasGrandparent ⇄ hasGrandchild`.

**OWL 2 DL rules that hold.** Cardinality restrictions, Functional, Asymmetric and Irreflexive are only used on *simple* properties (`hasChild`, `hasParent`, `hasFather`, `hasMother`, `marriedTo`, `siblingOf`, `bornIn`). The transitive properties (`ancestorOf`, `descendantOf`, `locatedIn`) and the chain property (`hasGrandparent`/`hasGrandchild`) only appear in `some`/`value` restrictions. `hasChild ⊑ ancestorOf` makes ancestry the transitive closure of parenthood. `siblingOf` is deliberately not transitive: symmetric + transitive would make everyone their own sibling, which contradicts irreflexivity.

## Data properties

| Property | Domain | Range | Functional |
|---|---|---|---|
| `firstName` | Person | xsd:string | |
| `lastName` | Person | xsd:string | |
| `arabicName` | Person | xsd:string | |
| `birthDate` | Person | xsd:dateTime | ✓ |
| `deathDate` | Person | xsd:dateTime | ✓ |
| `marriageDate` | Person | xsd:dateTime | |
| `generation` | Person | xsd:integer | ✓ |
| `isLiving` | Person | xsd:boolean | ✓ |
| `heightCm` | Person | xsd:decimal | |
| `population` | Place | xsd:integer | ✓ |
| `latitude` | Place | xsd:decimal | ✓ |
| `longitude` | Place | xsd:decimal | ✓ |
| `sector` | Occupation | xsd:string | |

## Restrictions (20 in total)

Necessary conditions (`SubClassOf`):

| Class | Restriction | Kind |
|---|---|---|
| Person | `hasParent max 2 Person` | max |
| Person | `marriedTo max 1 Person` | max |
| Person | `birthDate exactly 1 xsd:dateTime` | exactly |
| Person | `bornIn only Place` | only |
| City | `locatedIn some Country` | some |
| Governorate | `locatedIn some Country` | some |
| Governorate | `locatedIn only Country` | only |

There are 10 necessary-and-sufficient definitions (`EquivalentTo`). They are listed in the hierarchy above and use 13 more restrictions: `some` (×10), `min 2` (×1), `value Egypt` (×1) and the `deathDate some xsd:dateTime` data restriction (×1).

`owl:AllDifferent` covers all 46 individuals. OWL makes no unique-name assumption, so without it HermiT could not prove that two children are distinct, and `hasChild min 2 Person` / `ParentOfMany` would return nothing.

## Individuals: the El-Masry family (fictional)

20 people across 4 generations, 13 places and 13 occupations. Only `hasFather`/`hasMother` are asserted for kinship. `hasParent`, `hasChild`, `ancestorOf`, `descendantOf`, `hasGrandparent` and `hasGrandchild` are all inferred. `marriedTo` and `siblingOf` are asserted in one direction only.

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

Generation 1: Mahmoud, Fatma. Generation 2: Ahmed, Aisha, Mona, Khaled, Youssef, Nadia. Generation 3: Omar, Laila, Sara, Hana, Mostafa, Tarek, Karim. Generation 4: Adam, Mariam, Yasmin, Ziad, Salma. Each person has an English and an Arabic `rdfs:label`, for example *Mahmoud El-Masry* / *محمود المصري*.

**Places** (`locatedIn` asserted only one level up): the cities Tanta, Alexandria, Cairo, Giza and Mansoura each sit in their governorate, and each governorate sits in Egypt. London sits in the United Kingdom. Every place has `population`, `latitude` and `longitude` (approximate).

**Occupations:** Farmer, Homemaker, Civil engineer, Physician, Teacher, Accountant, Lawyer, Pharmacist, Software engineer, Architect, Journalist, Data scientist, Student. Each has a `sector`.

## Kinship extension

`ontology/lineage-kinship.owl` (IRI `…/lineage-kinship`, version 1.0.0, 438 triples) imports the base ontology and adds 12 object properties, 6 classes and 7 SWRL rules. Its source is `scripts/build_kinship.py` (`make kinship`). The base files are not touched, and `catalog-v001.xml` resolves the import to the local `lineage.owl`. New terms use the `lin:` namespace.

| Property | Definition |
|---|---|
| `hasBloodSibling` | symmetric; super-property of `siblingOf`; rule S1 |
| `hasAuntOrUncle` | chain `hasParent ∘ hasBloodSibling` |
| `hasNephewOrNiece` | inverse of `hasAuntOrUncle` |
| `hasUncle`, `hasAunt` | sub-properties of `hasAuntOrUncle`; rules S2, S3 |
| `hasNephew`, `hasNiece` | sub-properties of `hasNephewOrNiece`; rules S4, S5 |
| `hasFirstCousin` | symmetric; chain `hasParent ∘ hasBloodSibling ∘ hasChild` |
| `hasSecondCousin` | symmetric; chain `hasParent ∘ hasFirstCousin ∘ hasChild` |
| `hasParentInLaw` | chain `marriedTo ∘ hasParent` |
| `hasChildInLaw` | inverse of `hasParentInLaw` |
| `hasSiblingInLaw` | symmetric; chains `marriedTo ∘ hasBloodSibling` and `hasBloodSibling ∘ marriedTo` |

Defined classes: `LivingPerson` (`isLiving value true`), `Uncle` (male with a nephew or niece), `Aunt` (female with a nephew or niece), `Cousin` (has a first cousin). `Orphan` and `Widowed` are filled by rules.

### Why `hasBloodSibling`

The base asserts `siblingOf` once per pair and declares it irreflexive. Siblinghood should also follow from a shared parent, but that cannot go into `siblingOf`:

- A chain `hasParent ∘ hasChild` would make every person with a parent their own sibling, because OWL chains cannot say that the two ends differ.
- A property defined by a chain is not *simple*, and OWL 2 DL only allows `IrreflexiveProperty` on simple properties.

So the extension adds `hasBloodSibling` as a super-property of `siblingOf`, and derives the shared-parent case with a rule that requires two different individuals. The base axioms keep their meaning.

### SWRL rules

| Rule | Body → head |
|---|---|
| S1 sibling | `hasParent(x,p) ∧ hasParent(y,p) ∧ x ≠ y` → `hasBloodSibling(x,y)` |
| S2 uncle | `hasParent(x,p) ∧ hasBloodSibling(p,u) ∧ Male(u)` → `hasUncle(x,u)` |
| S3 aunt | `hasParent(x,p) ∧ hasBloodSibling(p,a) ∧ Female(a)` → `hasAunt(x,a)` |
| S4 nephew | `hasBloodSibling(x,p) ∧ hasChild(p,n) ∧ Male(n)` → `hasNephew(x,n)` |
| S5 niece | `hasBloodSibling(x,p) ∧ hasChild(p,n) ∧ Female(n)` → `hasNiece(x,n)` |
| S6 orphan | `hasFather(x,f) ∧ hasMother(x,m) ∧ DeceasedPerson(f) ∧ DeceasedPerson(m)` → `Orphan(x)` |
| S7 widowed | `marriedTo(x,y) ∧ DeceasedPerson(y) ∧ LivingPerson(x)` → `Widowed(x)` |

### OWL 2 DL notes

- The rules are **DL-safe**: they bind only named individuals, which keeps reasoning decidable. S1 relies on the individuals being declared different.
- Rule bodies use only simple properties, and the property chains form a regular hierarchy, so the merged ontology stays in OWL 2 DL.
- A *living* orphan or widow is concluded from the data present. Under the open-world assumption a missing death date does not prove that someone is alive, which is why `LivingPerson` uses the asserted `isLiving` value.
- HermiT reports the most specific property (`hasUncle`, not also `hasAuntOrUncle`), so programs reading its output add the super-property facts themselves.

## Queries

DL queries live in `queries/dl/` (Manchester syntax, exactly as typed into Protégé's DL Query tab). SPARQL queries live in `queries/sparql/`. Results generated by `make validate` are in `results/`.

| DL query | Results | Shows |
|---|---|---|
| `ancestorOf value Adam_ElMasry` | 6 (all inferred) | transitivity, incl. great-grandparents |
| `hasChild min 2 Person` | 10 | min cardinality over inferred inverse |
| `Grandparent` | 6 | defined class |
| `Person and hasChild some (hasChild some (hasChild some Person))` | 2 | nested restrictions |
| `marriedTo value Mahmoud_ElMasry` | 1 (Fatma) | symmetry |
| `siblingOf value Omar_ElMasry` | 1 (Sara) | symmetry |
| `hasGrandparent value Mahmoud_ElMasry` | 5 | property chain |
| `locatedIn value Egypt` | 10 (5 inferred) | transitivity of `locatedIn` |
| `Female and bornIn some (locatedIn value Egypt)` | 9 | value + transitive, Yasmin excluded |

| SPARQL query | Rows | Features |
|---|---|---|
| `01-grandchildren-of-mahmoud` | 5 | property path, ORDER BY |
| `02-born-before-1980` | 11 | FILTER on xsd:dateTime |
| `03-children-per-parent` | 12 | COUNT, GROUP BY, ORDER BY DESC |
| `04-births-per-city` | 6 | COUNT, transitive path `locatedIn+` |
| `05-married-couples` | 6 | UNION over a symmetric property |
| `06-lifespan-of-deceased` | 3 | computed column `YEAR()` |
| `07-ancestors-of-adam` | 6 | transitive path `(hasFather\|hasMother)+` |
| `08-grandchildren-inferred` | 0 asserted / 5 inferred | needs the reasoner |

Queries 01–07 return the same rows on the raw file (Protégé's SPARQL tab) and on the inferred graph. Query 08 only works after HermiT's inferences are materialised.

The extension adds six DL and three SPARQL queries in `queries/kinship/`, checked by the same `make validate`.

## Rubric → evidence

| # | Requirement | Evidence |
|---|---|---|
| 1 | ≥7 classes, hierarchy, disjointness | 18 classes (8 primitive + 10 defined), 3 disjointness axioms incl. Male/Female; inferred hierarchy above |
| 2 | ≥5 object properties with domain & range, ≥1 inverse | 14 object properties, all with domain + range; 3 inverse pairs |
| 3 | ≥10 data properties with XSD ranges | 13 data properties; xsd:string, dateTime, integer, decimal, boolean |
| 4 | ≥10 individuals, typed, with assertions | 46 individuals (20 people), 314 property assertions |
| 5 | ≥3 restrictions / defined classes | 20 restrictions (some, only, value, min, max, exactly) + 10 defined classes |
| 6 | HermiT consistent; ≥2 DL queries, one inferred | consistent (OWL API + Owlready2); 9 DL queries, all answers reasoner-derived |
| 7 | ≥2 SPARQL queries, one with FILTER/aggregate | 8 queries; grandchildren of Mahmoud; born before 1980 (FILTER); COUNT/GROUP BY |
| 8 | Functional, Transitive, Symmetric in use | Functional `hasFather`/`hasMother`/`bornIn` (+7 data); Transitive `ancestorOf`/`descendantOf`/`locatedIn`; Symmetric `marriedTo`/`siblingOf`. Inferences checked: all 13 reverse marriage/sibling links, 26 `hasChild` links, `Cairo locatedIn Egypt`, `Mahmoud ancestorOf Adam`. Functional and disjointness checked by adding a violation (a second father, a second birthplace, Adam typed Female), each of which HermiT reports as inconsistent |
| 9 | Visualization | Clean, labelled model; OntoGraf views in [screenshots/](screenshots/README.md) |

`make validate` checks every row automatically. It prints a checklist and writes `results/validation-report.md`.
