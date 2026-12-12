#!/usr/bin/env python3
"""Build the Lineage family-tree ontology.

This script is the single source of truth for the ontology. It assembles the
TBox (classes, properties, restrictions) and the ABox (the El-Masry family,
places and occupations) with rdflib and writes two serialisations of the very
same graph:

    ontology/lineage.owl   RDF/XML  (the file opened in Protégé / graded)
    ontology/lineage.ttl   Turtle   (human-readable diff-friendly copy)

Never edit those files by hand; change this script and run ``make build``.
"""

from __future__ import annotations

from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "ontology"

ONTOLOGY_IRI = URIRef("https://ali-ezz.github.io/lineage-ontology/lineage")
VERSION = "1.0.0"
LIN = Namespace(str(ONTOLOGY_IRI) + "#")

g = Graph()
g.bind("lin", LIN)
g.bind("owl", OWL)
g.bind("rdfs", RDFS)
g.bind("xsd", XSD)
g.bind("dcterms", DCTERMS)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def en(text: str) -> Literal:
    return Literal(text, lang="en")


def annotate(node: URIRef, label: str, comment: str | None = None, ar: str | None = None) -> None:
    g.add((node, RDFS.label, en(label)))
    if ar:
        g.add((node, RDFS.label, Literal(ar, lang="ar")))
    if comment:
        g.add((node, RDFS.comment, en(comment)))


_bnode_counter = 0


def bnode() -> BNode:
    """Deterministic blank-node ids keep rebuilds byte-identical."""
    global _bnode_counter
    _bnode_counter += 1
    return BNode(f"b{_bnode_counter:04d}")


def s(text: str) -> Literal:
    return Literal(text, datatype=XSD.string)


def dt(day: str) -> Literal:
    """A calendar day as xsd:dateTime (HermiT does not support xsd:date)."""
    return Literal(f"{day}T00:00:00", datatype=XSD.dateTime)


def rdf_list(items) -> BNode:
    head = bnode()
    Collection(g, head, list(items))
    return head


def restriction(prop: URIRef, **kw) -> BNode:
    """Create an owl:Restriction. kw: some/only/value/min/max/exactly (+ on=Class)."""
    r = bnode()
    g.add((r, RDF.type, OWL.Restriction))
    g.add((r, OWL.onProperty, prop))
    if "some" in kw:
        g.add((r, OWL.someValuesFrom, kw["some"]))
    elif "only" in kw:
        g.add((r, OWL.allValuesFrom, kw["only"]))
    elif "value" in kw:
        g.add((r, OWL.hasValue, kw["value"]))
    else:
        (kind, n), = [(k, kw[k]) for k in ("min", "max", "exactly") if k in kw]
        card = Literal(n, datatype=XSD.nonNegativeInteger)
        if "on" in kw:
            pred = {"min": OWL.minQualifiedCardinality, "max": OWL.maxQualifiedCardinality,
                    "exactly": OWL.qualifiedCardinality}[kind]
            g.add((r, pred, card))
            on_pred = OWL.onDataRange if str(kw["on"]).startswith(str(XSD)) else OWL.onClass
            g.add((r, on_pred, kw["on"]))
        else:
            pred = {"min": OWL.minCardinality, "max": OWL.maxCardinality,
                    "exactly": OWL.cardinality}[kind]
            g.add((r, pred, card))
    return r


def intersection(*members) -> BNode:
    c = bnode()
    g.add((c, RDF.type, OWL.Class))
    g.add((c, OWL.intersectionOf, rdf_list(members)))
    return c


def union(*members) -> BNode:
    c = bnode()
    g.add((c, RDF.type, OWL.Class))
    g.add((c, OWL.unionOf, rdf_list(members)))
    return c


# ---------------------------------------------------------------------------
# ontology header
# ---------------------------------------------------------------------------
g.add((ONTOLOGY_IRI, RDF.type, OWL.Ontology))
g.add((ONTOLOGY_IRI, OWL.versionIRI, URIRef(f"{ONTOLOGY_IRI}/{VERSION}")))
g.add((ONTOLOGY_IRI, OWL.versionInfo, s(VERSION)))
g.add((ONTOLOGY_IRI, DCTERMS.title, en("Lineage: a family-tree (genealogy) ontology")))
g.add((ONTOLOGY_IRI, DCTERMS.description, en(
    "An OWL 2 DL ontology of family relationships. It models people, their parents, "
    "children, spouses and siblings, where they were born and live, and what they do. "
    "Ancestry is transitive, marriage and siblinghood are symmetric, and defined classes "
    "such as Parent, Grandparent and ParentOfMany are recognised automatically by a DL "
    "reasoner (HermiT). The ABox describes four generations of the fictional Egyptian "
    "El-Masry family.")))
g.add((ONTOLOGY_IRI, DCTERMS.creator, s("Ali Ezz")))
g.add((ONTOLOGY_IRI, DCTERMS.created, s("2026-12-12")))
g.add((ONTOLOGY_IRI, DCTERMS.license, URIRef("https://creativecommons.org/licenses/by/4.0/")))
g.add((ONTOLOGY_IRI, RDFS.label, en("Lineage ontology")))
g.add((ONTOLOGY_IRI, RDFS.comment, en(
    "Built for DSC404 Knowledgebase Management Systems (Fall 2026). Generated from "
    "scripts/build_ontology.py; do not edit by hand.")))

for ap in (DCTERMS.title, DCTERMS.description, DCTERMS.creator, DCTERMS.created, DCTERMS.license):
    g.add((ap, RDF.type, OWL.AnnotationProperty))

# ---------------------------------------------------------------------------
# classes
# ---------------------------------------------------------------------------
C = {}


def cls(name: str, label: str, comment: str, parent: URIRef | None = None) -> URIRef:
    c = LIN[name]
    g.add((c, RDF.type, OWL.Class))
    annotate(c, label, comment)
    if parent is not None:
        g.add((c, RDFS.subClassOf, parent))
    C[name] = c
    return c


Person = cls("Person", "Person", "A human being recorded in the family tree.")
Male = cls("Male", "Male", "A male person.", Person)
Female = cls("Female", "Female", "A female person.", Person)
Place = cls("Place", "Place", "A geographic location where people are born or live.")
Country = cls("Country", "Country", "A sovereign country.", Place)
Governorate = cls("Governorate", "Governorate",
                  "A first-level administrative division (e.g. an Egyptian governorate).", Place)
City = cls("City", "City", "A city or town.", Place)
Occupation = cls("Occupation", "Occupation", "A profession or role a person has.")

# defined (equivalent) classes – their place in the hierarchy is inferred
Parent = cls("Parent", "Parent", "Defined class: a person who has at least one child.")
Father = cls("Father", "Father", "Defined class: a male parent.")
Mother = cls("Mother", "Mother", "Defined class: a female parent.")
Grandparent = cls("Grandparent", "Grandparent",
                  "Defined class: a person who has a child who in turn has a child.")
GreatGrandparent = cls("GreatGrandparent", "Great-grandparent",
                       "Defined class: a person with a great-grandchild (three generations down).")
Grandchild = cls("Grandchild", "Grandchild",
                 "Defined class: a person who has a parent who in turn has a parent.")
ParentOfMany = cls("ParentOfMany", "Parent of many",
                   "Defined class: a person with at least two (distinct) children.")
MarriedPerson = cls("MarriedPerson", "Married person",
                    "Defined class: a person who is married to someone.")
DeceasedPerson = cls("DeceasedPerson", "Deceased person",
                     "Defined class: a person who has a recorded date of death.")
EgyptianBorn = cls("EgyptianBorn", "Egyptian-born person",
                   "Defined class: a person born in a place that lies (transitively) in Egypt.")

# disjointness
g.add((Male, OWL.disjointWith, Female))
for members in ((Person, Place, Occupation), (Country, Governorate, City)):
    adc = bnode()
    g.add((adc, RDF.type, OWL.AllDisjointClasses))
    g.add((adc, OWL.members, rdf_list(members)))

# covering axiom: every person is male or female
g.add((Person, RDFS.subClassOf, union(Male, Female)))

# ---------------------------------------------------------------------------
# object properties
# ---------------------------------------------------------------------------
P = {}


def objprop(name, label, comment, domain, range_, chars=(), sub_of=None, inverse=None):
    p = LIN[name]
    g.add((p, RDF.type, OWL.ObjectProperty))
    annotate(p, label, comment)
    g.add((p, RDFS.domain, domain))
    g.add((p, RDFS.range, range_))
    for ch in chars:
        g.add((p, RDF.type, ch))
    if sub_of is not None:
        g.add((p, RDFS.subPropertyOf, sub_of))
    if inverse is not None:
        g.add((p, OWL.inverseOf, inverse))
    P[name] = p
    return p


ancestorOf = objprop("ancestorOf", "ancestor of",
                     "Transitive: x is an ancestor of y if x is y's parent, grandparent, and so on.",
                     Person, Person, chars=[OWL.TransitiveProperty])
descendantOf = objprop("descendantOf", "descendant of",
                       "Transitive inverse of ancestorOf.",
                       Person, Person, chars=[OWL.TransitiveProperty], inverse=ancestorOf)
hasChild = objprop("hasChild", "has child", "Links a parent to each of their children.",
                   Person, Person, sub_of=ancestorOf)
hasParent = objprop("hasParent", "has parent",
                    "Links a person to each of their (biological) parents. Inverse of hasChild.",
                    Person, Person, chars=[OWL.AsymmetricProperty], sub_of=descendantOf,
                    inverse=hasChild)
hasFather = objprop("hasFather", "has father",
                    "Functional: a person has at most one father.",
                    Person, Male, chars=[OWL.FunctionalProperty], sub_of=hasParent)
hasMother = objprop("hasMother", "has mother",
                    "Functional: a person has at most one mother.",
                    Person, Female, chars=[OWL.FunctionalProperty], sub_of=hasParent)
hasGrandparent = objprop("hasGrandparent", "has grandparent",
                         "Inferred through the property chain hasParent o hasParent.",
                         Person, Person, sub_of=descendantOf)
hasGrandchild = objprop("hasGrandchild", "has grandchild", "Inverse of hasGrandparent.",
                        Person, Person, sub_of=ancestorOf, inverse=hasGrandparent)
g.add((hasGrandparent, OWL.propertyChainAxiom, rdf_list([hasParent, hasParent])))

marriedTo = objprop("marriedTo", "married to",
                    "Symmetric and irreflexive: if x is married to y then y is married to x.",
                    Person, Person, chars=[OWL.SymmetricProperty, OWL.IrreflexiveProperty])
siblingOf = objprop("siblingOf", "sibling of",
                    "Symmetric and irreflexive: if x is a sibling of y then y is a sibling of x.",
                    Person, Person, chars=[OWL.SymmetricProperty, OWL.IrreflexiveProperty])
bornIn = objprop("bornIn", "born in", "Functional: the single place where a person was born.",
                 Person, Place, chars=[OWL.FunctionalProperty])
livesIn = objprop("livesIn", "lives in", "The place where a (living) person currently resides.",
                  Person, Place)
hasOccupation = objprop("hasOccupation", "has occupation", "A person's profession or role.",
                        Person, Occupation)
locatedIn = objprop("locatedIn", "located in",
                    "Transitive part-of relation between places (city → governorate → country).",
                    Place, Place, chars=[OWL.TransitiveProperty])

# ---------------------------------------------------------------------------
# data properties
# ---------------------------------------------------------------------------
D = {}


def dataprop(name, label, comment, domain, range_, functional=False):
    p = LIN[name]
    g.add((p, RDF.type, OWL.DatatypeProperty))
    annotate(p, label, comment)
    g.add((p, RDFS.domain, domain))
    g.add((p, RDFS.range, range_))
    if functional:
        g.add((p, RDF.type, OWL.FunctionalProperty))
    D[name] = p
    return p


firstName = dataprop("firstName", "first name", "Given name in Latin script.", Person, XSD.string)
lastName = dataprop("lastName", "last name", "Family name in Latin script.", Person, XSD.string)
arabicName = dataprop("arabicName", "Arabic name", "Full name written in Arabic script.",
                      Person, XSD.string)
birthDate = dataprop("birthDate", "birth date", "Date of birth.", Person, XSD.dateTime, functional=True)
deathDate = dataprop("deathDate", "death date", "Date of death (only for deceased people).",
                     Person, XSD.dateTime, functional=True)
marriageDate = dataprop("marriageDate", "marriage date", "Date of the person's (current) marriage.",
                        Person, XSD.dateTime)
generation = dataprop("generation", "generation",
                      "Generation number within the family tree (1 = eldest).",
                      Person, XSD.integer, functional=True)
isLiving = dataprop("isLiving", "is living", "Whether the person is alive.",
                    Person, XSD.boolean, functional=True)
heightCm = dataprop("heightCm", "height (cm)", "Body height in centimetres.", Person, XSD.decimal)
population = dataprop("population", "population", "Approximate population of a place.",
                      Place, XSD.integer, functional=True)
latitude = dataprop("latitude", "latitude", "WGS84 latitude in decimal degrees.",
                    Place, XSD.decimal, functional=True)
longitude = dataprop("longitude", "longitude", "WGS84 longitude in decimal degrees.",
                     Place, XSD.decimal, functional=True)
sector = dataprop("sector", "sector", "Economic sector an occupation belongs to.",
                  Occupation, XSD.string)

# ---------------------------------------------------------------------------
# restrictions and defined classes
# ---------------------------------------------------------------------------
# necessary conditions (subClassOf restrictions)
g.add((Person, RDFS.subClassOf, restriction(hasParent, max=2, on=Person)))          # max
g.add((Person, RDFS.subClassOf, restriction(marriedTo, max=1, on=Person)))          # max
g.add((Person, RDFS.subClassOf, restriction(birthDate, exactly=1, on=XSD.dateTime)))    # exactly
g.add((Person, RDFS.subClassOf, restriction(bornIn, only=Place)))                   # only
g.add((City, RDFS.subClassOf, restriction(locatedIn, some=Country)))                # some
g.add((Governorate, RDFS.subClassOf, restriction(locatedIn, some=Country)))         # some
g.add((Governorate, RDFS.subClassOf, restriction(locatedIn, only=Country)))         # only

# necessary and sufficient conditions (equivalent classes)
EQ = {
    Parent: intersection(Person, restriction(hasChild, some=Person)),
    Father: intersection(Male, Parent),
    Mother: intersection(Female, Parent),
    Grandparent: intersection(Person, restriction(hasChild, some=restriction(hasChild, some=Person))),
    GreatGrandparent: intersection(Person, restriction(
        hasChild, some=restriction(hasChild, some=restriction(hasChild, some=Person)))),
    Grandchild: intersection(Person, restriction(hasParent, some=restriction(hasParent, some=Person))),
    ParentOfMany: intersection(Person, restriction(hasChild, min=2, on=Person)),            # min
    MarriedPerson: intersection(Person, restriction(marriedTo, some=Person)),
    DeceasedPerson: intersection(Person, restriction(deathDate, some=XSD.dateTime)),
    EgyptianBorn: intersection(Person, restriction(
        bornIn, some=restriction(locatedIn, value=LIN.Egypt))),                             # value
}
for c, expr in EQ.items():
    g.add((c, OWL.equivalentClass, expr))

# ---------------------------------------------------------------------------
# ABox: occupations
# ---------------------------------------------------------------------------
INDIVIDUALS: list[URIRef] = []


def individual(name: str, types, label: str, ar: str | None = None, comment: str | None = None):
    i = LIN[name]
    g.add((i, RDF.type, OWL.NamedIndividual))
    for t in types if isinstance(types, (list, tuple)) else [types]:
        g.add((i, RDF.type, t))
    annotate(i, label, comment, ar)
    INDIVIDUALS.append(i)
    return i


OCCUPATIONS = {
    # id: (label, arabic, sector)
    "Farmer": ("Farmer", "مزارع", "Agriculture"),
    "Homemaker": ("Homemaker", "ربة منزل", "Household"),
    "CivilEngineer": ("Civil engineer", "مهندس مدني", "Engineering"),
    "Physician": ("Physician", "طبيب", "Healthcare"),
    "Teacher": ("Teacher", "معلم", "Education"),
    "Accountant": ("Accountant", "محاسب", "Finance"),
    "Lawyer": ("Lawyer", "محامٍ", "Law"),
    "Pharmacist": ("Pharmacist", "صيدلي", "Healthcare"),
    "SoftwareEngineer": ("Software engineer", "مهندس برمجيات", "Technology"),
    "Architect": ("Architect", "مهندس معماري", "Engineering"),
    "Journalist": ("Journalist", "صحفي", "Media"),
    "DataScientist": ("Data scientist", "عالم بيانات", "Technology"),
    "Student": ("Student", "طالب", "Education"),
}
for oid, (label, ar, sec) in OCCUPATIONS.items():
    o = individual(oid, Occupation, label, ar)
    g.add((o, sector, s(sec)))

# ---------------------------------------------------------------------------
# ABox: places   (approximate figures, for illustration)
# ---------------------------------------------------------------------------
PLACES = {
    # id: (class, label, arabic, locatedIn, population, lat, long)
    "Egypt": (Country, "Egypt", "مصر", None, 107_000_000, "26.8206", "30.8025"),
    "UnitedKingdom": (Country, "United Kingdom", "المملكة المتحدة", None, 68_000_000, "55.3781", "-3.436"),
    "GharbiaGovernorate": (Governorate, "Gharbia Governorate", "محافظة الغربية", "Egypt", 5_500_000, "30.8754", "31.0335"),
    "AlexandriaGovernorate": (Governorate, "Alexandria Governorate", "محافظة الإسكندرية", "Egypt", 5_500_000, "31.2001", "29.9187"),
    "CairoGovernorate": (Governorate, "Cairo Governorate", "محافظة القاهرة", "Egypt", 10_300_000, "30.0444", "31.2357"),
    "GizaGovernorate": (Governorate, "Giza Governorate", "محافظة الجيزة", "Egypt", 9_500_000, "29.987", "31.2118"),
    "DakahliaGovernorate": (Governorate, "Dakahlia Governorate", "محافظة الدقهلية", "Egypt", 7_000_000, "31.0409", "31.3785"),
    "Tanta": (City, "Tanta", "طنطا", "GharbiaGovernorate", 660_000, "30.7865", "31.0004"),
    "Alexandria": (City, "Alexandria", "الإسكندرية", "AlexandriaGovernorate", 5_200_000, "31.2001", "29.9187"),
    "Cairo": (City, "Cairo", "القاهرة", "CairoGovernorate", 10_000_000, "30.0444", "31.2357"),
    "Giza": (City, "Giza", "الجيزة", "GizaGovernorate", 4_400_000, "30.0131", "31.2089"),
    "Mansoura": (City, "Mansoura", "المنصورة", "DakahliaGovernorate", 550_000, "31.0409", "31.3785"),
    "London": (City, "London", "لندن", "UnitedKingdom", 8_900_000, "51.5074", "-0.1278"),
}
for pid, (klass, label, ar, parent, pop, lat, lon) in PLACES.items():
    p = individual(pid, klass, label, ar)
    if parent:
        g.add((p, locatedIn, LIN[parent]))     # only the direct parent is asserted
    g.add((p, population, Literal(pop, datatype=XSD.integer)))
    g.add((p, latitude, Literal(lat, datatype=XSD.decimal)))
    g.add((p, longitude, Literal(lon, datatype=XSD.decimal)))

# ---------------------------------------------------------------------------
# ABox: the El-Masry family (fictional)
# ---------------------------------------------------------------------------
# Only hasFather / hasMother are asserted. hasParent, hasChild, ancestorOf,
# descendantOf, hasGrandparent and hasGrandchild are all left to the reasoner.
PEOPLE = [
    # id, first, last, arabic, sex, gen, born, died, bornIn, livesIn, occupation, father, mother, height
    ("Mahmoud_ElMasry", "Mahmoud", "El-Masry", "محمود المصري", "M", 1, "1928-03-14", "2001-11-02", "Tanta", None, "Farmer", None, None, "172.0"),
    ("Fatma_Hassan", "Fatma", "Hassan", "فاطمة حسن", "F", 1, "1932-07-21", "2010-05-09", "Tanta", None, "Homemaker", None, None, "158.5"),
    ("Ahmed_ElMasry", "Ahmed", "El-Masry", "أحمد المصري", "M", 2, "1952-01-10", None, "Tanta", "Alexandria", "CivilEngineer", "Mahmoud_ElMasry", "Fatma_Hassan", "176.0"),
    ("Aisha_Farouk", "Aisha", "Farouk", "عائشة فاروق", "F", 2, "1956-09-03", None, "Alexandria", "Alexandria", "Physician", None, None, "162.0"),
    ("Mona_ElMasry", "Mona", "El-Masry", "منى المصري", "F", 2, "1955-05-25", None, "Tanta", "Cairo", "Teacher", "Mahmoud_ElMasry", "Fatma_Hassan", "160.5"),
    ("Khaled_Abdelrahman", "Khaled", "Abdelrahman", "خالد عبد الرحمن", "M", 2, "1950-12-12", "2019-03-03", "Cairo", None, "Accountant", None, None, "174.5"),
    ("Youssef_ElMasry", "Youssef", "El-Masry", "يوسف المصري", "M", 2, "1960-08-30", None, "Cairo", "Cairo", "Lawyer", "Mahmoud_ElMasry", "Fatma_Hassan", "180.0"),
    ("Nadia_Saleh", "Nadia", "Saleh", "نادية صالح", "F", 2, "1963-02-14", None, "Giza", "Cairo", "Pharmacist", None, None, "164.0"),
    ("Omar_ElMasry", "Omar", "El-Masry", "عمر المصري", "M", 3, "1978-04-18", None, "Alexandria", "London", "SoftwareEngineer", "Ahmed_ElMasry", "Aisha_Farouk", "181.5"),
    ("Laila_Mostafa", "Laila", "Mostafa", "ليلى مصطفى", "F", 3, "1981-01-27", None, "Mansoura", "London", "Teacher", None, None, "165.0"),
    ("Sara_ElMasry", "Sara", "El-Masry", "سارة المصري", "F", 3, "1982-11-05", None, "Alexandria", "Alexandria", "Architect", "Ahmed_ElMasry", "Aisha_Farouk", "167.5"),
    ("Hana_Abdelrahman", "Hana", "Abdelrahman", "هنا عبد الرحمن", "F", 3, "1979-06-09", None, "Cairo", "Giza", "Physician", "Khaled_Abdelrahman", "Mona_ElMasry", "163.0"),
    ("Mostafa_Ibrahim", "Mostafa", "Ibrahim", "مصطفى إبراهيم", "M", 3, "1976-08-08", None, "Giza", "Giza", "CivilEngineer", None, None, "178.0"),
    ("Tarek_Abdelrahman", "Tarek", "Abdelrahman", "طارق عبد الرحمن", "M", 3, "1985-03-22", None, "Cairo", "Cairo", "Journalist", "Khaled_Abdelrahman", "Mona_ElMasry", "177.0"),
    ("Karim_ElMasry", "Karim", "El-Masry", "كريم المصري", "M", 3, "1990-10-01", None, "Cairo", "Cairo", "DataScientist", "Youssef_ElMasry", "Nadia_Saleh", "183.0"),
    ("Adam_ElMasry", "Adam", "El-Masry", "آدم المصري", "M", 4, "2008-07-15", None, "Cairo", "London", "Student", "Omar_ElMasry", "Laila_Mostafa", "170.0"),
    ("Mariam_ElMasry", "Mariam", "El-Masry", "مريم المصري", "F", 4, "2011-12-03", None, "Cairo", "London", "Student", "Omar_ElMasry", "Laila_Mostafa", "152.0"),
    ("Yasmin_ElMasry", "Yasmin", "El-Masry", "ياسمين المصري", "F", 4, "2016-02-19", None, "London", "London", "Student", "Omar_ElMasry", "Laila_Mostafa", "128.5"),
    ("Ziad_Ibrahim", "Ziad", "Ibrahim", "زياد إبراهيم", "M", 4, "2010-05-05", None, "Cairo", "Giza", "Student", "Mostafa_Ibrahim", "Hana_Abdelrahman", "158.0"),
    ("Salma_Ibrahim", "Salma", "Ibrahim", "سلمى إبراهيم", "F", 4, "2013-09-14", None, "Giza", "Giza", "Student", "Mostafa_Ibrahim", "Hana_Abdelrahman", "141.0"),
]

# marriages: asserted in ONE direction only – symmetry gives the other.
MARRIAGES = [
    ("Mahmoud_ElMasry", "Fatma_Hassan", "1950-06-01"),
    ("Ahmed_ElMasry", "Aisha_Farouk", "1976-10-15"),
    ("Khaled_Abdelrahman", "Mona_ElMasry", "1977-04-20"),
    ("Youssef_ElMasry", "Nadia_Saleh", "1988-07-07"),
    ("Omar_ElMasry", "Laila_Mostafa", "2006-09-09"),
    ("Mostafa_Ibrahim", "Hana_Abdelrahman", "2008-02-14"),
]

# siblings: one direction only. siblingOf is not transitive, so pairs not
# listed (e.g. Ahmed–Youssef) are deliberately absent.
SIBLINGS = [
    ("Ahmed_ElMasry", "Mona_ElMasry"),
    ("Mona_ElMasry", "Youssef_ElMasry"),
    ("Omar_ElMasry", "Sara_ElMasry"),
    ("Hana_Abdelrahman", "Tarek_Abdelrahman"),
    ("Adam_ElMasry", "Mariam_ElMasry"),
    ("Mariam_ElMasry", "Yasmin_ElMasry"),
    ("Ziad_Ibrahim", "Salma_Ibrahim"),
]

for (pid, first, last, ar, sex, gen, born, died, born_in, lives_in, occ,
     father, mother, height) in PEOPLE:
    p = individual(pid, Male if sex == "M" else Female, f"{first} {last}", ar)
    g.add((p, firstName, s(first)))
    g.add((p, lastName, s(last)))
    g.add((p, arabicName, s(ar)))
    g.add((p, generation, Literal(gen, datatype=XSD.integer)))
    g.add((p, birthDate, dt(born)))
    if died:
        g.add((p, deathDate, dt(died)))
    g.add((p, isLiving, Literal(died is None)))
    g.add((p, heightCm, Literal(height, datatype=XSD.decimal)))
    g.add((p, bornIn, LIN[born_in]))
    if lives_in:
        g.add((p, livesIn, LIN[lives_in]))
    g.add((p, hasOccupation, LIN[occ]))
    if father:
        g.add((p, hasFather, LIN[father]))
    if mother:
        g.add((p, hasMother, LIN[mother]))

for a, b, date in MARRIAGES:
    g.add((LIN[a], marriedTo, LIN[b]))
    g.add((LIN[a], marriageDate, dt(date)))
    g.add((LIN[b], marriageDate, dt(date)))

for a, b in SIBLINGS:
    g.add((LIN[a], siblingOf, LIN[b]))

# Unique Name Assumption made explicit (needed for `hasChild min 2`).
ad = bnode()
g.add((ad, RDF.type, OWL.AllDifferent))
g.add((ad, OWL.distinctMembers, rdf_list(INDIVIDUALS)))


# ---------------------------------------------------------------------------
# write
# ---------------------------------------------------------------------------
def write_rdfxml(path: Path) -> None:
    """Write RDF/XML through Owlready2, whose writer nests restrictions and
    lists the way Protégé does (rdflib's pretty-xml writer drops list nodes).
    Triples are fed in sorted order so the output is deterministic."""
    import io

    import owlready2

    nt = "\n".join(sorted(g.serialize(format="nt").splitlines())) + "\n"
    world = owlready2.World()
    onto = world.get_ontology(str(ONTOLOGY_IRI)).load(
        fileobj=io.BytesIO(nt.encode("utf-8")), format="ntriples")
    onto.save(str(path), format="rdfxml")
    world.close()


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    g.serialize(OUT_DIR / "lineage.ttl", format="turtle", encoding="utf-8")
    write_rdfxml(OUT_DIR / "lineage.owl")
    print(f"wrote {len(g)} triples -> ontology/lineage.owl, ontology/lineage.ttl")


if __name__ == "__main__":
    main()
