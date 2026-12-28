# HiveTrust Demo/Test Mode

HiveTrust includes a safe integrity demonstration runner:

```bash
python demo_integrity.py
```

Run one scenario:

```bash
python demo_integrity.py --scenario clean
python demo_integrity.py --scenario forged
python demo_integrity.py --scenario duplicate
python demo_integrity.py --scenario cross-hive
```

## Scenarios

- **clean** — consistent hive weight drop, extracted weight and recorded weight; expected MATCH.
- **forged** — extracted weight conflicts with hive weight drop and recorded weight; expected MISMATCH.
- **duplicate** — repeated mismatched harvest events; expected repeat-offender review signal.
- **cross-hive** — one harvest event covers two hives but has only one event-level recorded weight; expected attribution gap, never full credit to both hives.

## Safety boundary

The runner uses synthetic in-memory dictionaries and calls the same pure-Python integrity functions as the application. It does not connect to Flask, Supabase/Postgres, SQLite, or the blockchain. It does not create, modify, or delete production records. Every result is marked `test_data: true` and `persisted: false`.

These scenarios validate detection behaviour, not real-world fraud. A repeat-offender signal is not proof of fraud, and a multi-hive attribution gap means the schema does not contain per-hive extracted weights.
