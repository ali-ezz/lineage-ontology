# Grandchildren of Mahmoud through the inferred property hasGrandparent

Source: [`queries/sparql/08-grandchildren-inferred.rq`](../../queries/sparql/08-grandchildren-inferred.rq)  
Rows: **5** on the inferred graph, 0 on the asserted file  
Status: PASS

```sparql
# Grandchildren of Mahmoud through the inferred property hasGrandparent
# (property chain hasParent o hasParent). Nothing like this is asserted, so the
# query returns 0 rows on the raw file and 5 rows once HermiT's inferences are
# materialised – a direct demonstration of what the reasoner adds.
# expected-rows-asserted: 0
# expected-rows-inferred: 5
PREFIX lin:  <https://ali-ezz.github.io/lineage-ontology/lineage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

SELECT ?grandchild ?name
WHERE {
  ?grandchild lin:hasGrandparent lin:Mahmoud_ElMasry ;
              rdfs:label ?name .
  FILTER (lang(?name) = "en")
}
ORDER BY ?name
```

| grandchild | name |
|---|---|
| Hana_Abdelrahman | Hana Abdelrahman |
| Karim_ElMasry | Karim El-Masry |
| Omar_ElMasry | Omar El-Masry |
| Sara_ElMasry | Sara El-Masry |
| Tarek_Abdelrahman | Tarek Abdelrahman |
