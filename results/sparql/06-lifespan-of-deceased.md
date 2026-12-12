# Deceased family members and their age at death (computed with YEAR()).

Source: [`queries/sparql/06-lifespan-of-deceased.rq`](../../queries/sparql/06-lifespan-of-deceased.rq)  
Rows: **3** on the inferred graph, 3 on the asserted file  
Status: PASS

```sparql
# Deceased family members and their age at death (computed with YEAR()).
# expected-rows-asserted: 3
# expected-rows-inferred: 3
PREFIX lin:  <https://ali-ezz.github.io/lineage-ontology/lineage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

SELECT ?name ?birthDate ?deathDate ((YEAR(?deathDate) - YEAR(?birthDate)) AS ?ageAtDeath)
WHERE {
  ?person lin:deathDate ?deathDate ;
          lin:birthDate ?birthDate ;
          rdfs:label ?name .
  FILTER (lang(?name) = "en")
}
ORDER BY ?birthDate
```

| name | birthDate | deathDate | ageAtDeath |
|---|---|---|---|
| Mahmoud El-Masry | 1928-03-14 | 2001-11-02 | 73 |
| Fatma Hassan | 1932-07-21 | 2010-05-09 | 78 |
| Khaled Abdelrahman | 1950-12-12 | 2019-03-03 | 69 |
