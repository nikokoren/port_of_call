import unittest

from scripts.check_openwaters import summarize


class OpenWatersCoverage(unittest.TestCase):
    def test_counts_only_recent_distinct_in_area_positions(self):
        def feature(mid, source, seen=9999, lon=4):
            return dict(properties=dict(mmsi=mid, source=source, seen=seen),
                        geometry=dict(coordinates=[lon, 52]))

        rows = [feature(123456789, 'station:example')] * 2 + [
            feature(223456789, 'aishub'), feature(323456789, 'udp:example'),
            feature(423456789, 'aisstream', 8200), feature(523456789, 'udp:x', 10001),
            feature(623456789, 'aisstream', lon=6)]
        self.assertEqual(summarize(rows, [3, 51, 5, 53], 10000),
                         dict(total=3, by_source={'station': 1, 'aishub': 1, 'udp': 1}, rejected=3))


class OpenWatersBeta(unittest.TestCase):
    def event(self, source='station:test'):
        return dict(type='event', source=source, mmsi=244123456, time='2026-12-20T12:00:00Z',
                    msg_type='PositionReport', lat=0, lon=0,
                    message=dict(UserID=244123456, Longitude=4.4, Latitude=51.92, Valid=True))

    def test_native_volunteers_only(self):
        from port_of_call.providers import openwaters
        from port_of_call.model import epoch
        now = epoch(self.event()['time'])
        self.assertEqual(openwaters(dict(self.event(), synthesized=True), now), (None, None))
        for source in ['aishub', 'aisstream', 'unknown', '', None, 'station:']:
            self.assertEqual(openwaters(self.event(source), now), (None, None))
        for source in ['station:test', 'udp:test', 'peer:test', 'mmsi:123456789']:
            loc, static = openwaters(self.event(source), now)
            self.assertEqual(loc['position'], [4.4, 51.92])
            self.assertEqual(loc['receiver'], source)
            self.assertIsNone(static)
        with self.assertRaises(ValueError):
            openwaters(self.event(), now+3600)
        event = self.event()
        del event['message']['Longitude']
        with self.assertRaises(ValueError):
            openwaters(event, now)

    def test_ship_static_and_snapshot(self):
        from port_of_call.catalog import served_harbors
        from port_of_call.memory_store import MemoryStore
        from port_of_call.model import epoch
        from port_of_call.providers import openwaters
        from port_of_call.snapshot import snapshot
        ports = served_harbors('openwaters')
        self.assertEqual(len(ports), 9)
        self.assertNotIn('houston', ports)
        self.assertEqual(ports['turku']['provider'], 'digitraffic')
        event = self.event()
        now = epoch(event['time'])
        store = MemoryStore()
        store.put(*openwaters(event, now))
        event.update(msg_type='ShipStaticData', message=dict(UserID=event['mmsi'], Type=70, Name='TEST'))
        loc, static = openwaters(event, now)
        self.assertIsNone(loc)
        self.assertEqual(static['facts_source'], 'Open Waters volunteers')
        store.put(static=static)
        store.state('last_success', now)
        data = snapshot(store, ports['rotterdam'], now, scale='wider')
        self.assertEqual(data['vessels'][0]['name'], 'TEST')
        self.assertIn('ODbL', data['attribution']['label'])
