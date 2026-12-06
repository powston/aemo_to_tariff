"""Export network parts checked against settled LocalVolts prices (Nov-Dec 2026).

For each tariff, a per-local-hour regression of the settled feed-in price on spot
gives the network part actually paid (the intercept). These cases pin
convert_feed_in_tariff to that shape. Times are interval END (the AEMO label);
windows are wall-clock ranges of the interval START.
"""
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from aemo_to_tariff import ausgrid, essential, sapower

SYD = ZoneInfo('Australia/Sydney')
ADL = ZoneInfo('Australia/Adelaide')


def _part(module, end, code, rrp=100.0):
    return round(module.convert_feed_in_tariff(end, code, rrp) - rrp / 10, 4)


class TestAusgridEA029Edges(unittest.TestCase):
    def test_interval_ending_on_a_window_start_is_outside_it(self):
        self.assertEqual(_part(ausgrid, datetime(2026, 12, 1, 10, 0, tzinfo=SYD), 'EA029'), 0)
        self.assertEqual(_part(ausgrid, datetime(2026, 12, 1, 16, 0, tzinfo=SYD), 'EA029'), 0)

    def test_interval_ending_on_a_window_end_is_inside_it(self):
        self.assertEqual(_part(ausgrid, datetime(2026, 12, 1, 15, 0, tzinfo=SYD), 'EA029'), -1.23)
        self.assertEqual(_part(ausgrid, datetime(2026, 12, 1, 21, 0, tzinfo=SYD), 'EA029'), 3.85)

    def test_inside_the_windows(self):
        self.assertEqual(_part(ausgrid, datetime(2026, 12, 1, 10, 5, tzinfo=SYD), 'EA029'), -1.23)
        self.assertEqual(_part(ausgrid, datetime(2026, 12, 1, 16, 5, tzinfo=SYD), 'EA029'), 3.85)


class TestEssentialBLNBEX1(unittest.TestCase):
    def test_reward_17_to_20_only(self):
        self.assertEqual(_part(essential, datetime(2026, 12, 1, 16, 30, tzinfo=SYD), 'BLNBEX1'), 0)
        self.assertEqual(_part(essential, datetime(2026, 12, 1, 17, 5, tzinfo=SYD), 'BLNBEX1'), 12.2425)
        self.assertEqual(_part(essential, datetime(2026, 12, 1, 20, 0, tzinfo=SYD), 'BLNBEX1'), 12.2425)
        self.assertEqual(_part(essential, datetime(2026, 12, 1, 20, 5, tzinfo=SYD), 'BLNBEX1'), 0)

    def test_charge_10_to_15_and_nothing_overnight(self):
        self.assertEqual(_part(essential, datetime(2026, 12, 1, 3, 0, tzinfo=SYD), 'BLNBEX1'), 0)
        self.assertEqual(_part(essential, datetime(2026, 12, 1, 10, 5, tzinfo=SYD), 'BLNBEX1'), -0.8277)
        self.assertEqual(_part(essential, datetime(2026, 12, 1, 15, 0, tzinfo=SYD), 'BLNBEX1'), -0.8277)
        self.assertEqual(_part(essential, datetime(2026, 12, 1, 15, 5, tzinfo=SYD), 'BLNBEX1'), 0)


class TestSAPNGEN2028(unittest.TestCase):
    def test_premium_feed_in_every_interval(self):
        for hour in (0, 3, 9, 12, 18, 23):
            self.assertEqual(_part(sapower, datetime(2026, 12, 1, hour, 30, tzinfo=ADL), 'GEN2028'), 44.0)

    def test_premium_applies_at_negative_spot(self):
        end = datetime(2026, 12, 1, 12, 30, tzinfo=ADL)
        self.assertAlmostEqual(sapower.convert_feed_in_tariff(end, 'GEN2028', -50.0), 39.0)

    def test_scheme_closes_30_september_2028(self):
        self.assertEqual(_part(sapower, datetime(2028, 9, 30, 23, 55, tzinfo=ADL), 'GEN2028'), 44.0)
        self.assertEqual(_part(sapower, datetime(2028, 10, 1, 0, 10, tzinfo=ADL), 'GEN2028'), 0)


if __name__ == '__main__':
    unittest.main()
