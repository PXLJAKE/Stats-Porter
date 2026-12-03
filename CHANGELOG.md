# Changelog

## 0.3.0-beta.1 – fix

### Added

- **Fix tab**: pick a statistic and a day and see every hour, with missing hours marked.
  - **Replace a value**: give an hour a new consumption (meters) or a new value (measurements). For meters the hours after it keep their consumption; their running total moves along.
  - **Fill a gap**: missing hours of a meter share the consumption that arrived all at once after the gap; measurements get a straight line between the neighbours.
  - **Delete a time range** (needs Home Assistant 2026.11).
- Every change is shown in plain words before it is done, and saved in a backup first. Backups of imports and fixes share one list with **Undo**.

## 0.2.0-beta.1 – import

### Added

- **Import tab**: drop a CSV or Excel file on the page. Stats Porter recognises its own export, the format of the "Import Statistics" integration (klausj1) and simple files with a date column and a value column, with German or English numbers and dates.
- Choose where the values go (an existing statistic or a new one like `stats_porter:old_meter`) and what the numbers mean: measurements, meter readings, consumption per row or exact values. Meter readings and consumption are turned into the running total the energy dashboard needs, continuing from the hour before.
- A check before anything is written, explained in plain words: unreadable lines, wrong unit or kind, values from the last two hours, hours that get replaced, meter resets, gaps. Errors block the import, warnings and notes only inform.
- Before/after chart of the consumption per hour (or the value per hour for measurements).
- Later hours of a meter are shifted automatically, so there is no jump in the energy dashboard where the import ends.
- Automatic backup before every import (folder `stats_porter/backups`, the newest 30 are kept) and **Undo** with one click (needs Home Assistant 2026.11).

### Fixed

- Exported values no longer show float noise like 172.7999999999738.

## 0.1.0-beta.2 – names and time ranges

### Fixed

- Sensors are shown and exported with the name you see in Home Assistant instead of their entity ID.
- Daily, weekly and monthly exports no longer contain an extra period that starts exactly at the end of the chosen range (e.g. today in "Last 7 days").

## 0.1.0-beta.1 – export

First test version.

### Added

- **Export tab** on the Stats Porter page: choose statistics (search, filter by area and by kind: meters or measurements), a time range (today, yesterday, last 7 days, this or last month, this or last year, or your own range) and a resolution (5 minutes, hour, day, week, month).
- Two layouts: one column per sensor (easiest for Excel charts; meters show the consumption per period, measurements the average) or one row per value (every detail with the exact time zone, the format the import will read).
- CSV for German Excel (semicolon, decimal comma) or English Excel, and real Excel workbooks (XLSX) without extra packages.
- Preview of the first rows and the number of rows before downloading. The download uses a signed link that works for two minutes, also in the phone app.
- Action `stats_porter.export` for automations: writes the file into the folder `stats_porter` in the config folder, e.g. every first of the month for last month.
- Protection for small devices: exports with more than 200,000 rows are refused with a hint to choose a coarser resolution.

## Skeleton

- One click setup, Stats Porter page in the sidebar (administrators only), tests and checks.
