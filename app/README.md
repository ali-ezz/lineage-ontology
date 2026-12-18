# Lineage Explorer

A local web app over the Lineage ontology (`ontology/lineage.owl` plus the
kinship extension `ontology/lineage-kinship.owl`). The backend loads both files
with Owlready2, reasons once with HermiT and caches the results. The front end
is plain HTML, CSS and JavaScript with inline SVG, and it uses no external
libraries, fonts or map tiles, so it runs fully offline.

```bash
make app            # http://127.0.0.1:8404/ (about 7 s of HermiT reasoning first)
make test-app       # 44 API tests (pytest)
make test           # make validate (102 checks) + make test-app
```

On macOS you can also double-click `Open Lineage Explorer.command` in the folder
above the repository. It starts the server if needed, waits until it is ready
and opens the browser. Stop the server with `pkill -f app/server.py`.

The ontology files are **never written**. Added people and asserted facts live
in memory for the session only. **Reset** removes them and re-reasons the
original ontology.

## Features

| Tab | What it shows |
|---|---|
| Family tree | All 4 generations with marriages (⚭) and parent links, blue for male and pink for female, dashed outlines for deceased people. The EN / ع toggle switches every label to Arabic (`rdfs:label@ar`). Drag to pan and scroll to zoom. |
| Person card | Opens when you click a person. It shows the data values, the classes and the relations, grouped (parents, spouse & siblings, ancestry, aunts/uncles/cousins, in-laws, places). Asserted facts are grey. Facts HermiT inferred are violet and tagged *inferred by HermiT*. |
| Why? | For an inferred relation or class, shows the chain of asserted facts that produces it, e.g. `Adam hasFather Omar`, `Omar hasFather Ahmed` ⇒ `Adam hasGrandparent Ahmed`, with the axiom or SWRL rule used. **Show on tree** highlights the path. |
| Relationship finder | Pick two people to get a sentence such as "Mahmoud is Adam's great-grandfather." or "Ziad is Adam's second cousin.", the connecting chain, and the properties HermiT inferred between the two. |
| Queries | One-click TA-demo queries plus every saved query in `queries/`, each with its DL or SPARQL text and a results table (asserted vs inferred). Also a free **DL class expression** box (answered by HermiT) and a **SPARQL** box (runs over the *reasoned* graph: asserted plus inferred triples). |
| Edit & break it | Add a person (re-reasons and lists the new inferences and classifications). **Try to break it** buttons assert one contradicting fact each: HermiT rejects it, the app shows *Inconsistent – rejected, change undone* with the reason, and the change is dropped. |
| Map & timeline | Birthplaces drawn from `lin:latitude` / `lin:longitude` on bundled outlines (Egypt, a Nile Delta zoom, the UK), plus a timeline of births, marriages and deaths. |

The stats strip at the top shows people, generations, couples, classes,
properties, SWRL rules, asserted triples, inferred facts and HermiT time.

## How it works

- `lineage_app/kb.py` is the knowledge base. It merges the base ontology and
  the extension into one N-Triples document (the same loader that
  `scripts/validate.py` uses) and builds an Owlready2 world. It runs
  `sync_reasoner_hermit(infer_property_values=True)` and keeps the asserted
  graph and the reasoned graph side by side. A fact counts as *inferred* when
  it is in the reasoned graph but not in the asserted one.
- Named-class and `property value individual` DL queries are read from
  HermiT's output. Anonymous class expressions such as `hasChild min 2 Person`
  each get a helper class `Qn ≡ expression` in a second world, which HermiT
  reasons in parallel with the main one.
- **Why?** searches paths over the asserted graph (`hasFather` / `hasMother`
  read up or down, `marriedTo`, `siblingOf`, and shared parents for rule S1),
  guided by each property's definition. For example, `hasSecondCousin` is
  `hasParent ∘ hasParent ∘ hasBloodSibling ∘ hasChild ∘ hasChild`. It returns
  the shortest matching chain.
- Each edit is a few extra triples appended to the ontology text before it is
  re-reasoned. A new person also gets `owl:differentFrom` every existing
  individual, so the unique-name assumption and rule S1 still hold. If HermiT
  raises an inconsistency, the edit is discarded and the previous cached state
  stays.
- `server.py` is a small Flask app. It starts listening only after the first
  reasoning run, so `/api/health` answering means the app is ready.

### API

| Method | Path | |
|---|---|---|
| GET | `/api/health`, `/api/bootstrap`, `/api/tree`, `/api/stats` | status, tree, stats, places, timeline, form options |
| GET | `/api/person/<id>` | person card (asserted vs inferred) |
| GET | `/api/why?s=&p=&o=` | derivation of an inferred fact (`p=rdf:type` for classes) |
| GET | `/api/relationship?a=&b=` | relationship sentence and path |
| GET | `/api/queries`, `/api/query/<id>[?year=]` | saved queries and their results |
| POST | `/api/dl` `{expr}`, `/api/sparql` `{query}` | free DL / SPARQL |
| POST | `/api/person`, `/api/assert` `{s,p,o}`, `/api/break/<key>`, `/api/reset` | in-memory edits |

## Demo script (about 5 minutes)

1. **Family tree.** Point out the 4 generations, the colours and the marriage
   rings. Click **ع** to show the Arabic labels, then **EN** to switch back.
2. Click **Adam El-Masry**. The card shows 6 asserted facts in grey and 16
   inferred ones in violet: `hasParent`, `hasGrandparent`, `descendantOf`,
   `hasSecondCousin` Salma and Ziad, `hasAunt` Sara. His classes include
   *Grandchild*, *Egyptian-born* and *Living person*, all inferred.
3. Click **Why?** next to *hasSecondCousin Ziad*. The chain is
   Adam → Omar → Ahmed → (sibling) Mona → Hana → Ziad, with the property
   chain axiom. Click **Show on tree** to see the path in amber.
4. Open **Mona El-Masry** and click the *Orphan* and *Widowed* class pills.
   SWRL rules S6 and S7 apply: both parents have a death date, and her husband
   Khaled died in 2019.
5. **Relationship finder.** Click the examples *Mahmoud → Adam*
   ("great-grandfather"), *Ziad → Adam* ("second cousin"), *Laila → Aisha*
   ("daughter-in-law") and *Khaled → Omar* ("uncle by marriage").
6. **Queries.** Click *Ancestors of Adam* (6, all inferred) and
   *hasChild min 2* (10). For *Born before a year*, type 1960 (6 rows). Then
   click *Children per parent*, *Grandchildren of Mahmoud*, *First cousins of
   Omar* (Hana, Karim, Tarek) and *Orphans*. Optionally run a free DL
   expression such as `Person and hasChild some (hasChild some Uncle)`.
7. **Edit & break it.** Click **Fill example**, then **Add & re-reason**.
   Samir, a 4th child of Mahmoud and Fatma, is classified *Orphan* and *Uncle*.
   HermiT infers about 40 new facts (Omar hasUncle Samir, …). He appears on the
   tree with a green dashed outline.
8. Click **Give Adam a second father**. The red banner reads *Inconsistent –
   rejected, change undone*, because hasFather is Functional and Omar ≠ Mostafa.
   Try **Make Karim his own sibling** (irreflexive) and **Declare Adam Female**
   (disjoint classes).
9. **Map & timeline.** Show where the family was born (click Cairo) and the
   lifespans with marriages and deaths.
10. Click **Reset**: the ontology is back to the original 20 people, and
    nothing was ever written to disk.
