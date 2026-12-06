"""NSW import network parts checked against settled LocalVolts prices (Nov-Dec 2026).

A per-site-slope, per-local-hour (weekday/weekend) regression of the settled import
price on spot gives the network part actually billed. These cases pin
convert() to that shape. Times are interval END (the AEMO/NEM12 label); windows are
wall-clock ranges of the interval START, so the interval ending 15:00 is outside a
15:00 peak and the one ending 21:00 is inside a peak that ends at 21:00.
"""
import unittest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from aemo_to_tariff import ausgrid, essential

SYD = ZoneInfo('Australia/Sydney')
GST = 1.1


def _part(module, end, code, rrp=100.0):
    return round(module.convert(end, code, rrp) - rrp / 10, 4)


# AER 2026-27 consolidated stakeholder report, 'Tariff schedule' sheet (ex GST):
#   Ausgrid    EA225   Small Business ToU             peak 39.7570  off-peak 5.8997
#   Essential  BLNRSS2 LV Residential ToU Sun Soaker  peak 17.9566  off-peak 6.3275
EA225_PEAK = round(39.7570 * GST, 4)
EA225_OFF = round(5.8997 * GST, 4)
BLNRSS2_PEAK = round(17.9566 * GST, 4)
BLNRSS2_OFF = round(6.3275 * GST, 4)

FRI = (2026, 12, 4)
SAT = (2026, 12, 5)
SUN = (2026, 12, 6)
MON = (2026, 12, 7)


def _syd(day, hour, minute=0):
    return datetime(*day, hour, minute, tzinfo=SYD)


class TestAusgridEA225WeekdayPeak(unittest.TestCase):
    def test_weekday_peak_15_to_21(self):
        for day in (FRI, MON):
            self.assertEqual(_part(ausgrid, _syd(day, 15, 5), 'EA225'), EA225_PEAK)
            self.assertEqual(_part(ausgrid, _syd(day, 18, 0), 'EA225'), EA225_PEAK)
            self.assertEqual(_part(ausgrid, _syd(day, 12, 0), 'EA225'), EA225_OFF)

    def test_weekend_is_off_peak_all_day(self):
        for day in (SAT, SUN):
            for hour, minute in ((0, 5), (9, 0), (15, 5), (18, 0), (21, 0), (23, 55)):
                self.assertEqual(_part(ausgrid, _syd(day, hour, minute), 'EA225'), EA225_OFF,
                                 f'{day} {hour:02d}:{minute:02d}')

    def test_interval_ending_on_peak_start_is_off_peak(self):
        self.assertEqual(_part(ausgrid, _syd(FRI, 15, 0), 'EA225'), EA225_OFF)

    def test_interval_ending_on_peak_end_is_peak(self):
        self.assertEqual(_part(ausgrid, _syd(FRI, 21, 0), 'EA225'), EA225_PEAK)
        self.assertEqual(_part(ausgrid, _syd(FRI, 21, 5), 'EA225'), EA225_OFF)

    def test_utc_input_uses_the_local_day(self):
        # Fri 18:00 AEDT = Fri 07:00 UTC; Sat 18:00 AEDT = Sat 07:00 UTC.
        self.assertEqual(_part(ausgrid, datetime(2026, 12, 4, 7, 0, tzinfo=timezone.utc), 'EA225'), EA225_PEAK)
        self.assertEqual(_part(ausgrid, datetime(2026, 12, 5, 7, 0, tzinfo=timezone.utc), 'EA225'), EA225_OFF)

    def test_shoulder_month_weekday_still_off_peak(self):
        self.assertEqual(_part(ausgrid, datetime(2027, 4, 15, 18, 0, tzinfo=SYD), 'EA225'), EA225_OFF)

    def test_residential_ea025_still_peaks_every_day(self):
        # Settled EA025 (22 sites) carries the peak 15:00-21:00 on weekends too.
        self.assertEqual(_part(ausgrid, _syd(SAT, 18, 0), 'EA025'), round(32.5164 * GST, 4))
        self.assertEqual(_part(ausgrid, _syd(SUN, 15, 5), 'EA025'), round(32.5164 * GST, 4))


class TestEssentialBLNRSS2(unittest.TestCase):
    """BLNRSS2 stays at the AER 2026-27 rates.

    Settled LocalVolts BLNRSS2 prices (13 sites, Nov-Dec 2026) match the 2025-26
    rates (peak 16.9522, off-peak 5.8530 ex GST) plus a flat ~1.32 c/kWh retailer
    fee -- the same fee seen on BLNBSS1 at 2026-27 rates -- i.e. the retailer still
    bills last year's BLNRSS2 network rate. The library follows the approved price;
    a change here must be a deliberate decision, not a fit to that data.
    """

    def test_peak_every_day_07_10_and_15_22(self):
        for day in (FRI, SAT, SUN):
            self.assertEqual(_part(essential, _syd(day, 7, 5), 'BLNRSS2'), BLNRSS2_PEAK)
            self.assertEqual(_part(essential, _syd(day, 10, 0), 'BLNRSS2'), BLNRSS2_PEAK)
            self.assertEqual(_part(essential, _syd(day, 15, 5), 'BLNRSS2'), BLNRSS2_PEAK)
            self.assertEqual(_part(essential, _syd(day, 22, 0), 'BLNRSS2'), BLNRSS2_PEAK)

    def test_off_peak_elsewhere_including_boundaries(self):
        for day in (FRI, SAT):
            self.assertEqual(_part(essential, _syd(day, 7, 0), 'BLNRSS2'), BLNRSS2_OFF)
            self.assertEqual(_part(essential, _syd(day, 10, 5), 'BLNRSS2'), BLNRSS2_OFF)
            self.assertEqual(_part(essential, _syd(day, 15, 0), 'BLNRSS2'), BLNRSS2_OFF)
            self.assertEqual(_part(essential, _syd(day, 22, 5), 'BLNRSS2'), BLNRSS2_OFF)
            self.assertEqual(_part(essential, _syd(day, 3, 0), 'BLNRSS2'), BLNRSS2_OFF)

    def test_rates_are_aer_2026_27(self):
        periods = {name: rate for name, _, _, rate in essential.get_periods('BLNRSS2', _syd(FRI, 12))}
        self.assertEqual(periods['Peak'], 17.9566)
        self.assertEqual(periods['Off-Peak'], 6.3275)


if __name__ == '__main__':
    unittest.main()
