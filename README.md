<div align="center">

# 🍯 HiveTrust

### Honey traceability that checks whether the record *could* be true

**Smart India Hackathon 2026** · Problem Statement **SIH26021** · Ministry of MSME
*Honey Chain: A blockchain-based system for honey traceability and smart beekeeping management*

<br>

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?style=for-the-badge&logo=flask&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-RandomForest-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)
![Solidity](https://img.shields.io/badge/Solidity-Sepolia-363636?style=for-the-badge&logo=solidity&logoColor=white)

![Status](https://img.shields.io/badge/status-working%20prototype-success?style=flat-square)
![Tests](https://img.shields.io/badge/tests-44%20passing-success?style=flat-square)
![Model](https://img.shields.io/badge/model-86%25%20accuracy-blue?style=flat-square)
![Calibrated](https://img.shields.io/badge/calibrated-7%2C066%20real%20readings-blue?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-lightgrey?style=flat-square)

</div>

---

## The problem

> In December 2020, the Centre for Science and Environment tested honey
> from India's leading brands. **10 of 13 failed** laboratory purity
> testing for sugar syrup.
>
> CSE then spiked pure honey with **50% sugar syrup** and submitted it
> for the tests India mandates. **It passed.**

The syrups now used are made from C3 plants such as rice and beet, whose
carbon-isotope signature closely matches natural honey — engineered
specifically to slip past the test. NMR spectroscopy catches them, and
has been mandatory for honey exported to the US since August 2020, but
is **not required for honey sold inside India**.

Syrup costs about ₹60/kg. Raw honey costs about ₹120/kg. The incentive
is obvious and the test is losing.

## The idea

**We stopped trying to test the product, and started verifying the event.**

Honey is a physical good:

- What leaves a hive must equal **the weight that hive loses**
- A jar cannot contain more honey than was **harvested into it**

Add syrup anywhere in that chain and mass appears from nowhere. That is
detectable with arithmetic — no laboratory, and no test for an adversary
to engineer around.

```mermaid
flowchart LR
    A["🐝 HIVE<br/>colony"] --> B["📡 SENSOR<br/>4 signals"]
    B --> C["🧠 AI<br/>risk · yield"]
    C --> D["⚖️ MATCH<br/>weight check"]
    D --> E["🔗 CHAIN<br/>SHA-256"]
    E --> F["✅ VERIFIED<br/>on-chain"]

    style D fill:#ffd166,stroke:#b8860b,stroke-width:3px,color:#000
    style F fill:#06d6a0,stroke:#06795c,stroke-width:2px,color:#000
```

The highlighted step is the one other traceability platforms do not have.

---

## What makes it different

| | Madhukranti | Trace platforms | **HiveTrust** |
|---|:---:|:---:|:---:|
| Registers supplier and origin | ✅ | ✅ | ✅ |
| Traces the batch | ✅ | ✅ | ✅ |
| Identifies the individual jar | ❌ | ❌ | ✅ |
| Survives a photocopied label | ❌ | ❌ | ✅ |
| **Cross-checks harvest against hive weight** | ❌ | ➖ | ✅ |
| Public receipt anyone can pull | ➖ | ❌ | ✅ |

> *"A QR code alone cannot establish authenticity — codes can be
> regenerated onto counterfeit packaging, and hive sensors are open to
> manipulation."*
> — Fujairah Honey Chain, *Information* 16(8):626, MDPI 2025

We agree. That is exactly why there are three layers:

| Layer | Answers |
|---|---|
| 🔑 **Lid code** | the copied label |
| ⚖️ **Weight match** | the faked sensor reading |
| ⛓️ **Public receipt** | the quietly edited record |

---

## The Harvest Integrity Engine

The core of the system. It reconciles three **independently sourced**
numbers:

| Source | Number | Who produces it |
|---|---|---|
| Hive scale | weight drop | a device |
| Extraction | honey extracted | measured at extraction |
| Operator | weight recorded | the person being audited |

When they disagree beyond sensor tolerance, the record is flagged with
the specific reason:

```
❌ MISMATCH
   6.00 kg more honey was recorded than extracted
   — unaccounted honey entering the batch
```

**Rules applied:**

- recorded **>** extracted → unaccounted honey entering the batch
- recorded **<** extracted → possible diversion before weighing
- extracted **>** hive weight drop → honey from an unrecorded source
- large extraction shortfall → unaccounted loss
- hive **gained** weight during extraction → physically impossible
- moisture **> 20%** → unripe or watered honey

**Cross-record checks** look across many records at once, where the
harder fraud lives. A single harvest can be made internally consistent
by anyone willing to write three numbers that agree. A whole season of
records that *also* agree with the number of hives on the ground is far
harder to fabricate.

- **Unaccounted origin** — everything batched from a hive vs everything
  ever harvested from it
- **Capacity exceeded** — seasonal total vs plausible per-hive output
- **Repeat offender** — distinguishes a pattern from a recording error

> Every verdict is computed **server-side**. The operator being audited
> cannot author their own result.

---

## Two credentials per jar

```mermaid
flowchart TD
    Q["📱 Public QR code"] --> P["Preview only<br/>product · origin · batch"]
    L["🔑 Lid code<br/>printed under the cap"] --> S["Server check"]
    P --> S
    S --> A["✅ AUTHENTIC"]
    S --> C["⚠️ POSSIBLE CLONE"]
    S --> F["❌ FAILED CODE"]

    style A fill:#06d6a0,color:#000
    style C fill:#ffd166,color:#000
    style F fill:#ef476f,color:#fff
```

The QR is public and safe to print — it gives away nothing a
counterfeiter could use. The second code is **never in the link**. So a
photocopied label yields a preview and a clone warning; only physical
possession of the sealed jar unlocks the full report.

---

## The AI, and how we calibrated it

A Random Forest returns a **risk class**, a **yield range**, and a
**plain-language reason**.

It trains on synthetic data, because no public hive telemetry exists for
Indian conditions or for *Apis cerana indica*. So we validated the
generator against real data — 7,066 *Apis mellifera* readings from an
instrumented apiary ([Zenodo 10.5281/zenodo.20399470](https://zenodo.org/records/20399470), CC-BY-4.0).

**It found two real errors in our model.**

Our temperature range was `18–42 °C`. Real interior temperature sits at
**35.2–38.0 °C, median 36.2, σ 0.4** — colonies thermoregulate the brood
nest tightly. Nearly every training sample was drawn from conditions no
living colony reaches. Interior humidity was similarly wrong: real
median **67.4%** against an assumed ideal of 60%.

| | original | after calibration |
|---|---:|---:|
| Held-out accuracy | 82.75% | **86.00%** |
| Healthy real colonies scored low-risk | 40.3% | **99.6%** |
| Chilled brood · overheating · dry · wet · idle | detected | **detected** |

A model that flags healthy beekeepers is one beekeepers learn to ignore.
The second row matters more than the first.

Reproduce it yourself:

```bash
python validate_against_real.py realdata/apis_hive2.csv
```

---

## Quick start

```bash
git clone https://github.com/aminul821/hive
cd hive
pip install -r requirements.txt

cp env.example .env          # add DATABASE_URL and HIVETRUST_SECRET_KEY

python smoke_test.py         # 44 tests, uses a throwaway database
python migrate_to_db.py      # create schema, import seed data
python train_model.py        # generate models/*.pkl
python app.py
```

Open **http://127.0.0.1:5000**

With `DATABASE_URL` unset it falls back to local SQLite, so the app runs
with no Supabase account.

> **Supabase note:** use the **Session pooler** string (port 5432), not
> "Direct connection" — the direct host is IPv6-only on the free tier
> and most hosts are IPv4-only. See [`MIGRATION.md`](MIGRATION.md).

---

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | service · database · model status |
| `GET /api/database` | full snapshot (lid codes excluded) |
| `POST /api/batches` · `GET /api/batches/<id>` | batch registry |
| `POST /api/bottles` · `GET /api/bottles/<token>` | bottle registry |
| `GET /api/qr/<token>` | scannable QR PNG |
| `POST /api/verify` | two-factor verification |
| `POST /api/sensor-data` · `GET /api/sensor-data/<id>` | telemetry |
| `POST /api/harvests` · `GET /api/harvests` | harvest records + verdict |
| `POST /api/harvests/evaluate` | dry-run check, nothing saved |
| `GET /api/integrity/audit` | supply-chain-wide audit |
| `POST /api/predict` | RandomForest risk + yield |
| `GET /api/blockchain/status` | on-chain record count |

## Project layout

```
├── app.py                    # Flask factory
├── config.py                 # Supabase connection handling
├── models.py                 # PostgreSQL schema
├── store.py                  # data access layer
├── integrity.py              # ⭐ the Harvest Integrity Engine
├── blockchain.py             # HoneyLedger, web3.py
├── ml_predictor.py           # inference
├── train_model.py            # calibrated synthetic generator
├── validate_against_real.py  # validates against real hive telemetry
├── smoke_test.py             # 44 tests
├── HoneyLedger.sol           # access-controlled ledger contract
├── routes/main.py            # API
└── static/js/app.js          # frontend
```

## Stack

| Layer | Technology |
|---|---|
| **Field** | ESP32 · SHT41 · HX711 load cell · IMU · solar + LoRa |
| **API** | Python 3 · Flask 3.1 · 9 services |
| **Data** | PostgreSQL (Supabase) · SQLAlchemy |
| **AI** | scikit-learn · RandomForest classifier + regressor |
| **Trust** | SHA-256 · Solidity · web3.py · Ethereum Sepolia |

---

## Feasibility

India produced **1,51,690 MT** of honey in 2025–26 and ranks **2nd
globally** in export volume. **₹250 crore** is committed under the
National Beekeeping and Honey Mission, and around **100 FPOs** already
aggregate beekeeper output.

| 50-hive cooperative | |
|---|---:|
| Honey produced | 900 kg/yr |
| Before — bulk @ ₹157/kg | ₹1.41 L |
| HiveTrust cost | ₹34,000 |
| After — verified @ ₹257/kg | ₹2.31 L |
| **Net gain** | **₹56,000/yr** |
| **Return per rupee spent** | **1.65×** |

At 1,000 hives the return rises to about **7×**. Running cost for a
100-hive pilot is ~₹2,170/month, of which the ledger is 7% — roughly ₹1
per record.

*The ₹100/kg uplift, 18 kg/hive/year, three-year node life and
one-node-per-five-hives ratio are our own assumptions, not observed
results. No revenue has been earned.*

---

## Honest limitations

Stated plainly, because they are the questions worth asking.

- **Sensors are simulated.** `simulate_sensors.py` posts to the same
  ingest endpoint real hardware would use. No hive is currently
  instrumented.
- **The model trains on synthetic data**, calibrated against real
  telemetry — not on labelled Indian hive data, which is not publicly
  available.
- **The contract is on Sepolia testnet.** Real chain, test currency.
- **Access control is new.** Dashboard and write routes need a Supabase login and a role, and devices can have their own keys. Devices not yet migrated still use the shared key, and public QR and verification routes remain open by design.
- **A blockchain proves a record was not altered after anchoring. It
  does not prove the record was true when written.** A beekeeper who
  records a false harvest weight produces a perfectly honest hash of a
  false record. Catching that is the integrity engine's job. The two
  mechanisms solve different halves of the problem and neither replaces
  the other.

---

## References

**Adulteration evidence** — Centre for Science and Environment, NMR study, December 2020
**Sector data** — DA&FW · National Bee Board · PIB · APEDA · NBHM · FSSAI
**Prior art** — Madhukranti Portal · NAFED Honey Corners · TraceX · FoodTraze
**Research** — *Information* 16(8):626, MDPI 2025
**Validation dataset** — [Zenodo 10.5281/zenodo.20399470](https://zenodo.org/records/20399470) (CC-BY-4.0)

Full notes in [`REFERENCES.md`](REFERENCES.md).

---

<div align="center">

**Team HexaDevelopers** · Smart India Hackathon 2026

*Traceability platforms record what was claimed to have happened.*
*HiveTrust tests whether the claim is physically possible.*

</div>

---

## Real-world research dataset integration (in progress)

HiveTrust is being extended beyond synthetic-only model development by evaluating the **MSPB 2.0 D5/D6 research dataset** hosted on Zenodo:

- Dataset record: [MSPB 2.0 — Zenodo record 21499431](https://zenodo.org/records/21499431)
- The D5/D6 archive checksum was checked against Zenodo's record metadata and matched:
  `md5:35530e66dcb9e70e426fffc83f2badfa`.
- The phenotypic workbook contains **59 colony records and 100 columns** in its Performance data sheet.
- Recorded outcomes and measurements include honey production, hive-weight observations, Varroa mite counts, sticky-board mite drop, brood surface area, hygienic behaviour, bee/brood frame counts, bee-cluster evaluations, Nosema spore counts and propolis production.
- The archive also contains a large sensor-data pickle (approximately 699 MiB). Its header identifies a protocol-5 pandas DataFrame pickle. It has **not yet been loaded or validated**.

### Current status

| Work item | Status |
|---|---|
| Download D5/D6 archive | Complete |
| Verify archive checksum against Zenodo metadata | Complete |
| Inspect phenotypic workbook and identify its two-row header | Complete |
| Inspect sensor pickle structure and columns | In progress |
| Establish sensor-to-colony / sensor-to-date mapping | Not yet established |
| Assess missingness, sampling intervals and data quality | Planned |
| Build leakage-safe training and evaluation datasets | Planned |
| Train and evaluate models on suitable real labels | Planned |
| Compare real-data models with the existing synthetic baseline | Planned |
| Validate performance on independent colonies / apiaries | Planned |
| Evaluate transfer to Indian beekeeping conditions | Planned |

### Planned machine-learning work

Subject to successful sensor/phenotype linkage and sufficient valid labels, candidate research tasks are:

1. **Honey-yield estimation** — predict a defined future or seasonal yield using only information available before the prediction date.
2. **Varroa infestation estimation** — estimate later mite counts or risk from earlier sensor and inspection observations.
3. **Colony-strength forecasting** — estimate later brood/bee-frame or cluster measurements.
4. **Nosema trend analysis** — investigate whether earlier observations contain useful signal for later spore-count measurements.

These are research directions, not completed model capabilities. A task will only be implemented if the dataset has a defensible target, adequate observations and a valid temporal relationship between inputs and outcomes.

### Data and evaluation safeguards

- Sensor readings are repeated observations from colonies; they must not be treated as independent colonies.
- Train/test splits will be grouped by colony, and temporal splits will be used where appropriate, to reduce colony and future-information leakage.
- Features recorded after a target measurement will not be used to predict that target.
- Missing values, inconsistent identifiers, sensor gaps and irregular sampling will be measured and documented rather than silently filled.
- The dataset's sensor identifiers must be mapped to the phenotypic workbook's hive / Nectar identifiers before supervised learning.
- The dataset is not evidence of model performance in Indian apiaries. Geographic, climate, species, management and sensor differences require external validation.
- The existing synthetic model remains a baseline until real-data training and independent evaluation are completed.
- Any pickle file will be handled cautiously. Matching a publisher checksum establishes file integrity relative to that archive; it does not make arbitrary pickle deserialization intrinsically safe.

### Product roadmap

The following are planned improvements, not promises of completed functionality:

**Data foundation**
- Finish parsing and documenting the MSPB sensor dataset.
- Create reproducible preprocessing and dataset-versioning scripts.
- Record feature definitions, units, timestamps, identifiers and missing-data rules.
- Keep research data separate from production beekeeper records.

**AI and analytics**
- Establish simple statistical baselines before complex models.
- Train only on defensible, labelled targets.
- Report sample counts, colony-level splits, metrics, confidence intervals and limitations.
- Compare model performance against the current synthetic baseline.
- Add model versioning, reproducible training and monitoring for data drift.
- Treat model outputs as decision support, not veterinary diagnosis.

**IoT and field validation**
- Define and test a documented sensor-ingestion format.
- Validate device identity, timestamp handling, calibration and missing-reading behaviour.
- Conduct controlled field pilots when hardware and participating apiaries are available.
- Compare sensor-derived estimates with beekeeper inspections and measured outcomes.

**Security and production readiness**
- Add per-device keys and hive ownership checks.
- Protect device credentials and rotate secrets.
- Add input validation, audit logging, backup and recovery procedures.
- Review smart-contract deployment, key management and transaction costs before any production-chain use.
- Conduct security and privacy reviews before onboarding real operators.

**Traceability and integrity**
- Continue testing harvest-to-hive and batch-to-bottle reconciliation.
- Document measurement tolerances and handling of sensor faults.
- Make clear that blockchain anchoring protects record integrity after submission; it does not independently prove the truth of the original measurement.

**Deployment and adoption**
- Validate the workflow with beekeepers, cooperatives and honey processors.
- Measure usability, operational cost and willingness to pay before setting commercial pricing.
- Do not claim commercial validation, production readiness or verified fraud prevention until demonstrated in field pilots.


## Login, roles and device keys

### Roles
| Role | How you get it | Access |
|---|---|---|
| Hive Owner (`beekeeper`) | "New hive owner? Create account" on the home page | Own gateways, batches, bottles, harvests and QR labels |
| Admin | Set in the database (below) | All data, plus Accounts, Assign Gateways and Device Keys |

Registration is open: anyone can create an owner account. An admin can disable it under **Accounts**.

Login is on the home page (`/`, or `/app`, which opens the login box). The session is not stored, so reloading the page signs you out.

### Setup
1. Set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `DATABASE_URL` and `HIVETRUST_SECRET_KEY` in `.env` (see `env.example`). For local runs also set `FLASK_ENV=development`.
2. Run the SQL files in `migrations/` in number order in the Supabase SQL Editor, if not already applied.
3. In Supabase Authentication: allow new sign-ups, and add your `/app` address (for example `http://localhost:5000/app`) to the Redirect URLs.
4. Run `python app.py` and open http://localhost:5000

### First admin
Create the user in Supabase Authentication, then run:

```sql
update public.user_profiles set role = 'admin'
where user_id = (select id from auth.users where email = 'admin@example.com');
```
It should report one updated row.

### Device keys
- **Admin → Device Keys → Generate** creates a key for one device. It is shown only once; the database keeps only its hash.
- The device sends it in the `X-Device-Key` header. It works only for that device.
- **Rotate** replaces the key and **Revoke** blocks the device. Both take effect at once.
- Devices without their own key still accept the shared `DEVICE_INGEST_KEY`. Remove that variable after every device has its own key.
- Apply `migrations/003_device_keys.sql` before running this version. Use HTTPS in production.

```bash
curl -X POST http://localhost:5000/api/sensor-data \
  -H "Content-Type: application/json" -H "X-Device-Key: YOUR_DEVICE_KEY" \
  -d '{"device_id":"YOUR_DEVICE_ID","temperature":34,"humidity":60,"weight":40,"activity":1}'
```

### Tests
The temporary database keeps tests away from Supabase:

```bash
(export DATABASE_URL=sqlite:////tmp/hive-test.db HIVETRUST_SECRET_KEY=test FLASK_ENV=development
 python -m unittest discover -s tests && python smoke_test.py)
```

## Rate limiting and account isolation
- Bottle verification limits (5 per bottle per 10 minutes, 60 per minute overall) are stored in the database, so they survive restarts and apply across workers. They use fixed windows.
- Owners see only their own batches, bottles, harvests and gateways. Batch details require login.
- A hive registered to another owner's gateway cannot be used in a batch, bottle or harvest.
- When a gateway is reassigned, the new owner sees only readings from that moment. The old owner loses access to the device; admins keep the full history. Batches and harvests stay with whoever created them.
- Gateways can be assigned only to active hive owners.
- Apply `migrations/004_rate_limits_and_owner_since.sql` before running this version.
- Cross-account checks: `tests/test_cross_account.py`.

## Smart contract deployment
`HoneyLedger.sol` accepts records only from approved writer wallets. The address deployed earlier has no access control, so deploy this version again:

1. In Remix, compile `HoneyLedger.sol` (Solidity 0.8.20 or later) and note the exact compiler and optimizer settings.
2. Deploy to Sepolia from an owner wallet.
3. Call `setWriter(<backend wallet address>, true)` if the backend uses a different wallet (recommended).
4. Verify the source on Etherscan with the same settings.
5. Set `HONEYLEDGER_CONTRACT_ADDRESS` to the new address and restart the app.

Records on the old contract stay there; they are not copied. Keep its address on file.
