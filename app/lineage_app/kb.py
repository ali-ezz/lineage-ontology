"""The knowledge base behind Lineage Explorer.

Loads ontology/lineage.owl + ontology/lineage-kinship.owl (read-only), reasons
once with HermiT through Owlready2 and caches everything the web API needs.
Edits (added people, asserted facts) live in memory only: each edit is a few
extra N-Triples appended to the ontology text, the whole thing is re-reasoned,
and an edit that makes the ontology inconsistent is dropped again.
"""

from __future__ import annotations

import io
import re
import sys
import threading
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

import owlready2
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import validate as V  # noqa: E402  (Manchester parser and loaders shared with `make validate`)

BASE = V.BASE
QNS = "http://example.org/lineage-explorer-queries#"
owlready2.reasoning.JAVA_MEMORY = 1000


def L(name: str) -> URIRef:
    return URIRef(BASE + name)


def short(term) -> str:
    return V.local(term)


class InconsistentEdit(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


# ---------------------------------------------------------------------------
# vocabulary used by the UI
# ---------------------------------------------------------------------------
GROUPS = [
    ("Parents & children", ["hasFather", "hasMother", "hasParent", "hasChild"]),
    ("Spouse & siblings", ["marriedTo", "siblingOf", "hasBloodSibling"]),
    ("Ancestry", ["hasGrandparent", "hasGrandchild", "ancestorOf", "descendantOf"]),
    ("Aunts, uncles & cousins", ["hasAuntOrUncle", "hasUncle", "hasAunt", "hasNephewOrNiece",
                                 "hasNephew", "hasNiece", "hasFirstCousin", "hasSecondCousin"]),
    ("In-laws", ["hasParentInLaw", "hasChildInLaw", "hasSiblingInLaw"]),
    ("Places & work", ["bornIn", "livesIn", "hasOccupation"]),
]
REL_PROPS = [p for _, props in GROUPS for p in props]
PERSON_DATA = ["firstName", "lastName", "arabicName", "birthDate", "deathDate", "marriageDate",
               "generation", "isLiving", "heightCm"]

# How each property is derived, as a sequence of basic steps over the asserted graph:
#   P  = asserted hasFather / hasMother        C  = the same link read downwards
#   M  = asserted marriedTo (either direction) S  = asserted siblingOf (either direction)
#   B  = blood sibling: S, or two people with a shared parent (rule S1)
#   P+ / C+ = one or more P / C steps          L+ = locatedIn chain
DERIVATIONS = {
    "hasParent": ([["P"]], "hasFather ⊑ hasParent, hasMother ⊑ hasParent"),
    "hasChild": ([["C"]], "hasChild is the inverse of hasParent"),
    "hasGrandparent": ([["P", "P"]], "property chain hasParent ∘ hasParent ⊑ hasGrandparent"),
    "hasGrandchild": ([["C", "C"]], "hasGrandchild is the inverse of hasGrandparent (= hasChild ∘ hasChild)"),
    "descendantOf": ([["P+"]], "hasParent ⊑ descendantOf, and descendantOf is transitive"),
    "ancestorOf": ([["C+"]], "hasChild ⊑ ancestorOf, and ancestorOf is transitive"),
    "marriedTo": ([["M"]], "marriedTo is symmetric"),
    "siblingOf": ([["S"]], "siblingOf is symmetric"),
    "hasBloodSibling": ([["B"]], "siblingOf ⊑ hasBloodSibling; SWRL S1: a shared parent makes blood siblings"),
    "hasAuntOrUncle": ([["P", "B"]], "property chain hasParent ∘ hasBloodSibling ⊑ hasAuntOrUncle"),
    "hasUncle": ([["P", "B"]], "SWRL S2: a male blood sibling of a parent is an uncle"),
    "hasAunt": ([["P", "B"]], "SWRL S3: a female blood sibling of a parent is an aunt"),
    "hasNephewOrNiece": ([["B", "C"]], "inverse of hasAuntOrUncle (= hasBloodSibling ∘ hasChild)"),
    "hasNephew": ([["B", "C"]], "SWRL S4: a male child of a blood sibling is a nephew"),
    "hasNiece": ([["B", "C"]], "SWRL S5: a female child of a blood sibling is a niece"),
    "hasFirstCousin": ([["P", "B", "C"]], "property chain hasParent ∘ hasBloodSibling ∘ hasChild ⊑ hasFirstCousin"),
    "hasSecondCousin": ([["P", "P", "B", "C", "C"]],
                        "property chain hasParent ∘ hasFirstCousin ∘ hasChild ⊑ hasSecondCousin"),
    "hasParentInLaw": ([["M", "P"]], "property chain marriedTo ∘ hasParent ⊑ hasParentInLaw"),
    "hasChildInLaw": ([["C", "M"]], "inverse of hasParentInLaw (= hasChild ∘ marriedTo)"),
    "hasSiblingInLaw": ([["M", "B"], ["B", "M"]],
                        "property chains marriedTo ∘ hasBloodSibling and hasBloodSibling ∘ marriedTo"),
}
GENDER_NEEDED = {"hasUncle": ("Male", -1), "hasAunt": ("Female", -1),
                 "hasNephew": ("Male", -1), "hasNiece": ("Female", -1)}

CLASS_DEFS = {
    "Person": "Male ⊑ Person, Female ⊑ Person",
    "Parent": "Parent ≡ Person and (hasChild some Person)",
    "Father": "Father ≡ Male and Parent",
    "Mother": "Mother ≡ Female and Parent",
    "Grandparent": "Grandparent ≡ Person and (hasChild some (hasChild some Person))",
    "GreatGrandparent": "GreatGrandparent ≡ Person and (hasChild some (hasChild some (hasChild some Person)))",
    "Grandchild": "Grandchild ≡ Person and (hasParent some (hasParent some Person))",
    "ParentOfMany": "ParentOfMany ≡ Person and (hasChild min 2 Person)",
    "MarriedPerson": "MarriedPerson ≡ Person and (marriedTo some Person)",
    "DeceasedPerson": "DeceasedPerson ≡ Person and (deathDate some xsd:dateTime)",
    "EgyptianBorn": "EgyptianBorn ≡ Person and (bornIn some (locatedIn value Egypt)); locatedIn is transitive",
    "LivingPerson": "LivingPerson ≡ Person and (isLiving value true)",
    "Uncle": "Uncle ≡ Male and (hasNephewOrNiece some Person)",
    "Aunt": "Aunt ≡ Female and (hasNephewOrNiece some Person)",
    "Cousin": "Cousin ≡ Person and (hasFirstCousin some Person)",
    "Orphan": "SWRL S6: hasFather(x,f) ∧ hasMother(x,m) ∧ DeceasedPerson(f) ∧ DeceasedPerson(m) → Orphan(x)",
    "Widowed": "SWRL S7: marriedTo(x,y) ∧ DeceasedPerson(y) ∧ LivingPerson(x) → Widowed(x)",
}

# One-click queries for the TA demo (the rest of queries/ is listed below them).
DEMO_QUERIES = [
    ("dl", "01-ancestors-of-adam.txt", "Ancestors of Adam"),
    ("dl", "02-parents-of-many.txt", "hasChild min 2 (parents of many)"),
    ("sparql", "02-born-before-1980.rq", "Born before a year"),
    ("sparql", "03-children-per-parent.rq", "Children per parent"),
    ("sparql", "01-grandchildren-of-mahmoud.rq", "Grandchildren of Mahmoud"),
    ("kdl", "k01-first-cousins-of-omar.txt", "First cousins of Omar"),
    ("kdl", "k02-second-cousins-of-adam.txt", "Second cousins of Adam"),
    ("kdl", "k03-aunts.txt", "Aunts"),
    ("kdl", "k04-orphans.txt", "Orphans"),
    ("kdl", "k05-widowed.txt", "Widowed"),
]
QUERY_DIRS = {"dl": ROOT / "queries" / "dl", "sparql": ROOT / "queries" / "sparql",
              "kdl": ROOT / "queries" / "kinship" / "dl", "ksparql": ROOT / "queries" / "kinship" / "sparql"}
PREFIXES = ("PREFIX lin: <%s>\nPREFIX rdf: <%s>\nPREFIX rdfs: <%s>\nPREFIX owl: <%s>\nPREFIX xsd: <%s>\n"
            % (BASE, RDF, RDFS, OWL, XSD))

# "Try to break it": each one asserts a single fact that HermiT must reject.
BREAKS = {
    "second-father": ("Adam_ElMasry", "hasFather", "Mostafa_Ibrahim",
                      "Give Adam a second father (Mostafa Ibrahim)"),
    "own-sibling": ("Karim_ElMasry", "siblingOf", "Karim_ElMasry", "Make Karim his own sibling"),
    "parent-loop": ("Laila_Mostafa", "hasMother", "Mariam_ElMasry", "Make Mariam her own mother's mother"),
    "female-adam": ("Adam_ElMasry", "rdf:type", "Female", "Declare Adam (a Male) Female as well"),
    "second-wife": ("Mahmoud_ElMasry", "marriedTo", "Mona_ElMasry", "Give Mahmoud a second wife"),
}


def nt_term(t) -> str:
    return t.n3()


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "", text.title()) or "Person"


# ---------------------------------------------------------------------------
# the knowledge base
# ---------------------------------------------------------------------------
class KnowledgeBase:
    def __init__(self):
        self.lock = threading.RLock()
        self.base_nt = V.kinship_nt()
        self.edits: list[dict] = []
        self.queries = self._load_queries()
        self.world = None
        self.state = self._reason(self.edits)

    # ----- loading & reasoning --------------------------------------------
    def _load_queries(self) -> list[dict]:
        out = []
        for kind, d in QUERY_DIRS.items():
            for path in sorted(d.glob("*.txt" if kind.endswith("dl") else "*.rq")):
                text = path.read_text(encoding="utf-8")
                if kind.endswith("dl"):
                    q = V.parse_dl_file(path)
                    q.update(lang="DL", text=q["query"])
                else:
                    exp = dict(re.findall(r"#\s*expected-rows-(asserted|inferred):\s*(\d+)", text))
                    q = {"file": path.name, "title": text.splitlines()[0].lstrip("# ").strip(),
                         "lang": "SPARQL", "text": text,
                         "expected": int(exp["inferred"]) if "inferred" in exp else None,
                         "expected_asserted": int(exp["asserted"]) if "asserted" in exp else None}
                q["id"] = f"{kind}:{path.name}"
                q["group"] = "Kinship extension" if kind.startswith("k") else "Base ontology"
                out.append(q)
        demo = {f"{k}:{f}": (i, t) for i, (k, f, t) in enumerate(DEMO_QUERIES)}
        for q in out:
            if q["id"] in demo:
                q["demo"], q["short"] = demo[q["id"]]
            q["param"] = "year" if q["file"] == "02-born-before-1980.rq" else None
        return out

    def _nt(self, edits) -> str:
        return self.base_nt + "".join(e["nt"] for e in edits)

    @staticmethod
    def _simple(expr: str) -> bool:
        """Named class or `property value individual`: read straight from HermiT's output."""
        return bool(re.fullmatch(r"\s*\w+\s*", expr) or re.fullmatch(r"\s*\w+ value \w+\s*", expr))

    def _load_world(self, nt: str):
        world = owlready2.World()
        world.get_ontology(BASE[:-1]).load(fileobj=io.BytesIO(nt.encode("utf-8")), format="ntriples")
        return world

    def _query_world(self, nt: str, exprs: list[str]) -> list[list[str]]:
        """Anonymous class expressions: one helper class each, reasoned in a separate world."""
        world = self._load_world(nt)
        try:
            with world.get_ontology(QNS[:-1]):
                classes = []
                for n, expr in enumerate(exprs):
                    c = owlready2.types.new_class(f"Q{n:02d}", (owlready2.Thing,))
                    c.equivalent_to = [V.Manchester(expr, world).parse()]
                    classes.append(c)
            owlready2.sync_reasoner_hermit(world, infer_property_values=True, debug=0)
            return [sorted({(i.iri, i.name) for i in c.instances()}) for c in classes]
        finally:
            world.close()

    def _simple_answers(self, expr: str, ig: Graph, types: dict, inds: set) -> list[str]:
        expr = expr.strip()
        m = re.fullmatch(r"(\w+) value (\w+)", expr)
        if m:
            return sorted(short(s) for s in ig.subjects(L(m[1]), L(m[2])) if s in inds)
        hits = {short(p) for p, t in types.items() if expr in t}
        hits |= {short(s) for s in ig.subjects(RDF.type, L(expr)) if s in inds}
        return sorted(hits)

    def _reason(self, edits: list[dict]) -> dict:
        """Build a fresh world for base + edits, run HermiT, return the cached state.
        The anonymous DL demo queries are reasoned in a second world at the same time.
        Raises InconsistentEdit if HermiT finds the ontology inconsistent."""
        t0 = time.time()
        nt = self._nt(edits)
        dl = [q for q in self.queries if q["lang"] == "DL"]
        hard = [q for q in dl if not self._simple(q["text"])]
        side: dict = {}

        def run_side():
            try:
                side["answers"] = self._query_world(nt, [q["text"] for q in hard])
            except Exception as e:  # noqa: BLE001  (inconsistency is reported by the main world)
                side["error"] = e
        th = threading.Thread(target=run_side, daemon=True)
        th.start()
        world = self._load_world(nt)
        try:
            owlready2.sync_reasoner_hermit(world, infer_property_values=True, debug=0)
        except owlready2.OwlReadyInconsistentOntologyError:
            world.close()
            th.join()
            raise InconsistentEdit("HermiT reports the ontology inconsistent.")
        th.join()
        if "error" in side:
            world.close()
            raise side["error"]

        ag = Graph().parse(data=nt, format="nt")
        ig = Graph()
        for s, p, o in world.as_rdflib_graph().triples((None, None, None)):
            ig.add((s, p, o))
        V.close_subproperties(ig, ag)

        st = {"ag": ag, "ig": ig, "world": world}
        st["people"] = sorted({s for s in ag.subjects(RDF.type, L("Male"))} |
                              {s for s in ag.subjects(RDF.type, L("Female"))}, key=str)
        st["types"] = self._types(world, ag, st["people"])
        inds = set(ag.subjects(RDF.type, OWL.NamedIndividual))
        st["dl"] = {}
        for q, answers in zip(hard, side.get("answers", [])):
            st["dl"][q["id"]] = sorted(name for iri, name in answers if URIRef(iri) in inds)
        for q in dl:
            if q not in hard:
                st["dl"][q["id"]] = self._simple_answers(q["text"], ig, st["types"], inds)
        st["seconds"] = round(time.time() - t0, 2)
        old = self.world
        self.world = world
        if old is not None:
            old.close()
        return st

    def _types(self, world, ag, people) -> dict:
        out = {}
        for p in people:
            ind = world[str(p)]
            names = set()
            for t in ind.is_a:
                if isinstance(t, owlready2.ThingClass):
                    for a in t.ancestors():
                        if a.iri.startswith(BASE):
                            names.add(a.name)
            asserted = {short(t) for t in ag.objects(p, RDF.type) if str(t).startswith(BASE)}
            out[p] = {n: n not in asserted for n in names | asserted}
        return out

    # ----- helpers ----------------------------------------------------------
    def label(self, term, lang="en") -> str:
        g = self.state["ag"]
        for l in g.objects(term, RDFS.label):
            if l.language == lang:
                return str(l)
        for l in g.objects(term, RDFS.label):
            return str(l)
        return short(term)

    def labels(self, term) -> dict:
        return {"en": self.label(term, "en"), "ar": self.label(term, "ar")}

    def first(self, term) -> str:
        v = self.state["ag"].value(term, L("firstName"))
        return str(v) if v else self.label(term).split()[0]

    def gender(self, term) -> str | None:
        g = self.state["ag"]
        if (term, RDF.type, L("Male")) in g:
            return "M"
        if (term, RDF.type, L("Female")) in g:
            return "F"
        return None

    def person(self, pid: str) -> URIRef:
        term = L(pid)
        if term not in self.state["types"]:
            raise KeyError(pid)
        return term

    def year(self, term, prop) -> int | None:
        v = self.state["ag"].value(term, L(prop))
        return int(str(v)[:4]) if v else None

    # ----- tree, stats, map, timeline --------------------------------------
    def tree(self) -> dict:
        g = self.state["ag"]
        added = {e["subject"] for e in self.edits if e["kind"] == "person"}
        people = []
        for p in self.state["people"]:
            spouses = sorted({short(o) for o in g.objects(p, L("marriedTo"))} |
                             {short(s) for s in g.subjects(L("marriedTo"), p)})
            gen = g.value(p, L("generation"))
            types = self.state["types"][p]
            people.append({
                "id": short(p), "label": self.labels(p), "first": self.first(p), "gender": self.gender(p),
                "born": self.year(p, "birthDate"), "died": self.year(p, "deathDate"),
                "generation": int(gen) if gen is not None else None,
                "father": short(g.value(p, L("hasFather"))) if g.value(p, L("hasFather")) else None,
                "mother": short(g.value(p, L("hasMother"))) if g.value(p, L("hasMother")) else None,
                "spouses": spouses, "added": short(p) in added,
                "badges": sorted(n for n, inf in types.items() if inf and n in (
                    "Grandparent", "GreatGrandparent", "Orphan", "Widowed", "Uncle", "Aunt", "Cousin")),
            })
        return {"people": people}

    def stats(self) -> dict:
        ag, ig = self.state["ag"], self.state["ig"]
        people = self.state["people"]
        inferred = [t for t in ig if t not in ag and str(t[0]).startswith(BASE)
                    and (str(t[1]).startswith(BASE) or (t[1] == RDF.type and str(t[2]).startswith(BASE)))]
        gens = {int(o) for p in people for o in ag.objects(p, L("generation"))}
        couples = {frozenset((s, o)) for s, o in ag.subject_objects(L("marriedTo"))}
        deceased = [p for p in people if ag.value(p, L("deathDate"))]
        return {"people": len(people), "generations": len(gens), "couples": len(couples),
                "living": len(people) - len(deceased), "deceased": len(deceased),
                "asserted": len(ag), "inferred": len(inferred),
                "classes": len([c for c in ag.subjects(RDF.type, OWL.Class) if str(c).startswith(BASE)]),
                "properties": len([c for c in ag.subjects(RDF.type, OWL.ObjectProperty)]) +
                len([c for c in ag.subjects(RDF.type, OWL.DatatypeProperty)]),
                "rules": len(list(ag.subjects(RDF.type, URIRef("http://www.w3.org/2003/11/swrl#Imp")))),
                "reasoning_seconds": self.state["seconds"], "consistent": True, "edits": len(self.edits)}

    def places(self) -> dict:
        ag = self.state["ag"]
        out = []
        for pl in ag.subjects(L("latitude"), None):
            born = sorted(short(p) for p in ag.subjects(L("bornIn"), pl))
            lives = sorted(short(p) for p in ag.subjects(L("livesIn"), pl))
            kind = next((short(t) for t in ag.objects(pl, RDF.type) if short(t) in ("City", "Country", "Governorate")), "")
            out.append({"id": short(pl), "label": self.labels(pl), "kind": kind,
                        "lat": float(ag.value(pl, L("latitude"))), "lon": float(ag.value(pl, L("longitude"))),
                        "born": born, "lives": lives})
        return {"places": sorted(out, key=lambda x: x["id"])}

    def timeline(self) -> dict:
        ag = self.state["ag"]
        events, seen = [], set()
        for p in self.state["people"]:
            for prop, kind in (("birthDate", "birth"), ("deathDate", "death")):
                v = ag.value(p, L(prop))
                if v:
                    events.append({"date": str(v)[:10], "kind": kind, "people": [short(p)]})
            v = ag.value(p, L("marriageDate"))
            spouse = ag.value(p, L("marriedTo")) or ag.value(None, L("marriedTo"), p) if v else None
            if v and spouse is not None:
                key = frozenset((p, spouse))
                if key not in seen:
                    seen.add(key)
                    events.append({"date": str(v)[:10], "kind": "marriage",
                                   "people": sorted([short(p), short(spouse)])})
        return {"events": sorted(events, key=lambda e: e["date"])}

    # ----- person card -------------------------------------------------------
    def card(self, pid: str) -> dict:
        p = self.person(pid)
        ag, ig = self.state["ag"], self.state["ig"]
        data = []
        for prop in PERSON_DATA:
            for v in ig.objects(p, L(prop)):
                data.append({"prop": prop, "label": self.label(L(prop)), "value": short(v),
                             "inferred": (p, L(prop), v) not in ag})
        types = [{"name": n, "label": self.labels(L(n)), "inferred": inf}
                 for n, inf in sorted(self.state["types"][p].items(), key=lambda kv: (kv[1], kv[0]))]
        groups = []
        for title, props in GROUPS:
            rels = []
            for prop in props:
                for o in sorted(ig.objects(p, L(prop)), key=lambda o: self.label(o)):
                    if not str(o).startswith(BASE):
                        continue
                    rels.append({"prop": prop, "label": self.labels(L(prop)), "target": short(o),
                                 "target_label": self.labels(o), "target_gender": self.gender(o),
                                 "inferred": (p, L(prop), o) not in ag})
            if rels:
                groups.append({"title": title, "relations": rels})
        return {"id": pid, "label": self.labels(p), "gender": self.gender(p), "data": data,
                "types": types, "groups": groups,
                "counts": {"asserted": sum(not r["inferred"] for g in groups for r in g["relations"]),
                           "inferred": sum(r["inferred"] for g in groups for r in g["relations"])}}

    # ----- "Why?" -----------------------------------------------------------
    def _edges(self):
        ag = self.state["ag"]
        P, C, M, S = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
        for prop in ("hasFather", "hasMother"):
            for a, b in ag.subject_objects(L(prop)):
                P[a].append((b, (a, prop, b)))
                C[b].append((a, (a, prop, b)))
        for a, b in ag.subject_objects(L("marriedTo")):
            M[a].append((b, (a, "marriedTo", b)))
            M[b].append((a, (a, "marriedTo", b)))
        for a, b in ag.subject_objects(L("siblingOf")):
            S[a].append((b, (a, "siblingOf", b)))
            S[b].append((a, (a, "siblingOf", b)))
        return {"P": P, "C": C, "M": M, "S": S}

    def _step(self, frm, to, kind, fact, note=None):
        verb = {"P": "hasParent", "C": "hasChild", "M": "marriedTo", "S": "siblingOf"}[kind]
        a, prop, b = fact
        return {"from": short(frm), "to": short(to), "relation": verb,
                "asserted": f"{short(a)} {prop} {short(b)}",
                "asserted_parts": [short(a), prop, short(b)],
                "note": note if note is not None else self._inverse_note(kind, frm, a)}

    @staticmethod
    def _inverse_note(kind, frm, a):
        if kind == "C":
            return "read upwards: hasChild is the inverse of hasParent"
        if kind in ("M", "S") and frm != a:
            return "symmetric property, read in reverse"
        return ""

    def _paths(self, start, pattern, edges, limit=2000):
        """All paths from start matching pattern (list of step tokens). Yields (end, steps)."""
        out = []

        def expand(node, i, steps, visited):
            if len(out) >= limit:
                return
            if i == len(pattern):
                out.append((node, steps))
                return
            tok = pattern[i]
            if tok in ("P+", "C+"):
                k = tok[0]
                for nxt, fact in edges[k][node]:
                    if nxt in visited:
                        continue
                    st = steps + [self._step(node, nxt, k, fact)]
                    expand(nxt, i + 1, st, visited | {nxt})          # stop here
                    expand(nxt, i, st, visited | {nxt})              # or keep climbing
                return
            if tok == "B":
                for nxt, fact in edges["S"][node]:
                    expand(nxt, i + 1, steps + [self._step(node, nxt, "S", fact)], visited | {nxt})
                for par, f1 in edges["P"][node]:
                    for sib, f2 in edges["C"][par]:
                        if sib != node:
                            st = steps + [self._step(node, par, "P", f1),
                                          self._step(par, sib, "C", f2,
                                                     note="shared parent ⇒ hasBloodSibling (SWRL S1)")]
                            expand(sib, i + 1, st, visited | {par, sib})
                return
            for nxt, fact in edges[tok][node]:
                expand(nxt, i + 1, steps + [self._step(node, nxt, tok, fact)], visited | {nxt})

        expand(start, 0, [], {start})
        return out

    def why(self, s: str, prop: str, o: str) -> dict:
        S, O = self.person(s), L(o)
        ig, ag = self.state["ig"], self.state["ag"]
        fact = f"{s} {prop} {o}"
        if prop == "rdf:type":
            return self._why_class(S, o)
        if (S, L(prop), O) not in ig:
            raise KeyError(f"{fact} is not entailed")
        if (S, L(prop), O) in ag:
            return {"fact": fact, "asserted": True, "rule": "asserted in the ontology file", "steps": []}
        if prop in ("bornIn", "livesIn", "hasOccupation"):
            raise KeyError("no derivation known")
        patterns, rule = DERIVATIONS[prop]
        edges = self._edges()
        best = None
        for pat in patterns:
            for end, steps in self._paths(S, pat, edges):
                if end == O and (best is None or len(steps) < len(best)):
                    best = steps
        extra = []
        if prop in GENDER_NEEDED:
            who = O
            g = GENDER_NEEDED[prop][0]
            extra.append({"from": short(who), "to": g, "relation": "rdf:type",
                          "asserted": f"{short(who)} a {g}", "asserted_parts": [short(who), "a", g],
                          "note": "gender condition of the rule"})
        if best is None:
            return {"fact": fact, "asserted": False, "rule": rule, "steps": [], "found": False,
                    "chain": "HermiT entails this, but no short chain was found in the asserted graph."}
        return {"fact": fact, "asserted": False, "rule": rule, "steps": best + extra, "found": True,
                "chain": self._chain_text(S, best, prop, O)}

    def _chain_text(self, S, steps, prop, O):
        parts = [self.first(S)]
        for st in steps:
            parts.append(f"→ {st['relation']} {self.first(L(st['to']))}")
        return " ".join(parts) + f" ⇒ {self.first(S)} {prop} {self.first(O)}"

    def _why_class(self, S, cls: str) -> dict:
        ag = self.state["ag"]
        types = self.state["types"][S]
        if cls not in types:
            raise KeyError(f"{short(S)} is not a {cls}")
        rule = CLASS_DEFS.get(cls, "")
        base = {"fact": f"{short(S)} a {cls}", "rule": rule}
        if not types[cls]:
            return {**base, "asserted": True, "rule": "asserted in the ontology file", "steps": []}
        edges = self._edges()

        def first_path(pat, end=None):
            hits = [(e, st) for e, st in self._paths(S, pat, edges) if end is None or e == end]
            return min(hits, key=lambda h: len(h[1]))[1] if hits else []

        def data(term, prop):
            v = ag.value(term, L(prop))
            return ({"from": short(term), "to": short(v), "relation": prop,
                     "asserted": f"{short(term)} {prop} {short(v)}",
                     "asserted_parts": [short(term), prop, short(v)], "note": ""} if v is not None else None)

        def typed(term, c, note=""):
            return {"from": short(term), "to": c, "relation": "rdf:type", "asserted": f"{short(term)} a {c}",
                    "asserted_parts": [short(term), "a", c], "note": note}

        g = self.gender(S)
        sex = typed(S, "Male" if g == "M" else "Female")
        steps = []
        if cls == "Person":
            steps = [sex]
        elif cls in ("Parent", "Father", "Mother"):
            steps = ([sex] if cls != "Parent" else []) + first_path(["C"])
        elif cls == "Grandparent":
            steps = first_path(["C", "C"])
        elif cls == "GreatGrandparent":
            steps = first_path(["C", "C", "C"])
        elif cls == "Grandchild":
            steps = first_path(["P", "P"])
        elif cls == "ParentOfMany":
            kids = self._paths(S, ["C"], edges)
            steps = [st for _, sts in kids[:2] for st in sts]
            if len(kids) >= 2:
                steps.append({"from": kids[0][1][0]["to"], "to": kids[1][1][0]["to"], "relation": "owl:differentFrom",
                              "asserted": f"{kids[0][1][0]['to']} ≠ {kids[1][1][0]['to']}",
                              "asserted_parts": [kids[0][1][0]["to"], "≠", kids[1][1][0]["to"]],
                              "note": "owl:AllDifferent (needed for min 2)"})
        elif cls == "MarriedPerson":
            steps = first_path(["M"])
        elif cls == "DeceasedPerson":
            steps = [data(S, "deathDate")]
        elif cls == "LivingPerson":
            steps = [data(S, "isLiving")]
        elif cls == "EgyptianBorn":
            place = ag.value(S, L("bornIn"))
            steps = [data(S, "bornIn")]
            cur, seen = place, set()
            while cur is not None and cur != L("Egypt") and cur not in seen:
                seen.add(cur)
                nxt = ag.value(cur, L("locatedIn"))
                if nxt is None:
                    break
                steps.append(data(cur, "locatedIn"))
                cur = nxt
        elif cls in ("Uncle", "Aunt"):
            steps = [sex] + first_path(["B", "C"])
        elif cls == "Cousin":
            steps = first_path(["P", "B", "C"])
        elif cls == "Orphan":
            for prop in ("hasFather", "hasMother"):
                par = ag.value(S, L(prop))
                steps += [data(S, prop), data(par, "deathDate")]
        elif cls == "Widowed":
            sp = ag.value(S, L("marriedTo")) or ag.value(None, L("marriedTo"), S)
            steps = [data(S, "isLiving")] + first_path(["M"], sp) + [data(sp, "deathDate")]
        steps = [s for s in steps if s]
        return {**base, "asserted": False, "steps": steps, "found": bool(steps),
                "chain": " → ".join(s["asserted"] for s in steps) + f" ⇒ {self.first(S)} is {self._a(cls)}"}

    def _a(self, cls: str) -> str:
        lab = self.label(L(cls))
        return ("an " if lab[:1].lower() in "aeiou" else "a ") + lab

    # ----- relationship finder ---------------------------------------------
    def _ancestors(self, term) -> dict:
        ag = self.state["ag"]
        dist, frontier = {term: 0}, [term]
        while frontier:
            nxt = []
            for t in frontier:
                for prop in ("hasFather", "hasMother"):
                    for par in ag.objects(t, L(prop)):
                        if par not in dist:
                            dist[par] = dist[t] + 1
                            nxt.append(par)
            frontier = nxt
        return dist

    def _blood(self, a, b):
        """(term, up_a, up_b, common) for the closest blood link, else None."""
        da, db = self._ancestors(a), self._ancestors(b)
        common = [(da[x] + db[x], da[x], db[x], x) for x in da if x in db]
        ag = self.state["ag"]
        if not common:
            if (a, L("siblingOf"), b) in self.state["ig"]:
                return self._blood_term(a, 1, 1), 1, 1, None
            return None
        _, ua, ub, x = min(common, key=lambda c: (c[0], str(c[3])))
        if (ua, ub) == (0, 0):
            return None
        _ = ag
        return self._blood_term(a, ua, ub), ua, ub, x

    def _blood_term(self, a, ua, ub) -> str:
        m = self.gender(a) == "M"

        def g(male, female, neutral=None):
            return male if m else female if self.gender(a) == "F" else (neutral or male)

        def greats(n):
            return "great-" * n
        if ua == 0:
            if ub == 1:
                return g("father", "mother", "parent")
            return greats(ub - 2) + g("grandfather", "grandmother", "grandparent")
        if ub == 0:
            if ua == 1:
                return g("son", "daughter", "child")
            return greats(ua - 2) + g("grandson", "granddaughter", "grandchild")
        if ua == 1 and ub == 1:
            return g("brother", "sister", "sibling")
        if ua == 1:
            return greats(ub - 2) + g("uncle", "aunt")
        if ub == 1:
            return greats(ua - 2) + g("nephew", "niece")
        degree = min(ua, ub) - 1
        removed = abs(ua - ub)
        ords = {1: "first", 2: "second", 3: "third", 4: "fourth"}
        term = f"{ords.get(degree, f'{degree}th')} cousin"
        if removed:
            term += " " + {1: "once", 2: "twice"}.get(removed, f"{removed} times") + " removed"
        return term

    def _spouses(self, t):
        ag = self.state["ag"]
        return sorted(set(ag.objects(t, L("marriedTo"))) | set(ag.subjects(L("marriedTo"), t)), key=str)

    def relationship(self, a: str, b: str) -> dict:
        A, B = self.person(a), self.person(b)
        fa, fb = self.first(A), self.first(B)
        ig = self.state["ig"]
        hermit = sorted({short(p) for p in ig.predicates(A, B) if str(p).startswith(BASE)})
        res = {"a": a, "b": b, "hermit": hermit, "path": [a, b]}
        if A == B:
            return {**res, "sentence": f"{fa} and {fb} are the same person.", "term": "self"}
        m = self.gender(A) == "M"
        blood = self._blood(A, B)
        if blood:
            term, ua, ub, x = blood
            path = self._blood_path(A, B, x)
            return {**res, "sentence": f"{fa} is {fb}'s {term}.", "term": term, "path": path, "kind": "blood"}
        if B in self._spouses(A):
            term = "husband" if m else "wife"
            return {**res, "sentence": f"{fa} is {fb}'s {term}.", "term": term, "kind": "marriage"}
        # A's spouse is related to B
        for x in self._spouses(A):
            bl = self._blood(x, B)
            if not bl:
                continue
            _, ux, ub, c = bl
            if ux == 0 and ub == 1:
                term = "stepfather" if m else "stepmother"
            elif ux == 1 and ub == 0:
                term = "son-in-law" if m else "daughter-in-law"
            elif ux == 1 and ub == 1:
                term = "brother-in-law" if m else "sister-in-law"
            elif ux == 1 and ub >= 2:
                term = ("great-" * (ub - 2)) + ("uncle" if m else "aunt") + " by marriage"
            else:
                rel = self._blood_term(x, ux, ub)
                term = None
                sentence = f"{fa} is married to {self.first(x)}, {fb}'s {rel}."
                return {**res, "sentence": sentence, "term": f"spouse of {rel}", "kind": "affinal",
                        "path": [a] + self._blood_path(x, B, c)}
            return {**res, "sentence": f"{fa} is {fb}'s {term}.", "term": term, "kind": "affinal",
                    "path": [a] + self._blood_path(x, B, c)}
        # A is related to B's spouse
        for y in self._spouses(B):
            bl = self._blood(A, y)
            if not bl:
                continue
            rel, ua, uy, c = bl
            if ua == 0 and uy == 1:
                term = "father-in-law" if m else "mother-in-law"
            elif ua == 1 and uy == 1:
                term = "brother-in-law" if m else "sister-in-law"
            elif uy == 1 and ua >= 2:
                term = ("great-" * (ua - 2)) + ("nephew" if m else "niece") + " by marriage"
            else:
                sp = "husband" if self.gender(y) == "M" else "wife"
                return {**res, "sentence": f"{fa} is the {rel} of {fb}'s {sp}, {self.first(y)}.",
                        "term": f"{sp}'s {rel}", "kind": "affinal", "path": self._blood_path(A, y, c) + [b]}
            return {**res, "sentence": f"{fa} is {fb}'s {term}.", "term": term, "kind": "affinal",
                    "path": self._blood_path(A, y, c) + [b]}
        # both through marriage
        for x in self._spouses(A):
            for y in self._spouses(B):
                bl = self._blood(x, y)
                if bl:
                    rel, _, _, c = bl
                    sp_a = "husband" if self.gender(x) == "M" else "wife"
                    sp_b = "husband" if self.gender(y) == "M" else "wife"
                    return {**res, "kind": "affinal", "term": f"related by marriage",
                            "sentence": f"{fa}'s {sp_a} {self.first(x)} is the {rel} of "
                                        f"{fb}'s {sp_b} {self.first(y)}.",
                            "path": [a] + self._blood_path(x, y, c) + [b]}
        return {**res, "sentence": f"{fa} and {fb} are not related in the family tree.",
                "term": None, "kind": None}

    def _blood_path(self, a, b, common):
        if common is None:
            return [short(a), short(b)]

        def up(start, goal):
            ag = self.state["ag"]
            prev, frontier = {start: None}, [start]
            while frontier and goal not in prev:
                nxt = []
                for t in frontier:
                    for prop in ("hasFather", "hasMother"):
                        for par in ag.objects(t, L(prop)):
                            if par not in prev:
                                prev[par] = t
                                nxt.append(par)
                frontier = nxt
            path, cur = [], goal
            while cur is not None:
                path.append(cur)
                cur = prev.get(cur)
            return list(reversed(path))        # start ... goal
        left = up(a, common)
        right = up(b, common)
        return [short(t) for t in left] + [short(t) for t in reversed(right[:-1])]

    # ----- queries -------------------------------------------------------------
    def query_list(self) -> list[dict]:
        keep = ("id", "file", "title", "lang", "text", "group", "demo", "short", "param", "expected")
        return [{k: q.get(k) for k in keep} for q in self.queries]

    def run_query(self, qid: str, year: int | None = None) -> dict:
        q = next((q for q in self.queries if q["id"] == qid), None)
        if q is None:
            raise KeyError(qid)
        if q["lang"] == "DL":
            names = self.state["dl"][qid]
            asserted = set(V.asserted_answers(self.state["ag"], q["text"]))
            rows = [[n, "asserted" if n in asserted else "inferred by HermiT"] for n in names]
            return {"id": qid, "lang": "DL", "text": q["text"], "title": q["title"],
                    "vars": ["individual", "how"], "rows": rows, "count": len(rows),
                    "inferred": sum(r[1] != "asserted" for r in rows), "expected": q.get("expected")}
        text = q["text"]
        if q["param"] == "year" and year is not None:
            text = text.replace('"1980-01-01T00:00:00"', f'"{int(year):04d}-01-01T00:00:00"')
            text = re.sub(r"before 1980", f"before {int(year)}", text)
        out = self._sparql(text)
        default = q["param"] != "year" or year in (None, 1980)
        out.update(id=qid, title=q["title"], expected=q.get("expected") if default else None)
        return out

    def _sparql(self, text: str) -> dict:
        if re.search(r"\b(SERVICE|LOAD|INSERT|DELETE|CLEAR|DROP)\b", text, re.I):
            raise ValueError("Only read-only SELECT/ASK queries over the local graph are allowed.")
        if "PREFIX lin:" not in text:
            text = PREFIXES + text
        res = self.state["ig"].query(text)
        try:
            asserted = len(list(self.state["ag"].query(text)))
        except Exception:  # noqa: BLE001
            asserted = None
        if res.type == "ASK":
            return {"lang": "SPARQL", "text": text, "vars": ["answer"], "rows": [[str(res.askAnswer)]],
                    "count": 1, "asserted_count": asserted, "graph": "reasoned"}
        rows = [[short(v) for v in row] for row in res]
        return {"lang": "SPARQL", "text": text, "vars": [str(v) for v in res.vars], "rows": rows,
                "count": len(rows), "asserted_count": asserted, "graph": "reasoned"}

    def sparql(self, text: str) -> dict:
        with self.lock:
            return self._sparql(text)

    def dl(self, expr: str) -> dict:
        """Free DL class expression: a helper class in a separate world, reasoned by HermiT."""
        t0 = time.time()
        with self.lock:
            st = self.state
            inds = set(st["ag"].subjects(RDF.type, OWL.NamedIndividual))
            person_classes = {n for t in st["types"].values() for n in t}
            if self._simple(expr) and (" value " in expr or expr.strip() in person_classes):
                term = expr.split()[-1]
                if (L(term), None, None) not in st["ag"]:
                    raise ValueError(f"Unknown name {term!r}. Use names like Person, Grandparent, "
                                     "hasChild value Omar_ElMasry.")
                names = self._simple_answers(expr, st["ig"], st["types"], inds)
                asserted = set(V.asserted_answers(st["ag"], expr.strip()))
                rows = [[n, "asserted" if n in asserted else "inferred by HermiT"]
                        for n in names]
                return {"lang": "DL", "text": expr, "vars": ["individual", "how"], "rows": rows,
                        "count": len(rows), "seconds": round(time.time() - t0, 2)}
            world = owlready2.World()
            nt = self._nt(self.edits)
            world.get_ontology(BASE[:-1]).load(fileobj=io.BytesIO(nt.encode("utf-8")), format="ntriples")
            try:
                parsed = V.Manchester(expr, world).parse()
            except (SyntaxError, NameError, IndexError, TypeError, AttributeError) as e:
                world.close()
                raise ValueError(f"Could not parse the class expression ({type(e).__name__}: {e}). "
                                 "Use names like Person, hasChild, Adam_ElMasry and the keywords "
                                 "and / or / not / some / only / value / min / max / exactly.")
            with world.get_ontology(QNS[:-1]):
                c = owlready2.types.new_class("FreeQuery", (owlready2.Thing,))
                c.equivalent_to = [parsed]
            owlready2.sync_reasoner_hermit(world, infer_property_values=True, debug=0)
            names = sorted(i.name for i in c.instances() if URIRef(i.iri) in inds)
            world.close()
            asserted = set(V.asserted_answers(self.state["ag"], expr.strip()))
            rows = [[n, "asserted" if n in asserted else "inferred by HermiT"] for n in names]
            return {"lang": "DL", "text": expr, "vars": ["individual", "how"], "rows": rows,
                    "count": len(rows), "seconds": round(time.time() - t0, 2)}

    # ----- edits -------------------------------------------------------------
    def _commit(self, edit: dict) -> dict:
        """Try an edit; keep it only if HermiT finds the result consistent."""
        before = self.state
        try:
            state = self._reason(self.edits + [edit])
        except InconsistentEdit:
            return {"ok": False, "reason": edit.get("why_inconsistent") or "HermiT reports the ontology inconsistent.",
                    "undone": True, "description": edit["description"]}
        self.edits.append(edit)
        self.state = state
        new = []
        for s, p, o in state["ig"]:
            if (s, p, o) in before["ig"] or (s, p, o) in state["ag"]:
                continue
            if not (str(s).startswith(BASE) and (str(p).startswith(BASE) or p == RDF.type)):
                continue
            if p == RDF.type:
                continue
            new.append([short(s), short(p), short(o)])
        new_types = []
        for person, types in state["types"].items():
            old = before["types"].get(person, {})
            for n, inf in types.items():
                if inf and not old.get(n):
                    new_types.append([short(person), "a", n])
        return {"ok": True, "description": edit["description"], "subject": edit.get("subject"),
                "new_facts": sorted(new), "new_types": sorted(new_types),
                "seconds": state["seconds"]}

    def add_person(self, form: dict) -> dict:
        with self.lock:
            first = (form.get("first") or "").strip()
            last = (form.get("last") or "").strip()
            if not first:
                raise ValueError("First name is required.")
            gender = form.get("gender")
            if gender not in ("M", "F"):
                raise ValueError("Choose a gender.")
            born = (form.get("born") or "").strip()
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", born):
                raise ValueError("Birth date must look like 1990-05-17.")
            died = (form.get("died") or "").strip()
            if died and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", died):
                raise ValueError("Death date must look like 2020-05-17.")
            ag = self.state["ag"]
            pid = slug(first) + "_" + slug(last or "Unknown")
            n = 2
            while (L(pid), None, None) in ag:
                pid = f"{slug(first)}_{slug(last or 'Unknown')}{n}"
                n += 1
            S = L(pid)
            label = f"{first} {last}".strip()
            t = [(S, RDF.type, OWL.NamedIndividual), (S, RDF.type, L("Male" if gender == "M" else "Female")),
                 (S, RDFS.label, Literal(label, lang="en")), (S, L("firstName"), Literal(first)),
                 (S, L("birthDate"), Literal(born + "T00:00:00", datatype=XSD.dateTime)),
                 (S, L("isLiving"), Literal(not died))]
            if last:
                t.append((S, L("lastName"), Literal(last)))
            if died:
                t.append((S, L("deathDate"), Literal(died + "T00:00:00", datatype=XSD.dateTime)))
            ar = (form.get("arabic") or "").strip()
            if ar:
                t += [(S, RDFS.label, Literal(ar, lang="ar")), (S, L("arabicName"), Literal(ar))]
            place = form.get("bornIn")
            if place:
                if (L(place), L("latitude"), None) not in ag:
                    raise ValueError(f"Unknown place {place}.")
                t.append((S, L("bornIn"), L(place)))
            gens = []
            for key, prop in (("father", "hasFather"), ("mother", "hasMother")):
                if form.get(key):
                    par = self.person(form[key])
                    t.append((S, L(prop), par))
                    g = ag.value(par, L("generation"))
                    if g is not None:
                        gens.append(int(g) + 1)
            if gens:
                t.append((S, L("generation"), Literal(max(gens), datatype=XSD.integer)))
            # unique names: the new person differs from every individual already there
            for other in ag.subjects(RDF.type, OWL.NamedIndividual):
                if str(other).startswith(BASE):
                    t.append((S, OWL.differentFrom, other))
            nt = "".join(f"{nt_term(a)} {nt_term(b)} {nt_term(c)} .\n" for a, b, c in t)
            why = None
            fa, mo = form.get("father"), form.get("mother")
            if fa and self.gender(L(fa)) == "F":
                why = f"hasFather has range Male, but {self.first(L(fa))} is Female (Male and Female are disjoint)."
            if mo and self.gender(L(mo)) == "M":
                why = f"hasMother has range Female, but {self.first(L(mo))} is Male (Male and Female are disjoint)."
            if fa and mo and fa == mo:
                why = "The same person cannot be both father (Male) and mother (Female)."
            res = self._commit({"kind": "person", "subject": pid, "nt": nt, "why_inconsistent": why,
                                "description": f"Added {label} ({'male' if gender == 'M' else 'female'}, born {born})"})
            res["subject"] = pid
            return res

    def _assert_reason(self, s, p, o) -> str:
        ig, ag = self.state["ig"], self.state["ag"]
        S, O = L(s), L(o)
        fs, fo = self.first(S), self.first(O) if (O, None, None) in ag else o
        if p == "rdf:type":
            other = "Female" if o == "Male" else "Male"
            if (S, RDF.type, L(other)) in ag:
                return f"Male and Female are disjoint classes, and {fs} is already {other}."
        if p == "hasFather" or p == "hasMother":
            cur = ag.value(S, L(p))
            if s == o:
                return f"hasParent is asymmetric (and irreflexive), so {fs} cannot be their own parent."
            if cur is not None and cur != O:
                role = "father" if p == "hasFather" else "mother"
                return (f"{p} is Functional: {fs} already has a {role}, {self.first(cur)}, and "
                        f"{self.first(cur)} ≠ {fo} (owl:AllDifferent), so a second one is a contradiction.")
            if (O, L("hasParent"), S) in ig or (O, L("descendantOf"), S) in ig:
                return (f"hasParent is asymmetric: {fo} already has parent {fs}, "
                        f"so {fs} cannot also have parent {fo}.")
            need = "Male" if p == "hasFather" else "Female"
            if (O, RDF.type, L("Female" if need == "Male" else "Male")) in ag:
                return f"{p} has range {need}, but {fo} is not {need} (Male and Female are disjoint)."
        if p in ("siblingOf", "marriedTo") and s == o:
            return f"{p} is irreflexive: nobody can be their own {'sibling' if p == 'siblingOf' else 'spouse'}."
        if p == "marriedTo":
            for x, y in ((S, O), (O, S)):
                cur = [sp for sp in self._spouses(x) if sp != y]
                if cur:
                    return (f"Person ⊑ marriedTo max 1 Person: {self.first(x)} is already married to "
                            f"{self.first(cur[0])}, and they are different individuals (owl:AllDifferent).")
        return "HermiT reports the ontology inconsistent."

    def assert_fact(self, s: str, p: str, o: str, description: str | None = None) -> dict:
        with self.lock:
            S = self.person(s)
            if p == "rdf:type":
                if o not in ("Male", "Female"):
                    raise ValueError("Only Male / Female can be asserted as a type here.")
                obj = L(o)
                pred = RDF.type
            else:
                if p not in ("hasFather", "hasMother", "marriedTo", "siblingOf"):
                    raise ValueError(f"Unsupported property {p}.")
                obj, pred = self.person(o), L(p)
            if (S, pred, obj) in self.state["ag"]:
                raise ValueError("That fact is already asserted.")
            nt = f"{nt_term(S)} {nt_term(pred)} {nt_term(obj)} .\n"
            why = self._assert_reason(s, p, o)
            return self._commit({"kind": "fact", "subject": s, "nt": nt, "why_inconsistent": why,
                                 "description": description or f"Asserted {s} {p} {o}"})

    def break_it(self, key: str) -> dict:
        s, p, o, desc = BREAKS[key]
        return self.assert_fact(s, p, o, desc)

    def reset(self) -> dict:
        with self.lock:
            if self.edits:
                self.state = self._reason([])
                self.edits = []
            return {"ok": True, "seconds": self.state["seconds"]}

    def edit_log(self) -> list[dict]:
        return [{"kind": e["kind"], "description": e["description"], "subject": e.get("subject")}
                for e in self.edits]

    def options(self) -> dict:
        ag = self.state["ag"]
        people = [{"id": short(p), "label": self.labels(p), "gender": self.gender(p),
                   "born": self.year(p, "birthDate")} for p in self.state["people"]]
        places = [{"id": short(p), "label": self.labels(p)} for p in ag.subjects(L("latitude"), None)
                  if (p, RDF.type, L("City")) in ag]
        return {"people": sorted(people, key=lambda x: (x["born"] or 0)),
                "places": sorted(places, key=lambda x: x["label"]["en"]),
                "breaks": [{"key": k, "label": v[3], "fact": f"{v[0]} {v[1]} {v[2]}"} for k, v in BREAKS.items()],
                "assertable": ["hasFather", "hasMother", "marriedTo", "siblingOf"]}
