# Contributing

Thanks for your interest! This is a small personal project, kept
standard-library-only on purpose.

## Run it locally

```bash
python3 -m supply_chain_dashboard generate
python3 -m supply_chain_dashboard report
python3 -m supply_chain_dashboard build
python3 -m unittest discover -s tests -v
```

## Guidelines

- No external dependencies in the core package.
- Sample data must stay fictional and deterministic (fixed seed).
- New KPIs or charts need a test with hand-checkable numbers and, where
  SQL is involved, an entry in `sql/queries.sql`.
- Keep the dashboard a single self-contained HTML file.
