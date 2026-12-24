# 0004: PyYAML for OpenAPI and configuration chunking

- **Status:** Proposed
- **Date:** 2026-12-24
- **Author:** @shreeyasriram10

## Problem

The OpenAPI and configuration chunkers (issue #24) have to read YAML and JSON and
report exact 1-based line ranges for every chunk. The standard library has no YAML
parser, and its JSON parser does not report where a value starts or ends.

## Options considered

1. **PyYAML.** Its composer returns a syntax tree with line marks and builds no
   Python objects. It also reads JSON, so one code path covers both formats.
2. **ruamel.yaml.** Supports YAML 1.2 and keeps comments, but has a larger API that
   is meant for editing files. We only read them.
3. **A line-based parser of our own.** No dependency, but quoting, block text,
   anchors and flow syntax are easy to get wrong, and a wrong range cites the wrong
   evidence.

## Decision

Use PyYAML and call only `yaml.compose` with `SafeLoader`. JSON files are first
checked with the `json` module, so YAML syntax in a `.json` file is an error.

## Cost

One package without dependencies of its own, MIT-licensed and widely used. The pure
Python parser takes about 2.5 seconds for a 900 KB OpenAPI file, and the default
limit is 1 MB.

## Consequences

Tags cannot create objects and aliases are not expanded, because values are never
constructed. PyYAML follows YAML 1.1, which matters for values such as `yes`, but
the chunkers use only the text of names. Revisit if large files make ingestion slow.
