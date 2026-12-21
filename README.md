# Water Tracker

A Home Assistant integration for water usage you only find out about once a month, e.g. from your water provider's email. You enter each month's usage in litres, plus the cost if you want, in a sidebar panel. Water Tracker then shows it in the Energy dashboard, spread evenly over the days of that month.

## Install

1. In HACS, open the menu → **Custom repositories**, add this repository's URL with type **Integration**, then install **Water Tracker**.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration → Water Tracker** and give the water supply a name.

Requires Home Assistant 2026.10 or later.

## Entering a month

Open **Water Tracker** in the sidebar (admins only). Pick a month, enter its usage in litres and, optionally, its cost, then press **Save**.

- You can only enter months that have ended. Older months can be backfilled at any time.
- Saving a month that's already recorded replaces it. The form shows the old values first.
- Months with no usage entered show as **Missing** in the table and stay empty in the Energy dashboard; nothing is estimated.

## Energy dashboard

Go to **Settings → Dashboards → Energy → Water → Add water source**:

- **Water consumption**: pick *Water usage* (from Water Tracker).
- **Costs**: choose *Use an entity tracking the total costs* and pick *Water cost*.

These are long-term statistics rather than entities, so each month's usage can land in the month it belongs to instead of on the day you typed it in. See [docs/adr/0001](docs/adr/0001-external-statistics-for-energy-dashboard.md) for why.

## Sensors

For dashboards and automations (not for the Energy dashboard):

| Sensor | Value |
| --- | --- |
| Latest monthly usage | Usage of the most recent recorded month, in litres. Its `month` attribute says which month. |
| Latest monthly cost | Cost of that same month, if entered. |
| Missing months | How many months are missing between the first recorded month and last month. The `months` attribute lists them. |

## Reminder

If last month hasn't been entered by the 10th, a notification appears. It clears itself once you enter the month. You can change the day under the integration's **Configure** option.

## Removing

Deleting the integration also deletes its recorded months and its Energy dashboard statistics.

## Development

```sh
uv venv -p 3.14 .venv
uv pip install -p .venv --group test
.venv/bin/python -m pytest
```

Domain terms are defined in [GLOSSARY.md](GLOSSARY.md).
