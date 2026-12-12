# All married couples with their wedding date, each couple listed once.

Source: [`queries/sparql/05-married-couples.rq`](../../queries/sparql/05-married-couples.rq)  
Rows: **6** on the inferred graph, 6 on the asserted file  
Status: PASS

```sparql
# All married couples with their wedding date, each couple listed once.
# marriedTo is symmetric but only one direction is asserted, so the query
# matches both directions and keeps the husband (Male) on the left.
# expected-rows-asserted: 6
# expected-rows-inferred: 6
PREFIX lin:  <https://ali-ezz.github.io/lineage-ontology/lineage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

SELECT DISTINCT ?husbandName ?wifeName ?marriageDate
WHERE {
  { ?husband lin:marriedTo ?wife } UNION { ?wife lin:marriedTo ?husband }
  ?husband a lin:Male ; rdfs:label ?husbandName ; lin:marriageDate ?marriageDate .
  ?wife    a lin:Female ; rdfs:label ?wifeName .
  FILTER (lang(?husbandName) = "en" && lang(?wifeName) = "en")
}
ORDER BY ?marriageDate
```

| husbandName | wifeName | marriageDate |
|---|---|---|
| Mahmoud El-Masry | Fatma Hassan | 1950-06-01 |
| Ahmed El-Masry | Aisha Farouk | 1976-10-15 |
| Khaled Abdelrahman | Mona El-Masry | 1977-04-20 |
| Youssef El-Masry | Nadia Saleh | 1988-07-07 |
| Omar El-Masry | Laila Mostafa | 2006-09-09 |
| Mostafa Ibrahim | Hana Abdelrahman | 2008-02-14 |
