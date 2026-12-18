"""API tests for Lineage Explorer (run with `make test-app`)."""

import re
from pathlib import Path

import pytest

from conftest import ROOT, digest

RESULTS = ROOT / "results"


def get(client, url):
    r = client.get(url)
    assert r.status_code == 200, r.get_json()
    return r.get_json()


def post(client, url, body=None):
    r = client.post(url, json=body or {})
    assert r.status_code == 200, r.get_json()
    return r.get_json()


# ---------------------------------------------------------------------------
# start-up, tree, stats
# ---------------------------------------------------------------------------
def test_startup_is_fast(app):
    assert app.config["STARTUP_SECONDS"] < 20


def test_health_and_static(client):
    assert get(client, "/api/health")["ok"] is True
    page = client.get("/")
    assert page.status_code == 200 and b"Lineage Explorer" in page.data
    for name in ("app.js", "app.css", "geo.js"):
        assert client.get(f"/static/{name}").status_code == 200


def test_no_external_resources():
    """The demo runs offline: no CDN links in the front end."""
    for f in (ROOT / "app" / "static").glob("*"):
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"""(src|href)=["']https?://""", text), f.name
        assert "cdn" not in text.lower(), f.name


def test_tree_has_four_generations(client):
    people = {p["id"]: p for p in get(client, "/api/tree")["people"]}
    assert len(people) == 20
    assert {p["generation"] for p in people.values()} == {1, 2, 3, 4}
    adam = people["Adam_ElMasry"]
    assert (adam["father"], adam["mother"], adam["gender"]) == ("Omar_ElMasry", "Laila_Mostafa", "M")
    assert people["Mahmoud_ElMasry"]["spouses"] == ["Fatma_Hassan"]
    assert people["Mahmoud_ElMasry"]["died"] == 2001
    assert people["Adam_ElMasry"]["label"]["ar"] == "آدم المصري"
    assert "GreatGrandparent" in people["Mahmoud_ElMasry"]["badges"]


def test_stats(client):
    s = get(client, "/api/stats")
    assert (s["people"], s["generations"], s["couples"], s["deceased"], s["rules"]) == (20, 4, 6, 3, 7)
    assert s["consistent"] and s["inferred"] > 300


def test_places_and_timeline(client):
    places = {p["id"]: p for p in get(client, "/api/bootstrap")["places"]["places"]}
    assert places["Cairo"]["lat"] == pytest.approx(30.0444) and places["London"]["lon"] < 0
    assert "Adam_ElMasry" in places["Cairo"]["born"]
    events = get(client, "/api/bootstrap")["timeline"]["events"]
    kinds = [e["kind"] for e in events]
    assert (kinds.count("birth"), kinds.count("marriage"), kinds.count("death")) == (20, 6, 3)


# ---------------------------------------------------------------------------
# person card: asserted vs inferred
# ---------------------------------------------------------------------------
def relations(card):
    return {(r["prop"], r["target"]): r["inferred"] for g in card["groups"] for r in g["relations"]}


def test_card_splits_asserted_and_inferred(client):
    card = get(client, "/api/person/Adam_ElMasry")
    rel = relations(card)
    assert rel[("hasFather", "Omar_ElMasry")] is False            # asserted
    assert rel[("siblingOf", "Mariam_ElMasry")] is False
    assert rel[("hasParent", "Omar_ElMasry")] is True              # inferred
    assert rel[("hasGrandparent", "Ahmed_ElMasry")] is True
    assert rel[("descendantOf", "Mahmoud_ElMasry")] is True
    assert rel[("hasSecondCousin", "Ziad_Ibrahim")] is True
    assert rel[("hasAunt", "Sara_ElMasry")] is True
    assert rel[("hasBloodSibling", "Yasmin_ElMasry")] is True
    types = {t["name"]: t["inferred"] for t in card["types"]}
    assert types["Male"] is False and types["Grandchild"] is True and types["EgyptianBorn"] is True
    assert card["counts"]["inferred"] > card["counts"]["asserted"]


def test_card_inferred_classes(client):
    mona = {t["name"]: t["inferred"] for t in get(client, "/api/person/Mona_ElMasry")["types"]}
    assert mona["Orphan"] and mona["Widowed"] and mona["Aunt"] and mona["Mother"]
    mahmoud = {t["name"] for t in get(client, "/api/person/Mahmoud_ElMasry")["types"]}
    assert {"Grandparent", "GreatGrandparent", "Father", "ParentOfMany", "DeceasedPerson"} <= mahmoud
    laila = relations(get(client, "/api/person/Laila_Mostafa"))
    assert laila[("hasParentInLaw", "Ahmed_ElMasry")] is True
    assert laila[("hasSiblingInLaw", "Sara_ElMasry")] is True


def test_unknown_person_is_404(client):
    assert client.get("/api/person/Nobody").status_code == 404


# ---------------------------------------------------------------------------
# Why?
# ---------------------------------------------------------------------------
def why(client, s, p, o):
    return get(client, f"/api/why?s={s}&p={p}&o={o}")


def test_why_grandparent(client):
    w = why(client, "Adam_ElMasry", "hasGrandparent", "Ahmed_ElMasry")
    assert [s["asserted"] for s in w["steps"]] == ["Adam_ElMasry hasFather Omar_ElMasry",
                                                   "Omar_ElMasry hasFather Ahmed_ElMasry"]
    assert "hasParent ∘ hasParent" in w["rule"]
    assert w["chain"] == "Adam → hasParent Omar → hasParent Ahmed ⇒ Adam hasGrandparent Ahmed"


def test_why_second_cousin_and_uncle(client):
    w = why(client, "Adam_ElMasry", "hasSecondCousin", "Ziad_Ibrahim")
    assert w["found"] and w["steps"][0]["from"] == "Adam_ElMasry" and w["steps"][-1]["to"] == "Ziad_Ibrahim"
    assert [s["relation"] for s in w["steps"]][:2] == ["hasParent", "hasParent"]
    w = why(client, "Karim_ElMasry", "hasUncle", "Ahmed_ElMasry")
    assert w["found"] and any(s["asserted"] == "Ahmed_ElMasry a Male" for s in w["steps"])


def test_why_classes(client):
    w = why(client, "Mona_ElMasry", "rdf:type", "Widowed")
    facts = [s["asserted"] for s in w["steps"]]
    assert "Khaled_Abdelrahman deathDate 2019-03-03" in facts and "Mona_ElMasry isLiving true" in facts
    w = why(client, "Mahmoud_ElMasry", "rdf:type", "GreatGrandparent")
    assert len(w["steps"]) == 3
    w = why(client, "Adam_ElMasry", "rdf:type", "EgyptianBorn")
    assert w["steps"][-1]["asserted"] == "CairoGovernorate locatedIn Egypt"


def test_why_asserted_fact(client):
    assert why(client, "Adam_ElMasry", "hasFather", "Omar_ElMasry")["asserted"] is True


# ---------------------------------------------------------------------------
# queries: counts match queries/ headers and the generated results/
# ---------------------------------------------------------------------------
def result_count(q) -> int:
    sub = "kinship/" if q["id"].startswith("k") else ""
    kind = "dl" if q["lang"] == "DL" else "sparql"
    md = RESULTS / f"{sub}{kind}" / re.sub(r"\.(txt|rq)$", ".md", q["file"])
    return int(re.search(r"(?:Results|Rows): \*\*(\d+)\*\*", md.read_text(encoding="utf-8"))[1])


def test_every_saved_query_matches_results(client):
    queries = get(client, "/api/queries")
    assert len(queries) == 26
    assert sum(q["demo"] is not None for q in queries) == 10
    for q in queries:
        r = get(client, f"/api/query/{q['id']}")
        expected = len(q["expected"]) if isinstance(q["expected"], list) else q["expected"]
        assert r["count"] == expected == result_count(q), q["id"]
        if q["lang"] == "DL":
            assert sorted(row[0] for row in r["rows"]) == q["expected"], q["id"]


@pytest.mark.parametrize("year,count", [(1980, 11), (1960, 6), (1930, 1), (2030, 20)])
def test_born_before_year(client, year, count):
    r = get(client, f"/api/query/sparql:02-born-before-1980.rq?year={year}")
    assert r["count"] == count


def test_free_dl_and_sparql(client):
    r = post(client, "/api/dl", {"expr": "Person and hasChild some (hasChild some Uncle)"})
    assert sorted(row[0] for row in r["rows"]) == ["Fatma_Hassan", "Mahmoud_ElMasry"]
    assert post(client, "/api/dl", {"expr": "Orphan"})["count"] == 3
    assert client.post("/api/dl", json={"expr": "hasChild some ("}).status_code == 400
    r = post(client, "/api/sparql", {"query": "SELECT ?c WHERE { lin:Omar_ElMasry lin:hasFirstCousin ?c }"})
    assert sorted(row[0] for row in r["rows"]) == ["Hana_Abdelrahman", "Karim_ElMasry", "Tarek_Abdelrahman"]
    assert r["graph"] == "reasoned" and r["asserted_count"] == 0
    assert client.post("/api/sparql", json={"query": "SELECT ?x WHERE {"}).status_code == 400
    bad = "SELECT * WHERE { SERVICE <http://example.org/sparql> { ?s ?p ?o } }"
    assert client.post("/api/sparql", json={"query": bad}).status_code == 400


# ---------------------------------------------------------------------------
# relationship finder
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("a,b,sentence", [
    ("Mahmoud_ElMasry", "Adam_ElMasry", "Mahmoud is Adam's great-grandfather."),
    ("Adam_ElMasry", "Mahmoud_ElMasry", "Adam is Mahmoud's great-grandson."),
    ("Ziad_Ibrahim", "Adam_ElMasry", "Ziad is Adam's second cousin."),
    ("Sara_ElMasry", "Adam_ElMasry", "Sara is Adam's aunt."),
    ("Adam_ElMasry", "Sara_ElMasry", "Adam is Sara's nephew."),
    ("Hana_Abdelrahman", "Omar_ElMasry", "Hana is Omar's first cousin."),
    ("Karim_ElMasry", "Ziad_Ibrahim", "Karim is Ziad's first cousin once removed."),
    ("Mariam_ElMasry", "Yasmin_ElMasry", "Mariam is Yasmin's sister."),
    ("Fatma_Hassan", "Mahmoud_ElMasry", "Fatma is Mahmoud's wife."),
    ("Laila_Mostafa", "Aisha_Farouk", "Laila is Aisha's daughter-in-law."),
    ("Aisha_Farouk", "Laila_Mostafa", "Aisha is Laila's mother-in-law."),
    ("Khaled_Abdelrahman", "Omar_ElMasry", "Khaled is Omar's uncle by marriage."),
    ("Mostafa_Ibrahim", "Tarek_Abdelrahman", "Mostafa is Tarek's brother-in-law."),
])
def test_relationship_sentences(client, a, b, sentence):
    r = get(client, f"/api/relationship?a={a}&b={b}")
    assert r["sentence"] == sentence
    assert r["path"][0] == a and r["path"][-1] == b


def test_relationship_lists_hermit_properties(client):
    r = get(client, "/api/relationship?a=Ziad_Ibrahim&b=Adam_ElMasry")
    assert "hasSecondCousin" in r["hermit"]


# ---------------------------------------------------------------------------
# edits: add a person, inconsistency is rejected and undone, reset
# ---------------------------------------------------------------------------
SAMIR = {"first": "Samir", "last": "El-Masry", "arabic": "سمير المصري", "gender": "M",
         "born": "1965-04-02", "bornIn": "Tanta", "father": "Mahmoud_ElMasry", "mother": "Fatma_Hassan"}


def test_add_person_is_classified(client, app):
    r = post(client, "/api/person", SAMIR)
    assert r["ok"] and r["subject"] == "Samir_ElMasry"
    new_types = {t[2] for t in r["new_types"] if t[0] == "Samir_ElMasry"}
    assert {"Orphan", "Uncle", "EgyptianBorn", "LivingPerson"} <= new_types
    assert ["Omar_ElMasry", "hasUncle", "Samir_ElMasry"] in r["new_facts"]
    assert ["Ahmed_ElMasry", "hasBloodSibling", "Samir_ElMasry"] in r["new_facts"]
    assert r["state"]["stats"]["people"] == 21 and r["state"]["stats"]["edits"] == 1
    samir = next(p for p in r["state"]["tree"]["people"] if p["id"] == "Samir_ElMasry")
    assert samir["added"] and samir["generation"] == 2
    assert get(client, "/api/relationship?a=Samir_ElMasry&b=Adam_ElMasry")["sentence"] == \
        "Samir is Adam's great-uncle."
    assert get(client, "/api/query/kdl:k04-orphans.txt")["count"] == 4
    w = why(client, "Omar_ElMasry", "hasUncle", "Samir_ElMasry")
    assert any("SWRL S1" in s["note"] for s in w["steps"])
    # reset brings back the original ontology
    r = post(client, "/api/reset")
    assert r["state"]["stats"]["people"] == 20 and r["state"]["stats"]["edits"] == 0
    assert client.get("/api/person/Samir_ElMasry").status_code == 404


@pytest.mark.parametrize("key,reason", [
    ("second-father", "Functional"),
    ("own-sibling", "irreflexive"),
    ("parent-loop", "asymmetric"),
    ("female-adam", "disjoint"),
    ("second-wife", "max 1"),
])
def test_breaking_is_rejected_and_undone(client, app, key, reason):
    kb = app.config["KB"]
    before = len(kb.state["ag"])
    r = post(client, f"/api/break/{key}")
    assert r["ok"] is False and r["undone"] is True
    assert reason in r["reason"]
    assert len(kb.state["ag"]) == before and kb.edits == []
    assert r["state"]["stats"]["consistent"] is True


def test_rejected_edit_keeps_earlier_edits(client, app):
    post(client, "/api/person", SAMIR)
    r = post(client, "/api/assert", {"s": "Samir_ElMasry", "p": "hasFather", "o": "Omar_ElMasry"})
    assert r["ok"] is False and "Functional" in r["reason"]
    assert r["state"]["stats"]["edits"] == 1 and r["state"]["stats"]["people"] == 21


def test_inconsistent_new_person_is_rejected(client):
    r = post(client, "/api/person", {**SAMIR, "first": "Bad", "father": "Mona_ElMasry", "mother": ""})
    assert r["ok"] is False and "Female" in r["reason"]
    assert r["state"]["stats"]["people"] == 20


def test_consistent_assertion_is_kept(client):
    r = post(client, "/api/assert", {"s": "Karim_ElMasry", "p": "marriedTo", "o": "Salma_Ibrahim"})
    assert r["ok"] and ["Salma_Ibrahim", "marriedTo", "Karim_ElMasry"] in r["new_facts"]


def test_add_person_validation(client):
    assert client.post("/api/person", json={"first": "", "gender": "M", "born": "1990-01-01"}).status_code == 400
    assert client.post("/api/person", json={"first": "X", "gender": "M", "born": "1990"}).status_code == 400


def test_ontology_files_never_modified(files_before):
    """Runs last in this module: every edit above stayed in memory."""
    assert digest() == files_before
