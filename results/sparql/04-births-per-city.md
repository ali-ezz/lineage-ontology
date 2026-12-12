# How many family members were born in each city, and in which country?

Source: [`queries/sparql/04-births-per-city.rq`](../../queries/sparql/04-births-per-city.rq)  
Rows: **6** on the inferred graph, 6 on the asserted file  
Status: PASS

```sparql
# How many family members were born in each city, and in which country?
# Aggregate + a transitive property path (locatedIn+) from city to country.
# expected-rows-asserted: 6
# expected-rows-inferred: 6
PREFIX lin:  <https://ali-ezz.github.io/lineage-ontology/lineage#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

SELECT ?cityName ?countryName (COUNT(?person) AS ?births)
WHERE {
  ?person lin:bornIn ?city .
  ?city a lin:City ;
        rdfs:label ?cityName ;
        lin:locatedIn+ ?country .
  ?country a lin:Country ;
           rdfs:label ?countryName .
  FILTER (lang(?cityName) = "en" && lang(?countryName) = "en")
}
GROUP BY ?cityName ?countryName
ORDER BY DESC(?births) ?cityName
```

| cityName | countryName | births |
|---|---|---|
| Cairo | Egypt | 8 |
| Tanta | Egypt | 4 |
| Alexandria | Egypt | 3 |
| Giza | Egypt | 3 |
| London | United Kingdom | 1 |
| Mansoura | Egypt | 1 |
