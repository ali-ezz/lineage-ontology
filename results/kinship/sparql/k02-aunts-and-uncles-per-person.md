# Number of aunts and uncles per person (COUNT, GROUP BY)

Source: [`queries/kinship/sparql/k02-aunts-and-uncles-per-person.rq`](../../../queries/kinship/sparql/k02-aunts-and-uncles-per-person.rq)  
Rows: **10** on the inferred graph, 0 on the asserted file  
Status: PASS

```sparql
# Number of aunts and uncles per person (COUNT, GROUP BY)
# expected-rows-asserted: 0
# expected-rows-inferred: 10
PREFIX lin: <https://ali-ezz.github.io/lineage-ontology/lineage#>

SELECT ?person (COUNT(DISTINCT ?relative) AS ?auntsAndUncles) WHERE {
  ?person lin:hasAuntOrUncle ?relative .
}
GROUP BY ?person
ORDER BY DESC(?auntsAndUncles) ?person
```

| person | auntsAndUncles |
|---|---|
| Hana_Abdelrahman | 2 |
| Karim_ElMasry | 2 |
| Omar_ElMasry | 2 |
| Sara_ElMasry | 2 |
| Tarek_Abdelrahman | 2 |
| Adam_ElMasry | 1 |
| Mariam_ElMasry | 1 |
| Salma_Ibrahim | 1 |
| Yasmin_ElMasry | 1 |
| Ziad_Ibrahim | 1 |
