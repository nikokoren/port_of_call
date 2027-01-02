# Port of Call world service

[Install or update](copy-paste.md) · [Health](https://port-of-call-world.5g5wqr7kzx-466.workers.dev/health) · [Current catalog](https://port-of-call-world.5g5wqr7kzx-466.workers.dev/api/v1/harbors)

The production polling URL stays the same. Rotterdam, Amsterdam, Antwerp, Hamburg, Rostock, Southampton, Los Angeles / Long Beach, New York / New Jersey, San Francisco, Seattle and Singapore use Open Waters. Helsinki, Turku and Rauma use the separate Finnish service. No personal token, receiver or paid plan is required. This installation uses free non-commercial access. AIS observations can be delayed or incomplete. Never use for navigation.

Bremerhaven, Felixstowe, Savannah, Houston and Charleston are paused. A saved selection containing only paused ports keeps the selected map and shows a notice. Mixed selections rotate among supported ports. Clear the selection to rotate through all fourteen. Updating an existing plugin requires Custom Fields, Shared and all four layouts for the new menu and display features. The previous world URL continues to serve older layouts.

Los Angeles / Long Beach returned on 2 January 2027. A volunteer receiver began covering it after the 1 January check found none, with 215 vessels in the first check. All of those reports came from one receiver, so the port goes quiet if that receiver stops.

New York / New Jersey returned the same day. Every daily check since 26 December found 63 to 111 vessels from volunteer sources. It also depends on a single receiver for nearly all reports.

Amsterdam, Rostock and San Francisco were added the same day at the maintainer's request, before several days of checks had accumulated. First counts were 769, 88 and 4 vessels. San Francisco is thin: only a few ships are reported at a time, mostly at anchor south of the Bay Bridge. Rostock relies on one receiver.

## Data access and terms

Contains information from the [Open Waters AIS volunteer database](https://openwaters.io/ais/), available under the [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The filtered volunteer database and its transformations are offered under ODbL 1.0. Keep this notice with redistributed data. See the [source-specific licenses](https://openwaters.io/ais/faq/license/) and [access terms](https://openwaters.io/terms/).

[Machine-readable Seattle view](https://port-of-call-world.5g5wqr7kzx-466.workers.dev/api/v1/harbors/seattle/vessels) · [Download the complete transformation code](https://github.com/nikokoren/port_of_call/archive/refs/heads/main.zip). The API returns a bounded selection. The machine-readable method for reproducing the database changes is in [the collector](../cloudflare/src/entry.py), [source validation](../port_of_call/providers.py), [bounds](../port_of_call/harbors.json), [storage](../port_of_call/memory_store.py), [snapshot selection](../port_of_call/snapshot.py) and [payload budgeting](../port_of_call/payload.py). The collector filters native volunteer reports by source, area and time, ignores synthesized reports, normalizes fields and deduplicates by vessel. AISStream and AISHub reports are excluded. The field volunteer_credit carries the source, license links and changes so old layouts do not apply the Finnish notice.

Finnish positions are separately filtered and normalized from [Fintraffic / digitraffic.fi](https://www.digitraffic.fi/en/marine-traffic/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Reference information from Wikidata is CC0. Map data © OpenStreetMap contributors. These sources keep their respective terms.

## Operations

Deploy with the Open Waters option in [Deploy Cloudflare backend](https://github.com/nikokoren/port_of_call/actions/workflows/deploy-cloudflare.yml). Hourly checks cover both services. The twice-daily Open Waters coverage artifact includes aggregate counts only. It also measures the [candidate ports](../scripts/candidate_ports.json): Gothenburg, Barcelona and Copenhagen. These areas are not in the catalog or the plugin. Review several days of independent volunteer reports before restoring paused ports. The beta Worker and its storage are separate.

For a service regression use Cloudflare Workers deployment history for port-of-call-world and restore a known working version. The original source and templates are at cac0780. Reverting to AISStream cannot restore a retired upstream feed. For an independent fallback use the Finnish service and its three ports with python scripts/package_recipe.py --provider digitraffic. Preserve the existing plugin settings before changing profiles.
