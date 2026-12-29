
# 🍯 HiveTrust AI

**Honey traceability that checks whether a harvest record could be true.**

Smart India Hackathon 2026 · Problem Statement SIH26021 · Ministry of MSME · Team HexaDevelopers

![Status](https://img.shields.io/badge/status-working%20prototype-orange)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![CI](https://img.shields.io/github/actions/workflow/status/aminul821/hive/ci.yml?branch=main&label=CI)

> **Project status:** Working software prototype. Sensor readings are currently simulated. Physical hive hardware integration and field validation are still pending. This project is not a certified honey-purity testing system.

---

## 1. The Problem

Honey adulteration and unreliable supply-chain records make it difficult for consumers to establish the origin and authenticity of honey.

Traditional traceability systems often depend on manually entered information. If the original information is incorrect, storing it digitally or on a blockchain does not automatically make it trustworthy.

HiveTrust addresses this problem by connecting hive monitoring, harvest integrity checks, bottle-level verification and blockchain-backed records.

## 2. Our Solution

HiveTrust AI is a smart beekeeping and honey traceability platform designed to connect the journey of honey from the hive to the consumer.

The system combines:

- IoT-based hive monitoring.
- Harvest weight consistency validation.
- AI-assisted sensor anomaly screening.
- Honey batch and bottle traceability.
- Two-stage bottle verification.
- Blockchain fingerprint anchoring.

The central idea is simple:

**The amount of honey recorded as harvested should be consistent with the amount of honey extracted and the corresponding change in hive weight.**

This helps identify inconsistent records before they become part of a consumer-facing product history.

It does not independently prove honey purity or eliminate the possibility of deliberately fabricated but internally consistent data.

## 3. System Architecture

```mermaid
flowchart TD
    A[Smart Beehive] --> B[ESP32 / IoT Sensors]
    B --> C[Sensor Data Ingestion]
    C --> D[HiveTrust Flask Backend]

    D --> E[Supabase PostgreSQL]
    D --> F[AI Anomaly Screening]
    D --> G[Harvest Integrity Engine]

    G --> H[Harvest Records]
    H --> I[Honey Batch Registration]
    I --> J[Bottle Registration]

    J --> K[Public QR Token]
    J --> L[Hidden Lid Code]

    K --> M[Consumer Verification]
    L --> M

    M --> N[Detailed Honey Passport]
    M --> O[Verification Event]

    O --> P[Ethereum Sepolia]
    H --> P
```

### Technology flow

1. Sensors collect hive readings.
2. The backend receives authenticated device data.
3. Sensor readings are stored in PostgreSQL.
4. Anomaly screening compares readings against the hive's recent history.
5. Harvest records are evaluated for physical and numerical consistency.
6. Honey batches and bottles are registered.
7. Each bottle receives a public QR token and a separate hidden lid code.
8. Verification events can be anchored to Ethereum Sepolia.

## 4. Core Features

### 4.1 Harvest Integrity Engine

The backend evaluates harvest records instead of trusting a status supplied by the frontend.

It checks:

- Difference between recorded and extracted honey weight.
- Whether extraction exceeds the supported hive weight drop.
- Extraction significantly below the recorded weight drop.
- Physically inconsistent hive weight changes.
- Moisture values above the configured 20% threshold.
- Inconsistencies across multiple harvest records and batches.

The system uses configurable tolerances, including a 0.5 kg or 5% weight difference threshold.

An integrity audit can examine records across multiple harvests and batches.

### 4.2 Two-Stage Bottle Verification

Each bottle has two separate credentials.

| Credential | Purpose |
|---|---|
| Public QR token | Allows anyone to access basic product information |
| Hidden lid code | Unlocks detailed bottle and honey provenance information |

**Public QR verification**

Consumers can view basic information such as:

- Product name.
- Origin.
- Batch information.
- Harvest information.

**Hidden lid-code verification**

After entering the code inside the bottle cap, consumers can access the detailed honey record.

Security measures:

- Lid codes are generated during bottle registration.
- The original code is displayed only once at creation.
- Lid codes are stored as salted password hashes.
- Hidden codes are excluded from normal database and public API responses.
- Repeated successful verification attempts can trigger a possible-clone warning.
- Verification attempts are rate-limited.

The current rate limits are:

- 5 attempts per bottle per 10 minutes.
- 60 attempts globally per minute.

Repeated use is treated as a warning signal, not definitive proof of counterfeiting.

### 4.3 Bottle Labels

The system supports:

- Public QR label generation.
- QR label printing.
- Separate hidden lid-code sticker printing.
- Bottle identification using its public token.

The hidden lid code must be securely transferred to the physical inside-lid sticker and must not be published in public source code or API responses.

### 4.4 Smart Device Management

Administrators can manage registered IoT devices through the Device Keys interface.

Available operations:

- Register a new device.
- Associate a device with a hive and gateway.
- Generate a device-specific authentication key.
- Rotate an existing key.
- Revoke a device key.

Security:

- Each device can use its own authentication key.
- Only the hash of an issued device key is stored.
- Rotating a key immediately invalidates the old key.
- Revoked device keys cannot authenticate.
- The shared device key is restricted in production unless explicitly enabled for migration.

The backend exposes an administrative device-registration endpoint:

```http
POST /api/admin/devices
```

Device ingestion uses:

```http
POST /api/sensor-data
```

### 4.5 Hive Monitoring and Anomaly Screening

The dashboard includes an experimental Hive Alerts section.

It compares a device's recent sensor readings against its own historical readings.

The system can identify unusual changes in:

- Temperature.
- Humidity.
- Hive weight.

The anomaly screening feature requires sufficient historical data to establish a baseline.

It is designed to highlight readings that deserve inspection, not to diagnose bee diseases or identify their physical causes.

### 4.6 Sensor Data Quality

The platform includes sensor data quality checks to identify:

- Missing or irregular readings.
- Suspicious telemetry values.
- Potentially inconsistent sensor measurements.

These checks help distinguish potential hive changes from unreliable sensor data.

### 4.7 AI-Based Prediction

HiveTrust includes machine-learning components for risk and yield prediction.

Current implementation:

- RandomForest classification.
- RandomForest regression.
- Synthetic training data.
- Experimental sensor anomaly screening.

The synthetic generator was calibrated using published *Apis mellifera* readings.

Model outputs are experimental and should not be interpreted as validated field predictions.

### 4.8 Blockchain Traceability

HiveTrust uses an Ethereum smart contract to anchor SHA-256 fingerprints.

The blockchain stores fingerprints rather than complete honey records.

The implementation includes:

- Solidity smart contract.
- Ethereum Sepolia testnet integration.
- Record fingerprint generation.
- Approved writer-wallet access.
- Transaction hash recording.

Blockchain anchoring helps demonstrate that an anchored record has not subsequently been altered.

It cannot prove that the original information was true.

If blockchain writing fails, the application is designed to continue operating without making verification dependent on a successful transaction.

## 5. User Roles and Access Control

| Role | Permissions |
|---|---|
| Consumer | Public QR and bottle verification |
| Beekeeper | Own batches, bottles, harvests, gateways and associated device information |
| Admin | Administrative access, account management, device registration and key management |

### Account security

- Authentication is integrated with Supabase Auth.
- Roles are resolved and checked by the backend.
- Beekeepers are isolated from other owners' records.
- Administrative endpoints require admin authorization.
- Gateway ownership controls access to associated sensor information.
- Disabled accounts cannot use protected application functionality.

## 6. Database and Storage

HiveTrust uses PostgreSQL through Supabase for persistent application data.

Important database entities include:

- User profiles.
- Honey batches.
- Bottles.
- Verification events.
- Gateways.
- IoT devices.
- Device keys.
- Sensor readings.
- Harvest records.
- Hive inspections.

The storage layer uses SQLAlchemy for database operations.

SQLite is used for local testing.

Private bottle credentials and device authentication secrets are not returned through ordinary public database serialization.

## 7. Demo Mode

The repository includes a guided sensor simulation mode for demonstrations.

The demo can:

1. Send simulated stable sensor readings.
2. Establish a baseline for a registered test device.
3. Introduce a simulated hive-weight drop.
4. Allow the dashboard to display an anomaly alert.

Example:

```bash
python simulate_sensors.py --demo --device SIM-001
```

Before running:

- Register the test device through the Device Keys interface.
- Assign its gateway to an owner.
- Generate its device-specific key.
- Configure `sim_devices.json` locally with the device ID and key.
- Never commit the device key file to GitHub.

Use a fresh test device when repeating the demonstration if previous readings affect its baseline.

**Important:** These are simulated readings, not measurements collected from a physical beehive.

See [`docs/DEMO.md`](docs/DEMO.md) for the demonstration sequence.

## 8. Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Flask |
| ORM | SQLAlchemy |
| Database | PostgreSQL, Supabase |
| Authentication | Supabase Auth |
| Machine Learning | scikit-learn |
| Data Processing | Pandas, NumPy |
| Blockchain | Ethereum Sepolia |
| Smart Contract | Solidity |
| Blockchain Integration | web3.py |
| QR Generation | Python QRCode |
| IoT Controller (planned) | ESP32 |
| Hardware Integration (planned) | Sensors, load cell and gateway |

## 9. Repository Setup

### Prerequisites

- Python 3.12 recommended.
- Git.
- PostgreSQL or a local SQLite database.
- Supabase project for authentication and hosted database functionality.
- Optional Sepolia RPC endpoint and funded testnet wallet for blockchain integration.

### Installation

```bash
git clone https://github.com/aminul821/hive.git

cd hive

python3 -m venv venv
```

Activate the virtual environment.

**Linux / macOS**

```bash
source venv/bin/activate
```

**Windows PowerShell**

```powershell
venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create the environment file:

```bash
cp env.example .env
```

On Windows, you can use:

```powershell
Copy-Item env.example .env
```

Configure the required environment variables before starting the application.

### Local execution

```bash
python app.py
```

Open:

```text
http://localhost:5000
```

### Configuration

| Environment variable | Purpose |
|---|---|
| `FLASK_ENV` | Application environment |
| `HIVETRUST_SECRET_KEY` | Flask application secret |
| `DATABASE_URL` | Database connection URL |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_ANON_KEY` | Public Supabase authentication key |
| `DEVICE_INGEST_KEY` | Optional shared device key for migration or development |
| `ALLOW_SHARED_DEVICE_KEY` | Explicit production opt-in for shared-key compatibility |
| `PUBLIC_BASE_URL` | Public base URL used in QR links |
| `INFURA_SEPOLIA_URL` | Sepolia RPC endpoint |
| `HONEYCHAIN_PRIVATE_KEY` | Backend blockchain writer wallet |
| `HONEYLEDGER_CONTRACT_ADDRESS` | Deployed smart contract address |

Never commit `.env`, private keys, generated device keys or other credentials.

## 10. Supabase Setup

1. Create a Supabase project.
2. Configure the project URL and anon key.
3. Apply the SQL migration files in the `migrations/` directory in the required order.
4. Enable the required authentication signup functionality.
5. Configure the application redirect URL.
6. Create the initial administrative account.
7. Assign its admin role securely through the database.

Example administrative role assignment:

```sql
UPDATE public.user_profiles
SET role = 'admin'
WHERE user_id = (
    SELECT id
    FROM auth.users
    WHERE email = 'admin@example.com'
);
```

Replace the example email with the actual administrator account.

See [`MIGRATION.md`](MIGRATION.md) for database migration details.

## 11. Smart Contract Deployment

The project includes `HoneyLedger.sol`.

To deploy:

1. Open the contract in Remix.
2. Compile using Solidity 0.8.20 or later.
3. Deploy to Ethereum Sepolia using the owner wallet.
4. Configure the backend writer wallet as an approved writer using `setWriter`.
5. Verify the deployed contract source using matching compiler settings.
6. Configure the deployed address and RPC endpoint in `.env`.

Example:

```solidity
setWriter(backendWalletAddress, true);
```

Do not expose the backend private key.

The contract stores record fingerprints. Full application records remain in the database.

## 12. API Overview

| Endpoint | Access |
|---|---|
| `GET /api/health` | Public |
| `GET /api/blockchain/status` | Public |
| `GET /api/bottles/<token>` | Public |
| `GET /api/qr/<token>` | Public |
| `POST /api/verify` | Public, rate-limited |
| `POST /api/harvests/evaluate` | Public evaluation |
| `POST /api/predict` | Public prediction |
| `POST /api/sensor-data` | Device authentication |
| `GET /api/me` | Authenticated |
| `GET /api/database` | Authenticated |
| `GET /api/stats` | Authenticated |
| `GET /api/batches/<id>` | Authenticated, owner or admin |
| `GET /api/harvests` | Authenticated |
| `GET /api/integrity/audit` | Authenticated |
| `GET /api/sensor-data/<id>` | Authenticated, authorized device owner or admin |
| `GET /api/sensor-data/<id>/quality` | Authenticated |
| `GET /api/sensor-data/<id>/anomaly` | Authenticated |
| `POST /api/batches` | Beekeeper or admin |
| `POST /api/bottles` | Beekeeper or admin |
| `POST /api/harvests` | Beekeeper or admin |
| `POST /api/admin/devices` | Admin |
| `/api/admin/devices/<id>/key` | Admin |
| `/api/admin/devices/<id>/revoke` | Admin |
| `/api/admin/...` | Admin |

## 13. Testing and CI

The repository includes automated tests and an application smoke-test suite.

Run the tests locally:

```bash
export DATABASE_URL=sqlite:////tmp/hive-test.db
export HIVETRUST_SECRET_KEY=test
export FLASK_ENV=development

python -m unittest discover -s tests
python smoke_test.py
```

For Windows PowerShell:

```powershell
$env:DATABASE_URL="sqlite:///hive-test.db"
$env:HIVETRUST_SECRET_KEY="test"
$env:FLASK_ENV="development"

python -m unittest discover -s tests
python smoke_test.py
```

GitHub Actions runs the automated test workflow.

The latest checked workflow completed successfully.

**Testing scope and limitations:**

- Automated tests use SQLite.
- Tests do not establish compatibility with every live PostgreSQL deployment.
- Live Supabase authentication is not fully covered by the local test suite.
- Live Ethereum Sepolia transactions are not guaranteed by local tests.
- Hardware sensor behaviour requires separate physical testing.

## 14. Research and Model Limitations

The synthetic data generator was calibrated against 7,066 *Apis mellifera* readings.

Reference dataset:

[Zenodo – Dataset 20399470](https://zenodo.org/records/20399470)

Previously reported model accuracy on held-out synthetic data increased from 82.75% to 86.00%.

These figures are not real-world field accuracy.

Research using the [MSPB 2.0 dataset](https://zenodo.org/records/21499431) is ongoing.

No validated prediction accuracy is claimed for Indian beehives or *Apis cerana indica*.

Related research documentation:

- [`docs/REAL_DATA_AI.md`](docs/REAL_DATA_AI.md)
- [`docs/REAL_DATA_AI_V2.md`](docs/REAL_DATA_AI_V2.md)
- [`docs/SENSOR_QUALITY_CHECKS.md`](docs/SENSOR_QUALITY_CHECKS.md)

## 15. Current Limitations and Future Development

### Current limitations

- Physical hive sensors have not yet been integrated.
- Sensor readings used in demonstrations are simulated.
- No external security audit has been completed.
- AI models require real-world validation.
- Blockchain anchoring cannot establish the truth of the original data.
- A hidden lid code cannot independently prove that a bottle was not refilled after opening.
- The application is not a laboratory honey-purity testing system.

### Future development

- ESP32-based physical hive monitoring.
- Load-cell integration for hive weight measurements.
- Temperature and humidity sensor integration.
- LoRa-based communication between hive nodes and gateways.
- Solar-powered sensor nodes.
- Real-world dataset collection.
- AI model validation using field data.
- Improved device provisioning and hardware lifecycle management.
- Field trials with beekeepers and honey producers.

## 16. Business Potential

The team has explored a preliminary economic model for a 50-hive cooperative.

An estimated annual net gain of approximately ₹56,000 was calculated using assumptions about:

- Honey production per hive.
- Potential price uplift for traceable honey.
- Monitoring and node costs.

This is a theoretical estimate, not demonstrated revenue or a validated commercial result.

A field study is required to establish actual costs, benefits and adoption potential.

## 17. Team

**Team HexaDevelopers**

Smart India Hackathon 2026

Project: HiveTrust AI – HoneyChain

Problem Statement: SIH26021

## 18. Licence

No repository-wide licence has been selected yet, and the repository does not currently contain a `LICENSE` file.

Please contact the authors before reusing or redistributing the project.

Third-party libraries, datasets and components remain subject to their respective licences.

## 19. References

- Centre for Science and Environment – Honey adulteration study, December 2020.
- [Apis mellifera reference dataset – Zenodo](https://zenodo.org/records/20399470).
- [MSPB 2.0 dataset – Zenodo](https://zenodo.org/records/21499431).
- Ethereum Sepolia test network documentation.
- Supabase documentation.
- scikit-learn documentation.

---

**HiveTrust AI — From the hive to the consumer, building a more transparent honey supply chain.** 🐝
