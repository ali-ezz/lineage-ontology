# First-cousin pairs, each listed once (FILTER)

Source: [`queries/kinship/sparql/k01-first-cousin-pairs.rq`](../../../queries/kinship/sparql/k01-first-cousin-pairs.rq)  
Rows: **8** on the inferred graph, 0 on the asserted file  
Status: PASS

```sparql
# First-cousin pairs, each listed once (FILTER)
# Run on the inferred graph; nothing here is asserted.
# expected-rows-asserted: 0
# expected-rows-inferred: 8
PREFIX lin: <https://ali-ezz.github.io/lineage-ontology/lineage#>

SELECT ?person ?cousin WHERE {
  ?person lin:hasFirstCousin ?cousin .
  FILTER (STR(?person) < STR(?cousin))
}
ORDER BY ?person ?cousin
```

| person | cousin |
|---|---|
| Hana_Abdelrahman | Karim_ElMasry |
| Hana_Abdelrahman | Omar_ElMasry |
| Hana_Abdelrahman | Sara_ElMasry |
| Karim_ElMasry | Omar_ElMasry |
| Karim_ElMasry | Sara_ElMasry |
| Karim_ElMasry | Tarek_Abdelrahman |
| Omar_ElMasry | Tarek_Abdelrahman |
| Sara_ElMasry | Tarek_Abdelrahman |
