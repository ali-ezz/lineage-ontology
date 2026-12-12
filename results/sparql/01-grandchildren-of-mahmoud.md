# Grandchildren of a specific person (scenario requirement).

Source: [`queries/sparql/01-grandchildren-of-mahmoud.rq`](../../queries/sparql/01-grandchildren-of-mahmoud.rq)  
Rows: **5** on the inferred graph, 5 on the asserted file  
Status: PASS

```sparql
# Grandchildren of a specific person (scenario requirement).
# Who are the grandchildren of Mahmoud El-Masry?
# Follows two parent links (hasFather | hasMother) upwards with a SPARQL
# property path, so it works on the asserted data in Protégé's SPARQL tab too.
# expected-rows-asserted: 5
# expected-rows-inferred: 5
PREFIX lin:  <https://ali-ezz.github.io/lineage-ontology/lineage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

SELECT ?grandchild ?name ?birthDate
WHERE {
  ?grandchild (lin:hasFather|lin:hasMother)/(lin:hasFather|lin:hasMother) lin:Mahmoud_ElMasry ;
              rdfs:label ?name ;
              lin:birthDate ?birthDate .
  FILTER (lang(?name) = "en")
}
ORDER BY ?birthDate
```

| grandchild | name | birthDate |
|---|---|---|
| Omar_ElMasry | Omar El-Masry | 1978-04-18 |
| Hana_Abdelrahman | Hana Abdelrahman | 1979-06-09 |
| Sara_ElMasry | Sara El-Masry | 1982-11-05 |
| Tarek_Abdelrahman | Tarek Abdelrahman | 1985-03-22 |
| Karim_ElMasry | Karim El-Masry | 1990-10-01 |
