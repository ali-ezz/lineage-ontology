# Everyone born before 1980 (scenario requirement) – FILTER on a typed date.

Source: [`queries/sparql/02-born-before-1980.rq`](../../queries/sparql/02-born-before-1980.rq)  
Rows: **11** on the inferred graph, 11 on the asserted file  
Status: PASS

```sparql
# Everyone born before 1980 (scenario requirement) – FILTER on a typed date.
# birthDate is xsd:dateTime (HermiT does not support xsd:date), so the
# comparison is against an xsd:dateTime literal.
# expected-rows-asserted: 11
# expected-rows-inferred: 11
PREFIX lin:  <https://ali-ezz.github.io/lineage-ontology/lineage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

SELECT ?person ?name ?birthDate
WHERE {
  ?person lin:birthDate ?birthDate ;
          rdfs:label ?name .
  FILTER (lang(?name) = "en")
  FILTER (?birthDate < "1980-01-01T00:00:00"^^xsd:dateTime)
}
ORDER BY ?birthDate
```

| person | name | birthDate |
|---|---|---|
| Mahmoud_ElMasry | Mahmoud El-Masry | 1928-03-14 |
| Fatma_Hassan | Fatma Hassan | 1932-07-21 |
| Khaled_Abdelrahman | Khaled Abdelrahman | 1950-12-12 |
| Ahmed_ElMasry | Ahmed El-Masry | 1952-01-10 |
| Mona_ElMasry | Mona El-Masry | 1955-05-25 |
| Aisha_Farouk | Aisha Farouk | 1956-09-03 |
| Youssef_ElMasry | Youssef El-Masry | 1960-08-30 |
| Nadia_Saleh | Nadia Saleh | 1963-02-14 |
| Mostafa_Ibrahim | Mostafa Ibrahim | 1976-08-08 |
| Omar_ElMasry | Omar El-Masry | 1978-04-18 |
| Hana_Abdelrahman | Hana Abdelrahman | 1979-06-09 |
