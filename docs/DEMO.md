# Demo (2 to 3 minutes)

Say at the start: sensor data is **simulated** and this is a prototype.

Before recording: add device `SIM-001` (Device Keys), assign its gateway an owner,
generate its key and put `{"SIM-001": "<key>"}` in `sim_devices.json` (never commit it).
Use a new device (SIM-002, ...) if you run the demo again.

| Time | Screen | Say |
|---|---|---|
| 0:00 | Home page | Honey buyers cannot check where a bottle came from. |
| 0:20 | Terminal: `python simulate_sensors.py --demo --device SIM-001` | A hive node sends temperature, humidity and weight. |
| 0:45 | Dashboard, Hive alerts: Normal | Each hive is compared with its own history. |
| 1:00 | Press Enter, then Check again | A sudden weight drop raises an alert to inspect the hive. |
| 1:20 | Honey Batches: batch, bottle, print lid sticker | The lid code is shown once and stored only as a hash. |
| 1:50 | Scan the QR with a phone, enter the code | Basic details first, full record after the lid code. |
| 2:20 | Close | It proves the registered record, not purity. Next: field testing. |
