# Port of Call Beta

Install as a **new private TRMNL plugin**. Keep the existing Port of Call plugin and its settings for rollback. Use the six-file ZIP from the successful **Open Waters TRMNL beta** workflow artifact, or run `python scripts/package_recipe.py --provider openwaters` on this branch to build `dist/port-of-call-beta.zip`.

For manual setup, copy the polling URL and options from `dist/beta-settings.yml`, paste `dist/beta-fields.yml` into Custom Fields, and copy Shared and the four Liquid templates from this branch. Use GET every 15 minutes with framework 3.4.4 and no screen padding. The root settings and custom fields remain the production profile.

For the location priority update, replace only **Shared** with [shared.liquid](../shared.liquid) and enable **Show port facts**. The map reserves the named place and its connector before positioning Spotlight and ordinary ship labels. Ship names can move farther away or be omitted. On a tight map the overview can replace Spotlight. Exact hull locations, fixed controls and the harbor camera remain protected. A point outside the frame or directly under a hull can still be hidden.

Start with Antwerp or Singapore and turn on Ship Spotlight. Check for the Open Waters volunteer credit, then check Helsinki for the Finnish credit. Selecting several ports rotates them every 15 minutes. A pinned international port may show no reports while receivers are quiet. Names and voyages can take longer to arrive than positions.

[Beta health](https://port-of-call-beta.5g5wqr7kzx-466.workers.dev/health) should say openwaters and show recent accepted messages. The beta Worker starts on request and reuses the Finnish service for its three ports. It has separate Durable Object storage and never uses an AISStream key. Pushes to beta deploy only the beta Worker. To stop testing, remove the beta plugin from rotation. No live recipe migration is required.

Personal non-commercial use only. Contains information from the [Open Waters AIS volunteer database](https://openwaters.io/ais/), available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The beta filters volunteer reports, normalizes positions and selects markers. Volunteer AIS data in the JSON views is available under the same license. Independent Finnish data comes from [Fintraffic / Digitraffic](https://www.digitraffic.fi/en/marine-traffic/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Coverage and limitations](ais-migration.md). Never use for navigation.
