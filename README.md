# 🍯 HiveTrust

**Honey traceability that checks whether a record *could* be true.**

Smart India Hackathon 2026 · Problem Statement SIH26021 · Ministry of MSME · Team HexaDevelopers

![Status](https://img.shields.io/badge/status-working%20prototype-orange) ![Python](https://img.shields.io/badge/Python-3.12-blue) ![Tests](https://img.shields.io/badge/tests-53%20unit%20%2B%2052%20smoke-green)

> **Status:** a working prototype, not a production system. Sensor data is simulated, no hive is instrumented and no revenue has been earned. See [Limitations](#limitations).

## The problem

In December 2020 the Centre for Science and Environment reported that 10 of 13 honey brands it tested failed tests for sugar syrup, and that some spiked samples passed the tests required in India.

## The idea

Instead of only testing the product, HiveTrust checks the harvest event:

- Honey taken from a hive should match the weight that hive lost.
- More honey should not be recorded than was extracted.

This catches inconsistent records. It does not prove purity, and it cannot catch a set of false numbers that agree with each other.

## Features

### Harvest integrity engine
The server computes every verdict; a `status` sent by the client is ignored. A record is flagged when:

- recorded weight differs from extracted weight beyond tolerance (0.5 kg or 5%)
- more was extracted than the hive's weight drop supports
- extraction falls more than 25% short of the drop
- the hive weight change is physically inconsistent
- moisture is above 20%

A separate **integrity audit** looks across many records and batches.

### Bottles and consumer verification
- Each bottle has a public QR token and a separate lid code, shown only once at creation.
- Scanning the QR shows basic details. The lid code unlocks the full record.
- Repeated use of a valid code is flagged as a possible clone.
- Attempts are limited to 5 per bottle per 10 minutes and 60 per minute overall, stored in the database (fixed windows).
- Owners can download or print QR labels.

### Accounts and roles
| Role | How you get it | Access |
|---|---|---|
| Consumer | No account needed | Bottle verification |
| Hive Owner (`beekeeper`) | "New hive owner? Create account" | Own gateways, batches, bottles, harvests, QR labels |
| Admin | Set in the database | All data, plus Accounts, Assign Gateways and Device Keys |

- Login is a popup on the home page. `/app` opens it directly.
- The session is not stored: reloading the page signs you out.
- Registration is open to anyone. An admin can disable an account.

### Account isolation
- Owners see only their own batches, bottles, harvests and gateways. Batch details require login.
- A hive registered to another owner's gateway cannot be used in a batch, bottle or harvest. Unregistered hive IDs are not restricted.
- After a gateway is reassigned, the new owner sees only newer readings. Admins keep the full history. Batches and harvests stay with their creator.
- Gateways can be assigned only to active hive owners.

### Sensor ingestion and device keys
- Endpoint for temperature, humidity, weight and activity readings.
- Admins can generate, rotate and revoke a key per device. Only its hash is stored.
- A device without its own key still accepts the shared `DEVICE_INGEST_KEY`.

### Analytics (API only unless noted)
- **Risk and yield prediction:** RandomForest trained on synthetic data (`/api/predict`). Run `train_model.py` first.
- **Anomaly screening:** compares a hive's latest reading with its own last 3 days. Experimental; needs enough history.
- **Sensor data quality:** flags gaps and suspicious telemetry.

None of these is a disease diagnosis, and the current home page does not display them.

### Ledger
- `HoneyLedger.sol` stores SHA-256 fingerprints on Ethereum Sepolia, not the records themselves.
- Harvest records and bottle verifications are anchored when blockchain settings are configured. If a write fails, the app still works.
- Only approved writer wallets can add records. Contracts deployed before this change have no access control.

## Architecture

```mermaid
flowchart LR
    C[Consumer scans QR] --> A[Flask API on Azure]
    K[Beekeeper / admin browser] --> A
    E[ESP32 hive node or simulator] -->|per-device key| A
    K -->|sign in| S[(Supabase Auth)]
    A --> D[(Supabase Postgres)]
    A -->|record hashes| L[Ethereum Sepolia]
```

## Quick start

```bash
git clone https://github.com/aminul821/hive
cd hive
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp env.example .env
python smoke_test.py       # uses a temporary database
python migrate_to_db.py    # creates schema, imports seed data
python train_model.py      # optional: prediction models
python app.py
```

Open http://localhost:5000

### Configuration (`.env`)
| Variable | Purpose |
|---|---|
| `FLASK_ENV=development` | Needed to run `python app.py` locally |
| `HIVETRUST_SECRET_KEY` | App secret |
| `DATABASE_URL` | Supabase Postgres (session pooler, port 5432). Unset uses local SQLite |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | Required for login |
| `DEVICE_INGEST_KEY` | Shared key for devices without their own |
| `PUBLIC_BASE_URL` | Address placed in QR codes |
| `INFURA_SEPOLIA_URL`, `HONEYCHAIN_PRIVATE_KEY`, `HONEYLEDGER_CONTRACT_ADDRESS` | Optional blockchain |

### Supabase setup
1. Run the SQL files in `migrations/` (001 to 004) in order in the SQL Editor.
2. Allow new sign-ups, and add your `/app` address to the Redirect URLs.
3. Create your admin user under Authentication, then run:

```sql
update public.user_profiles set role = 'admin'
where user_id = (select id from auth.users where email = 'admin@example.com');
```
It should report one updated row.

See [`MIGRATION.md`](MIGRATION.md) for database details. Use HTTPS in production.

### Smart contract deployment
1. Compile `HoneyLedger.sol` in Remix (Solidity 0.8.20 or later) and note the compiler and optimizer settings.
2. Deploy to Sepolia from an owner wallet.
3. If the backend uses a different wallet, call `setWriter(<backend address>, true)`.
4. Verify the source on Etherscan with the same settings.
5. Put the new address in `HONEYLEDGER_CONTRACT_ADDRESS` and restart.

Records on an earlier contract are not copied.

### Send a test reading
```bash
curl -X POST http://localhost:5000/api/sensor-data \
  -H "Content-Type: application/json" -H "X-Device-Key: YOUR_DEVICE_KEY" \
  -d '{"device_id":"YOUR_DEVICE_ID","temperature":34,"humidity":60,"weight":40,"activity":1}'
```

## API

| Endpoint | Access |
|---|---|
| `GET /api/health`, `GET /api/blockchain/status` | Public |
| `GET /api/bottles/<token>`, `GET /api/qr/<token>`, `POST /api/verify` | Public |
| `POST /api/harvests/evaluate`, `POST /api/predict` | Public, nothing saved |
| `POST /api/sensor-data` | Device key |
| `GET /api/me`, `/api/database`, `/api/stats` | Login |
| `GET /api/batches/<id>`, `GET /api/harvests`, `GET /api/integrity/audit` | Login, own data |
| `GET /api/sensor-data/<id>` (also `/quality`, `/anomaly`) | Login, own devices |
| `POST /api/batches`, `/api/bottles`, `/api/harvests` | Owner or admin |
| `/api/admin/...` | Admin |

## Tests
```bash
(export DATABASE_URL=sqlite:////tmp/hive-test.db HIVETRUST_SECRET_KEY=test FLASK_ENV=development
 python -m unittest discover -s tests && python smoke_test.py)
```
CI runs both on pull requests. The tests use SQLite, not Postgres, and do not exercise a live Supabase login or a live blockchain.

## Data and model results

Figures in this section are the team's earlier reported results. The tests above do not reproduce them.

- The synthetic generator was calibrated against 7,066 *Apis mellifera* readings ([Zenodo 20399470](https://zenodo.org/records/20399470), CC-BY-4.0).
- Accuracy on held-out **synthetic** data went from 82.75% to 86.00%. This is not field accuracy.
- Research on the [MSPB 2.0 dataset](https://zenodo.org/records/21499431) is in progress (`train_colony_strength.py`). No validated result is claimed.
- No model has been validated on Indian hives or *Apis cerana indica*.

More: [`docs/REAL_DATA_AI.md`](docs/REAL_DATA_AI.md), [`docs/REAL_DATA_AI_V2.md`](docs/REAL_DATA_AI_V2.md), [`docs/SENSOR_QUALITY_CHECKS.md`](docs/SENSOR_QUALITY_CHECKS.md).

## Limitations

- Sensors are simulated. The repository contains no hardware firmware; ESP32, load cell and LoRa are the intended design.
- `simulate_sensors.py` reads the device list without logging in, so it currently fails against the protected API.
- There is no screen or API for registering new gateways or devices; they come from seed data or the database.
- The older dashboard files (`templates/index.html`, `static/js/app.js`) are no longer served.
- A blockchain shows a record was not changed after anchoring, not that it was true when written.
- The lid code cannot prove the jar was not refilled after opening.
- No external security audit has been done.

## Business estimate (assumptions, not results)

For a 50-hive cooperative the team estimates about ₹56,000 a year in net gain. This assumes 18 kg per hive per year, a ₹100/kg price uplift for verified honey and a node cost that has not been proven in the field.

## Stack

Flask · SQLAlchemy · PostgreSQL (Supabase) · Supabase Auth · scikit-learn · Solidity · web3.py · Three.js

## Licence

No licence has been chosen yet and there is no `LICENSE` file. Please ask the authors before reusing the code. (`HoneyLedger.sol` carries an MIT identifier in its header.) Third-party datasets and libraries keep their own terms.

## References

Centre for Science and Environment, honey adulteration study (December 2020). Sector and research notes are in the team's references; validation datasets are linked above.
