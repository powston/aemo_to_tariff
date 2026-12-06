"""SA Power Networks import windows checked against settled LocalVolts prices.

Settled LocalVolts import price = spot x DLF x MLF + network rate (GST incl.) +
LocalVolts fee. Over 22 Nov - 5 Dec 2026, every 5-minute interval of two SBELE
meters (meter:3a5fb194eb03, meter:7e0ad7fd9a44) and one RTOU import circuit
(meter:9a74152b72de) fits
buy = 1.2372 x spot + 0.888 + sapower.convert(t, code, 0) with a residual under
0.001 c/kWh. These cases pin that shape. Times are the interval END (the AEMO
label); windows are local wall-clock ranges of the interval START.
Source tags (meter:/src:) are explained in test/SOURCES.md.
"""
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from aemo_to_tariff import sapower

ADL = ZoneInfo('Australia/Adelaide')
GST = 1.1

# AER 2026-27 consolidated stakeholder report (20 May 2026), SA Power Networks:
# SBELE Peak 0.3636, Shoulder 0.1875, Off-Peak 0.1072 $/kWh (no Solar Sponge
# rate); RTOU Peak 0.2133, Off-Peak 0.1067, Solar Sponge 0.0535 $/kWh.
SBELE_PEAK, SBELE_SHOULDER, SBELE_OFFPEAK = 36.36 * GST, 18.75 * GST, 10.72 * GST
RTOU_PEAK, RTOU_OFFPEAK, RTOU_SPONGE = 21.33 * GST, 10.67 * GST, 5.35 * GST

# Fitted on the settled data above.
K, FEE = 1.2372, 0.888


def _net(end, code):
    return sapower.convert(end, code, 0.0)


def _at(y, mo, d, h, mi):
    return datetime(y, mo, d, h, mi, tzinfo=ADL)


class TestSBELEWindows(unittest.TestCase):
    def assertNet(self, end, expected, code='SBELE'):
        self.assertAlmostEqual(_net(end, code), expected, places=3, msg=str(end))

    def test_weekday_shoulder_is_07_to_10_and_16_to_17(self):
        # Tuesday 1 Dec 2026.
        self.assertNet(_at(2026, 12, 1, 7, 0), SBELE_OFFPEAK)    # starts 06:55
        self.assertNet(_at(2026, 12, 1, 7, 5), SBELE_SHOULDER)   # starts 07:00
        self.assertNet(_at(2026, 12, 1, 10, 0), SBELE_SHOULDER)  # starts 09:55
        self.assertNet(_at(2026, 12, 1, 10, 5), SBELE_OFFPEAK)
        self.assertNet(_at(2026, 12, 1, 16, 0), SBELE_OFFPEAK)
        self.assertNet(_at(2026, 12, 1, 16, 5), SBELE_SHOULDER)
        self.assertNet(_at(2026, 12, 1, 17, 0), SBELE_SHOULDER)
        self.assertNet(_at(2026, 12, 1, 17, 5), SBELE_PEAK)
        self.assertNet(_at(2026, 12, 1, 21, 0), SBELE_PEAK)
        self.assertNet(_at(2026, 12, 1, 21, 5), SBELE_OFFPEAK)

    def test_overnight_and_midday_are_offpeak_every_day(self):
        for day in (1, 5, 6):  # Tue, Sat, Sun
            for hour in (0, 3, 6, 12, 15, 22):
                self.assertNet(_at(2026, 12, day, hour, 30), SBELE_OFFPEAK)

    def test_weekend_has_no_shoulder(self):
        for day in (5, 6):  # Sat, Sun
            self.assertNet(_at(2026, 12, day, 7, 5), SBELE_OFFPEAK)
            self.assertNet(_at(2026, 12, day, 9, 30), SBELE_OFFPEAK)
            self.assertNet(_at(2026, 12, day, 16, 30), SBELE_OFFPEAK)
            self.assertNet(_at(2026, 12, day, 18, 0), SBELE_PEAK)

    def test_weekday_follows_the_interval_start(self):
        # Interval ending Mon 07:05 starts Mon 07:00 -> Shoulder; interval
        # ending Sun 17:00 starts Sun 16:55 -> Off-peak.
        self.assertNet(_at(2026, 12, 7, 7, 5), SBELE_SHOULDER)
        self.assertNet(_at(2026, 12, 6, 17, 0), SBELE_OFFPEAK)

    def test_2025_26_has_the_same_windows(self):
        self.assertNet(_at(2025, 11, 11, 0, 10), 10.26 * GST)  # Tue overnight
        self.assertNet(_at(2025, 11, 11, 8, 0), 17.96 * GST)   # Tue morning
        self.assertNet(_at(2025, 11, 15, 8, 0), 10.26 * GST)   # Sat morning
        self.assertNet(_at(2025, 11, 15, 18, 0), 34.83 * GST)  # Sat peak

    def test_settled_sbele_intervals(self):
        # (interval end, rrp $/MWh, settled buy c/kWh) from LocalVolts.
        rows = [
            (_at(2026, 12, 1, 7, 5), -14.01, 19.77989024),  # src:e12e75a9a845
            (_at(2026, 12, 1, 10, 5), -21.01, 10.08087336),  # src:4c705cacb9f4
            (_at(2026, 12, 1, 16, 5), -7.1, 20.63477261),  # src:e0b1c5a0f82b
            (_at(2026, 12, 1, 17, 5), -7.01, 40.01690711),  # src:0bb3465ca39d
            (_at(2026, 12, 1, 21, 5), 96.06, 24.56438701),  # src:7da77fa28d9d
            (_at(2026, 12, 5, 7, 5), -2.72, 12.34365174),  # src:f2b6cc422249
            (_at(2026, 12, 5, 16, 5), -140.0, -4.64017634),  # src:8b6778119066
            (_at(2026, 12, 5, 17, 5), -198.0, 16.38825527),  # src:ac73afaa22a1
        ]
        for end, rrp, buy in rows:
            self.assertAlmostEqual(K * rrp / 10 + FEE + _net(end, 'SBELE'), buy, delta=0.002, msg=str(end))

    def test_settled_2025_26_intervals_fit_one_loss_factor_and_fee(self):
        # The three LocalVolts SBELE rows recorded in test_sapower (11 Nov 2025).
        # With 00:05-00:10 at Off-peak a single (k, fee) fits all three; with
        # the old overnight Shoulder no single k and fee comes close.
        rows = [
            (_at(2025, 11, 11, 0, 10), 112.0, 25.75),
            (_at(2025, 11, 11, 12, 40), -24.0, 9.63),
            (_at(2025, 11, 11, 20, 5), 131.0, 55.10),
        ]
        (e0, r0, b0), (e1, r1, b1), (e2, r2, b2) = rows
        y0, y1, y2 = b0 - _net(e0, 'SBELE'), b1 - _net(e1, 'SBELE'), b2 - _net(e2, 'SBELE')
        k = (y0 - y1) / ((r0 - r1) / 10)
        fee = y0 - k * r0 / 10
        self.assertAlmostEqual(k, 1.185, delta=0.01)
        self.assertAlmostEqual(fee, 1.19, delta=0.01)
        self.assertAlmostEqual(k * r2 / 10 + fee, y2, delta=0.1)


class TestRTOUMidnight(unittest.TestCase):
    def assertNet(self, end, expected, code='RTOU'):
        self.assertAlmostEqual(_net(end, code), expected, places=3, msg=str(end))

    def test_daylight_saving_peak_runs_to_00_30_acdt(self):
        # 00:30 ACDT = 00:00 AEST (NEM time).
        self.assertNet(_at(2026, 12, 1, 23, 55), RTOU_PEAK)
        self.assertNet(_at(2026, 12, 2, 0, 5), RTOU_PEAK)    # starts 00:00
        self.assertNet(_at(2026, 12, 2, 0, 30), RTOU_PEAK)   # starts 00:25
        self.assertNet(_at(2026, 12, 2, 0, 35), RTOU_OFFPEAK)  # starts 00:30
        self.assertNet(_at(2026, 12, 2, 6, 0), RTOU_OFFPEAK)
        self.assertNet(_at(2026, 12, 2, 6, 5), RTOU_PEAK)

    def test_other_boundaries_are_local_wall_clock(self):
        self.assertNet(_at(2026, 12, 2, 10, 0), RTOU_PEAK)
        self.assertNet(_at(2026, 12, 2, 10, 5), RTOU_SPONGE)
        self.assertNet(_at(2026, 12, 2, 16, 0), RTOU_SPONGE)
        self.assertNet(_at(2026, 12, 2, 16, 5), RTOU_PEAK)

    def test_standard_time_keeps_the_published_midnight_end(self):
        # In ACST local midnight is after NEM midnight; unverified by settled
        # data, so the published 16:00-24:00 Peak is kept.
        self.assertNet(_at(2026, 7, 15, 23, 55), RTOU_PEAK)
        self.assertNet(_at(2026, 7, 15, 0, 0), RTOU_PEAK)    # starts 23:55
        self.assertNet(_at(2026, 7, 15, 0, 5), RTOU_OFFPEAK)  # starts 00:00

    def test_rtoune_matches_rtou(self):
        for end in (_at(2026, 12, 2, 0, 5), _at(2026, 12, 2, 0, 35), _at(2026, 7, 15, 0, 5)):
            self.assertEqual(_net(end, 'RTOUNE'), _net(end, 'RTOU'))

    def test_settled_rtou_intervals(self):
        rows = [
            (_at(2026, 12, 1, 23, 55), 95.0, 36.10424731),  # src:98bdee77eda5
            (_at(2026, 12, 2, 0, 5), 102.3, 37.0073792),  # src:0d5f93967178
            (_at(2026, 12, 2, 0, 30), 113.23, 38.35960269),  # src:c2fd42bd934e
            (_at(2026, 12, 2, 0, 35), 101.02, 25.12302183),  # src:e79d2af4ca76
            (_at(2026, 12, 2, 6, 5), 27.52, 27.75584464),  # src:784cc8aee096
            (_at(2026, 12, 5, 0, 20), 125.0, 39.81574821),  # src:f50ccd62ac35
            (_at(2026, 12, 5, 0, 35), 132.91, 29.06834727),  # src:50e6dfa57706
        ]
        for end, rrp, buy in rows:
            self.assertAlmostEqual(K * rrp / 10 + FEE + _net(end, 'RTOU'), buy, delta=0.002, msg=str(end))



class TestSbeleGetPeriodsShape(unittest.TestCase):
    """Every SBELE period has a start and an end, so callers can read its windows."""

    def test_no_open_ended_period(self):
        from aemo_to_tariff import sapower
        for when in (datetime(2025, 12, 1, tzinfo=ADL), datetime(2026, 12, 1, tzinfo=ADL)):
            for name, start, end, *_ in sapower.get_periods('SBELE', when):
                self.assertIsNotNone(start, name)
                self.assertIsNotNone(end, name)


if __name__ == '__main__':
    unittest.main()
