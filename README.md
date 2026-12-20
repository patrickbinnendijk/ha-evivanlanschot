# Evi van Lanschot for Home Assistant

Custom integration that follows the price of investment funds offered by
[Evi van Lanschot](https://www.evivanlanschot.nl), using its public API. No account is needed.

- Select a fund by name; add the integration again for each additional fund.
- Each fund gets a price sensor in EUR.
- Every price is kept permanently in Home Assistant's long-term statistics, stored on its own date.

Requires Home Assistant 2025.11 or newer, with the recorder enabled (the default).

## Installation

**HACS:** add `https://github.com/patrickbinnendijk/ha-evivanlanschot` as a custom repository of
type *Integration*, install **Evi van Lanschot** and restart Home Assistant.

**Manually:** copy `custom_components/evivanlanschot` to the `custom_components` folder in your
Home Assistant configuration directory and restart Home Assistant.

Then go to **Settings > Devices & services > Add integration**, search for **Evi van Lanschot**
and select a fund.

## Price history

When a fund is added, all prices the API offers are imported. For some funds that is three months
of daily prices. Others also have older prices, up to ten years back, at weekly or monthly
intervals. From then on, new prices are added every time the API is checked (every 6 hours).

Long-term statistics are not removed by the recorder's `purge_keep_days` setting, so the history
keeps growing after the API has dropped the older prices. If Home Assistant is offline for a
while, the missing days are filled in as long as the API still provides them.

To show the full history, use a **Statistics graph** card with the statistic named after the fund.
Its id is `evivanlanschot:` followed by the fund id in lower case:

```yaml
type: statistics-graph
title: Evi Go Offensief
entities:
  - evivanlanschot:nl0012671986
stat_types:
  - mean
period: day
days_to_show: 365
chart_type: line
```

Use this statistic rather than the sensor for long-term graphs. The sensor's own history starts
when you add the fund, and records when Home Assistant saw a price instead of the date the price
applies to.

Removing a fund from Home Assistant keeps its stored prices. They can be deleted under
**Developer tools > Statistics**.

## Sensor

The state is the most recently published price, usually that of the previous trading day or
earlier. Attributes:

| Attribute | Description |
| --- | --- |
| `fund_id` | The fund id used by the API |
| `price_date` | The date the price applies to |

## Development

```
pip install -r requirements_test.txt
pytest
```

The Home Assistant test tools do not support Windows; use Linux, macOS or WSL.

This project is not affiliated with Evi van Lanschot. The name and icon are the property of their owner.
