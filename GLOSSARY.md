# Water Tracker

Records the household's water use from the provider's monthly emails so it can be shown alongside Home Assistant's other energy and utility data.

## Language

**Water Provider**:
The utility company that supplies the household's water and emails the monthly usage figures.
_Avoid_: Supplier, utility, water company

**Month**:
A calendar month (e.g. November 2026), which is the period each **Monthly Usage** covers.
_Avoid_: Billing period, billing cycle, period

**Monthly Usage**:
The total volume of water, in litres, that the **Water Provider** reports the household used during one **Month**.
_Avoid_: Reading, meter reading, consumption, value

**Monthly Cost**:
The total amount the **Water Provider** charges for one **Month**, entered by hand alongside the **Monthly Usage**. Optional.
_Avoid_: Bill, price, rate, charge

**Missing Month**:
A **Month** that has ended but has no **Monthly Usage** recorded for it.
_Avoid_: Gap, missing reading, unreported month
