# Number of children per parent – aggregate (COUNT + GROUP BY + ORDER BY).

Source: [`queries/sparql/03-children-per-parent.rq`](../../queries/sparql/03-children-per-parent.rq)  
Rows: **12** on the inferred graph, 12 on the asserted file  
Status: PASS

```sparql
# Number of children per parent – aggregate (COUNT + GROUP BY + ORDER BY).
# Children are found from their hasFather / hasMother links.
# expected-rows-asserted: 12
# expected-rows-inferred: 12
PREFIX lin:  <https://ali-ezz.github.io/lineage-ontology/lineage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

SELECT ?parent ?name (COUNT(DISTINCT ?child) AS ?children)
WHERE {
  ?child (lin:hasFather|lin:hasMother) ?parent .
  ?parent rdfs:label ?name .
  FILTER (lang(?name) = "en")
}
GROUP BY ?parent ?name
ORDER BY DESC(?children) ?name
```

| parent | name | children |
|---|---|---|
| Fatma_Hassan | Fatma Hassan | 3 |
| Laila_Mostafa | Laila Mostafa | 3 |
| Mahmoud_ElMasry | Mahmoud El-Masry | 3 |
| Omar_ElMasry | Omar El-Masry | 3 |
| Ahmed_ElMasry | Ahmed El-Masry | 2 |
| Aisha_Farouk | Aisha Farouk | 2 |
| Hana_Abdelrahman | Hana Abdelrahman | 2 |
| Khaled_Abdelrahman | Khaled Abdelrahman | 2 |
| Mona_ElMasry | Mona El-Masry | 2 |
| Mostafa_Ibrahim | Mostafa Ibrahim | 2 |
| Nadia_Saleh | Nadia Saleh | 1 |
| Youssef_ElMasry | Youssef El-Masry | 1 |
