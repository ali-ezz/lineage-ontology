#!/usr/bin/env python3
"""Validate the Lineage ontology against the DSC404 project rubric.

What it does, in order:

  0. Build checks   – lineage.owl and lineage.ttl hold the same graph and match
                      the builder script (scripts/build_ontology.py).
  1-5, 8. Counts    – classes, properties, individuals, restrictions and
                      property characteristics, read from the asserted graph.
  6. Reasoning      – HermiT via the OWL API command line (the same parser and
                      reasoner Protégé uses) and via Owlready2; every DL query in
                      queries/dl/ is evaluated by HermiT and compared with the
                      expected answer written in the file.
  8. Inferences     – symmetric / transitive / inverse / chain / defined-class
                      inferences are checked triple by triple, and Functional and
                      disjointness are proven by injecting a violation and
                      expecting HermiT to report the ontology inconsistent.
  7. SPARQL         – every queries/sparql/*.rq runs on the asserted graph and
                      on the inferred graph; row counts are compared with the
                      expected-rows headers.

Section K repeats the essentials for the kinship extension
(ontology/lineage-kinship.owl, which imports the base): see queries/kinship/.

Results are written to results/ and a rubric checklist is printed. The exit
status is non-zero if anything fails.
"""

from __future__ import annotations

import io
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import owlready2
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import OWL, RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parent.parent
OWL_FILE = ROOT / "ontology" / "lineage.owl"
TTL_FILE = ROOT / "ontology" / "lineage.ttl"
DL_DIR = ROOT / "queries" / "dl"
SPARQL_DIR = ROOT / "queries" / "sparql"
RESULTS = ROOT / "results"

BASE = "https://ali-ezz.github.io/lineage-ontology/lineage#"
LIN = Namespace(BASE)
DCT = Namespace("http://purl.org/dc/terms/")

owlready2.reasoning.JAVA_MEMORY = 1000

# ---------------------------------------------------------------------------
# reporting
# ---------------------------------------------------------------------------
CHECKS: list[tuple[str, str, bool, str]] = []   # (section, name, ok, detail)


def check(section: str, name: str, ok: bool, detail: str = "") -> bool:
    CHECKS.append((section, name, bool(ok), detail))
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail else ""))
    return bool(ok)


def heading(text: str) -> None:
    print(f"\n== {text} ==")


def local(term) -> str:
    if isinstance(term, URIRef):
        s = str(term)
        return s[len(BASE):] if s.startswith(BASE) else s
    if isinstance(term, Literal):
        if term.datatype == XSD.dateTime and str(term).endswith("T00:00:00"):
            return str(term)[:10]
        return str(term)
    return "" if term is None else str(term)


# ---------------------------------------------------------------------------
# graphs
# ---------------------------------------------------------------------------
def load_asserted() -> Graph:
    return Graph().parse(OWL_FILE, format="xml")


def in_lin(t) -> bool:
    return isinstance(t, URIRef) and str(t).startswith(BASE)


def named(g: Graph, rdf_type) -> list[URIRef]:
    return sorted(s for s in g.subjects(RDF.type, rdf_type) if in_lin(s))


# ---------------------------------------------------------------------------
# 0. build checks
# ---------------------------------------------------------------------------
def build_checks(ag: Graph) -> None:
    heading("0. Build & serialisation")
    ttl = Graph().parse(TTL_FILE, format="turtle")
    check("build", "lineage.owl and lineage.ttl contain the same graph",
          isomorphic(ag, ttl), f"{len(ag)} triples")
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_ontology  # noqa: E402  (builds the graph in memory on import)
    check("build", "ontology files are up to date with scripts/build_ontology.py",
          isomorphic(ag, build_ontology.g), "run `make build` if this fails")


# ---------------------------------------------------------------------------
# 1-5, 8: structural counts
# ---------------------------------------------------------------------------
RESTRICTION_KINDS = {
    OWL.someValuesFrom: "some", OWL.allValuesFrom: "only", OWL.hasValue: "value",
    OWL.minCardinality: "min", OWL.minQualifiedCardinality: "min",
    OWL.maxCardinality: "max", OWL.maxQualifiedCardinality: "max",
    OWL.cardinality: "exactly", OWL.qualifiedCardinality: "exactly",
}


def structure_checks(ag: Graph) -> dict:
    stats: dict = {}

    heading("1. Classes")
    classes = named(ag, OWL.Class)
    defined = [c for c in classes if (c, OWL.equivalentClass, None) in ag]
    sub_axioms = [(s, o) for s, o in ag.subject_objects(RDFS.subClassOf) if in_lin(s)]
    named_sub = [(s, o) for s, o in sub_axioms if in_lin(o)]
    disjoint = len(list(ag.subject_objects(OWL.disjointWith))) + \
        len(list(ag.subjects(RDF.type, OWL.AllDisjointClasses)))
    stats["classes"] = (len(classes), len(defined), len(named_sub), disjoint)
    check("1", "at least 7 named classes", len(classes) >= 7,
          f"{len(classes)} classes ({len(classes) - len(defined)} primitive, {len(defined)} defined)")
    check("1", "class hierarchy (named subClassOf axioms)", len(named_sub) >= 5,
          f"{len(named_sub)} named subClassOf axioms, {len(sub_axioms) - len(named_sub)} restriction/union superclasses")
    check("1", "disjointness axioms present", disjoint >= 1, f"{disjoint} disjointness axioms")
    check("1", "Male and Female are disjoint", (LIN.Male, OWL.disjointWith, LIN.Female) in ag)

    heading("2. Object properties")
    ops = named(ag, OWL.ObjectProperty)
    missing = [local(p) for p in ops if (p, RDFS.domain, None) not in ag or (p, RDFS.range, None) not in ag]
    inverses = [(local(s), local(o)) for s, o in ag.subject_objects(OWL.inverseOf)]
    stats["ops"] = (len(ops), inverses)
    check("2", "at least 5 object properties", len(ops) >= 5, f"{len(ops)} object properties")
    check("2", "every object property has a domain and a range", not missing,
          "missing: " + ", ".join(missing) if missing else f"{len(ops)}/{len(ops)}")
    check("2", "at least one inverse pair", len(inverses) >= 1,
          ", ".join(f"{a} ⇄ {b}" for a, b in inverses))

    heading("3. Data properties")
    dps = named(ag, OWL.DatatypeProperty)
    bad = [local(p) for p in dps
           if (p, RDFS.domain, None) not in ag
           or not any(str(r).startswith(str(XSD)) for r in ag.objects(p, RDFS.range))]
    ranges = Counter(local(r).replace(str(XSD), "xsd:") for p in dps for r in ag.objects(p, RDFS.range))
    stats["dps"] = (len(dps), dict(ranges))
    check("3", "at least 10 data properties", len(dps) >= 10, f"{len(dps)} data properties")
    check("3", "every data property has a domain and an XSD datatype range", not bad,
          ", ".join(f"{k}×{v}" for k, v in sorted(ranges.items())) if not bad else "bad: " + ", ".join(bad))

    heading("4. Individuals")
    inds = named(ag, OWL.NamedIndividual)
    untyped = [local(i) for i in inds
               if not any(in_lin(t) for t in ag.objects(i, RDF.type))]
    no_assert = [local(i) for i in inds
                 if not any(in_lin(p) for p in ag.predicates(i, None))]
    people = [i for i in inds if any(t in (LIN.Male, LIN.Female) for t in ag.objects(i, RDF.type))]
    n_assertions = sum(1 for s, p, o in ag if in_lin(s) and in_lin(p) and s in set(inds))
    stats["inds"] = (len(inds), len(people), n_assertions)
    check("4", "at least 10 individuals", len(inds) >= 10,
          f"{len(inds)} individuals ({len(people)} people, "
          f"{len(inds) - len(people)} places/occupations)")
    check("4", "every individual is typed with an ontology class", not untyped,
          ", ".join(untyped) or f"{len(inds)}/{len(inds)}")
    check("4", "every individual has property assertions", not no_assert,
          ", ".join(no_assert) or f"{n_assertions} property assertions in total")
    gens = sorted({int(o) for o in ag.objects(None, LIN.generation)})
    check("4", "family spans several generations", len(gens) >= 3, f"generations {gens}")

    heading("5. Restrictions & defined classes")
    kinds = Counter()
    for r in ag.subjects(RDF.type, OWL.Restriction):
        for pred, kind in RESTRICTION_KINDS.items():
            if (r, pred, None) in ag:
                kinds[kind] += 1
    n_restr = sum(kinds.values())
    stats["restrictions"] = (n_restr, dict(kinds), [local(c) for c in defined])
    check("5", "at least 3 restrictions", n_restr >= 3,
          f"{n_restr} restrictions: " + ", ".join(f"{k}×{v}" for k, v in sorted(kinds.items())))
    check("5", "uses some / only / value / min / max / exactly",
          all(kinds[k] for k in ("some", "only", "value", "min", "max", "exactly")))
    check("5", "defined (equivalent) classes", len(defined) >= 1,
          f"{len(defined)}: " + ", ".join(local(c) for c in defined))

    heading("8. Property characteristics (declared)")
    chars = {}
    for ch in ("FunctionalProperty", "TransitiveProperty", "SymmetricProperty",
               "AsymmetricProperty", "IrreflexiveProperty"):
        chars[ch] = [local(p) for p in named(ag, OWL[ch])]
    chains = [local(p) for p in ag.subjects(OWL.propertyChainAxiom, None)]
    stats["chars"] = (chars, chains)
    for ch in ("FunctionalProperty", "TransitiveProperty", "SymmetricProperty"):
        check("8", f"at least one {ch}", bool(chars[ch]), ", ".join(chars[ch]))
    check("8", "property chain axiom", bool(chains), ", ".join(f"{c} ⊒ hasParent o hasParent" for c in chains))

    heading("Quality: annotations")
    entities = set(classes) | set(ops) | set(dps) | set(inds)
    unlabelled = [local(e) for e in entities if not any(
        getattr(l, "language", None) == "en" for l in ag.objects(e, RDFS.label))]
    uncommented = [local(e) for e in set(classes) | set(ops) | set(dps)
                   if (e, RDFS.comment, None) not in ag]
    no_ar = [local(p) for p in people if not any(
        getattr(l, "language", None) == "ar" for l in ag.objects(p, RDFS.label))]
    onto = next(ag.subjects(RDF.type, OWL.Ontology))
    meta = {k: ag.value(onto, v) for k, v in (("title", DCT.title), ("description", DCT.description),
                                              ("version", OWL.versionInfo), ("license", DCT.license),
                                              ("creator", DCT.creator))}
    check("Q", "every entity has an English rdfs:label", not unlabelled,
          ", ".join(unlabelled) or f"{len(entities)} entities")
    check("Q", "every class and property has an rdfs:comment", not uncommented, ", ".join(uncommented))
    check("Q", "every person has an Arabic (@ar) label", not no_ar, ", ".join(no_ar) or f"{len(people)} people")
    check("Q", "ontology metadata (title, description, version, license, creator)",
          all(meta.values()), f"version {meta['version']}, license {meta['license']}")
    return stats


# ---------------------------------------------------------------------------
# Manchester-syntax subset → Owlready2 class expressions
# ---------------------------------------------------------------------------
TOKEN = re.compile(r"\(|\)|'[^']*'|[A-Za-z_][\w\-]*|\d+")
KEYWORDS = {"and", "or", "not", "some", "only", "value", "min", "max", "exactly"}


class Manchester:
    """Parses the subset of Manchester syntax used in queries/dl/*.txt."""

    def __init__(self, text: str, world: owlready2.World):
        self.toks = TOKEN.findall(text)
        self.i = 0
        self.world = world

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else None

    def take(self, expected=None):
        tok = self.peek()
        if expected is not None and tok != expected:
            raise SyntaxError(f"expected {expected!r}, got {tok!r}")
        self.i += 1
        return tok

    def entity(self, tok):
        if tok.startswith("'"):
            hits = self.world.search(label=tok.strip("'"))
            if not hits:
                raise NameError(tok)
            return hits[0]
        e = self.world[BASE + tok]
        if e is None:
            raise NameError(tok)
        return e

    def parse(self):
        expr = self.expr()
        if self.peek() is not None:
            raise SyntaxError(f"unexpected {self.peek()!r}")
        return expr

    def expr(self):
        parts = [self.term()]
        while self.peek() == "or":
            self.take()
            parts.append(self.term())
        return parts[0] if len(parts) == 1 else owlready2.Or(parts)

    def term(self):
        parts = [self.factor()]
        while self.peek() == "and":
            self.take()
            parts.append(self.factor())
        return parts[0] if len(parts) == 1 else owlready2.And(parts)

    def factor(self):
        tok = self.take()
        if tok == "not":
            return owlready2.Not(self.factor())
        if tok == "(":
            e = self.expr()
            self.take(")")
            return e
        ent = self.entity(tok)
        op = self.peek()
        if isinstance(ent, owlready2.PropertyClass) and op in KEYWORDS - {"and", "or", "not"}:
            self.take()
            if op == "some":
                return ent.some(self.factor())
            if op == "only":
                return ent.only(self.factor())
            if op == "value":
                return ent.value(self.entity(self.take()))
            n = int(self.take())
            filler = None
            if self.peek() not in (None, ")", "and", "or"):
                filler = self.factor()
            return getattr(ent, op)(n, filler)
        return ent


def parse_dl_file(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = lines[0].split(":", 1)[1].strip()
    qi = next(i for i, l in enumerate(lines) if l.strip() == "Query:")
    query = lines[qi + 1].strip()
    ei = next(i for i, l in enumerate(lines) if l.startswith("Expected instances"))
    expected = sorted(l.strip() for l in lines[ei + 1:] if l.strip())
    return {"file": path.name, "title": title, "query": query, "expected": expected}


# ---------------------------------------------------------------------------
# 6. reasoning
# ---------------------------------------------------------------------------
def hermit_owlapi() -> None:
    heading("6. HermiT via the OWL API (same stack as Protégé)")
    here = Path(owlready2.__file__).parent / "hermit"
    cp = f"{here}{':' if sys.platform != 'win32' else ';'}{here / 'HermiT.jar'}"
    cmd = [owlready2.JAVA_EXE, "-cp", cp, "org.semanticweb.HermiT.cli.CommandLine",
           "-k", OWL_FILE.resolve().as_uri()]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        ok = out.returncode == 0 and "is satisfiable" in out.stdout
        detail = "RDF/XML parsed by the OWL API; HermiT: consistent" if ok else \
            (out.stderr.strip().splitlines() or ["no output"])[0][:200]
    except FileNotFoundError:
        ok, detail = False, "java not found on PATH"
    check("6", "lineage.owl parses with the OWL API and HermiT finds it consistent", ok, detail)


def load_world(extra_nt: str = "") -> tuple[owlready2.World, object]:
    world = owlready2.World()
    nt = Graph().parse(OWL_FILE, format="xml").serialize(format="nt") + extra_nt
    onto = world.get_ontology(BASE[:-1]).load(fileobj=io.BytesIO(nt.encode("utf-8")), format="ntriples")
    return world, onto


def reason(world) -> None:
    owlready2.sync_reasoner_hermit(world, infer_property_values=True, debug=0)


def reasoning(ag: Graph) -> tuple[Graph, list[dict]]:
    heading("6. HermiT via Owlready2")
    # world 1: the ontology alone -> consistency, inferred graph, inference checks
    world, _ = load_world()
    try:
        reason(world)
        consistent = True
    except owlready2.OwlReadyInconsistentOntologyError:
        consistent = False
    check("6", "HermiT: ontology is consistent", consistent)
    queries = [parse_dl_file(p) for p in sorted(DL_DIR.glob("*.txt"))]
    if not consistent:
        return Graph(), queries
    ig = Graph()
    for t in world.as_rdflib_graph().triples((None, None, None)):
        ig.add(t)
    print(f"  inferred graph: {len(ig)} triples ({len(ig) - len(ag):+d} vs asserted)")

    # world 2: the ontology + one helper class per DL query (Query ≡ expression),
    # kept apart so the helper classes cannot disturb the checks on world 1.
    heading("6. DL queries (evaluated by HermiT)")
    qworld, _ = load_world()
    qonto = qworld.get_ontology("http://example.org/lineage-dl-queries")
    with qonto:
        for n, q in enumerate(queries):
            q["class"] = owlready2.types.new_class(f"Query{n:02d}", (owlready2.Thing,))
            q["class"].equivalent_to = [Manchester(q["query"], qworld).parse()]
    reason(qworld)
    inds = set(named(ag, OWL.NamedIndividual))
    for q in queries:
        q["actual"] = sorted(i.name for i in q["class"].instances() if URIRef(i.iri) in inds)
        q["asserted"] = asserted_answers(ag, q["query"])
        q["inferred"] = [a for a in q["actual"] if a not in q["asserted"]]
        q["ok"] = q["actual"] == q["expected"]
        check("6", f"DL `{q['query']}`", q["ok"],
              f"{len(q['actual'])} results, {len(q['inferred'])} inferred"
              + ("" if q["ok"] else f"; expected {q['expected']}, got {q['actual']}"))
    qworld.close()
    with_inferred = [q for q in queries if q["inferred"]]
    check("6", "at least 2 DL queries pass", sum(q["ok"] for q in queries) >= 2,
          f"{sum(q['ok'] for q in queries)}/{len(queries)} pass")
    check("6", "at least one DL query returns inferred results", bool(with_inferred),
          f"{len(with_inferred)} queries return reasoner-only answers")

    inference_checks(ag, ig, world)
    world.close()
    return ig, queries


def asserted_answers(ag: Graph, query: str) -> list[str]:
    """Answers that are directly asserted (so not reasoner-derived)."""
    m = re.fullmatch(r"(\w+) value (\w+)", query)
    if m:
        return sorted(local(s) for s in ag.subjects(LIN[m[1]], LIN[m[2]]))
    if re.fullmatch(r"\w+", query):
        return sorted(local(s) for s in ag.subjects(RDF.type, LIN[query]))
    return []   # anonymous class expressions: nobody is asserted to be an instance


def inference_checks(ag: Graph, ig: Graph, world) -> None:
    heading("8. Inferences (symmetric, transitive, inverse, chain, defined classes)")

    def inferred_only(s, p, o) -> bool:
        return (s, p, o) in ig and (s, p, o) not in ag

    for prop in (LIN.marriedTo, LIN.siblingOf):
        pairs = list(ag.subject_objects(prop))
        rev = [(a, b) for a, b in pairs if inferred_only(b, prop, a)]
        check("8", f"Symmetric {local(prop)}: every reverse direction is inferred",
              len(rev) == len(pairs) > 0,
              f"{len(rev)}/{len(pairs)} reverse triples inferred, e.g. "
              f"{local(pairs[0][1])} {local(prop)} {local(pairs[0][0])}")

    parent_links = list(ag.subject_objects(LIN.hasFather)) + list(ag.subject_objects(LIN.hasMother))
    inv = [(c, p) for c, p in parent_links if inferred_only(p, LIN.hasChild, c)]
    check("8", "Inverse hasParent ⇄ hasChild: every hasChild link is inferred",
          len(inv) == len(parent_links), f"{len(inv)} hasChild triples, none asserted")

    check("8", "Transitive locatedIn: Cairo locatedIn Egypt is inferred",
          inferred_only(LIN.Cairo, LIN.locatedIn, LIN.Egypt),
          f"{len(list(ig.subject_objects(LIN.locatedIn)))} locatedIn triples after reasoning "
          f"vs {len(list(ag.subject_objects(LIN.locatedIn)))} asserted")
    check("8", "Transitive ancestorOf: great-grandparent Mahmoud ancestorOf Adam is inferred",
          inferred_only(LIN.Mahmoud_ElMasry, LIN.ancestorOf, LIN.Adam_ElMasry))
    check("8", "Property chain: Omar hasGrandparent Mahmoud is inferred",
          inferred_only(LIN.Omar_ElMasry, LIN.hasGrandparent, LIN.Mahmoud_ElMasry))

    L = world.get_namespace(BASE)
    expected_subs = [("Father", "Parent"), ("Father", "Male"), ("Mother", "Female"),
                     ("Grandparent", "Parent"), ("GreatGrandparent", "Grandparent"),
                     ("ParentOfMany", "Parent")]
    got = [(a, b) for a, b in expected_subs if issubclass(getattr(L, a), getattr(L, b))]
    check("8", "Defined classes are classified into the hierarchy", len(got) == len(expected_subs),
          ", ".join(f"{a} ⊑ {b}" for a, b in got))
    for cls in ("Parent", "Grandparent", "ParentOfMany", "MarriedPerson", "DeceasedPerson", "EgyptianBorn"):
        members = [i for i in getattr(L, cls).instances() if i.namespace.base_iri == BASE]
        asserted = list(ag.subjects(RDF.type, LIN[cls]))
        check("8", f"Defined class {cls} is populated by the reasoner", members and not asserted,
              f"{len(members)} inferred members")

    heading("8. Functional & disjointness (proof by contradiction)")
    violations = [
        ("Functional hasFather: a second father for Adam is rejected",
         f"<{BASE}Adam_ElMasry> <{BASE}hasFather> <{BASE}Mostafa_Ibrahim> .\n"),
        ("Functional bornIn: a second birthplace for Sara is rejected",
         f"<{BASE}Sara_ElMasry> <{BASE}bornIn> <{BASE}Cairo> .\n"),
        ("Disjoint Male/Female: typing Adam as Female is rejected",
         f"<{BASE}Adam_ElMasry> <{RDF.type}> <{BASE}Female> .\n"),
    ]
    for name, triple in violations:
        w, _ = load_world(triple)
        try:
            reason(w)
            inconsistent = False
        except owlready2.OwlReadyInconsistentOntologyError:
            inconsistent = True
        w.close()
        check("8", name, inconsistent, "HermiT reports the modified ontology inconsistent"
              if inconsistent else "HermiT accepted the violation")


# ---------------------------------------------------------------------------
# 7. SPARQL
# ---------------------------------------------------------------------------
def sparql(ag: Graph, ig: Graph) -> list[dict]:
    heading("7. SPARQL")
    out = []
    for path in sorted(SPARQL_DIR.glob("*.rq")):
        text = path.read_text(encoding="utf-8")
        exp = {k: int(v) for k, v in re.findall(r"#\s*expected-rows-(asserted|inferred):\s*(\d+)", text)}
        title = text.splitlines()[0].lstrip("# ").strip()
        try:
            ra = list(ag.query(text))
            ri = ag.query(text) if not len(ig) else ig.query(text)
            ri_rows = list(ri)
            ok = len(ra) == exp.get("asserted") and len(ri_rows) == exp.get("inferred")
            detail = (f"{len(ra)} rows on asserted, {len(ri_rows)} on inferred"
                      + ("" if ok else f" (expected {exp})"))
            vars_ = [str(v) for v in ri.vars]
        except Exception as e:  # noqa: BLE001
            ok, detail, ra, ri_rows, vars_ = False, f"error: {e}", [], [], []
        features = [f for f, rx in (("FILTER", r"\bFILTER\b"), ("aggregate", r"\b(COUNT|SUM|AVG|MIN|MAX)\s*\("),
                                    ("GROUP BY", r"GROUP BY"), ("ORDER BY", r"ORDER BY"),
                                    ("property path", r"[|/+]\s*\??\w*:?\w*\s*(\?|lin:)|\)\+"))
                    if re.search(rx, text)]
        check("7", path.name, ok, detail + (f" [{', '.join(features)}]" if features else ""))
        out.append({"file": path.name, "title": title, "text": text, "ok": ok, "vars": vars_,
                    "rows": [[local(v) for v in row] for row in ri_rows], "features": features,
                    "asserted": len(ra), "inferred": len(ri_rows)})
    check("7", "at least 2 SPARQL queries work", sum(q["ok"] for q in out) >= 2,
          f"{sum(q['ok'] for q in out)}/{len(out)}")
    check("7", "at least one uses FILTER or an aggregate",
          any(("FILTER" in q["features"] or "aggregate" in q["features"]) and q["ok"] for q in out))
    return out


# ---------------------------------------------------------------------------
# K. kinship extension (ontology/lineage-kinship.owl, imports the base)
# ---------------------------------------------------------------------------
KIN_FILE = ROOT / "ontology" / "lineage-kinship.owl"
KIN_TTL = ROOT / "ontology" / "lineage-kinship.ttl"
CATALOG = ROOT / "ontology" / "catalog-v001.xml"
KIN_DIR = ROOT / "queries" / "kinship"

# every property / class that a property chain or SWRL rule has to populate
KIN_CHAINS = ["hasAuntOrUncle", "hasFirstCousin", "hasSecondCousin", "hasParentInLaw", "hasSiblingInLaw"]


def kinship_nt(extra_nt: str = "") -> str:
    """Base + extension as one N-Triples document (import already resolved)."""
    merged = Graph().parse(OWL_FILE, format="xml")
    ext = Graph().parse(KIN_FILE, format="xml")
    ext_onto = next(ext.subjects(OWL.imports, None))
    ext.remove((ext_onto, None, None))          # one ontology header is enough
    merged += ext
    return merged.serialize(format="nt") + extra_nt


def load_kinship(extra_nt: str = "") -> owlready2.World:
    world = owlready2.World()
    world.get_ontology(BASE[:-1]).load(
        fileobj=io.BytesIO(kinship_nt(extra_nt).encode("utf-8")), format="ntriples")
    return world


def close_subproperties(ig: Graph, axioms: Graph) -> None:
    """Owlready2 does not repeat a fact on a super-property when it already holds
    on a sub-property (hasUncle but no hasAuntOrUncle). Protégé shows both, so
    add them back before running SPARQL."""
    subs = list(axioms.subject_objects(RDFS.subPropertyOf))
    size = -1
    while size != len(ig):
        size = len(ig)
        for sub, sup in subs:
            for s, o in list(ig.subject_objects(sub)):
                ig.add((s, sup, o))


def kinship_checks(ag: Graph, base_bytes: dict) -> tuple[list[dict], list[dict]]:
    heading("K. Kinship extension")
    import build_kinship  # noqa: E402  (scripts/ is on sys.path since build_checks)

    kg = Graph().parse(KIN_FILE, format="xml")
    check("K", "lineage-kinship.owl and .ttl contain the same graph",
          isomorphic(kg, Graph().parse(KIN_TTL, format="turtle")), f"{len(kg)} triples")
    check("K", "extension files are up to date with scripts/build_kinship.py",
          isomorphic(kg, build_kinship.g), "run `make kinship` if this fails")
    check("K", "catalog-v001.xml maps the import to the local lineage.owl",
          CATALOG.read_text(encoding="utf-8") == build_kinship.CATALOG)

    here = Path(owlready2.__file__).parent / "hermit"
    cp = f"{here}{':' if sys.platform != 'win32' else ';'}{here / 'HermiT.jar'}"
    cmd = [owlready2.JAVA_EXE, "-cp", cp, str(ROOT / "scripts" / "CheckImports.java"),
           str(KIN_FILE), BASE[:-1], str(OWL_FILE)]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    res = dict(l.split("=", 1) for l in out.stdout.splitlines() if "=" in l and not l.startswith("violation:"))
    error = (out.stderr.strip().splitlines() or ["no output"])[0][:200]
    check("K", "extension parses with the OWL API and resolves its import",
          res.get("imports") == "1", f"{res.get('rules')} SWRL rules loaded" if res else error)
    check("K", "extension + import is within the OWL 2 DL profile",
          res.get("violations") == "0", f"{res.get('violations')} violations")
    check("K", "HermiT (OWL API): extension with import is consistent", res.get("consistent") == "true")

    world = load_kinship()
    try:
        reason(world)
        consistent = True
    except owlready2.OwlReadyInconsistentOntologyError:
        consistent = False
    check("K", "HermiT (Owlready2): extension with import is consistent", consistent)
    ig = Graph()
    if consistent:
        for t in world.as_rdflib_graph().triples((None, None, None)):
            ig.add(t)
    asserted = Graph().parse(data=kinship_nt(), format="nt")
    close_subproperties(ig, asserted)

    # the chains on their own: the same ontology with every SWRL rule removed
    no_rules = Graph().parse(data=kinship_nt(), format="nt")
    for imp in list(no_rules.subjects(RDF.type, URIRef("http://www.w3.org/2003/11/swrl#Imp"))):
        no_rules.remove((imp, None, None))
    cworld = owlready2.World()
    cworld.get_ontology(BASE[:-1]).load(
        fileobj=io.BytesIO(no_rules.serialize(format="nt").encode("utf-8")), format="ntriples")
    reason(cworld)
    cg = Graph()
    for t in cworld.as_rdflib_graph().triples((None, None, None)):
        cg.add(t)
    cworld.close()

    def new_facts(name: str, graph: Graph = None) -> list[tuple]:
        term = LIN[name]
        graph = ig if graph is None else graph
        if (term, RDF.type, OWL.Class) in asserted:
            found = ((s, RDF.type, term) for s in graph.subjects(RDF.type, term))
        else:
            found = ((s, term, o) for s, o in graph.subject_objects(term))
        return sorted(t for t in found if t not in asserted and in_lin(t[0]))

    def example(facts) -> str:
        if not facts:
            return "nothing inferred"
        s, p, o = facts[0]
        return f"{len(facts)} inferred, e.g. {local(s)} {'a' if p == RDF.type else local(p)} {local(o)}"

    for name in KIN_CHAINS:
        facts = new_facts(name, cg)
        check("K", f"property chain for {name} infers facts (rules removed)", facts, example(facts))
    for rule_name, head in build_kinship.RULES:
        facts = new_facts(local(head))
        check("K", f"SWRL rule {rule_name} infers facts", facts, example(facts))
    check("K", "rule S1 makes Ahmed and Youssef siblings (not asserted)",
          (LIN.Ahmed_ElMasry, LIN.hasBloodSibling, LIN.Youssef_ElMasry) in ig)
    for name in ("LivingPerson", "Uncle", "Aunt", "Cousin"):
        facts = new_facts(name)
        check("K", f"defined class {name} is populated by the reasoner", facts, f"{len(facts)} members")
    world.close()

    # DL queries: one helper class per query, in a separate world
    queries = [parse_dl_file(p) for p in sorted((KIN_DIR / "dl").glob("*.txt"))]
    qworld = load_kinship()
    qonto = qworld.get_ontology("http://example.org/lineage-kinship-queries")
    with qonto:
        for n, q in enumerate(queries):
            q["class"] = owlready2.types.new_class(f"KinQuery{n:02d}", (owlready2.Thing,))
            q["class"].equivalent_to = [Manchester(q["query"], qworld).parse()]
    reason(qworld)
    inds = set(named(ag, OWL.NamedIndividual))
    for q in queries:
        q["actual"] = sorted(i.name for i in q["class"].instances() if URIRef(i.iri) in inds)
        q["inferred"] = list(q["actual"])   # no kinship fact is asserted
        q["ok"] = q["actual"] == q["expected"]
        check("K", f"DL `{q['query']}`", q["ok"],
              f"{len(q['actual'])} results"
              + ("" if q["ok"] else f"; expected {q['expected']}, got {q['actual']}"))
    qworld.close()
    check("K", "4 to 6 kinship DL queries", 4 <= len(queries) <= 6, str(len(queries)))

    sp = []
    for path in sorted((KIN_DIR / "sparql").glob("*.rq")):
        text = path.read_text(encoding="utf-8")
        exp = {k: int(v) for k, v in re.findall(r"#\s*expected-rows-(asserted|inferred):\s*(\d+)", text)}
        before, after = list(asserted.query(text)), ig.query(text)
        rows = list(after)
        ok = len(before) == exp.get("asserted") and len(rows) == exp.get("inferred")
        check("K", path.name, ok, f"{len(before)} rows on asserted, {len(rows)} on inferred"
              + ("" if ok else f" (expected {exp})"))
        sp.append({"file": path.name, "title": text.splitlines()[0].lstrip("# ").strip(), "text": text,
                   "ok": ok, "vars": [str(v) for v in after.vars],
                   "rows": [[local(v) for v in row] for row in rows],
                   "asserted": len(before), "inferred": len(rows)})
    check("K", "2 to 4 kinship SPARQL queries", 2 <= len(sp) <= 4, str(len(sp)))

    # negative test: denying an inferred cousinship must be a contradiction
    a = "_:neg"
    denial = (f"{a} <{RDF.type}> <{OWL.NegativePropertyAssertion}> .\n"
              f"{a} <{OWL.sourceIndividual}> <{BASE}Omar_ElMasry> .\n"
              f"{a} <{OWL.assertionProperty}> <{BASE}hasFirstCousin> .\n"
              f"{a} <{OWL.targetIndividual}> <{BASE}Karim_ElMasry> .\n")
    w = load_kinship(denial)
    try:
        reason(w)
        inconsistent = False
    except owlready2.OwlReadyInconsistentOntologyError:
        inconsistent = True
    w.close()
    check("K", "negative test: 'Karim is not Omar's first cousin' is rejected", inconsistent,
          "HermiT reports inconsistency" if inconsistent else "HermiT accepted the denial")

    check("K", "base lineage.owl / lineage.ttl untouched by the extension run",
          all(p.read_bytes() == b for p, b in base_bytes.items())
          and isomorphic(ag, sys.modules["build_ontology"].g))
    return queries, sp


# ---------------------------------------------------------------------------
# results
# ---------------------------------------------------------------------------
def md_table(header, rows) -> str:
    esc = lambda v: str(v).replace("|", "\\|")  # noqa: E731
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(esc(v) for v in r) + " |" for r in rows]
    return "\n".join(lines)


def write_results(dl: list[dict], sp: list[dict], kin: tuple) -> None:
    kdl, ksp = kin
    write_query_results(dl, sp, RESULTS, "queries")
    write_query_results(kdl, ksp, RESULTS / "kinship", "queries/kinship")

    rubric = ["# Validation report", "",
              "Generated by `make validate` (scripts/validate.py). Do not edit by hand.", "",
              md_table(["Section", "Check", "Result", "Detail"],
                       [[s, n, "PASS" if ok else "**FAIL**", d] for s, n, ok, d in CHECKS]), ""]
    (RESULTS / "validation-report.md").write_text("\n".join(rubric), encoding="utf-8")


def write_query_results(dl: list[dict], sp: list[dict], results: Path, source: str) -> None:
    up = "../" * (len(results.relative_to(ROOT).parts) + 1)
    for sub in ("sparql", "dl"):
        d = results / sub
        d.mkdir(parents=True, exist_ok=True)
        for f in d.glob("*.md"):
            f.unlink()
    for q in sp:
        body = (f"# {q['title']}\n\nSource: [`{source}/sparql/{q['file']}`]({up}{source}/sparql/{q['file']})"
                f"  \nRows: **{q['inferred']}** on the inferred graph, {q['asserted']} on the asserted file"
                f"  \nStatus: {'PASS' if q['ok'] else 'FAIL'}\n\n```sparql\n{q['text'].strip()}\n```\n\n"
                + md_table(q["vars"], q["rows"]) + "\n")
        (results / "sparql" / q["file"].replace(".rq", ".md")).write_text(body, encoding="utf-8")
    for q in dl:
        rows = [[a, "inferred" if a in q.get("inferred", []) else "asserted"] for a in q.get("actual", [])]
        body = (f"# {q['title']}\n\nSource: [`{source}/dl/{q['file']}`]({up}{source}/dl/{q['file']})"
                f"  \nResults: **{len(q.get('actual', []))}** ({len(q.get('inferred', []))} inferred by HermiT)"
                f"  \nStatus: {'PASS' if q.get('ok') else 'FAIL'}\n\n```\n{q['query']}\n```\n\n"
                + md_table(["Individual", "How"], rows) + "\n")
        (results / "dl" / q["file"].replace(".txt", ".md")).write_text(body, encoding="utf-8")


RUBRIC = [
    ("1", "Classes, hierarchy, disjointness"),
    ("2", "Object properties with domain & range, inverse pair"),
    ("3", "Data properties with XSD ranges"),
    ("4", "Individuals typed with assertions"),
    ("5", "Restrictions / defined classes"),
    ("6", "HermiT consistency + DL queries"),
    ("7", "SPARQL (FILTER / aggregate)"),
    ("8", "Functional / Transitive / Symmetric with inferences"),
    ("K", "Kinship extension (bonus)"),
]


def main() -> int:
    print(f"Lineage ontology validation\nnamespace: {BASE}\nfile: {OWL_FILE.relative_to(ROOT)}")
    base_bytes = {p: p.read_bytes() for p in (OWL_FILE, TTL_FILE)}
    ag = load_asserted()
    build_checks(ag)
    stats = structure_checks(ag)
    hermit_owlapi()
    ig, dl = reasoning(ag)
    sp = sparql(ag, ig)
    kin = kinship_checks(ag, base_bytes)
    write_results(dl, sp, kin)

    c, d, sub, disj = stats["classes"]
    summary = {
        "1": f"{c} classes ({d} defined), {sub} subClassOf, {disj} disjointness axioms",
        "2": f"{stats['ops'][0]} object properties, {len(stats['ops'][1])} inverse pairs",
        "3": f"{stats['dps'][0]} data properties ({len(stats['dps'][1])} XSD types)",
        "4": f"{stats['inds'][0]} individuals ({stats['inds'][1]} people), {stats['inds'][2]} assertions",
        "5": f"{stats['restrictions'][0]} restrictions, {len(stats['restrictions'][2])} defined classes",
        "6": f"consistent; {sum(q.get('ok', False) for q in dl)}/{len(dl)} DL queries pass",
        "7": f"{sum(q['ok'] for q in sp)}/{len(sp)} SPARQL queries pass",
        "8": ", ".join(f"{k.replace('Property', '')}×{len(v)}" for k, v in stats["chars"][0].items()),
        "K": f"{sum(q['ok'] for q in kin[0])}/{len(kin[0])} DL, {sum(q['ok'] for q in kin[1])}/{len(kin[1])} SPARQL",
    }
    print("\n" + "=" * 78 + "\nRUBRIC CHECKLIST\n" + "=" * 78)
    all_ok = True
    for sec, name in RUBRIC:
        ok = all(c_ok for s, _, c_ok, _ in CHECKS if s == sec)
        all_ok &= ok
        print(f"  [{'PASS' if ok else 'FAIL'}] {sec}. {name:<52} {summary[sec]}")
    other_ok = all(ok for s, _, ok, _ in CHECKS if s not in dict(RUBRIC))
    print(f"  [{'PASS' if other_ok else 'FAIL'}] build integrity and annotation quality")
    all_ok &= other_ok
    failed = sum(not ok for _, _, ok, _ in CHECKS)
    print("=" * 78)
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed. Results written to results/.")
    print("ALL CHECKS PASSED" if all_ok else "VALIDATION FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
