# Parents-in-law and siblings-in-law of those who married into the family (UNION)

Source: [`queries/kinship/sparql/k03-in-laws.rq`](../../../queries/kinship/sparql/k03-in-laws.rq)  
Rows: **10** on the inferred graph, 0 on the asserted file  
Status: PASS

```sparql
# Parents-in-law and siblings-in-law of those who married into the family (UNION)
# expected-rows-asserted: 0
# expected-rows-inferred: 10
PREFIX lin: <https://ali-ezz.github.io/lineage-ontology/lineage#>

SELECT ?person ?relation ?relative WHERE {
  VALUES ?person { lin:Laila_Mostafa lin:Aisha_Farouk lin:Mostafa_Ibrahim }
  { ?person lin:hasParentInLaw ?relative . BIND("parent-in-law" AS ?relation) }
  UNION
  { ?person lin:hasSiblingInLaw ?relative . BIND("sibling-in-law" AS ?relation) }
}
ORDER BY ?person ?relation ?relative
```

| person | relation | relative |
|---|---|---|
| Aisha_Farouk | parent-in-law | Fatma_Hassan |
| Aisha_Farouk | parent-in-law | Mahmoud_ElMasry |
| Aisha_Farouk | sibling-in-law | Mona_ElMasry |
| Aisha_Farouk | sibling-in-law | Youssef_ElMasry |
| Laila_Mostafa | parent-in-law | Ahmed_ElMasry |
| Laila_Mostafa | parent-in-law | Aisha_Farouk |
| Laila_Mostafa | sibling-in-law | Sara_ElMasry |
| Mostafa_Ibrahim | parent-in-law | Khaled_Abdelrahman |
| Mostafa_Ibrahim | parent-in-law | Mona_ElMasry |
| Mostafa_Ibrahim | sibling-in-law | Tarek_Abdelrahman |
