"""Amber settled prices on Energex NTC 96200 (Residential Two-Way Tariff Trial), both directions.

The existing settled-reconciliation fixtures are all LocalVolts import prices. Amber's plan is a
pass-through too, but its shape differs in two ways that matter to callers:

    buy  = 1.1 * (LF * rrp + network + A)      network = 96200 import rate (ex GST)
    sell = LF * rrp + reward                   reward  = 96200 export reward/charge (no GST)

* LF is the site's loss factor (DLF x MLF). It is applied to BOTH directions: Amber's invoice
  shows the same factor on the wholesale import and export lines, and every feed-in interval
  below is LF * rrp (+ reward) to the cent. A caller that passes dlf=mlf=market=1 for exports
  under-states every Amber feed-in price by (LF - 1), about 6 % here.
* A is Amber's flat per-kWh adder (environmental + hedging + market fees on the invoice),
  2.566 c ex GST = 2.823 c incl GST at this site in December 2026. It sits above the 2.5 c
  ceiling that test_settled_reconciliation assumes for a retail margin, so Amber fixtures
  cannot share that file's per-network checks.

Cases are final (ActualInterval) prices from Amber's public API for one site on 96200, Energex,
3-4 Dec 2026 (AEST summer), interval-end times, no site, meter or account identifier. RRP is
public market data (Amber's spotPerKwh / 1.1, $/MWh). Network rates and the summer 17:00-20:00
export reward come from the library itself; only LF and A are fitted.
"""
import statistics
import unittest
from collections import defaultdict
from datetime import datetime

from aemo_to_tariff.convert import spot_to_tariff, spot_to_feed_in_tariff

GST = 1.1

# interval end (UTC), rrp $/MWh, Amber settled buy c/kWh incl GST, Amber settled sell c/kWh
CASES = [
    ('2026-12-03T15:30:00+00:00', 103.95, 21.66846, 11.06290),  # 01:30 AEST shoulder
    ('2026-12-03T19:00:00+00:00', 113.01, 22.72809, 12.02620),  # 05:00 AEST shoulder
    ('2026-12-04T00:30:00+00:00', -3.10, 2.93788, -0.32990),    # 10:30 AEST off-peak
    ('2026-12-04T03:00:00+00:00', -6.00, 2.59841, -0.63851),    # 13:00 AEST off-peak
    ('2026-12-04T06:00:00+00:00', 60.50, 16.58155, 6.43844),    # 16:00 AEST shoulder
    ('2026-12-04T07:30:00+00:00', 115.15, 37.78942, 24.44931),  # 17:30 AEST peak, export reward
    ('2026-12-04T08:45:00+00:00', 145.68, 41.36280, 27.69785),  # 18:45 AEST peak, export reward
    ('2026-12-04T09:30:00+00:00', 125.81, 39.03730, 25.58376),  # 19:30 AEST peak, export reward
    ('2026-12-04T11:00:00+00:00', 114.73, 22.92985, 12.20962),  # 21:00 AEST shoulder
    ('2026-12-04T13:00:00+00:00', 117.42, 23.24468, 12.49583),  # 23:00 AEST shoulder
]

NETWORK, TARIFF = 'energex', '96200'
NO_LF = dict(dlf=1, mlf=1, market=1)


def _t(s):
    return datetime.fromisoformat(s)


def network_component(t, rrp):
    """The library's import price minus its (unadjusted) energy term = network rate x GST."""
    return spot_to_tariff(t, NETWORK, TARIFF, rrp, **NO_LF) - rrp / 10


def export_adjustment(t, rrp):
    """The library's feed-in price minus its (unadjusted) energy term = reward or charge."""
    return spot_to_feed_in_tariff(t, NETWORK, TARIFF, rrp, import_tariff=TARIFF, **NO_LF) - rrp / 10


def fit_buy():
    """settled = k * rrp_c + network*GST + fee; fit k and one fee per network rate."""
    pts = [(rrp / 10, buy - network_component(_t(ts), rrp), round(network_component(_t(ts), rrp), 4))
           for ts, rrp, buy, _sell in CASES]
    n = len(pts); sx = sum(x for x, _y, _g in pts); sy = sum(y for _x, y, _g in pts)
    sxx = sum(x * x for x, _y, _g in pts); sxy = sum(x * y for x, y, _g in pts)
    k = (n * sxy - sx * sy) / (n * sxx - sx * sx)
    fees = defaultdict(list)
    for x, y, g in pts:
        fees[g].append(y - k * x)
    return k, {g: statistics.fmean(f) for g, f in fees.items()}, max(max(f) - min(f) for f in fees.values())


def fit_sell_lf():
    """settled = LF * rrp_c + reward; one LF per case (cases with |rrp| large enough)."""
    return [(sell - export_adjustment(_t(ts), rrp)) / (rrp / 10)
            for ts, rrp, _buy, sell in CASES if abs(rrp) > 10]


class TestAmberEnergex96200Buy(unittest.TestCase):

    def test_fee_agrees_across_network_periods(self):
        """Off-peak, shoulder and peak imply the same flat fee: the 96200 import rates and GST
        on the network component are right."""
        _k, fees, _r = fit_buy()
        self.assertEqual(len(fees), 3)
        self.assertLess(max(fees.values()) - min(fees.values()), 0.01, msg=str(fees))

    def test_spot_multiplier_is_loss_factor_times_gst(self):
        k, _f, _r = fit_buy()
        self.assertAlmostEqual(k / GST, 1.06425, places=3)

    def test_flat_fee(self):
        _k, fees, _r = fit_buy()
        self.assertAlmostEqual(statistics.fmean(fees.values()), 2.823, places=2)

    def test_model_reproduces_every_settled_buy(self):
        k, fees, _r = fit_buy()
        fee = statistics.fmean(fees.values())
        for ts, rrp, buy, _sell in CASES:
            with self.subTest(interval=ts):
                model = k * rrp / 10 + network_component(_t(ts), rrp) + fee
                self.assertAlmostEqual(model, buy, delta=0.01)


class TestAmberEnergex96200Sell(unittest.TestCase):

    def test_export_reward_window_and_amount(self):
        """17:00-20:00 summer intervals carry exactly the library's +12.195 c reward; others none."""
        lf = statistics.fmean(fit_sell_lf())
        for ts, rrp, _buy, sell in CASES:
            with self.subTest(interval=ts):
                self.assertAlmostEqual(sell - lf * rrp / 10, export_adjustment(_t(ts), rrp), delta=0.01)

    def test_loss_factor_applies_to_exports(self):
        """Feed-in carries the same loss factor as the import side, not 1.0."""
        lfs = fit_sell_lf()
        self.assertLess(max(lfs) - min(lfs), 0.001, msg=str(lfs))
        self.assertAlmostEqual(statistics.fmean(lfs), 1.06425, places=3)

    def test_library_with_site_loss_factor_reproduces_every_settled_sell(self):
        for ts, rrp, _buy, sell in CASES:
            with self.subTest(interval=ts):
                lib = spot_to_feed_in_tariff(_t(ts), NETWORK, TARIFF, rrp, dlf=1.06425, mlf=1, market=1,
                                             import_tariff=TARIFF)
                self.assertAlmostEqual(lib, sell, delta=0.005)


class TestAmberProductionInputs(unittest.TestCase):
    """The production call documented in test_observed_cases (buy: dlf 1.1, mlf 1, market default,
    plus a per-site market adder of 4.25 c on Amber sites; sell: all factors 1) against these
    Amber settled prices. Expected failures, like TestKnownDiscrepancies there: the gaps come from
    caller-supplied inputs, not library code, and an unexpected pass means the inputs were fixed.
    """

    TOL = 0.25  # c/kWh

    @unittest.expectedFailure
    def test_production_sell_matches_amber(self):
        for ts, rrp, _buy, sell in CASES:
            prod = spot_to_feed_in_tariff(_t(ts), NETWORK, TARIFF, rrp, import_tariff=TARIFF, **NO_LF)
            self.assertLessEqual(abs(prod - sell), self.TOL, msg=f'{ts}: {prod:.3f} vs Amber {sell:.3f}')

    @unittest.expectedFailure
    def test_production_buy_matches_amber(self):
        for ts, rrp, buy, _sell in CASES:
            prod = spot_to_tariff(_t(ts), NETWORK, TARIFF, rrp, dlf=1.1, mlf=1) + 4.25
            self.assertLessEqual(abs(prod - buy), self.TOL, msg=f'{ts}: {prod:.3f} vs Amber {buy:.3f}')

    def test_inputs_that_reproduce_amber(self):
        """What the caller would pass to match Amber at this site: buy dlf = GST x LF / market
        default, adder 2.823 c; sell dlf = LF."""
        lf, adder, market_default = 1.06425, 2.823, 1.0154
        for ts, rrp, buy, sell in CASES:
            with self.subTest(interval=ts):
                b = spot_to_tariff(_t(ts), NETWORK, TARIFF, rrp, dlf=GST * lf / market_default, mlf=1) + adder
                s = spot_to_feed_in_tariff(_t(ts), NETWORK, TARIFF, rrp, dlf=lf, mlf=1, market=1,
                                           import_tariff=TARIFF)
                self.assertAlmostEqual(b, buy, delta=0.01)
                self.assertAlmostEqual(s, sell, delta=0.005)


if __name__ == '__main__':
    unittest.main()
