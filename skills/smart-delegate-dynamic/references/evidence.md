# Choosing roles

The role assignments are preferences. Use the routing table in SKILL.md and the configured limits in roles.json. Keep workers independent, verify findings and use local calibration before changing assignments. The owner controls model changes.

## Review preferences

Use the light seats for routine reviews. Each checks correctness, requirements, coverage and affected callers. Reserve the full panel for critical work. Run the panel command with the actual author vendor to select reviewers. The optional quick review of small changes uses Terra.

## Model and access preferences

- Only `write-realism` grants Astra workspace writes, for realistic visualizations. All other OpenAI roles remain read-only.
- Sonnet is not used.
- One review seat per vendor; Astra and Sol are not both seated because they share a vendor.
- Code may be sent to all three vendors.

## Known failure modes the briefs counter

| Family | Failure | Counter in the launcher contract |
|---|---|---|
| Astra and Sol | Stopping early or omitting blockers | Each numbered item marked done or blocked; a required obstacles section |
| Astra | Over-engineering | Smallest change consistent with existing patterns |
| Neon | Careless slips; occasional fabrication; missed downstream effects | File, line and observed output for every claim; callers checked listed; what was not checked stated |
| Fable | Uses allowance quickly | Never a first call for writing; high effort, not higher |

## What would change a seat

- Twenty logged entries for the seat, with findings confirmed by a failing test or the user.
- A reviewer seat with no confirmed, unique findings across those entries is a candidate to change, unless the reviewed changes simply had few defects.
- A new model release from any vendor: re-read the vendor's notes and re-run the first live checks in [validation.md](validation.md).

