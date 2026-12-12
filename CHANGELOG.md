# Changelog

This project follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-12

### Added

- OWL 2 DL family-tree ontology (RDF/XML and Turtle), generated from `scripts/build_ontology.py`.
- 18 classes, 14 object properties, 13 data properties and 46 individuals.
- 9 DL queries and 8 SPARQL queries with expected results.
- Automated validation with HermiT, run locally by `make validate` and in GitHub Actions.
- Design note, Protégé screenshots and README.
