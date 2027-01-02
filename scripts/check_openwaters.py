"""One anonymous Open Waters snapshot per world area. Print aggregate counts only."""
import json
import time
from collections import Counter
from urllib.request import Request, urlopen

from port_of_call.catalog import stream_harbors
from port_of_call.model import contains, iso, position

AGENT = 'PortOfCall/0.1 (https://github.com/nikokoren/port_of_call)'


# Areas under evaluation: measured here, but absent from the harbor registry,
# the public catalog and the collector.
CANDIDATES = [
    # Bounds cover the approved OG and X views in both orientations. See docs/san-francisco.md.
    dict(id='san-francisco', bbox=[-122.73, 37.44, -122.01, 38.01],
         cameras={'og': {'focus': [-122.37, 37.785], 'zoom': 10},
                  'x': {'focus': [-122.37, 37.785], 'zoom': 10}}),
]


def summarize(features, bbox, now):
    sources = {}
    rejected = 0
    for feature in features:
        try:
            p = feature['properties']
            if p.get('kind', 'vessel') != 'vessel':
                raise ValueError('Base station or navigation aid')
            lon, lat = feature['geometry']['coordinates']
            loc = position(p['mmsi'], lon, lat, p['seen'], now, ttl=1800)
            if not contains(bbox, loc['position']):
                raise ValueError('Outside harbor')
            source = p.get('source') or 'unknown'
            sources[loc['mmsi']] = source.split(':', 1)[0]
        except (KeyError, ValueError, TypeError):
            rejected += 1
    return dict(total=len(sources), by_source=dict(Counter(sources.values())), rejected=rejected)


def main():
    report = dict(started=iso(time.time()), areas={})
    for harbor in stream_harbors() + CANDIDATES:
        west, south, east, north = harbor['bbox']
        url = f'https://ais.openwaters.io/v1/vessels?bbox={south},{west},{north},{east}&max_age=30m'
        request = Request(url, headers={'User-Agent': AGENT})
        with urlopen(request, timeout=30) as response:
            data = json.load(response)
        report['areas'][harbor['id']] = summarize(data['features'], harbor['bbox'], time.time())
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
