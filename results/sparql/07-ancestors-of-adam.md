# All ancestors of Adam El-Masry using the SPARQL transitive path (…)+ .

Source: [`queries/sparql/07-ancestors-of-adam.rq`](../../queries/sparql/07-ancestors-of-adam.rq)  
Rows: **6** on the inferred graph, 6 on the asserted file  
Status: PASS

```sparql
# All ancestors of Adam El-Masry using the SPARQL transitive path (…)+ .
# This is the query-time equivalent of the reasoner's transitive ancestorOf.
# expected-rows-asserted: 6
# expected-rows-inferred: 6
PREFIX lin:  <https://ali-ezz.github.io/lineage-ontology/lineage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

SELECT ?ancestor ?name ?generation
WHERE {
  lin:Adam_ElMasry (lin:hasFather|lin:hasMother)+ ?ancestor .
  ?ancestor rdfs:label ?name ;
            lin:generation ?generation .
  FILTER (lang(?name) = "en")
}
ORDER BY ?generation ?name
```

| ancestor | name | generation |
|---|---|---|
| Fatma_Hassan | Fatma Hassan | 1 |
| Mahmoud_ElMasry | Mahmoud El-Masry | 1 |
| Ahmed_ElMasry | Ahmed El-Masry | 2 |
| Aisha_Farouk | Aisha Farouk | 2 |
| Laila_Mostafa | Laila Mostafa | 3 |
| Omar_ElMasry | Omar El-Masry | 3 |
