# Changelog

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
