# Refreshing the data

The page reads one file, `site/salmon.json`. Never edit it by hand. It is built by:

    python3 scripts/update.py

That pulls river levels from USGS and merges in the fish counts from `data/counts.json`, stopping if the counts look wrong.

## Fish counts, edited in `data/counts.json`

| What | Where it comes from |
|---|---|
| `stations`, `weekly` (Shasta, Scott, Bogus, Shovel, Jenny) | CDFW weekly in-season update, as reported at https://www.siskiyou.news/category/survey/ |
| `nests.trinity` | `https://www.fws.gov/sites/default/files/documents/YYYY-MM/trinityreddupdate_YYYY_MM_DD.pdf` (Fridays; some weeks are skipped) |
| `nests.middle`, `nests.upper` | `https://www.fws.gov/sites/default/files/documents/YYYY-MM/klamath-spawn-update-DDmonYYYY.pdf` (sometimes with `_0`) |
| `areas`, `areasTotal`, `catch`, `years` | CDFW Fall Chinook "Megatable", new each March |
| `above` | CalTrout sonar report, August to December |

Rules:

- Station arrays are `[this year, last year]`, net upstream. Chinook include jacks (the in-season reports say "adult", but the 2025 final report shows jacks are in there), so never label them adults or set them beside the adults-only yearly and area totals. In `weekly` (this year only), add one row per report: Chinook is the sum of all five stations, coho is the Scott only.
- `nests.middle` is Shasta to Indian Creek (the figure's 2026 label), plus Indian Creek to Wingate Bar, plus Iron Gate to Shasta. `nests.upper` is the other three reaches.
- Only enter a number read in the source itself. If a source has nothing new or cannot be read, leave the old value and its `through` date alone. Never estimate.
- If a new number is lower than the old one by more than a few fish, or jumps oddly, leave it and say so.
- Update every date that goes with a number: `through`, `text.counted`, `text.bars`. The date under the title fills itself in.
- The second station number is always last year's full-season total at the station, read from CDFW's final report (sonar and outage estimates included, fish below the station left out). Label it a total, never "same week".
- Direct sources only: the agency's or researchers' own report. Never enter numbers from fishing columns, blogs or news. The one exception, until the owner gets CDFW's email, is the 2026 station counts from Siskiyou News, and the page must keep saying so.
- `text.states` holds the four status lines: a plain reading ("Low", "Above last year") and one relevant fact. No slogans, no advice, no scene-setting, no exact numbers. Change one only when the facts behind it change. "River flow" follows the gauge states the script prints.
- When a source PDF changes, update its link on the Sources page in `site/index.html`.
- Season end: counts stop around January. After that only river levels change, until the Megatable in March and new counts in September. Starting a new season needs a person: the page still names 2025 and 2026 directly.
