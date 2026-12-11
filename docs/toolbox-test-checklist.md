# Hydrologic Toolbox test checklist: the dataretrieval 1.4 round

For Paul Duda, to test a new `hydrotoolbox_dataretrieval.exe` before it is
released. This round, named for dataretrieval 1.4, the first release to read
the new API, moves the CLI to dataretrieval 1.5, which reads the
USGS Water Data API v1 instead of v0, and builds the exe with a Water Data app
key in it, so Toolbox users need no key of their own.

The files the exe writes should not change. Run on the evening of 2026-12-09
(US time), this build and v0.1.0's code wrote byte-identical files for the six
README commands. v0.1.0's code ran on dataretrieval 1.3 and Python 3.12; the
dataretrieval 1.1.2 that the v0.1.0 exe bundles gave the same files. So the
main thing to confirm is that the Toolbox still reads everything as before.

Every expected response below was captured from this branch between 02:26 and
02:28 UTC on 2026-12-10 (the evening of 2026-12-09 in US time), with the save
folder replaced by the `C:\HTDR-test\...` folder each request names
([log](../examples/sandbox/dataretrieval_1_4/log.md), "checklist capture").
Record counts are what the service returned then; new data can raise them,
and a series can end later.

## Before you start

1. Unzip the build and open a Command Prompt (`cmd`) in the folder that holds
   `hydrotoolbox_dataretrieval.exe`. A build downloaded from a pull request's
   GitHub Actions run has the exe at the top of the zip; a release zip has it
   inside a `hydrotoolbox_dataretrieval` folder.

2. Make the test folder if it is missing: `mkdir C:\HTDR-test`.

3. Check the version:

   ```cmd
   hydrotoolbox_dataretrieval.exe --version
   ```

   It prints the version alone, such as `0.2.0`. For a release it matches the
   release name without the `v`. A pull-request build prints a development
   version ending in `+g` and a commit id, such as `0.1.1.dev12+g1a2b3c4`. That
   commit is the one GitHub made to test merging the pull request, so it does
   not match the newest commit on the pull request's branch.

4. Check that the app key is in the build:

   ```cmd
   hydrotoolbox_dataretrieval.exe xml-compat --debug --xml "<function"
   ```

   Among the debug lines is `[htdr-cli debug] Water Data app key: embedded`.
   A build without the key says `none`; report that, since a release must
   carry it. The key itself is never printed. The command also prints the
   error for this deliberately broken request, which starts with
   `<error>Invalid XML:`.

## 1. Station discovery

One request per data type, all using the README's example region (Mercator
bounds in north Georgia) and its Albers output projection. Each writes one
shapefile set (`.shp`, `.shx`, `.dbf`, `.prj`, `.cpg`).

### `discharge`

```cmd
hydrotoolbox_dataretrieval.exe xml-compat --xml "<function name='GetNWISStations'><arguments><DataType>discharge</DataType><SaveIn>C:\HTDR-test\stations_discharge</SaveIn><DesiredProjection>+proj=aea +ellps=GRS80 +lon_0=-96 +lat_0=23.0 +lat_1=29.5 +lat_2=45.5 +x_0=0 +y_0=0 +datum=NAD83 +units=m</DesiredProjection><region><northbc>4116087.71455496</northbc><southbc>3971380.60224013</southbc><eastbc>-9284994.6510355</eastbc><westbc>-9412819.34952669</westbc><projection>+x_0=0 +y_0=0 +lon_0=0 +lat_1=0 +proj=merc +ellps=WGS84 +no_defs</projection></region></arguments></function>"
```

Expected response:

```xml
<success><add_shape workflow="discharge">C:\HTDR-test\stations_discharge\discharge.shp</add_shape></success>
```

Shapefile: `discharge.shp`, 258 stations.

### `gw_daily`

```cmd
hydrotoolbox_dataretrieval.exe xml-compat --xml "<function name='GetNWISStations'><arguments><DataType>gw_daily</DataType><SaveIn>C:\HTDR-test\stations_gw_daily</SaveIn><DesiredProjection>+proj=aea +ellps=GRS80 +lon_0=-96 +lat_0=23.0 +lat_1=29.5 +lat_2=45.5 +x_0=0 +y_0=0 +datum=NAD83 +units=m</DesiredProjection><region><northbc>4116087.71455496</northbc><southbc>3971380.60224013</southbc><eastbc>-9284994.6510355</eastbc><westbc>-9412819.34952669</westbc><projection>+x_0=0 +y_0=0 +lon_0=0 +lat_1=0 +proj=merc +ellps=WGS84 +no_defs</projection></region></arguments></function>"
```

Expected response:

```xml
<success><add_shape workflow="gw_daily">C:\HTDR-test\stations_gw_daily\daily.shp</add_shape></success>
```

Shapefile: `daily.shp`, 48 stations. The file is `daily.shp`, as in v0.1.0,
although the workflow is `gw_daily`.

### `gw_periodic`

```cmd
hydrotoolbox_dataretrieval.exe xml-compat --xml "<function name='GetNWISStations'><arguments><DataType>gw_periodic</DataType><SaveIn>C:\HTDR-test\stations_gw_periodic</SaveIn><DesiredProjection>+proj=aea +ellps=GRS80 +lon_0=-96 +lat_0=23.0 +lat_1=29.5 +lat_2=45.5 +x_0=0 +y_0=0 +datum=NAD83 +units=m</DesiredProjection><region><northbc>4116087.71455496</northbc><southbc>3971380.60224013</southbc><eastbc>-9284994.6510355</eastbc><westbc>-9412819.34952669</westbc><projection>+x_0=0 +y_0=0 +lon_0=0 +lat_1=0 +proj=merc +ellps=WGS84 +no_defs</projection></region></arguments></function>"
```

Expected response:

```xml
<success><add_shape workflow="gw_periodic">C:\HTDR-test\stations_gw_periodic\periodic.shp</add_shape></success>
```

Shapefile: `periodic.shp`, 365 stations. Check the `constructi` field (the
well construction date): `YYYY-MM-DD` where the date is known to the day or
the year (a year alone is written as 1 January). Where only the month is
known, it is blank, as v0.1.0 wrote it.

## 2. Add data

One request per workflow, for the stations the project's tests use. Each
writes one CSV.

### `discharge` (`GetNWISDailyDischarge`)

```cmd
hydrotoolbox_dataretrieval.exe xml-compat --xml "<function name='GetNWISDailyDischarge'><arguments><SaveIn>C:\HTDR-test\add_discharge</SaveIn><stationid>02225500</stationid></arguments></function>"
```

Expected response:

```xml
<success><add_data type="CSV" subtype="discharge" stationid="02225500">C:\HTDR-test\add_discharge\discharge_02225500.csv</add_data></success>
```

CSV: `discharge_02225500.csv`, 34,357 rows from `1903-06-24,1740.0,Approved,`,
ending on 2026-12-08 or later.

### `gw_daily` (`GetNWISDailyGroundwater`)

```cmd
hydrotoolbox_dataretrieval.exe xml-compat --xml "<function name='GetNWISDailyGroundwater'><arguments><SaveIn>C:\HTDR-test\add_gw_daily</SaveIn><stationid>324209082430201</stationid></arguments></function>"
```

Expected response:

```xml
<success><add_data type="CSV" subtype="gw_daily" stationid="324209082430201">C:\HTDR-test\add_gw_daily\gw_daily_324209082430201.csv</add_data></success>
```

CSV: `gw_daily_324209082430201.csv`, 15,427 rows from
`1980-09-25,129.73,Approved,`, ending on 2026-12-09 or later.

### `gw_periodic` (`GetNWISPeriodicGroundwater`)

```cmd
hydrotoolbox_dataretrieval.exe xml-compat --xml "<function name='GetNWISPeriodicGroundwater'><arguments><SaveIn>C:\HTDR-test\add_gw_periodic</SaveIn><stationid>410947071344803</stationid></arguments></function>"
```

Expected response:

```xml
<success><add_data type="CSV" subtype="gw_periodic" stationid="410947071344803">C:\HTDR-test\add_gw_periodic\gw_periodic_410947071344803.csv</add_data></success>
```

CSV: `gw_periodic_410947071344803.csv`, 245 rows. Check three things in it,
the parts of the periodic file the new API changed and this build restores:

- In the second header line, `construction_date` reads `1989-09-21`.
- The `time` column reads `1989-10-25T12:00:00+00:00` in the first row
  (12:00 UTC where the time of day is unknown) and `2014-01-31T20:00:00+00:00`
  in the last.
- The body has 21 columns, the same as v0.1.0, from `time` to
  `field_measurement_id`.

## 3. Two functions in one request

The Toolbox can send several `<function>` blocks at once. This one runs
station discovery and add-data together:

```cmd
hydrotoolbox_dataretrieval.exe xml-compat --xml "<function name='GetNWISStations'><arguments><DataType>discharge</DataType><SaveIn>C:\HTDR-test\bundle</SaveIn><DesiredProjection>+proj=aea +ellps=GRS80 +lon_0=-96 +lat_0=23.0 +lat_1=29.5 +lat_2=45.5 +x_0=0 +y_0=0 +datum=NAD83 +units=m</DesiredProjection><region><northbc>4116087.71455496</northbc><southbc>3971380.60224013</southbc><eastbc>-9284994.6510355</eastbc><westbc>-9412819.34952669</westbc><projection>+x_0=0 +y_0=0 +lon_0=0 +lat_1=0 +proj=merc +ellps=WGS84 +no_defs</projection></region></arguments></function><function name='GetNWISDailyDischarge'><arguments><SaveIn>C:\HTDR-test\bundle</SaveIn><stationid>02225500</stationid></arguments></function>"
```

Expected response, one line:

```xml
<success><add_shape workflow="discharge">C:\HTDR-test\bundle\discharge.shp</add_shape><add_data type="CSV" subtype="discharge" stationid="02225500">C:\HTDR-test\bundle\discharge_02225500.csv</add_data></success>
```

## 4. An invalid request

A request with no `SaveIn`:

```cmd
hydrotoolbox_dataretrieval.exe xml-compat --xml "<function name='GetNWISDailyDischarge'><arguments><stationid>02225500</stationid></arguments></function>"
```

Expected response, with exit code 1 (`echo %ERRORLEVEL%` prints `1`):

```xml
<error>Missing required tag: SaveIn</error>
```

## 5. In the Toolbox

Repeat sections 1 and 2 from inside the Toolbox, as in your June 2026 test:
create a project, discover stations for all three data types, and add data for
a station of each type. Nothing should look different from v0.1.0.

## Expected differences from v0.1.0

From the comparison of 2026-12-09
([log](../examples/sandbox/dataretrieval_1_4/log.md), "2026-12-09
regeneration"):

- **In the files the exe writes: none.** All 23 files from the six README
  commands were byte-identical to v0.1.0's output the same day.
- **The exe's name**, already agreed: `hydrotoolbox_dataretrieval.exe`, in a
  `hydrotoolbox_dataretrieval` folder and `hydrotoolbox_dataretrieval.zip`. It
  was `hydrologic_toolbox_data_retrieval_cli.exe`.
- **The app key.** Requests carry the key USGS issued for this exe, so they
  count against that key's request limit rather than the lower limit for
  requests without a key.
- **Dates are read as UTC.** A request's start and end dates are read as UTC
  dates. dataretrieval 1.4 read them in the computer's own time zone. No
  Toolbox request sends a date range, so this reaches only direct `add-data`
  runs with `--start-date` or `--end-date`.

Against the older sample outputs in `dist/outputs/` (2026-05-27), v0.1.0 and
this build differ in the same ways: the quoted ID fields in the CSV header
line (the quoting fix made at the Toolbox team's request in June 2026, for
station 04193500), the five newer columns in the
periodic body, and a latitude the source now rounds (`32.077139`). Those
sample outputs will be refreshed once you sign off.

## Answered on issue #22

- **The Toolbox finds its critical fields by name:** `time`, `value`,
  `parameter_code` and `unit_of_measure` (Paul Duda, 2026-12-10). It stores
  any other columns with the data. So a column the service adds later cannot
  shift the ones the Toolbox reads, and this build still writes v0.1.0's 21
  periodic columns.

## Open questions

- How does the Toolbox read the discharge and daily CSVs, whose columns are
  `Time`, `Daily values`, `Approval status` and `Qualifier`? Paul's answer on
  issue #22 (2026-12-10) names the periodic fields. These columns are the
  same as in v0.1.0, so nothing changes either way.
- Should a construction date known only to the month be written as
  `YYYY-MM-01` instead of blank? That would fill 26 blank dates in the sample
  `periodic.shp` without changing its layout.
