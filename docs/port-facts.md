# Optional rotating port facts

**Show port facts?** is off by default. When enabled, one short blurb appears below the port name. Selection uses shared hourly slots, lengthened to a complete harbor-rotation cycle when necessary so every fact gets a turn. A normal device refresh picks up the change. These are static geography/history/port facts, separate from live traffic.

The catalog has 509 facts for 19 harbors. The fourteen live harbors use 379 of them. The [December review](facts-december-2026.md) records the changes and remaining citation checks. The [source module](../port_of_call/port_facts.py) retains a reference URL for every text. The API returns one fact with its ID, text and source URL. Rotation requires no extra upstream requests.

All four layouts use native labels and clamping. The smallest OG half-horizontal and quadrant layouts omit the blurb using native responsive visibility; larger X versions have room. The port card remains at the bottom-left. Measurements in port facts are plain text. The display preserves the units in the wording regardless of device location. Ship Spotlight separately shows dimensions in metres and speed in knots.

Under the shared 15 KB response budget, unrelated landmarks and optional ship voyage lines yield before a fact with a mapped place. If necessary the fact and place are dropped together before any vessel positions.

Examples: [overview](screenshots/facts-full.png), [dark Spotlight](screenshots/facts-full-dark.png), [half vertical](screenshots/facts-half-vertical.png), [X quadrant](screenshots/facts-x-quadrant.png). These are historical 5 November 2026 vessel captures with curated port facts, not current traffic.

All 509 facts have a map review record. The built-in catalog contains 161 sourced places, and 219 facts have an associated place. When a fact is visible, its POI gets first chance at label space while hulls and fixed overlays remain protected. A POI outside the view or without clear space stays hidden; the map does not move to find it. [Full review, associations, exclusions and previews](port-fact-pois.md).

## Other destination and provenance copy

`LVMRX` is the exact UN/LOCODE for **Mērsrags, Latvia**, checked against the UNECE code-list CSV mirror (`LV`, `MRX`, Mersrags). The resolver supplies a name/country only; it does not invent a ship position or previous port. Reference: https://service.unece.org/trade/locode/lv.htm and https://github.com/datasets/un-locode/blob/main/data/code-list.csv.

`FAIRWAY WORKS` is a free-text activity in the destination field, meaning work on navigable shipping channels. Only that exact normalized phrase is rendered as **Activity: Fairway works**; it is not resolved as a destination port or made into a route arrow. It does not tell us the ship's precise work assignment. Other unknown free text is preserved without guessing.

The visible flag line omits the `(AIS)` qualifier. The API retains original values, inference method and provenance. Footer credits use native inline `map__attribution` spans; each wrapped text fragment receives the native canvas background, while the containing layout row is transparent.
