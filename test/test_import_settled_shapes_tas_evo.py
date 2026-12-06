"""TasNetworks and Evoenergy import windows, pinned against settled LocalVolts prices.

Both DNSPs publish their time-of-use windows in AEST (UTC+10, no daylight saving):
TasNetworks' 2024-2029 tariff fact sheets head the window tables "Time periods
(AEST)", and Evoenergy's 2026-27 Schedule of Electricity Network Charges gives every
window as "Charge applicability (times in AEST)". From October to April the windows
therefore sit one hour later on the local wall clock.

``SETTLED`` holds the per-hour network level fitted from 14 days of settled LocalVolts
import prices (22 Nov - 5 Dec 2026, daylight saving in force) as
``buy = k * spot + level[day type, local start hour]``: TAS94 (4 sites), TAS97 (1),
Evoenergy 017 (2), 018 (1), each fit exact to the cent (residual RMSE 0.000). The
level includes LocalVolts' flat retail fee, which is the same for every site on a
network (0.83 c/kWh TasNetworks, 1.222 c/kWh Evoenergy), so the library network
component plus that fee must reproduce every hour.

Intervals are passed as the interval END (NEM / ``utility_meter_records`` label) in
UTC; the library prices the interval that STARTS five minutes earlier.
"""
import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aemo_to_tariff.convert import spot_to_tariff, get_periods

UTC = ZoneInfo('UTC')
HOBART = ZoneInfo('Australia/Hobart')
CANBERRA = ZoneInfo('Australia/Sydney')
GST = 1.1


def _network(network, tariff, local_start):
    """Library network component (spot 0) for the interval starting at ``local_start``."""
    end_utc = (local_start + timedelta(minutes=5)).astimezone(UTC)
    return spot_to_tariff(end_utc, network, tariff, 0.0, dlf=1, mlf=1, market=1)


def _runs(*spans):
    """24 hourly values from (value, from_hour, to_hour) spans, later spans winning."""
    out = [None] * 24
    for value, lo, hi in spans:
        for h in range(lo, hi):
            out[h] = value
    return out


# Settled per-hour level (c/kWh, incl. LocalVolts fee), local wall-clock start hour,
# December 2026 (AEDT). Weekday then weekend.
SETTLED = {
    ('tasnetworks', 'TAS94'): (
        0.83,
        _runs((3.77, 0, 24), (22.57, 8, 11), (13.64, 11, 17), (22.57, 17, 22)),
        _runs((3.77, 0, 24)),
    ),
    ('tasnetworks', 'TAS97'): (
        0.83,
        _runs((4.27, 0, 24), (0.94, 1, 5), (23.77, 8, 11), (23.77, 17, 23)),
        _runs((4.27, 0, 24), (0.94, 1, 5)),
    ),
    ('evoenergy', '017'): (
        1.222,
        _runs((9.35, 0, 24), (22.21, 8, 10), (6.52, 12, 16), (22.21, 18, 22)),
        _runs((9.35, 0, 24), (22.21, 8, 10), (6.52, 12, 16), (22.21, 18, 22)),
    ),
    ('evoenergy', '018'): (
        1.222,
        _runs((9.35, 0, 24), (6.52, 12, 16)),
        _runs((9.35, 0, 24), (6.52, 12, 16)),
    ),
}

TZ = {'tasnetworks': HOBART, 'evoenergy': CANBERRA}
SUMMER_WEEKDAY = (2026, 12, 2)   # Wednesday, daylight saving
SUMMER_WEEKEND = (2026, 12, 5)   # Saturday, daylight saving


class TestSettledHourlyShape(unittest.TestCase):
    """Library network component + flat fee reproduces every settled hour."""

    def test_every_hour_matches_settled(self):
        for (network, tariff), (fee, weekday, weekend) in SETTLED.items():
            for day, levels in ((SUMMER_WEEKDAY, weekday), (SUMMER_WEEKEND, weekend)):
                for hour in range(24):
                    for minute in (0, 55):  # first and last interval of the hour
                        start = datetime(*day, hour, minute, tzinfo=TZ[network])
                        with self.subTest(network=network, tariff=tariff, start=start.isoformat()):
                            self.assertAlmostEqual(
                                _network(network, tariff, start) + fee, levels[hour], delta=0.01)


class TestTasNetworksWindows(unittest.TestCase):

    def _rate(self, tariff, y, mo, d, h, mi):
        return _network('tasnetworks', tariff, datetime(y, mo, d, h, mi, tzinfo=HOBART))

    def test_tas94_summer_peak_starts_0800_local(self):
        # 07:00 AEST = 08:00 AEDT. The interval starting 07:55 is the last off-peak one.
        self.assertAlmostEqual(self._rate('TAS94', 2026, 12, 2, 7, 55), 2.670 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 12, 2, 8, 0), 19.766 * GST, places=6)

    def test_tas94_summer_shoulder_and_evening_edges(self):
        self.assertAlmostEqual(self._rate('TAS94', 2026, 12, 2, 10, 55), 19.766 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 12, 2, 11, 0), 11.643 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 12, 2, 16, 55), 11.643 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 12, 2, 17, 0), 19.766 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 12, 2, 21, 55), 19.766 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 12, 2, 22, 0), 2.670 * GST, places=6)

    def test_tas94_winter_windows_are_published_hours(self):
        # 2026-07-09 Thursday, no daylight saving: AEST = Hobart wall clock.
        self.assertAlmostEqual(self._rate('TAS94', 2026, 7, 9, 6, 55), 2.670 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 7, 9, 7, 0), 19.766 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 7, 9, 10, 0), 11.643 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 7, 9, 16, 0), 19.766 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 7, 9, 20, 55), 19.766 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 7, 9, 21, 0), 2.670 * GST, places=6)

    def test_tas94_weekend_is_all_offpeak(self):
        for y, mo, d in ((2026, 12, 5), (2026, 7, 11)):  # summer and winter Saturdays
            for h in (8, 12, 18):
                self.assertAlmostEqual(self._rate('TAS94', y, mo, d, h, 0), 2.670 * GST, places=6)

    def test_tas97_super_offpeak_and_peak_edges_summer(self):
        # Super off-peak 00:00-04:00 AEST = 01:00-05:00 AEDT, every day.
        for d in (2, 5):
            self.assertAlmostEqual(self._rate('TAS97', 2026, 12, d, 0, 55), 3.128 * GST, places=6)
            self.assertAlmostEqual(self._rate('TAS97', 2026, 12, d, 1, 0), 0.104 * GST, places=6)
            self.assertAlmostEqual(self._rate('TAS97', 2026, 12, d, 4, 55), 0.104 * GST, places=6)
            self.assertAlmostEqual(self._rate('TAS97', 2026, 12, d, 5, 0), 3.128 * GST, places=6)
        # Evening peak 16:00-22:00 AEST = 17:00-23:00 AEDT, weekdays only.
        self.assertAlmostEqual(self._rate('TAS97', 2026, 12, 2, 22, 55), 20.853 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS97', 2026, 12, 2, 23, 0), 3.128 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS97', 2026, 12, 5, 18, 0), 3.128 * GST, places=6)

    def test_tas97_winter(self):
        self.assertAlmostEqual(self._rate('TAS97', 2026, 7, 9, 0, 0), 0.104 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS97', 2026, 7, 9, 4, 0), 3.128 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS97', 2026, 7, 9, 21, 55), 20.853 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS97', 2026, 7, 9, 22, 0), 3.128 * GST, places=6)

    def test_2025_26_uses_same_windows(self):
        # 2026-01-14 Wednesday (AEDT) prices from the 2025-26 table.
        self.assertAlmostEqual(self._rate('TAS94', 2026, 1, 14, 7, 30), 2.426 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 1, 14, 8, 30), 16.784 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS94', 2026, 1, 14, 12, 0), 9.886 * GST, places=6)
        self.assertAlmostEqual(self._rate('TAS93', 2026, 1, 17, 18, 0), 3.618 * GST, places=6)  # Saturday

    def test_weekday_is_taken_on_the_aest_clock_not_the_input_zone(self):
        # Friday 23:00 AEST (= Saturday 00:00 AEDT, = Friday 13:00 UTC) is the same
        # interval however the caller labels it.
        start = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
        prices = {spot_to_tariff(start.astimezone(tz) + timedelta(minutes=5), 'tasnetworks', 'TAS97', 0.0,
                                 dlf=1, mlf=1, market=1) for tz in (UTC, HOBART, CANBERRA)}
        self.assertEqual(len(prices), 1)


class TestEvoenergyWindows(unittest.TestCase):

    def _rate(self, tariff, y, mo, d, h, mi):
        return _network('evoenergy', tariff, datetime(y, mo, d, h, mi, tzinfo=CANBERRA))

    def test_017_summer_edges(self):
        peak, soak, off = 19.084 * GST, 4.814 * GST, 7.386 * GST
        for d in (2, 5):  # weekday and weekend alike
            self.assertAlmostEqual(self._rate('017', 2026, 12, d, 7, 55), off, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 12, d, 8, 0), peak, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 12, d, 9, 55), peak, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 12, d, 10, 0), off, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 12, d, 11, 55), off, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 12, d, 12, 0), soak, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 12, d, 15, 55), soak, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 12, d, 16, 0), off, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 12, d, 17, 55), off, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 12, d, 18, 0), peak, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 12, d, 21, 55), peak, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 12, d, 22, 0), off, places=6)

    def test_017_winter_windows_are_published_hours(self):
        peak, soak, off = 19.084 * GST, 4.814 * GST, 7.386 * GST
        for d in (9, 11):  # Thursday, Saturday
            self.assertAlmostEqual(self._rate('017', 2026, 7, d, 6, 55), off, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 7, d, 7, 0), peak, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 7, d, 9, 0), off, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 7, d, 11, 0), soak, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 7, d, 15, 0), off, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 7, d, 17, 0), peak, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 7, d, 20, 55), peak, places=6)
            self.assertAlmostEqual(self._rate('017', 2026, 7, d, 21, 0), off, places=6)

    def test_018_has_no_peak_but_shares_017_soak(self):
        soak, off = 4.814 * GST, 7.386 * GST
        for y, mo, d in ((2026, 12, 2), (2026, 12, 5), (2026, 7, 9)):
            for h in (7, 8, 17, 18, 20):
                self.assertAlmostEqual(self._rate('018', y, mo, d, h, 30), off, places=6)
        self.assertAlmostEqual(self._rate('018', 2026, 12, 2, 12, 0), soak, places=6)
        self.assertAlmostEqual(self._rate('018', 2026, 12, 2, 16, 0), off, places=6)
        self.assertAlmostEqual(self._rate('018', 2026, 7, 9, 11, 0), soak, places=6)
        periods = get_periods('evoenergy', '018', interval_time=datetime(2026, 12, 2, tzinfo=CANBERRA))
        self.assertNotIn('Peak', {p[0] for p in periods})


if __name__ == '__main__':
    unittest.main()
