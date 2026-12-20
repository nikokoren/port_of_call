import unittest

from port_of_call.rotation import available_selection, parse_selection, rotate, ROTATION_SECONDS


class FeedOutageTests(unittest.TestCase):
    partner = ['helsinki', 'turku', 'rauma']
    catalog = ['hamburg', 'singapore', *partner]

    def test_default_rotates_partner_ports_until_recovery(self):
        chosen = parse_selection('', self.catalog)
        active = available_selection(chosen, self.partner, False)
        self.assertEqual([rotate(active, i * ROTATION_SECONDS) for i in range(3)], self.partner)
        self.assertEqual(available_selection(chosen, self.partner, True), self.catalog)

    def test_only_selected_ports(self):
        for selected, expected in [('hamburg', ['hamburg']),
                                   ('hamburg,turku', ['turku']),
                                   ('rauma', ['rauma'])]:
            chosen = parse_selection(selected, self.catalog)
            self.assertEqual(available_selection(chosen, self.partner, False), expected)
            self.assertEqual(available_selection(chosen, [], False), chosen)
