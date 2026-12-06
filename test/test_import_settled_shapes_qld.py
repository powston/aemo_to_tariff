"""Queensland import network parts checked against settled LocalVolts prices (Nov-Dec 2026).

Settled import price = k * spot + LocalVolts fee + network energy rate (GST-inclusive).
With k and the fee fitted per site, the residual against these models is 0.000 c/kWh.
Times are interval END (the AEMO label); windows are wall-clock ranges of the
interval START, Brisbane time (no daylight saving).
"""
import unittest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from aemo_to_tariff import energex, ergon

BNE = ZoneInfo('Australia/Brisbane')
GST = 1.1

# Ergon 2026-27 EBTOUET1 rates, c/kWh ex GST (AER 2026-27 consolidated stakeholder
# report, Tariff schedule: Volume Peak 0.25594, Off-peak 0.0147, Shoulder 0.06971 $/kWh).
EBTOUET1_PEAK = round(25.594 * GST, 4)
EBTOUET1_OFF_PEAK = round(1.470 * GST, 4)
EBTOUET1_SHOULDER = round(6.971 * GST, 4)


def _net(module, end, code):
    """Network part (c/kWh) of an interval ending at ``end``, spot 0."""
    return round(module.convert(end, code, 0.0), 4)


class TestErgonSmallBusinessToUWindows(unittest.TestCase):
    # Mon 30 Nov 2026 is a weekday; Sat 5 Dec 2026 is a weekend day.

    def test_weekday_off_peak_is_11_to_13_only(self):
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 11, 0, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_SHOULDER)
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 11, 5, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_OFF_PEAK)
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 13, 0, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_OFF_PEAK)
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 13, 5, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_SHOULDER)
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 15, 30, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_SHOULDER)

    def test_weekday_peak_is_17_to_20_only(self):
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 16, 30, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_SHOULDER)
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 17, 0, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_SHOULDER)
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 17, 5, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_PEAK)
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 20, 0, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_PEAK)
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 20, 5, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_SHOULDER)
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 3, 0, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_SHOULDER)

    def test_weekend_has_no_peak(self):
        for hour in (16, 17, 18, 19, 20, 21):
            self.assertEqual(_net(ergon, datetime(2026, 12, 5, hour, 30, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_SHOULDER)
        self.assertEqual(_net(ergon, datetime(2026, 12, 5, 12, 0, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_OFF_PEAK)
        self.assertEqual(_net(ergon, datetime(2026, 12, 5, 13, 30, tzinfo=BNE), 'EBTOUET1'), EBTOUET1_SHOULDER)

    def test_day_type_follows_the_interval_start(self):
        # The interval ending 00:00 Saturday started 23:55 Friday (a weekday);
        # both are Shoulder, so check via get_periods on the start instead.
        friday = ergon.get_periods('EBTOUET1', interval_time=datetime(2026, 12, 4, 23, 55, tzinfo=BNE))
        saturday = ergon.get_periods('EBTOUET1', interval_time=datetime(2026, 12, 5, 0, 0, tzinfo=BNE))
        self.assertIn('Peak', [p[0] for p in friday])
        self.assertNotIn('Peak', [p[0] for p in saturday])

    def test_utc_input_uses_brisbane_day(self):
        # 07:05Z Sat 5 Dec = 17:05 Brisbane Saturday -> Shoulder, not Peak.
        self.assertEqual(_net(ergon, datetime(2026, 12, 5, 7, 5, tzinfo=timezone.utc), 'EBTOUET1'), EBTOUET1_SHOULDER)
        # 07:05Z Fri 4 Dec = 17:05 Brisbane Friday -> Peak.
        self.assertEqual(_net(ergon, datetime(2026, 12, 4, 7, 5, tzinfo=timezone.utc), 'EBTOUET1'), EBTOUET1_PEAK)

    def test_business_family_shares_the_windows(self):
        weekday_1730 = datetime(2026, 11, 30, 17, 30, tzinfo=BNE)
        weekday_1630 = datetime(2026, 11, 30, 16, 30, tzinfo=BNE)
        saturday_1730 = datetime(2026, 12, 5, 17, 30, tzinfo=BNE)
        for code, peak, shoulder in (('WBTOUET1', 25.594, 6.971), ('MBTOUET4', 24.384, 5.761),
                                     ('EBTDEMT1', 1.594, 7.496), ('WBTDEMT1', 1.594, 7.496),
                                     ('MBTDEMT4', 0.384, 6.286)):
            with self.subTest(code=code):
                self.assertEqual(_net(ergon, weekday_1730, code), round(peak * GST, 4))
                self.assertEqual(_net(ergon, weekday_1630, code), round(shoulder * GST, 4))
                self.assertEqual(_net(ergon, saturday_1730, code), round(shoulder * GST, 4))

    def test_residential_tou_keeps_its_every_day_16_to_21_peak(self):
        peak = round(18.387 * GST, 4)
        off_peak = round(0.277 * GST, 4)
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 16, 30, tzinfo=BNE), 'ERTOUET1'), peak)
        self.assertEqual(_net(ergon, datetime(2026, 12, 5, 20, 30, tzinfo=BNE), 'ERTOUET1'), peak)
        self.assertEqual(_net(ergon, datetime(2026, 11, 30, 15, 30, tzinfo=BNE), 'ERTOUET1'), off_peak)


class TestErgonEBTOUET1SettledRows(unittest.TestCase):
    """Settled LocalVolts import prices for an EBTOUET1 meter (meter:dd559e2e0818).

    Fitted over 1,275 sampled intervals for that meter (384 for meter:979fd4f32d3b; both give the same
    fit): k = 1.09988
    (0.9999 x GST), fee = 0.84295 c/kWh, max residual < 1e-8 c/kWh.
    """
    K = 1.0998834
    FEE = 0.84295
    ROWS = (
        # (interval end UTC, rrp $/MWh, settled buy c/kWh)  local start
        ('2026-11-23T01:05:00+00:00', 0.9, 2.55894203),     # Mon 11:00 off-peak  src:b92efd4e1d8c
        ('2026-11-23T03:05:00+00:00', -1.29, 8.36916757),   # Mon 13:00 shoulder  src:3e3357cf611c
        ('2026-11-23T06:05:00+00:00', 61.25, 15.24783835),  # Mon 16:00 shoulder  src:e26b0228e288
        ('2026-11-23T07:05:00+00:00', 92.52, 39.17247374),  # Mon 17:00 peak  src:71204d1959d0
        ('2026-11-23T10:05:00+00:00', 115.72, 21.23890323),  # Mon 20:00 shoulder  src:59c2c987a36e
        ('2026-11-22T08:05:00+00:00', 101.81, 19.70896542),  # Sun 18:00 shoulder  src:db25fa8e2c22
        ('2026-11-28T02:05:00+00:00', 58.89, 8.93716587),   # Sat 12:00 off-peak  src:a33a525d85e0
    )

    def test_settled_rows_reproduce(self):
        for end, rrp, buy in self.ROWS:
            with self.subTest(end=end):
                t = datetime.fromisoformat(end)
                predicted = self.K * rrp / 10 + self.FEE + ergon.convert(t, 'EBTOUET1', 0.0)
                self.assertAlmostEqual(predicted, buy, places=3)


class TestEnergexTariffChangeMidWeek(unittest.TestCase):
    """Energex 6900 is unchanged; one meter's settled import was billed on 3900 first.

    One meter (meter:f298722fc6e2; LocalVolts import '6900', export '7500', first settled
    29 Nov 2026) fits
    k = 1.17216 (export DLF x MLF 1.0656 x GST) and fee 0.8244 c/kWh (the same fee
    as the other 6900 sites) with residual 0.000 c/kWh when the network part is
    Energex 3900 (Residential TOU Demand & Energy, evening 2.533 c ex GST) up to
    2 Dec and 6900 (evening 19.533 c) from 3 Dec. The two tariffs share every
    other energy rate, so only the 16:00-21:00 evening reveals the change.
    """
    K = 1.17216
    FEE = 0.8244

    def _predict(self, end, rrp, code):
        return self.K * rrp / 10 + self.FEE + energex.convert(datetime.fromisoformat(end), code, 0.0)

    def test_before_3_december_evening_is_3900(self):
        # Tue 1 Dec 18:00 Brisbane start.
        self.assertAlmostEqual(self._predict('2026-12-01T08:05:00+00:00', 93.21, '3900'), 14.53607751, places=3)  # src:f11f32d47e95
        self.assertGreater(abs(self._predict('2026-12-01T08:05:00+00:00', 93.21, '6900') - 14.53607751), 15)

    def test_from_3_december_evening_is_6900(self):
        # Fri 4 Dec 18:00 Brisbane start.
        self.assertAlmostEqual(self._predict('2026-12-04T08:05:00+00:00', 130.51, '6900'), 37.60811093, places=3)  # src:bd089a276b70

    def test_outside_the_evening_3900_and_6900_agree(self):
        self.assertAlmostEqual(self._predict('2026-11-30T02:05:00+00:00', 1.0, '6900'), 1.41899515, places=3)  # src:693a5983bf94
        self.assertAlmostEqual(self._predict('2026-11-29T21:05:00+00:00', 9.99, '6900'), 8.67123725, places=3)  # src:d6694acad7cc
        for end in ('2026-11-30T02:05:00+00:00', '2026-11-29T21:05:00+00:00'):
            t = datetime.fromisoformat(end)
            self.assertEqual(energex.convert(t, '3900', 0.0), energex.convert(t, '6900', 0.0))



class TestErgonGetPeriodsDefault(unittest.TestCase):
    """get_periods() without a time must not depend on the day it is called."""

    def test_no_interval_returns_weekday_windows(self):
        weekday = ergon.get_periods('EBTOUET1', datetime(2026, 12, 7, 12, 0, tzinfo=BNE))
        self.assertEqual(ergon.get_periods('EBTOUET1'), weekday)
        self.assertIn('Peak', [p[0] for p in ergon.get_periods('EBTOUET1')])


if __name__ == '__main__':
    unittest.main()
