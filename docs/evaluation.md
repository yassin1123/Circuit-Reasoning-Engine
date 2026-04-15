# Evaluation

## Automated tests

```bash
pytest -q
```

Gold examples live in `examples/<name>/` with:

- `circuit.json` — input circuit
- `expected.json` — expected `block_types`, optional numeric checks, expected warning codes

Integration tests: `tests/test_integration_examples.py`.

## Harness CLI

```bash
python -m eval.harness
```

Runs the example integration suite via pytest and prints a short banner (exit code matches pytest).

## Adding a new gold case

1. Create `examples/my_case/circuit.json`.
2. Run the engine locally and capture `block_types` and key calculations.
3. Add `expected.json` with `block_types` (sorted set), optional `calculations_checks`, and `warning_codes` / `warning_codes_contains`.
