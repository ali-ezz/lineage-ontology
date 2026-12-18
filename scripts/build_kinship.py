#!/usr/bin/env python3
"""Build the Lineage kinship extension ontology.

The single source of truth for the extension. It imports the base ontology
(scripts/build_ontology.py -> ontology/lineage.owl, never modified here) and
adds aunts/uncles, nephews/nieces, cousins and in-laws. It writes

    ontology/lineage-kinship.owl   RDF/XML  (open this one in Protégé)
    ontology/lineage-kinship.ttl   Turtle
    ontology/catalog-v001.xml      resolves the import to the local lineage.owl

Property chains are used where OWL 2 DL can express the relationship. DL-safe
SWRL rules are used where it cannot (two different people sharing a parent,
filtering a relative by gender). Rule bodies use only simple properties, and
rules only ever fire on named individuals.

Never edit the outputs by hand; change this script and run ``make kinship``.
"""

from __future__ import annotations

from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "ontology"

BASE_IRI = URIRef("https://ali-ezz.github.io/lineage-ontology/lineage")
ONTOLOGY_IRI = URIRef("https://ali-ezz.github.io/lineage-ontology/lineage-kinship")
VERSION = "1.0.0"
LIN = Namespace(str(BASE_IRI) + "#")
SWRL = Namespace("http://www.w3.org/2003/11/swrl#")
VAR = Namespace("urn:swrl:var#")

g = Graph()
g.bind("lin", LIN)
g.bind("owl", OWL)
g.bind("rdfs", RDFS)
g.bind("swrl", SWRL)
g.bind("var", VAR)
g.bind("dcterms", DCTERMS)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
_bnode_counter = 0


def bnode() -> BNode:
    """Deterministic blank-node ids keep rebuilds byte-identical."""
    global _bnode_counter
    _bnode_counter += 1
    return BNode(f"k{_bnode_counter:04d}")


def en(text: str) -> Literal:
    return Literal(text, lang="en")


def annotate(node, label: str, comment: str, ar: str | None = None) -> None:
    g.add((node, RDFS.label, en(label)))
    if ar:
        g.add((node, RDFS.label, Literal(ar, lang="ar")))
    g.add((node, RDFS.comment, en(comment)))


def rdf_list(items) -> BNode:
    head = bnode()
    Collection(g, head, list(items))
    return head


def intersection(*members) -> BNode:
    c = bnode()
    g.add((c, RDF.type, OWL.Class))
    g.add((c, OWL.intersectionOf, rdf_list(members)))
    return c


def restriction(prop, pred, filler) -> BNode:
    r = bnode()
    g.add((r, RDF.type, OWL.Restriction))
    g.add((r, OWL.onProperty, prop))
    g.add((r, pred, filler))
    return r


# ---------------------------------------------------------------------------
# ontology header
# ---------------------------------------------------------------------------
g.add((ONTOLOGY_IRI, RDF.type, OWL.Ontology))
g.add((ONTOLOGY_IRI, OWL.imports, BASE_IRI))
g.add((ONTOLOGY_IRI, OWL.versionIRI, URIRef(f"{ONTOLOGY_IRI}/{VERSION}")))
g.add((ONTOLOGY_IRI, OWL.versionInfo, Literal(VERSION, datatype=XSD.string)))
g.add((ONTOLOGY_IRI, DCTERMS.title, en("Lineage kinship extension")))
g.add((ONTOLOGY_IRI, DCTERMS.description, en(
    "Extends the Lineage family-tree ontology with aunts and uncles, nephews and nieces, "
    "first and second cousins and in-laws, using OWL 2 property chains and DL-safe SWRL "
    "rules.")))
g.add((ONTOLOGY_IRI, DCTERMS.creator, Literal("Ali Ezz", datatype=XSD.string)))
g.add((ONTOLOGY_IRI, DCTERMS.created, Literal("2026-12-18", datatype=XSD.string)))
g.add((ONTOLOGY_IRI, DCTERMS.license, URIRef("https://creativecommons.org/licenses/by/4.0/")))
g.add((ONTOLOGY_IRI, RDFS.label, en("Lineage kinship extension")))
g.add((ONTOLOGY_IRI, RDFS.comment, en(
    "Generated from scripts/build_kinship.py; do not edit by hand.")))
for ap in (DCTERMS.title, DCTERMS.description, DCTERMS.creator, DCTERMS.created, DCTERMS.license):
    g.add((ap, RDF.type, OWL.AnnotationProperty))


# ---------------------------------------------------------------------------
# object properties
# ---------------------------------------------------------------------------
def objprop(name, label, ar, comment, chains=(), sub_of=None, inverse=None, symmetric=False):
    p = LIN[name]
    g.add((p, RDF.type, OWL.ObjectProperty))
    annotate(p, label, comment, ar)
    g.add((p, RDFS.domain, LIN.Person))
    g.add((p, RDFS.range, LIN.Person))
    if symmetric:
        g.add((p, RDF.type, OWL.SymmetricProperty))
    if sub_of is not None:
        g.add((p, RDFS.subPropertyOf, sub_of))
    if inverse is not None:
        g.add((p, OWL.inverseOf, inverse))
    for chain in chains:
        g.add((p, OWL.propertyChainAxiom, rdf_list(chain)))
    return p


hasBloodSibling = objprop(
    "hasBloodSibling", "has blood sibling", "له أخ أو أخت",
    "A sibling: either asserted with siblingOf, or a different person who shares a parent "
    "(SWRL rule). siblingOf itself is left exactly as the base ontology defines it.",
    symmetric=True)
g.add((LIN.siblingOf, RDFS.subPropertyOf, hasBloodSibling))

hasAuntOrUncle = objprop(
    "hasAuntOrUncle", "has aunt or uncle", "له عم أو خال",
    "A blood sibling of one of the person's parents (hasParent o hasBloodSibling).",
    chains=[[LIN.hasParent, hasBloodSibling]])
hasUncle = objprop("hasUncle", "has uncle", "له عم / خال",
                   "A male aunt-or-uncle, inferred by SWRL rule.", sub_of=hasAuntOrUncle)
hasAunt = objprop("hasAunt", "has aunt", "لها عمة / خالة",
                  "A female aunt-or-uncle, inferred by SWRL rule.", sub_of=hasAuntOrUncle)
hasNephewOrNiece = objprop(
    "hasNephewOrNiece", "has nephew or niece", "له ابن أو ابنة أخ أو أخت",
    "Inverse of hasAuntOrUncle.", inverse=hasAuntOrUncle)
hasNephew = objprop("hasNephew", "has nephew", "له ابن أخ / أخت",
                    "A male nephew-or-niece, inferred by SWRL rule.", sub_of=hasNephewOrNiece)
hasNiece = objprop("hasNiece", "has niece", "له ابنة أخ / أخت",
                   "A female nephew-or-niece, inferred by SWRL rule.", sub_of=hasNephewOrNiece)
hasFirstCousin = objprop(
    "hasFirstCousin", "has first cousin", "له ابن عم أو خال (درجة أولى)",
    "A child of an aunt or uncle (hasParent o hasBloodSibling o hasChild).",
    chains=[[LIN.hasParent, hasBloodSibling, LIN.hasChild]], symmetric=True)
hasSecondCousin = objprop(
    "hasSecondCousin", "has second cousin", "له قريب من الدرجة الثانية",
    "A child of a parent's first cousin (hasParent o hasFirstCousin o hasChild).",
    chains=[[LIN.hasParent, hasFirstCousin, LIN.hasChild]], symmetric=True)
hasParentInLaw = objprop(
    "hasParentInLaw", "has parent-in-law", "له حمو أو حماة",
    "A parent of the person's spouse (marriedTo o hasParent).",
    chains=[[LIN.marriedTo, LIN.hasParent]])
hasChildInLaw = objprop(
    "hasChildInLaw", "has child-in-law", "له زوج ابنة أو زوجة ابن",
    "Inverse of hasParentInLaw.", inverse=hasParentInLaw)
hasSiblingInLaw = objprop(
    "hasSiblingInLaw", "has sibling-in-law", "له صهر أو سلف",
    "A spouse's sibling, or a sibling's spouse.",
    chains=[[LIN.marriedTo, hasBloodSibling], [hasBloodSibling, LIN.marriedTo]], symmetric=True)


# ---------------------------------------------------------------------------
# classes
# ---------------------------------------------------------------------------
def cls(name, label, ar, comment, equivalent=None):
    c = LIN[name]
    g.add((c, RDF.type, OWL.Class))
    annotate(c, label, comment, ar)
    g.add((c, RDFS.subClassOf, LIN.Person))
    if equivalent is not None:
        g.add((c, OWL.equivalentClass, equivalent))
    return c


def person_with(prop):
    return intersection(LIN.Person, restriction(prop, OWL.someValuesFrom, LIN.Person))


LivingPerson = cls("LivingPerson", "Living person", "شخص على قيد الحياة",
                   "Defined class: a person whose isLiving value is true.",
                   intersection(LIN.Person, restriction(LIN.isLiving, OWL.hasValue, Literal(True))))
Uncle = cls("Uncle", "Uncle", "عم / خال", "Defined class: a male with a nephew or niece.",
            intersection(LIN.Male, restriction(hasNephewOrNiece, OWL.someValuesFrom, LIN.Person)))
Aunt = cls("Aunt", "Aunt", "عمة / خالة", "Defined class: a female with a nephew or niece.",
           intersection(LIN.Female, restriction(hasNephewOrNiece, OWL.someValuesFrom, LIN.Person)))
Cousin = cls("Cousin", "Cousin", "ابن العم أو الخال",
             "Defined class: a person who has a first cousin.", person_with(hasFirstCousin))
Orphan = cls("Orphan", "Orphan", "يتيم الأبوين",
             "Both parents are deceased (SWRL rule).")
Widowed = cls("Widowed", "Widowed person", "أرمل / أرملة",
              "A living person whose spouse is deceased (SWRL rule).")


# ---------------------------------------------------------------------------
# DL-safe SWRL rules
# ---------------------------------------------------------------------------
def var(name: str) -> URIRef:
    v = VAR[name]
    g.add((v, RDF.type, SWRL.Variable))
    return v


def atom(kind, **parts) -> BNode:
    a = bnode()
    g.add((a, RDF.type, SWRL[kind]))
    for key, value in parts.items():
        g.add((a, SWRL[key], value))
    return a


def C(klass, x):
    return atom("ClassAtom", classPredicate=klass, argument1=var(x))


def R(prop, x, y):
    return atom("IndividualPropertyAtom", propertyPredicate=prop,
                argument1=var(x), argument2=var(y))


def different(x, y):
    return atom("DifferentIndividualsAtom", argument1=var(x), argument2=var(y))


def atom_list(atoms) -> URIRef | BNode:
    tail = RDF.nil
    for a in reversed(atoms):
        node = bnode()
        g.add((node, RDF.type, SWRL.AtomList))
        g.add((node, RDF.first, a))
        g.add((node, RDF.rest, tail))
        tail = node
    return tail


RULES: list[tuple[str, URIRef]] = []   # (name, head predicate)


def rule(name: str, comment: str, body, head) -> None:
    node = bnode()
    g.add((node, RDF.type, SWRL.Imp))
    annotate(node, name, comment)
    g.add((node, SWRL.body, atom_list(body)))
    g.add((node, SWRL.head, atom_list([head])))
    pred = g.value(head, SWRL.propertyPredicate) or g.value(head, SWRL.classPredicate)
    RULES.append((name, pred))


rule("S1 shared parent makes siblings",
     "Two different people with a common parent are blood siblings.",
     [R(LIN.hasParent, "x", "p"), R(LIN.hasParent, "y", "p"), different("x", "y")],
     R(hasBloodSibling, "x", "y"))
rule("S2 uncle", "A male sibling of a parent is an uncle.",
     [R(LIN.hasParent, "x", "p"), R(hasBloodSibling, "p", "u"), C(LIN.Male, "u")],
     R(hasUncle, "x", "u"))
rule("S3 aunt", "A female sibling of a parent is an aunt.",
     [R(LIN.hasParent, "x", "p"), R(hasBloodSibling, "p", "a"), C(LIN.Female, "a")],
     R(hasAunt, "x", "a"))
rule("S4 nephew", "A male child of a sibling is a nephew.",
     [R(hasBloodSibling, "x", "p"), R(LIN.hasChild, "p", "n"), C(LIN.Male, "n")],
     R(hasNephew, "x", "n"))
rule("S5 niece", "A female child of a sibling is a niece.",
     [R(hasBloodSibling, "x", "p"), R(LIN.hasChild, "p", "n"), C(LIN.Female, "n")],
     R(hasNiece, "x", "n"))
rule("S6 orphan", "Both parents deceased.",
     [R(LIN.hasFather, "x", "f"), R(LIN.hasMother, "x", "m"),
      C(LIN.DeceasedPerson, "f"), C(LIN.DeceasedPerson, "m")],
     C(Orphan, "x"))
rule("S7 widowed", "Alive, and married to someone who has died.",
     [R(LIN.marriedTo, "x", "y"), C(LIN.DeceasedPerson, "y"), C(LivingPerson, "x")],
     C(Widowed, "x"))


# ---------------------------------------------------------------------------
# write
# ---------------------------------------------------------------------------
CATALOG = f"""<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<catalog prefer="public" xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
    <uri id="lineage" name="{BASE_IRI}" uri="lineage.owl"/>
</catalog>
"""


def write_rdfxml(path: Path) -> None:
    """Same Owlready2 writer (and sorted input) as build_ontology.write_rdfxml."""
    import io

    import owlready2

    nt = "\n".join(sorted(g.serialize(format="nt").splitlines())) + "\n"
    world = owlready2.World()
    # load the imported base from disk first, so nothing is fetched from the web
    with open(path.parent / "lineage.owl", "rb") as f:
        world.get_ontology(str(BASE_IRI)).load(fileobj=f, only_local=True)
    onto = world.get_ontology(str(ONTOLOGY_IRI)).load(
        fileobj=io.BytesIO(nt.encode("utf-8")), format="ntriples", only_local=True)
    onto.save(str(path), format="rdfxml")
    world.close()


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    g.serialize(OUT_DIR / "lineage-kinship.ttl", format="turtle", encoding="utf-8")
    write_rdfxml(OUT_DIR / "lineage-kinship.owl")
    (OUT_DIR / "catalog-v001.xml").write_text(CATALOG, encoding="utf-8")
    print(f"wrote {len(g)} triples -> ontology/lineage-kinship.owl, ontology/lineage-kinship.ttl")


if __name__ == "__main__":
    main()
