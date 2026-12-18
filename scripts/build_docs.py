#!/usr/bin/env python3
"""Build the HTML documentation site for the Lineage ontology.

Reads ontology/lineage.ttl and writes a static site to ``site/`` (or the
directory given as the first argument), laid out so that the ontology IRIs
resolve on GitHub Pages:

    /lineage-ontology/                 landing page
    /lineage-ontology/lineage/         ontology documentation (namespace IRI;
                                       every term has an anchor, so
                                       .../lineage#Grandparent lands on it)
    /lineage-ontology/lineage/1.0.0/   documentation of the 1.0.0 version IRI
    /lineage-ontology/lineage.owl      RDF/XML
    /lineage-ontology/lineage.ttl      Turtle

GitHub Pages serves static files only, so there is no content negotiation:
the IRIs always return HTML, and the RDF is at the download URLs above.

Run with ``make docs``. Output is not committed; CI builds and deploys it.
"""

from __future__ import annotations

import html
import shutil
import sys
from collections import defaultdict
from pathlib import Path

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, XSD

ROOT = Path(__file__).resolve().parent.parent
ONTOLOGY_DIR = ROOT / "ontology"
REPO = "https://github.com/ali-ezz/lineage-ontology"
SITE_BASE = "https://ali-ezz.github.io/lineage-ontology"

g = Graph()
g.parse(ONTOLOGY_DIR / "lineage.ttl")

ONT = next(g.subjects(RDF.type, OWL.Ontology))
NS = str(ONT) + "#"
VERSION = str(g.value(ONT, OWL.versionInfo))
VERSION_IRI = str(g.value(ONT, OWL.versionIRI))


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def esc(x) -> str:
    return html.escape(str(x), quote=True)


def local(node) -> str:
    s = str(node)
    return s[len(NS):] if s.startswith(NS) else s


def label(node, lang: str = "en") -> str:
    for lit in g.objects(node, RDFS.label):
        if isinstance(lit, Literal) and lit.language == lang:
            return str(lit)
    return local(node)


def comment(node) -> str:
    c = g.value(node, RDFS.comment)
    return str(c) if c else ""


def named(nodes) -> list:
    return sorted((n for n in nodes if isinstance(n, URIRef)), key=local)


def ref(node) -> str:
    """Link to a term: anchors for our own terms, prefixed names otherwise."""
    if isinstance(node, URIRef) and str(node).startswith(NS):
        return f'<a class="term" href="#{esc(local(node))}">{esc(local(node))}</a>'
    for prefix, ns in (("xsd", XSD), ("owl", OWL), ("rdfs", RDFS)):
        if str(node).startswith(str(ns)):
            return f'<code class="ext">{prefix}:{esc(str(node)[len(str(ns)):])}</code>'
    return f"<code>{esc(node)}</code>"


def year(lit) -> str:
    return str(lit)[:4] if lit is not None else ""


def date(lit) -> str:
    return str(lit)[:10] if lit is not None else ""


# ---------------------------------------------------------------------------
# Manchester-style rendering of class expressions
# ---------------------------------------------------------------------------
KW = '<span class="kw">{}</span>'


def expr(node) -> str:
    if isinstance(node, URIRef):
        return ref(node)
    if (node, RDF.type, OWL.Restriction) in g:
        prop = ref(g.value(node, OWL.onProperty))
        for p, word in ((OWL.someValuesFrom, "some"), (OWL.allValuesFrom, "only")):
            if (v := g.value(node, p)) is not None:
                return f"{prop} {KW.format(word)} {expr(v)}"
        if (v := g.value(node, OWL.hasValue)) is not None:
            return f"{prop} {KW.format('value')} {ref(v)}"
        for p, word in (
            (OWL.minQualifiedCardinality, "min"),
            (OWL.maxQualifiedCardinality, "max"),
            (OWL.qualifiedCardinality, "exactly"),
            (OWL.minCardinality, "min"),
            (OWL.maxCardinality, "max"),
            (OWL.cardinality, "exactly"),
        ):
            if (n := g.value(node, p)) is not None:
                filler = g.value(node, OWL.onClass) or g.value(node, OWL.onDataRange)
                tail = f" {expr(filler)}" if filler is not None else ""
                return f"{prop} {KW.format(word)} {n}{tail}"
    for p, word in ((OWL.intersectionOf, "and"), (OWL.unionOf, "or")):
        if (lst := g.value(node, p)) is not None:
            parts = [expr(x) for x in Collection(g, lst)]
            return f" {KW.format(word)} ".join(
                p if p.startswith("<a") or p.startswith("<code") else f"({p})" for p in parts
            )
    if (c := g.value(node, OWL.complementOf)) is not None:
        return f"{KW.format('not')} ({expr(c)})"
    return esc(node)


# ---------------------------------------------------------------------------
# collect the model
# ---------------------------------------------------------------------------
classes = named(g.subjects(RDF.type, OWL.Class))
obj_props = named(g.subjects(RDF.type, OWL.ObjectProperty))
data_props = named(g.subjects(RDF.type, OWL.DatatypeProperty))
individuals = named(g.subjects(RDF.type, OWL.NamedIndividual))
defined = {c for c in classes if g.value(c, OWL.equivalentClass) is not None}

disjoint = defaultdict(set)
for a, b in g.subject_objects(OWL.disjointWith):
    disjoint[a].add(b)
    disjoint[b].add(a)
for axiom in g.subjects(RDF.type, OWL.AllDisjointClasses):
    members = list(Collection(g, g.value(axiom, OWL.members)))
    for m in members:
        disjoint[m].update(x for x in members if x != m)

types_of = {i: named(o for o in g.objects(i, RDF.type) if o != OWL.NamedIndividual) for i in individuals}
instances = defaultdict(list)
for i, ts in types_of.items():
    for t in ts:
        instances[t].append(i)

people = [i for i in individuals if any(t in (URIRef(NS + "Male"), URIRef(NS + "Female")) for t in types_of[i])]
places = [i for i in individuals if any(t in (URIRef(NS + n) for n in ("Country", "Governorate", "City")) for t in types_of[i])]
jobs = [i for i in individuals if URIRef(NS + "Occupation") in types_of[i]]

L = lambda name: URIRef(NS + name)  # noqa: E731
CHARACTERISTICS = [
    (OWL.FunctionalProperty, "Functional"),
    (OWL.InverseFunctionalProperty, "Inverse functional"),
    (OWL.TransitiveProperty, "Transitive"),
    (OWL.SymmetricProperty, "Symmetric"),
    (OWL.AsymmetricProperty, "Asymmetric"),
    (OWL.ReflexiveProperty, "Reflexive"),
    (OWL.IrreflexiveProperty, "Irreflexive"),
]

n_restrictions = len(set(g.subjects(RDF.type, OWL.Restriction)))
n_assertions = sum(
    1 for s, p, o in g if s in set(individuals) and str(p).startswith(NS)
)


# ---------------------------------------------------------------------------
# family diagram (Mermaid, generated from the asserted parent links)
# ---------------------------------------------------------------------------
def family_mermaid() -> str:
    lines = [
        "flowchart TD",
        "  classDef male fill:#dbeafe,stroke:#1d4ed8,color:#111",
        "  classDef female fill:#fce7f3,stroke:#be185d,color:#111",
        "  classDef union fill:#fff,stroke:#999,color:#555",
    ]
    by_gen = sorted(people, key=lambda p: (int(g.value(p, L("generation")) or 0), str(g.value(p, L("birthDate")))))
    for p in by_gen:
        born, died = year(g.value(p, L("birthDate"))), year(g.value(p, L("deathDate")))
        life = f"{born}–{died}" if died else born
        place = label(g.value(p, L("bornIn")))
        job = label(g.value(p, L("hasOccupation")))
        cls = "male" if L("Male") in types_of[p] else "female"
        lines.append(f'  {local(p)}["{label(p)}<br/>{life} · {place} · {job}"]:::{cls}')
    couples = {}
    for p in by_gen:
        f, m = g.value(p, L("hasFather")), g.value(p, L("hasMother"))
        if f is not None and m is not None:
            couples.setdefault((f, m), []).append(p)
    for k, ((f, m), kids) in enumerate(couples.items(), 1):
        wed = year(g.value(f, L("marriageDate")) or g.value(m, L("marriageDate")))
        lines.append(f'  u{k}(("⚭ {wed}")):::union' if wed else f'  u{k}(("⚭")):::union')
        lines.append(f"  {local(f)} --- u{k}")
        lines.append(f"  {local(m)} --- u{k}")
        lines.append(f"  u{k} --> {' & '.join(local(c) for c in kids)}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# HTML sections
# ---------------------------------------------------------------------------
def def_row(name: str, value: str) -> str:
    return f"<tr><th>{name}</th><td>{value}</td></tr>" if value else ""


def class_tree() -> str:
    children = defaultdict(list)
    has_parent = set()
    for c in classes:
        for sup in g.objects(c, RDFS.subClassOf):
            if isinstance(sup, URIRef):
                children[sup].append(c)
                has_parent.add(c)
        # a definition "A and B and ..." makes every named conjunct a superclass
        for eq in g.objects(c, OWL.equivalentClass):
            if (lst := g.value(eq, OWL.intersectionOf)) is not None:
                for sup in Collection(g, lst):
                    if isinstance(sup, URIRef):
                        children[sup].append(c)
                        has_parent.add(c)

    def walk(c) -> str:
        mark = ' <span class="badge def" title="defined class">≡</span>' if c in defined else ""
        kids = "".join(walk(k) for k in sorted(children[c], key=local))
        return f"<li>{ref(c)}{mark}{f'<ul>{kids}</ul>' if kids else ''}</li>"

    roots = [c for c in classes if c not in has_parent]
    return '<ul class="tree"><li><code class="ext">owl:Thing</code><ul>' + "".join(walk(r) for r in roots) + "</ul></li></ul>"


def class_section(c) -> str:
    supers = [expr(s) for s in g.objects(c, RDFS.subClassOf)]
    equiv = [expr(e) for e in g.objects(c, OWL.equivalentClass)]
    subs = named(g.subjects(RDFS.subClassOf, c))
    dom = named(g.subjects(RDFS.domain, c))
    rng = named(g.subjects(RDFS.range, c))
    inst = sorted(instances.get(c, []), key=local)
    kind = '<span class="badge def">defined</span>' if c in defined else '<span class="badge">primitive</span>'
    rows = "".join([
        def_row("IRI", f"<code>{esc(c)}</code>"),
        def_row("Equivalent to", "<br>".join(equiv)),
        def_row("Subclass of", "<br>".join(supers)),
        def_row("Superclass of", ", ".join(ref(s) for s in subs)),
        def_row("Disjoint with", ", ".join(ref(d) for d in sorted(disjoint.get(c, ()), key=local))),
        def_row("In domain of", ", ".join(ref(p) for p in dom)),
        def_row("In range of", ", ".join(ref(p) for p in rng)),
        def_row("Asserted instances", ", ".join(ref(i) for i in inst)),
    ])
    return (
        f'<article class="entity" id="{esc(local(c))}"><h3>{esc(label(c))} {kind}</h3>'
        f'<p class="desc">{esc(comment(c))}</p><table class="defs">{rows}</table></article>'
    )


def property_section(p, kind: str) -> str:
    chars = [name for t, name in CHARACTERISTICS if (p, RDF.type, t) in g]
    inv = named(g.objects(p, OWL.inverseOf)) + named(g.subjects(OWL.inverseOf, p))
    chain = g.value(p, OWL.propertyChainAxiom)
    chain_html = " ∘ ".join(ref(x) for x in Collection(g, chain)) if chain is not None else ""
    badges = "".join(f'<span class="badge char">{c}</span>' for c in chars)
    rows = "".join([
        def_row("IRI", f"<code>{esc(p)}</code>"),
        def_row("Domain", ", ".join(expr(d) for d in g.objects(p, RDFS.domain))),
        def_row("Range", ", ".join(expr(r) for r in g.objects(p, RDFS.range))),
        def_row("Characteristics", ", ".join(chars)),
        def_row("Inverse of", ", ".join(ref(x) for x in inv)),
        def_row("Subproperty of", ", ".join(ref(x) for x in named(g.objects(p, RDFS.subPropertyOf)))),
        def_row("Superproperty of", ", ".join(ref(x) for x in named(g.subjects(RDFS.subPropertyOf, p)))),
        def_row("Property chain", chain_html),
    ])
    return (
        f'<article class="entity" id="{esc(local(p))}"><h3>{esc(local(p))} {badges}</h3>'
        f'<p class="desc">{esc(comment(p))}</p><table class="defs">{rows}</table></article>'
    )


def people_table() -> str:
    rows = []
    for p in sorted(people, key=lambda p: (int(g.value(p, L("generation"))), str(g.value(p, L("birthDate"))))):
        parents = ", ".join(ref(x) for x in (g.value(p, L("hasFather")), g.value(p, L("hasMother"))) if x is not None)
        spouse = ", ".join(ref(x) for x in named(set(g.objects(p, L("marriedTo"))) | set(g.subjects(L("marriedTo"), p))))
        rows.append(
            f'<tr id="{esc(local(p))}"><td>{g.value(p, L("generation"))}</td>'
            f'<td><b>{esc(label(p))}</b><br><span class="ar" lang="ar" dir="rtl">{esc(label(p, "ar"))}</span>'
            f'<br><code class="small">lin:{esc(local(p))}</code></td>'
            f'<td>{"♂" if L("Male") in types_of[p] else "♀"}</td>'
            f'<td class="nw">{date(g.value(p, L("birthDate")))}</td><td class="nw">{date(g.value(p, L("deathDate"))) or "—"}</td>'
            f'<td>{ref(g.value(p, L("bornIn")))}</td><td>{ref(g.value(p, L("hasOccupation")))}</td>'
            f"<td>{parents or '—'}</td><td>{spouse or '—'}</td></tr>"
        )
    head = "<tr><th>Gen.</th><th>Person</th><th></th><th>Born</th><th>Died</th><th>Birthplace</th><th>Occupation</th><th>Parents (asserted)</th><th>Spouse</th></tr>"
    return f'<div class="scroll"><table class="data"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>'


def places_table() -> str:
    rows = []
    for p in sorted(places, key=lambda p: (local(types_of[p][0]), local(p))):
        pop = g.value(p, L("population"))
        rows.append(
            f'<tr id="{esc(local(p))}"><td><b>{esc(label(p))}</b> <span class="ar" lang="ar" dir="rtl">{esc(label(p, "ar"))}</span></td>'
            f'<td>{", ".join(ref(t) for t in types_of[p])}</td><td>{ref(g.value(p, L("locatedIn"))) if g.value(p, L("locatedIn")) else "—"}</td>'
            f'<td class="num">{f"{int(pop):,}" if pop is not None else "—"}</td>'
            f'<td class="num">{g.value(p, L("latitude"))}, {g.value(p, L("longitude"))}</td></tr>'
        )
    head = "<tr><th>Place</th><th>Type</th><th>Located in (asserted)</th><th>Population</th><th>Lat, long</th></tr>"
    return f'<div class="scroll"><table class="data"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>'


def jobs_list() -> str:
    return '<ul class="chips">' + "".join(
        f'<li id="{esc(local(j))}">{esc(label(j))} <span class="ar" lang="ar" dir="rtl">{esc(label(j, "ar"))}</span></li>'
        for j in jobs
    ) + "</ul>"


CSS = """
:root{--bg:#fff;--fg:#1f2328;--muted:#59636e;--line:#d1d9e0;--soft:#f6f8fa;--accent:#1d4ed8;--teal:#0f766e;--violet:#7c3aed;--code:#eff2f5}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--muted:#9198a1;--line:#30363d;--soft:#161b22;--accent:#58a6ff;--teal:#2dd4bf;--violet:#a78bfa;--code:#1f2630}}
*{box-sizing:border-box}html{scroll-padding-top:16px}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans",Helvetica,Arial,sans-serif}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
code{font:13.5px/1.4 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;background:var(--code);padding:.1em .35em;border-radius:5px}
code.small{font-size:12px;background:none;padding:0;color:var(--muted)}
.layout{display:grid;grid-template-columns:250px minmax(0,1fr);max-width:1320px;margin:0 auto}
nav.toc{position:sticky;top:0;height:100vh;overflow:auto;padding:24px 16px 24px 24px;border-right:1px solid var(--line);font-size:14px}
nav.toc .brand{font-weight:800;font-size:18px;color:var(--fg);display:block;margin-bottom:4px}
nav.toc ul{list-style:none;padding-left:0;margin:6px 0}nav.toc ul ul{padding-left:12px}
nav.toc li{margin:2px 0}nav.toc .group{margin-top:14px;font-weight:600;color:var(--muted);text-transform:uppercase;font-size:11.5px;letter-spacing:.06em}
main{padding:24px 40px 80px;min-width:0}
header.hero img{width:100%;border-radius:14px;display:block}
h1{font-size:30px;margin:24px 0 4px}h2{font-size:23px;margin:48px 0 12px;padding-bottom:6px;border-bottom:1px solid var(--line)}
h3{font-size:17px;margin:0 0 4px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.lead{font-size:17px;color:var(--muted)}
.btns{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0}
.btn{display:inline-block;padding:7px 14px;border:1px solid var(--line);border-radius:8px;background:var(--soft);color:var(--fg);font-weight:600;font-size:14px}
.btn.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.btn:hover{text-decoration:none;border-color:var(--accent)}
table{border-collapse:collapse}
table.meta,table.defs{width:100%;table-layout:fixed}table.meta th,table.defs th{text-align:left;vertical-align:top;color:var(--muted);font-weight:600;width:170px;padding:5px 12px 5px 0;font-size:14px}
table.meta td,table.defs td{padding:5px 0;font-size:14.5px;overflow-wrap:anywhere}
table.data{width:100%;font-size:14px}table.data th,table.data td{border:1px solid var(--line);padding:6px 9px;text-align:left;vertical-align:top}
table.data thead th{background:var(--soft)}table.data td.nw{white-space:nowrap}table.data td.num{text-align:right;white-space:nowrap}
.scroll{overflow-x:auto}
.stats{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin:16px 0}
.stat{border:1px solid var(--line);border-radius:10px;padding:10px 14px;background:var(--soft)}.stat b{display:block;font-size:24px}.stat span{color:var(--muted);font-size:13px}
.entity{border:1px solid var(--line);border-radius:10px;padding:14px 18px;margin:12px 0}
.entity:target,tr:target,li:target{outline:2px solid var(--accent);outline-offset:2px}
.desc{margin:2px 0 10px}
.badge{font-size:11.5px;font-weight:600;border:1px solid var(--line);border-radius:999px;padding:1px 8px;color:var(--muted)}
.badge.def{color:var(--teal);border-color:var(--teal)}.badge.char{color:var(--violet);border-color:var(--violet)}
.kw{color:var(--violet);font-weight:600}
a.term{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:13.5px}
ul.tree{font-size:14.5px;line-height:1.8}ul.tree ul{border-left:1px dashed var(--line);margin-left:6px;padding-left:18px}
ul.chips{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:8px}ul.chips li{border:1px solid var(--line);border-radius:8px;padding:4px 10px;font-size:14px}
.ar{color:var(--muted);font-size:13.5px}
.note{border-left:4px solid var(--accent);background:var(--soft);padding:10px 16px;border-radius:0 8px 8px 0;font-size:14.5px;margin:16px 0}
figure{margin:16px 0}figure img{max-width:100%;border:1px solid var(--line);border-radius:10px}figcaption{color:var(--muted);font-size:13.5px}
pre.mermaid{background:#fff;border:1px solid var(--line);border-radius:10px;padding:16px;overflow:auto;text-align:center;color:#111}
footer{margin-top:60px;padding-top:16px;border-top:1px solid var(--line);color:var(--muted);font-size:13.5px}
@media (max-width:900px){.layout{display:block}nav.toc{position:static;height:auto;border-right:0;border-bottom:1px solid var(--line)}main{padding:20px}}
"""


def page(title: str, description: str, body: str, *, root: str, toc: str = "", mermaid: bool = False) -> str:
    script = (
        '<script type="module">import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs";'
        'mermaid.initialize({startOnLoad:true,theme:"default",securityLevel:"strict"});</script>'
        if mermaid else ""
    )
    layout = f'<div class="layout"><nav class="toc">{toc}</nav><main>{body}</main></div>' if toc else f'<main style="max-width:960px;margin:0 auto">{body}</main>'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:image" content="{SITE_BASE}/assets/social-preview.png">
<meta name="color-scheme" content="light dark">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Ctext y='.9em' font-size='90'%3E%F0%9F%8C%B3%3C/text%3E%3C/svg%3E">
<link rel="alternate" type="application/rdf+xml" href="{root}lineage.owl">
<link rel="alternate" type="text/turtle" href="{root}lineage.ttl">
<style>{CSS}</style>
{script}
</head>
<body>
{layout}
</body>
</html>
"""


def footer(root: str) -> str:
    return (
        f'<footer>Lineage ontology {esc(VERSION)} · ontology and data '
        f'<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, code MIT · '
        f'<a href="{REPO}">source on GitHub</a> · generated from <code>ontology/lineage.ttl</code> by '
        f'<a href="{REPO}/blob/main/scripts/build_docs.py"><code>scripts/build_docs.py</code></a></footer>'
    )


def downloads(root: str, here: str = "") -> str:
    return (
        f'<div class="btns"><a class="btn primary" href="{root}lineage.owl" download>Download OWL (RDF/XML)</a>'
        f'<a class="btn" href="{root}lineage.ttl" download>Download Turtle</a>'
        f'<a class="btn" href="{root}lineage-report.pdf">Project report (PDF)</a>'
        f'<a class="btn" href="{REPO}">GitHub repository</a></div>'
    )


def docs_page(root: str, *, versioned: bool) -> str:
    title = str(g.value(ONT, DCTERMS.title))
    iri_note = (
        f'<div class="note">This page documents the version IRI <code>{esc(VERSION_IRI)}</code>. '
        f'The latest version is at <a href="{root}lineage/"><code>{esc(ONT)}</code></a>. '
        f'Version files: <a href="lineage.owl">lineage.owl</a>, <a href="lineage.ttl">lineage.ttl</a>.</div>'
        if versioned else ""
    )
    meta = "".join([
        def_row("Ontology IRI", f"<code>{esc(ONT)}</code>"),
        def_row("Version IRI", f'<a href="{root}lineage/{esc(VERSION)}/"><code>{esc(VERSION_IRI)}</code></a>'),
        def_row("Namespace", f"<code>{esc(NS)}</code> (prefix <code>lin:</code>)"),
        def_row("Version", esc(VERSION)),
        def_row("Created", esc(g.value(ONT, DCTERMS.created))),
        def_row("Creator", f'<a href="https://github.com/ali-ezz">{esc(g.value(ONT, DCTERMS.creator))}</a>'),
        def_row("License", f'<a href="{esc(g.value(ONT, DCTERMS.license))}">CC BY 4.0</a>'),
        def_row("Profile", "OWL 2 DL, consistent under HermiT"),
        def_row("Serialisations", f'<a href="{root}lineage.owl">RDF/XML</a> · <a href="{root}lineage.ttl">Turtle</a>'),
    ])
    stats = [
        (len(classes), f"classes ({len(defined)} defined)"),
        (len(obj_props), "object properties"),
        (len(data_props), "data properties"),
        (len(individuals), f"individuals ({len(people)} people)"),
        (n_restrictions, "restrictions"),
        (n_assertions, "property assertions"),
        (len(g), "triples"),
    ]
    stats_html = '<div class="stats">' + "".join(f'<div class="stat"><b>{n}</b><span>{t}</span></div>' for n, t in stats) + "</div>"

    toc = (
        f'<a class="brand" href="{root}">Lineage</a><span class="ar">v{esc(VERSION)}</span>'
        '<div class="group">Contents</div><ul><li><a href="#overview">Overview</a></li><li><a href="#family">The family</a></li>'
        '<li><a href="#hierarchy">Class hierarchy</a></li></ul>'
        '<div class="group">Classes</div><ul>' + "".join(f"<li>{ref(c)}</li>" for c in classes) + "</ul>"
        '<div class="group">Object properties</div><ul>' + "".join(f"<li>{ref(p)}</li>" for p in obj_props) + "</ul>"
        '<div class="group">Data properties</div><ul>' + "".join(f"<li>{ref(p)}</li>" for p in data_props) + "</ul>"
        '<div class="group">Individuals</div><ul><li><a href="#people">People</a></li><li><a href="#places">Places</a></li><li><a href="#occupations">Occupations</a></li></ul>'
    )

    body = f"""
<h1 id="overview">{esc(title)}</h1>
<p class="lead">{esc(g.value(ONT, DCTERMS.description))}</p>
{iri_note}
{downloads(root)}
<table class="meta">{meta}</table>
<div class="note">GitHub Pages serves static files and cannot do HTTP content negotiation. The ontology IRI
always returns this HTML page; RDF clients should fetch <a href="{root}lineage.owl"><code>lineage.owl</code></a> or
<a href="{root}lineage.ttl"><code>lineage.ttl</code></a> directly. Every term IRI such as
<code>{esc(NS)}Grandparent</code> resolves to its anchor on this page.</div>
{stats_html}

<h2 id="family">The family</h2>
<p>Four generations of the fictional El-Masry family, drawn from the asserted <a class="term" href="#hasFather">hasFather</a>
and <a class="term" href="#hasMother">hasMother</a> links. Everything else about kinship (children, grandparents,
ancestors, the other direction of each marriage and sibling link) is inferred by the reasoner.</p>
<pre class="mermaid">
{esc(family_mermaid())}
</pre>
<noscript><figure><img src="{root}assets/ontograf-family.png" alt="OntoGraf view of the family"></figure></noscript>

<h2 id="hierarchy">Class hierarchy</h2>
<p>Named subclass links, asserted or implied by the named parts of a definition (a class can appear under
several parents). Classes marked <span class="badge def">≡</span> are defined by a necessary and
sufficient condition, so HermiT places them in the inferred hierarchy and fills them with instances.</p>
{class_tree()}

<h2 id="classes">Classes</h2>
{"".join(class_section(c) for c in classes)}

<h2 id="object-properties">Object properties</h2>
{"".join(property_section(p, "object") for p in obj_props)}

<h2 id="data-properties">Data properties</h2>
{"".join(property_section(p, "data") for p in data_props)}

<h2 id="individuals">Individuals</h2>
<p>All {len(individuals)} individuals are declared pairwise different (<code class="ext">owl:AllDifferent</code>).</p>
<h3 id="people">People</h3>
{people_table()}
<h3 id="places" style="margin-top:28px">Places</h3>
{places_table()}
<h3 id="occupations" style="margin-top:28px">Occupations</h3>
{jobs_list()}
{footer(root)}
"""
    t = f"{title} — v{VERSION}" if versioned else title
    return page(t, str(g.value(ONT, DCTERMS.description)), body, root=root, toc=toc, mermaid=True)


def landing_page() -> str:
    root = ""
    body = f"""
<header class="hero" style="margin-top:24px"><img src="assets/banner.svg" alt="Lineage: an OWL 2 knowledge base for family trees"></header>
<h1>Lineage ontology</h1>
<p class="lead">An OWL 2 DL genealogy ontology. It stores who each person's father and mother are, and the HermiT
reasoner works out ancestors, grandparents, spouses and siblings.</p>
<div class="btns"><a class="btn primary" href="lineage/">Ontology documentation</a>
<a class="btn" href="lineage.owl" download>Download OWL</a><a class="btn" href="lineage.ttl" download>Download Turtle</a>
<a class="btn" href="lineage-report.pdf">Report (PDF)</a><a class="btn" href="{REPO}">GitHub</a></div>
<div class="stats">
<div class="stat"><b>{len(classes)}</b><span>classes ({len(defined)} defined)</span></div>
<div class="stat"><b>{len(obj_props)}</b><span>object properties</span></div>
<div class="stat"><b>{len(data_props)}</b><span>data properties</span></div>
<div class="stat"><b>{len(people)}</b><span>people, 4 generations</span></div>
</div>
<h2>Persistent URLs</h2>
<table class="data">
<thead><tr><th>What</th><th>URL</th></tr></thead><tbody>
<tr><td>Ontology IRI (latest documentation)</td><td><a href="lineage/"><code>{esc(ONT)}</code></a></td></tr>
<tr><td>Version {esc(VERSION)}</td><td><a href="lineage/{esc(VERSION)}/"><code>{esc(VERSION_IRI)}</code></a></td></tr>
<tr><td>RDF/XML (open in Protégé)</td><td><a href="lineage.owl"><code>{SITE_BASE}/lineage.owl</code></a></td></tr>
<tr><td>Turtle</td><td><a href="lineage.ttl"><code>{SITE_BASE}/lineage.ttl</code></a></td></tr>
<tr><td>Kinship extension (imports the base)</td><td><a href="lineage-kinship.owl"><code>{SITE_BASE}/lineage-kinship.owl</code></a></td></tr>
<tr><td>Kinship extension, Turtle</td><td><a href="lineage-kinship.ttl"><code>{SITE_BASE}/lineage-kinship.ttl</code></a></td></tr>
</tbody></table>
<div class="note">These are static files on GitHub Pages, so there is no content negotiation: the IRIs return HTML
and the RDF lives at the <code>.owl</code> and <code>.ttl</code> URLs. In Protégé use
<b>File → Open from URL</b> with <code>{SITE_BASE}/lineage.owl</code>.</div>
<figure><img src="assets/ontograf-family.png" alt="OntoGraf view in Protégé of four generations of the El-Masry family">
<figcaption>Four generations of the El-Masry family, drawn by OntoGraf in Protégé.</figcaption></figure>
{footer(root)}
"""
    return page("Lineage ontology", "OWL 2 DL family-tree ontology with HermiT reasoning: documentation and downloads.", body, root=root)


def kinship_page() -> str:
    root = "../"
    body = f"""
<h1 style="margin-top:48px">Lineage kinship extension</h1>
<p class="lead">Aunts and uncles, nephews and nieces, cousins and in-laws, inferred with property chains and
SWRL rules on top of the <a href="{root}lineage/">Lineage ontology</a>.</p>
<div class="btns"><a class="btn primary" href="{root}lineage-kinship.owl" download>Download OWL</a>
<a class="btn" href="{root}lineage-kinship.ttl" download>Download Turtle</a>
<a class="btn" href="{REPO}#kinship-extension">Description</a></div>
<div class="note">To open it in Protégé, keep <code>lineage-kinship.owl</code>,
<a href="{root}lineage.owl" download><code>lineage.owl</code></a> and
<a href="{root}catalog-v001.xml" download><code>catalog-v001.xml</code></a> in one folder.</div>
{footer(root)}
"""
    return page("Lineage kinship extension", "Kinship extension of the Lineage ontology.", body, root=root)


def not_found_page() -> str:
    root = "/lineage-ontology/"
    body = (
        f'<h1 style="margin-top:48px">Page not found</h1><p class="lead">Nothing lives at this address.</p>'
        f'<div class="btns"><a class="btn primary" href="{root}">Lineage home</a>'
        f'<a class="btn" href="{root}lineage/">Ontology documentation</a></div>{footer(root)}'
    )
    return page("Not found · Lineage ontology", "Page not found", body, root=root)


def main(out: Path) -> None:
    if out.exists():
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    (out / "lineage" / VERSION).mkdir(parents=True)

    for name in ("lineage.owl", "lineage.ttl"):
        shutil.copy2(ONTOLOGY_DIR / name, out / name)
        shutil.copy2(ONTOLOGY_DIR / name, out / "lineage" / VERSION / name)
    for name in ("lineage-kinship.owl", "lineage-kinship.ttl", "catalog-v001.xml"):
        shutil.copy2(ONTOLOGY_DIR / name, out / name)
    shutil.copy2(ROOT / "report" / "lineage-report.pdf", out / "lineage-report.pdf")
    shutil.copy2(ROOT / "docs" / "assets" / "banner.svg", out / "assets" / "banner.svg")
    shutil.copy2(ROOT / "docs" / "assets" / "social-preview.png", out / "assets" / "social-preview.png")
    shutil.copy2(ROOT / "docs" / "screenshots" / "14-ontograf-family.png", out / "assets" / "ontograf-family.png")

    (out / ".nojekyll").write_text("")
    (out / "index.html").write_text(landing_page(), encoding="utf-8")
    (out / "lineage-kinship").mkdir()
    (out / "lineage-kinship" / "index.html").write_text(kinship_page(), encoding="utf-8")
    (out / "404.html").write_text(not_found_page(), encoding="utf-8")
    (out / "lineage" / "index.html").write_text(docs_page("../", versioned=False), encoding="utf-8")
    (out / "lineage" / VERSION / "index.html").write_text(docs_page("../../", versioned=True), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}/ "
          f"({len(classes)} classes, {len(obj_props)} object properties, {len(data_props)} data properties, "
          f"{len(individuals)} individuals)")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "site")
