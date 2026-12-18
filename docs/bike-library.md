# Bike library

A dropdown of common bikes, so a new user picks their frame instead of typing
eight numbers off a geometry chart before seeing a single result.

Data lives in
[src/suspensionlab/data/bike_library.yaml](../src/suspensionlab/data/bike_library.yaml),
is served by `GET /api/bike-library`, and appears in the dashboard's Garage as
"Start from a known bike". Picking one opens Setup Lab with the frame filled
in and nothing saved yet — edit it, then save it to the garage like any other
bike.

## What's in an entry, and what isn't

Only the frame fields the physics consumes: wheelbase, chainstay, BB height,
head angle, front and rear travel, shock stroke, claimed mass, and leverage
progression — plus `suspension_type`, which is published, identifies the bike,
and is what a progression estimate falls back on. Reach, stack, seat angle and seat tube length are not here,
because nothing in the model reads them.

Springs and dampers are **not** in the library. Piston areas and click counts
vary per unit and per service, so shipping them under a product name would
lend a guess authority it hasn't earned — see
[user-entered-components.md](user-entered-components.md). Frame geometry is
different in kind: it's a specification the brand publishes.

`avg_lr` isn't stored. It's `rear_travel_mm / shock_stroke_mm`, derived on
load, so the two can't drift apart.

## progression_source

Average leverage falls out of travel and stroke, but *progression* doesn't
appear on a spec page, so each entry says where its figure came from:

| value | meaning |
|---|---|
| `manufacturer` | off a published leverage curve for that bike |
| `linkage` | read from a Linkage/BikeChecker model |
| `measured` | somebody measured the linkage |
| `estimate` | a plausible number for this suspension layout — unchecked |
| `default` | nobody looked; 20% assumed |

The picker prints this in amber for the last two. Progression drives the
volume-spacer recommendation, so an unchecked figure means an unchecked spacer
count.

### The layout estimates

When no curve exists, the figure comes from `suspension_type` — which brands
*do* publish — using this table, and is marked `estimate`:

| layout | estimate |
|---|---|
| Horst link / four-bar | 15% |
| short dual link (VPP, DW-link, Switch Infinity) | 22% |
| single pivot with linkage | 18% |
| high pivot with idler | 26% |

`suspension_type` uses the brand's own name for the layout (VPP, DW-link,
Switch Infinity, Horst link, high pivot idler), so the row above is matched by
family, not by string.

These are the middle of the range each layout tends to land in, not a
measurement of any specific frame. A bike with a Cascade link, a flip chip, or
an unusual shock rate will be off. Replace with a real figure when you have
one — that's the whole point of the label.

## Adding a bike

1. Find the manufacturer's geometry chart for the model, year range and size.
   Some brands only render geometry in inches on the website but publish
   millimetres in the owner's manual PDF (Yeti does). Use the PDF, and cite
   it as the source. If you can't tell which size a table is for, don't add
   it: wheelbase is what scales rider bias, so a guessed size is a wrong bike.
2. Add an entry to the YAML. Slug is `brand-model-size-setting`, unique.
   `source` must be a URL, so the next person can check the numbers.
3. Run the library tests (range checks, then a solve for every entry):

   ```
   ./.venv/Scripts/python.exe -m pytest tests/test_bike_library_ranges.py tests/test_bike_library.py -q
   ```

4. Open a pull request. There's deliberately no API for writing to the
   library — review is the point.

One entry per frame/size/flip-chip combination that someone would actually
ride. Don't enumerate every size of every bike; add them when asked for.

## Where the numbers come from

Manufacturer pages and owner's manuals only. Not review sites, and not
geometry aggregators: a manufacturer figure is the one a reader can check
against the source, and aggregators and reviews don't publish leverage data
anyway. Typing in one chart takes a few minutes.

Spot-checked in December 2026 against the cited pages: Santa Cruz Megatower 2,
Ibis Ripmo, Transition Patrol, Forbidden Druid V2 and Dreadnought V2, every
field matching. Two earlier entries were dropped: one sourced from an
aggregator, and one where the size of an unlabelled chart had been guessed.
