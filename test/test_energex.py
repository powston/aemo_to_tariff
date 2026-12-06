import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
import aemo_to_tariff.energex as energex
from aemo_to_tariff import calculate_demand_fee

BRISBANE = ZoneInfo('Australia/Brisbane')


class TestEnergex(unittest.TestCase):
    def test_feed_in_convert(self):
        interval_time = datetime(2023, 1, 15, 17, 0, tzinfo=BRISBANE)
        tariff_code = '6900'
        feed_in_price = energex.convert_feed_in_tariff(interval_time, tariff_code, 100.0)
        self.assertAlmostEqual(feed_in_price, 10.00, places=1)

    def test_convert_2025_26(self):
        # Before 1 July 2026 transition: uses 2025–26 prices (Overnight 4.868 c/kWh)
        interval_time = datetime(2023, 7, 15, 10, 0, tzinfo=BRISBANE)
        price = energex.convert(interval_time, '6900', 100.0)
        self.assertAlmostEqual(price, 15.3548, places=2)

    def test_convert_2026_27(self):
        # On/after 1 July 2026: uses 2026–27 prices (Overnight 6.069 c/kWh)
        interval_time = datetime(2026, 7, 15, 10, 0, tzinfo=BRISBANE)
        price = energex.convert(interval_time, '6900', 100.0)
        self.assertAlmostEqual(price, 16.6759, places=2)

    def test_get_daily_fee_2025_26(self):
        interval_time = datetime(2025, 9, 1, 12, 0, tzinfo=BRISBANE)
        self.assertAlmostEqual(energex.get_daily_fee('6900', 20000, interval_time=interval_time), 51.8, 3)

    def test_daily_fees_2025_26_match_aer(self):
        # Fixed charges ($/day) from the AER 2025-26 consolidated stakeholder
        # report, Tariff schedule; get_daily_fee returns cents/day.
        interval_time = datetime(2025, 9, 1, 12, 0, tzinfo=BRISBANE)
        aer = {'8400': 0.694, '6900': 0.518, '3900': 0.323, '8500': 0.929,
               '6800': 0.977, '3800': 0.702, '8300': 7.603, '7200': 7.544,
               '6700': 7.603, '94300': 7.544, '94000': 7.544}
        for code, fee in aer.items():
            with self.subTest(code=code):
                self.assertAlmostEqual(
                    energex.get_daily_fee(code, annual_usage=10000, interval_time=interval_time),
                    fee * 100, places=3)

    def test_energy_rates_2025_26_match_aer(self):
        # AER 2025-26 consolidated stakeholder report, c/kWh ex-GST; convert()
        # adds GST. Weekday 2 Sep 2025; HH:05 lands in HH:00 after the 5-min shift.
        cases = [('8400', 14, 8.918), ('8500', 14, 9.862), ('6700', 14, 9.944),
                 ('8300', 14, 2.814), ('3900', 18, 2.367), ('3900', 12, 0.476),
                 ('3900', 2, 4.868)]
        for code, hour, rate in cases:
            dt = datetime(2025, 9, 2, hour, 5, tzinfo=BRISBANE)
            with self.subTest(code=code, hour=hour):
                self.assertAlmostEqual(energex.convert(dt, code, 100.0), 10.0 + rate * 1.1, places=3)

    def test_demand_charges_2025_26_match_aer(self):
        dt = datetime(2025, 9, 2, 18, 0, tzinfo=BRISBANE)
        self.assertAlmostEqual(energex.calculate_demand_fee('3900', 1.0, interval_time=dt), 7.000, places=6)
        self.assertAlmostEqual(energex.calculate_demand_fee('8300', 1.0, interval_time=dt), 13.427, places=6)

    def test_get_daily_fee_2026_27(self):
        interval_time = datetime(2026, 9, 1, 12, 0, tzinfo=BRISBANE)
        self.assertAlmostEqual(energex.get_daily_fee('6900', 20000, interval_time=interval_time), 65.1, 3)



class TestLvDemandTou7200(unittest.TestCase):
    # NTC 7200 demand is billed per kVA. Expected dollars are demand line items
    # from invoices for one Powston meter (meter:d710aa20b769; test/SOURCES.md): Jan 2026 (2025-26 prices) and Aug 2026
    # (2026-27 prices).
    JAN_2026 = datetime(2026, 1, 15, 17, 30, tzinfo=BRISBANE)
    AUG_2026 = datetime(2026, 8, 6, 17, 30, tzinfo=BRISBANE)

    def test_peak_demand_2025_26_matches_invoice(self):
        fee = energex.calculate_demand_fee('7200', 49.69, tou='Peak', interval_time=self.JAN_2026)
        self.assertAlmostEqual(fee, 667.19, places=2)

    def test_shoulder_demand_2025_26_matches_invoice(self):
        fee = energex.calculate_demand_fee('7200', 53.94, tou='Shoulder', interval_time=self.JAN_2026)
        self.assertAlmostEqual(fee, 161.82, places=2)

    def test_peak_demand_2026_27_matches_invoice(self):
        fee = energex.calculate_demand_fee('7200', 27.02, tou='Peak', interval_time=self.AUG_2026)
        self.assertAlmostEqual(fee, 375.93, places=2)

    def test_shoulder_demand_2026_27_matches_invoice(self):
        fee = energex.calculate_demand_fee('7200', 27.47, tou='Shoulder', interval_time=self.AUG_2026)
        self.assertAlmostEqual(fee, 100.87, places=2)

    def test_top_level_default_charges_peak(self):
        # convert.calculate_demand_fee passes no tou; it must default to the Peak
        # charge rather than silently returning 0 (27.02 kVA -> $375.93 invoiced).
        fee = calculate_demand_fee('energex', '7200', 27.02, interval_time=self.AUG_2026)
        self.assertAlmostEqual(fee, 375.93, places=2)

    def test_tou_lookup_is_case_insensitive(self):
        for tou in ('shoulder', 'Shoulder', 'SHOULDER'):
            fee = energex.calculate_demand_fee('7200', 27.47, tou=tou, interval_time=self.AUG_2026)
            self.assertAlmostEqual(fee, 100.87, places=2)
        self.assertEqual(energex.calculate_demand_fee('7200', 27.47, tou='off-peak', interval_time=self.AUG_2026), 0.0)

    def test_demand_fee_prorates_billing_period(self):
        # $/kVA/month over a 30-day month: a 1-day period is 1/30th, a 91-day quarter ~3x
        one_day = energex.calculate_demand_fee('7200', 27.02, days=1, interval_time=self.AUG_2026)
        quarter = energex.calculate_demand_fee('7200', 27.02, days=91, interval_time=self.AUG_2026)
        self.assertAlmostEqual(one_day, 27.02 * 13.913 / 30, places=4)
        self.assertAlmostEqual(quarter, 27.02 * 13.913 * 91 / 30, places=4)

    def test_residential_demand_3700_default_peak(self):
        fee = calculate_demand_fee('energex', '3700', 1.0, interval_time=self.AUG_2026)
        self.assertAlmostEqual(fee, 8.998, places=3)

    def test_estimate_uses_peak_rate_in_evening_window(self):
        self.assertAlmostEqual(energex.estimate_demand_fee(self.AUG_2026, '7200', 1.0), 13.913, places=3)

    def test_daily_fee_2026_27_matches_invoice(self):
        # DUOS 7.412 + TUOS 1.682 + jurisdictional 0.04 $/day, returned in c/day
        self.assertAlmostEqual(energex.get_daily_fee('7200', interval_time=self.AUG_2026), 913.4, places=1)

class TestLargeTouEnergy(unittest.TestCase):
    # NTC 94300 (SAC Large TOU Energy) — rates from the AER consolidated
    # stakeholder reports: 2025-26 peak 24.736 / off-peak 0.476 / shoulder
    # 20.136 c/kWh, $7.544/day; 2026-27 peak 25.876 / off-peak 1.627 /
    # shoulder 19.540 c/kWh, $7.777/day.

    def test_translate_tariff_94300(self):
        # 5-digit code must not be truncated
        self.assertEqual(energex.translate_tariff('94300'), '94300')

    def test_convert_peak_2025_26(self):
        # 18:05 → adjusted to 18:00 → Peak 24.736
        dt = datetime(2025, 8, 15, 18, 5, tzinfo=BRISBANE)
        price = energex.convert(dt, '94300', 100.0)
        self.assertAlmostEqual(price, 10.0 + 24.736 * 1.1, places=3)

    def test_convert_offpeak_2025_26(self):
        # 12:00 → Off-Peak 0.476 (was mistranscribed as 0.00476 in $/kWh)
        dt = datetime(2025, 8, 15, 12, 0, tzinfo=BRISBANE)
        price = energex.convert(dt, '94300', 100.0)
        self.assertAlmostEqual(price, 10.0 + 0.476 * 1.1, places=3)

    def test_convert_shoulder_afternoon_gap_2025_26(self):
        # 15:00 sits in the 14:00-16:00 window that used to be an uncovered gap
        dt = datetime(2025, 8, 15, 15, 0, tzinfo=BRISBANE)
        price = energex.convert(dt, '94300', 100.0)
        self.assertAlmostEqual(price, 10.0 + 20.136 * 1.1, places=3)

    def test_convert_shoulder_overnight_2025_26(self):
        dt = datetime(2025, 8, 15, 22, 0, tzinfo=BRISBANE)
        price = energex.convert(dt, '94300', 100.0)
        self.assertAlmostEqual(price, 10.0 + 20.136 * 1.1, places=3)

    def test_convert_peak_2026_27(self):
        dt = datetime(2026, 8, 15, 18, 5, tzinfo=BRISBANE)
        price = energex.convert(dt, '94300', 100.0)
        self.assertAlmostEqual(price, 10.0 + 25.876 * 1.1, places=3)

    def test_convert_shoulder_afternoon_gap_2026_27(self):
        dt = datetime(2026, 8, 15, 15, 0, tzinfo=BRISBANE)
        price = energex.convert(dt, '94300', 100.0)
        self.assertAlmostEqual(price, 10.0 + 19.540 * 1.1, places=3)

    def test_periods_cover_full_day(self):
        # Every minute of the day must match a period in both price years
        # (the old entries left 14:00-16:00 uncovered).
        from datetime import time as t
        for year in (2025, 2026):
            when = datetime(year, 8, 15, 12, 0, tzinfo=BRISBANE)
            periods = energex.get_periods('94300', interval_time=when)
            for minutes in range(0, 24 * 60):
                now = t(minutes // 60, minutes % 60)
                matched = any(
                    start <= now < end or (start > end and (now >= start or now < end))
                    for _, start, end, _ in periods
                )
                self.assertTrue(matched, f"no period covers {now} in {year}")

    def test_daily_fee_94300_2025_26(self):
        # Fee table is $/day; get_daily_fee returns cents/day.
        interval_time = datetime(2025, 9, 1, 12, 0, tzinfo=BRISBANE)
        self.assertAlmostEqual(energex.get_daily_fee('94300', interval_time=interval_time), 754.4, 3)

    def test_daily_fee_94300_2026_27(self):
        interval_time = datetime(2026, 9, 1, 12, 0, tzinfo=BRISBANE)
        self.assertAlmostEqual(energex.get_daily_fee('94300', interval_time=interval_time), 777.7, 3)

    def test_get_periods_94300(self):
        interval_time = datetime(2025, 9, 1, 12, 0, tzinfo=BRISBANE)
        names = {p[0] for p in energex.get_periods('94300', interval_time=interval_time)}
        self.assertEqual(names, {'Peak', 'Off-Peak', 'Shoulder'})

    def test_estimate_demand_fee_94300(self):
        # Energy-only tariff: must not fall back to the 3700 demand charge.
        interval_time = datetime(2025, 9, 1, 18, 0, tzinfo=BRISBANE)
        self.assertEqual(energex.estimate_demand_fee(interval_time, '94300', 5.0), 0.0)


class TestLargeDynamicFlexStorage(unittest.TestCase):
    # NTC 94000 (SAC Large Dynamic Flex Storage) — per the Energex TSS
    # 2025-30 Table 9 and the AER consolidated stakeholder reports, the only
    # volume charge is Peak 17:00-20:00 (1.736 c/kWh 2025-26, 1.876 c/kWh
    # 2026-27); off-peak (11:00-13:00) and shoulder are zero. Daily fees are
    # $7.544/day (2025-26) and $8.382/day (2026-27).

    def test_translate_tariff_94000(self):
        # 5-digit code must not be truncated
        self.assertEqual(energex.translate_tariff('94000'), '94000')

    def test_convert_peak_2025_26(self):
        # 18:05 → adjusted to 18:00 → Peak 1.736
        dt = datetime(2025, 8, 15, 18, 5, tzinfo=BRISBANE)
        price = energex.convert(dt, '94000', 100.0)
        self.assertAlmostEqual(price, 10.0 + 1.736 * 1.1, places=3)

    def test_convert_peak_2026_27(self):
        dt = datetime(2026, 8, 15, 18, 5, tzinfo=BRISBANE)
        price = energex.convert(dt, '94000', 100.0)
        self.assertAlmostEqual(price, 10.0 + 1.876 * 1.1, places=3)

    def test_convert_zero_network_outside_peak(self):
        # Off-peak and shoulder carry no volume charge: spot only
        for year in (2025, 2026):
            for hour in (0, 6, 12, 15, 22):
                dt = datetime(year, 8, 15, hour, 30, tzinfo=BRISBANE)
                price = energex.convert(dt, '94000', 100.0)
                self.assertAlmostEqual(price, 10.0, places=3, msg=f"{year} {hour}:30")

    def test_daily_fee_94000_2025_26(self):
        # Fee table is $/day; get_daily_fee returns cents/day.
        interval_time = datetime(2025, 9, 1, 12, 0, tzinfo=BRISBANE)
        self.assertAlmostEqual(energex.get_daily_fee('94000', interval_time=interval_time), 754.4, 3)

    def test_daily_fee_94000_2026_27(self):
        interval_time = datetime(2026, 9, 1, 12, 0, tzinfo=BRISBANE)
        self.assertAlmostEqual(energex.get_daily_fee('94000', interval_time=interval_time), 838.2, 3)

    def test_get_periods_94000(self):
        interval_time = datetime(2025, 9, 1, 12, 0, tzinfo=BRISBANE)
        names = {p[0] for p in energex.get_periods('94000', interval_time=interval_time)}
        self.assertEqual(names, {'Peak', 'Off-Peak', 'Shoulder'})

    def test_estimate_demand_fee_94000(self):
        # Energy-only tariff: must not fall back to the 3700 demand charge.
        interval_time = datetime(2025, 9, 1, 18, 0, tzinfo=BRISBANE)
        self.assertEqual(energex.estimate_demand_fee(interval_time, '94000', 5.0), 0.0)


class TestTwoWayTariff(unittest.TestCase):

    def test_import_peak_summer(self):
        # Summer peak: Jan 15, 18:00 → Peak rate 19.533
        dt = datetime(2027, 1, 15, 18, 0, tzinfo=BRISBANE)
        price = energex.convert_two_way_tariff(dt, 100.0, is_export=False)
        self.assertAlmostEqual(price, 10.0 + 19.533 * 1.1, places=2)

    def test_import_offpeak_summer(self):
        # Summer off-peak: Jan 15, 12:00 → Off-Peak 0.434
        dt = datetime(2027, 1, 15, 12, 0, tzinfo=BRISBANE)
        price = energex.convert_two_way_tariff(dt, 100.0, is_export=False)
        self.assertAlmostEqual(price, 10.0 + 0.434 * 1.1, places=2)

    def test_import_shoulder_summer(self):
        # Summer shoulder: Jan 15, 21:00 → Shoulder 6.069
        dt = datetime(2027, 1, 15, 21, 0, tzinfo=BRISBANE)
        price = energex.convert_two_way_tariff(dt, 100.0, is_export=False)
        self.assertAlmostEqual(price, 10.0 + 6.069 * 1.1, places=2)

    def test_import_offpeak_nonsummer(self):
        # Non-summer off-peak: Jul 15, 12:00 → Off-Peak 0.434
        dt = datetime(2026, 7, 15, 12, 0, tzinfo=BRISBANE)
        price = energex.convert_two_way_tariff(dt, 100.0, is_export=False)
        self.assertAlmostEqual(price, 10.0 + 0.434 * 1.1, places=2)

    def test_import_shoulder_nonsummer(self):
        # Non-summer shoulder (no peak period): Jul 15, 18:00 → Shoulder 6.069
        dt = datetime(2026, 7, 15, 18, 0, tzinfo=BRISBANE)
        price = energex.convert_two_way_tariff(dt, 100.0, is_export=False)
        self.assertAlmostEqual(price, 10.0 + 6.069 * 1.1, places=2)

    def test_export_reward_summer(self):
        # Summer export reward raises the sell price: Jan 15, 18:00 → +12.195
        dt = datetime(2027, 1, 15, 18, 0, tzinfo=BRISBANE)
        price = energex.convert_two_way_tariff(dt, 100.0, is_export=True)
        self.assertAlmostEqual(price, 10.0 + 12.195, places=2)

    def test_export_charge_nonsummer(self):
        # Non-summer export charge 11:00-13:00 lowers the sell price: Jul 15, 12:00 → -2.210
        dt = datetime(2026, 7, 15, 12, 0, tzinfo=BRISBANE)
        price = energex.convert_two_way_tariff(dt, 100.0, is_export=True)
        self.assertAlmostEqual(price, 10.0 - 2.210, places=2)

    def test_export_bel_exempt(self):
        # BEL exempt window 10:00-11:00: Jul 15, 10:30 → 0 network
        dt = datetime(2026, 7, 15, 10, 30, tzinfo=BRISBANE)
        price = energex.convert_two_way_tariff(dt, 100.0, is_export=True)
        self.assertAlmostEqual(price, 10.0 + 0.0, places=2)

    def test_export_no_charge_nonsummer_evening(self):
        # Non-summer evening export: no charge
        dt = datetime(2026, 7, 15, 20, 0, tzinfo=BRISBANE)
        price = energex.convert_two_way_tariff(dt, 100.0, is_export=True)
        self.assertAlmostEqual(price, 10.0, places=2)

    def test_pre_july_2026_returns_spot_only(self):
        # Before 1 July 2026 — tariff doesn't exist, should return spot only
        dt = datetime(2025, 12, 15, 18, 0, tzinfo=BRISBANE)  # summer but pre-2026-27
        price = energex.convert_two_way_tariff(dt, 100.0, is_export=False)
        self.assertAlmostEqual(price, 10.0, places=2)  # spot only, no network

    def test_pre_july_2026_export_returns_spot_only(self):
        # Before 1 July 2026 — export, should return spot only
        dt = datetime(2025, 12, 15, 18, 0, tzinfo=BRISBANE)
        price = energex.convert_two_way_tariff(dt, 100.0, is_export=True)
        self.assertAlmostEqual(price, 10.0, places=2)  # spot only, no network

    def test_daily_fee_96200(self):
        # Fee table is $/day; get_daily_fee returns cents/day.
        interval_time = datetime(2026, 9, 1, 12, 0, tzinfo=BRISBANE)
        self.assertAlmostEqual(energex.get_daily_fee('96200', interval_time=interval_time), 65.1, 3)

    def test_translate_tariff_96200(self):
        # 96200 must not be truncated
        self.assertEqual(energex.translate_tariff('96200'), '96200')

    def test_convert_96200_dispatches(self):
        # Ensure convert() with tariff '96200' reaches convert_two_way_tariff
        dt = datetime(2027, 1, 15, 18, 5, tzinfo=BRISBANE)  # 18:05 → adjusted to 18:00 → peak
        price = energex.convert(dt, '96200', 100.0)
        self.assertAlmostEqual(price, 10.0 + 19.533 * 1.1, places=2)

    def test_convert_feed_in_tariff_96200x_dispatches(self):
        # Export via the public feed-in API must apply the seasonal reward/charge.
        summer = datetime(2027, 1, 15, 18, 5, tzinfo=BRISBANE)  # adjusted to 18:00 → reward
        self.assertAlmostEqual(energex.convert_feed_in_tariff(summer, '96200X', 100.0), 10.0 + 12.195, places=2)
        winter = datetime(2026, 7, 15, 12, 5, tzinfo=BRISBANE)  # adjusted to 12:00 → export charge
        self.assertAlmostEqual(energex.convert_feed_in_tariff(winter, '96200X', 100.0), 10.0 - 2.210, places=2)
        # Other tariffs remain spot-only.
        self.assertAlmostEqual(energex.convert_feed_in_tariff(summer, '6900X', 100.0), 10.0, places=2)

    def test_convert_feed_in_tariff_follows_two_way_import_tariff(self):
        # A 96200 NMI reports its export register as 9800 (LocalVolts metadata
        # for QB03200779: B1=9800, E1=96200); the reward must still apply.
        summer = datetime(2026, 11, 1, 18, 5, tzinfo=BRISBANE)
        self.assertAlmostEqual(
            energex.convert_feed_in_tariff(summer, '9800', 100.0, import_tariff='96200'), 10.0 + 12.195, places=2)
        winter = datetime(2026, 7, 15, 12, 5, tzinfo=BRISBANE)
        self.assertAlmostEqual(
            energex.convert_feed_in_tariff(winter, '9800', 100.0, import_tariff='96200'), 10.0 - 2.210, places=2)
        # Outside the reward/charge windows it is spot.
        midday_summer = datetime(2026, 11, 1, 12, 5, tzinfo=BRISBANE)
        self.assertAlmostEqual(
            energex.convert_feed_in_tariff(midday_summer, '9800', 100.0, import_tariff='96200'), 10.0, places=2)
        # 9800 on any other import tariff stays spot-only.
        self.assertAlmostEqual(
            energex.convert_feed_in_tariff(summer, '9800', 100.0, import_tariff='6900'), 10.0, places=2)
        self.assertAlmostEqual(energex.convert_feed_in_tariff(summer, '9800', 100.0), 10.0, places=2)

    def test_get_periods_96200_seasonal(self):
        # get_periods must return season-specific periods: the 17:00-20:00
        # Peak only exists Nov-Mar; outside summer that window is Shoulder.
        summer = datetime(2027, 1, 15, 12, 0, tzinfo=BRISBANE)
        names = {p[0] for p in energex.get_periods('96200', interval_time=summer)}
        self.assertEqual(names, {'Peak', 'Off-Peak', 'Shoulder'})
        non_summer = datetime(2026, 9, 1, 12, 0, tzinfo=BRISBANE)
        names = {p[0] for p in energex.get_periods('96200', interval_time=non_summer)}
        self.assertEqual(names, {'Off-Peak', 'Shoulder'})

    def test_estimate_demand_fee_96200_is_zero(self):
        # Energy-only trial tariff must not fall back to the 3700 demand charge.
        interval_time = datetime(2026, 9, 1, 18, 0, tzinfo=BRISBANE)
        self.assertEqual(energex.estimate_demand_fee(interval_time, '96200', 5.0), 0.0)


class TestSmallBusinessTouWindows(unittest.TestCase):
    # Energex 2025-30 TSS (amended May 2026, Table 3 / "Business Tariffs"):
    # business ToU tariffs 6800, 3800 and 7200 share these windows -- Off-Peak
    # 11:00-13:00 every day, Peak 17:00-20:00 weekdays only, Shoulder all
    # other times. 3800 and 7200 peak demand is measured in weekday 17:00-20:00.
    # convert() shifts intervals back 5 minutes, so HH:05 lands in HH:00.
    WEEKDAY_2025 = (2025, 8, 15)   # Friday
    WEEKEND_2025 = (2025, 8, 16)   # Saturday
    WEEKDAY_2026 = (2026, 8, 14)   # Friday
    WEEKEND_2026 = (2026, 8, 15)   # Saturday

    # (peak, off-peak, shoulder) c/kWh ex-GST
    RATES = {
        ('6800', 2025): (25.065, 0.476, 6.998),
        ('3800', 2025): (2.065, 0.476, 6.998),
        ('6800', 2026): (26.318, 1.627, 7.695),
        ('3800', 2026): (2.318, 1.627, 8.220),
        ('7200', 2025): (1.736, 0.476, 2.611),
        ('7200', 2026): (1.876, 1.627, 2.947),
    }

    def _price(self, code, ymd, hour):
        dt = datetime(*ymd, hour, 5, tzinfo=BRISBANE)
        return energex.convert(dt, code, 100.0)

    def _check(self, code, year, weekday, weekend):
        peak, offpeak, shoulder = self.RATES[(code, year)]
        cases = [
            (weekday, 18, peak),
            (weekend, 18, shoulder),
            (weekday, 12, offpeak),
            (weekend, 12, offpeak),
            (weekday, 14, shoulder),
            (weekend, 14, shoulder),
            (weekday, 16, shoulder),
            (weekday, 20, shoulder),
            (weekday, 22, shoulder),
        ]
        for ymd, hour, rate in cases:
            with self.subTest(code=code, day=ymd, hour=hour):
                self.assertAlmostEqual(self._price(code, ymd, hour),
                                       10.0 + rate * 1.1, places=3)

    def test_6800_2025_26(self):
        self._check('6800', 2025, self.WEEKDAY_2025, self.WEEKEND_2025)

    def test_6800_2026_27(self):
        self._check('6800', 2026, self.WEEKDAY_2026, self.WEEKEND_2026)

    def test_3800_2026_27(self):
        self._check('3800', 2026, self.WEEKDAY_2026, self.WEEKEND_2026)

    def test_7200_2025_26(self):
        self._check('7200', 2025, self.WEEKDAY_2025, self.WEEKEND_2025)

    def test_7200_2026_27(self):
        self._check('7200', 2026, self.WEEKDAY_2026, self.WEEKEND_2026)

    def test_7200_demand_weekend_evening_is_shoulder(self):
        for weekday, weekend, peak, shoulder in ((self.WEEKDAY_2025, self.WEEKEND_2025, 13.427, 3.000),
                                                 (self.WEEKDAY_2026, self.WEEKEND_2026, 13.913, 3.672)):
            cases = [(weekday, 18, peak), (weekend, 18, shoulder),
                     (weekday, 12, 0.0), (weekend, 12, 0.0), (weekday, 14, shoulder)]
            for ymd, hour, expected in cases:
                dt = datetime(*ymd, hour, 0, tzinfo=BRISBANE)
                with self.subTest(day=ymd, hour=hour):
                    self.assertAlmostEqual(energex.estimate_demand_fee(dt, '7200', 1.0), expected, places=6)

    def test_3800_2025_26(self):
        self._check('3800', 2025, self.WEEKDAY_2025, self.WEEKEND_2025)

    def test_daily_fees_2025_26(self):
        # AER 2025-26 consolidated stakeholder report fixed charges, in c/day.
        dt = datetime(*self.WEEKDAY_2025, 12, tzinfo=BRISBANE)
        self.assertAlmostEqual(energex.get_daily_fee('3800', interval_time=dt), 70.2, places=3)
        self.assertAlmostEqual(energex.get_daily_fee('6800', annual_usage=10000, interval_time=dt), 97.7, places=3)

    def test_get_periods_weekday_vs_weekend(self):
        for code, ymd_wd, ymd_we in (('6800', self.WEEKDAY_2025, self.WEEKEND_2025),
                                     ('6800', self.WEEKDAY_2026, self.WEEKEND_2026),
                                     ('3800', self.WEEKDAY_2025, self.WEEKEND_2025),
                                     ('3800', self.WEEKDAY_2026, self.WEEKEND_2026),
                                     ('7200', self.WEEKDAY_2025, self.WEEKEND_2025),
                                     ('7200', self.WEEKDAY_2026, self.WEEKEND_2026)):
            wd = energex.get_periods(code, datetime(*ymd_wd, 12, tzinfo=BRISBANE))
            we = energex.get_periods(code, datetime(*ymd_we, 12, tzinfo=BRISBANE))
            with self.subTest(code=code, year=ymd_wd[0]):
                self.assertIn('Peak', [p[0] for p in wd])
                self.assertNotIn('Peak', [p[0] for p in we])

    def test_3800_demand_only_weekday_evening(self):
        for weekday, weekend, rate in ((self.WEEKDAY_2025, self.WEEKEND_2025, 7.000),
                                       (self.WEEKDAY_2026, self.WEEKEND_2026, 7.000)):
            cases = [
                (weekday, 18, rate),
                (weekend, 18, 0.0),
                (weekday, 12, 0.0),
                (weekday, 14, 0.0),
                (weekday, 16, 0.0),
                (weekday, 20, 0.0),
            ]
            for ymd, hour, expected in cases:
                dt = datetime(*ymd, hour, 0, tzinfo=BRISBANE)
                with self.subTest(day=ymd, hour=hour):
                    self.assertAlmostEqual(
                        energex.estimate_demand_fee(dt, '3800', 10.0),
                        expected * 10.0, places=6)

    def test_3800_monthly_demand_fee_2026_27(self):
        dt = datetime(*self.WEEKDAY_2026, 18, tzinfo=BRISBANE)
        self.assertAlmostEqual(
            energex.calculate_demand_fee('3800', 10.0, days=30, interval_time=dt),
            70.0, places=6)
