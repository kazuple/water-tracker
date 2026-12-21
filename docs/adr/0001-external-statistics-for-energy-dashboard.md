# External statistics, not a sensor, feed the Energy dashboard

Each Monthly Usage and Monthly Cost is entered after its Month has ended, but it should show up spread evenly across the days of that Month. A sensor entity can't do this: the recorder builds statistics from state changes as they happen, so backdating a sensor's history would count the water twice. Instead, the integration writes external statistics (`water_tracker:<entry id>_water_usage` and `water_tracker:<entry id>_water_cost`, one pair per water supply) and rebuilds them from the recorded Months on every add, edit or delete. This is the same approach HA's Opower integration uses. Sensor entities still exist, but only for dashboards and automations.

## Considered Options

- **Sensor with `total_increasing`**: simplest, and matches the original "expose an entity" idea, but every Month's usage would land in the hour it was entered.
