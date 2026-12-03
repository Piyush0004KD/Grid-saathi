# Grid-Saathi

Grid-Saathi is a Streamlit demo that simulates how a neighbourhood could manage an evening power shortage. It uses batteries first, then asks eligible households to pause flexible loads. All households, stations, and results are simulated.

## Run the app

Install Python 3.10 or newer, then run these commands from the project folder:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local URL shown in the terminal, usually `http://localhost:8501`.

## Simulation controls

Adjust the controls in the sidebar and click **Run Grid-Saathi**:

| Control | What it changes | Default |
| --- | --- | ---: |
| Electricity demand | Total neighbourhood demand in kW | 1,000 kW |
| Solar generation | Solar power available in kW | 275 kW |
| Grid supply | Power available from the grid in kW | 75 kW |
| Battery availability | Share of simulated station capacity available | 20% |
| Shortage duration | How long the simulated shortage lasts | 1.5 hours |
| Households on this feeder | Number of simulated homes and shops | 1,000 |
| Random seed | Makes the generated neighbourhood repeatable | 0 |
| Live weather | Optionally adjusts tonight's shortfall using Open-Meteo | Off |
| Weather city | Location used when live weather is enabled | Delhi |

The starting shortfall is `max(0, demand - solar generation - grid supply)`. Station output is also limited by an assumed 1.5 hours of usable battery energy; longer shortages reduce the sustained battery power.

## What the dashboard shows

- **Verdict and key figures:** whether the simulated resources cover the shortage, plus peak shortfall, battery energy used, households asked, and remaining gap.
- **Tonight chart:** the shortfall covered by batteries and paused household loads over the evening.
- **Neighbourhood map:** simulated stations and opted-in homes, with a time slider to see which loads are paused and where critical homes are.
- **Who was asked:** a table of selected homes and an explanation of why each was eligible.
- **Fairness over 30 evenings:** compares the fairness rules with a random-pick baseline using pause counts, cap and critical-load checks, charts, and maps.
- **Battery availability chart:** compares how often a gap remains at different battery availability levels.
- **Confirm, replace, and hand off:** a reply-rate slider (70% by default) controls simulated replies; missed replies trigger replacement asks, and helpers hand off after 20 minutes. Includes a timeline and event log.
- **Mock message log:** shows example English or Hindi message templates. Nothing is sent.
- **Sources and assumptions:** explains the simulated data and the assumptions behind the demo.

The fair selection simulation considers opted-in homes, skips critical loads, caps each home at two pauses per 30-day run, and rotates asks toward homes paused less often. The comparison baseline uses a random opted-in selection without the critical-load check or monthly cap.

## Scope and limitations

This is a simulation, not a utility control system. It does not enroll households, send SMS or calls, operate smart plugs or batteries, or connect to feeder controls. Replies and household delivery are simulated assumptions; STOP replies are not modeled. Map locations are generated around Kumaraswamy Layout, Bengaluru. The optional weather input uses Open-Meteo when reachable and falls back to the calculated shortfall otherwise. Hindi templates should be checked and corrected for encoding before use.
