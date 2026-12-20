# AISStream retirement

[AISStream](https://aisstream.io/) says that its free WebSocket and existing keys stop working on December 31, 2026. On December 20 around 15:00 UTC, the world Worker reported a connected socket but nearly seven hours since its last successful ingestion. All 13 international map responses returned unavailable. By 16:40 UTC all 13 areas had recovered, reporting 3,815 observations in total. The cause of the earlier outage is unconfirmed. Keep working international installations on the world service while it lasts.

## Keep the display running

For an existing world plugin, selecting only Helsinki, Turku and/or Rauma worked through the Finnish service binding during the check. For independence from the world Worker, use the Finnish profile. Save any international selections first. New installations can use the default archive from `python scripts/package_recipe.py --provider digitraffic`. The deployed [Finnish service](https://port-of-call.5g5wqr7kzx-466.workers.dev/health) passed 30 live snapshot checks on December 20. It uses [Digitraffic](https://www.digitraffic.fi/en/marine-traffic/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with filtering and normalization.

The world Worker code also limits mixed and default rotations to selected Finnish ports while the local collector is warming or expired. This requires a world Worker deployment. A selection containing only international ports continues to display its own status. Installing the Finnish profile does not require that deployment.

## Restore international service

Keep the existing harbor IDs, cameras and Finnish service binding. Test the replacement separately before routing the world hostname to it. Do not reuse the AISStream permission record, checkpoints or historical verification as evidence for another feed.

No receiver is available. [AISHub](https://www.aishub.net/terms) and [AIS Friends](https://www.aisfriends.com/docs/api/v1) both require contributing a station. Neither is a viable replacement here.

## Open Waters evaluation

The [Open Waters API](https://openwaters.io/api/ais/#limits) supports free non-commercial access without hardware, a token or a payment card. The anonymous allowance includes 20 area queries per minute. For continuous collection use the native stream, which identifies the source of each report. Anonymous streams are thinned above 20 messages per second per stream. Include a descriptive User-Agent. Recheck the [terms](https://openwaters.io/terms/) if this service generates revenue.

[Two upstream feeds leave on January 1, 2027](https://openwaters.io/updates/ais-coverage-is-changing/). On December 20 at 16:42 UTC a single anonymous scan found recent reports from station or UDP sources in six areas after excluding AISStream and AISHub. Counts are distinct MMSIs per area with positions under 30 minutes old.

| Harbor | Other sources |
| --- | ---: |
| Singapore | 554 |
| Antwerp | 389 |
| Rotterdam | 127 |
| Seattle | 104 |
| Southampton | 75 |
| Hamburg | 33 |

Bremerhaven, Felixstowe, Los Angeles / Long Beach, New York / New Jersey, Savannah, Houston and Charleston showed only the two departing feeds. A latest-position snapshot can hide another receiver reporting the same vessel. These counts cannot predict January coverage. [Aggregate results](openwaters-coverage.json) can be refreshed with `python -m scripts.check_openwaters` from the repository root. Allow at least a minute between runs.

Keep Digitraffic for Finland. Pilot the six candidates privately, then repeat all 13 checks after January 1. Before enabling public snapshots, preserve provenance per position and static field, exclude unreviewed sources, and follow [source-specific license and attribution requirements](https://openwaters.io/ais/faq/license/). The JSON endpoint constitutes redistribution. Keep the volunteer database separate, include its ODbL notice and links, and meet applicable share-alike and machine-readable access requirements. Do not assume one position's source covers merged vessel metadata.
