# aemo_to_tariff/sapower.py
import logging
from datetime import time, datetime, timedelta
from zoneinfo import ZoneInfo


# GST on the network component. Settled retail data shows the distributor's
# c/kWh rate is billed GST-inclusive, so convert() grosses it up here (matching
# evoenergy, which has always done so). Confirmed out-of-sample for this network:
# fitting a site's plan on a pre-1-July day and predicting a post-1-July day
# drops the mean error to <0.15 c/kWh with GST and leaves it at 0.2-1.2 without.
# Not applied to convert_feed_in_tariff -- export credits do not carry GST --
# nor to the unknown-tariff slope/intercept fallbacks.
GST = 1.1


_logger = logging.getLogger(__name__)

def time_zone():
    return 'Australia/Adelaide'

# AER-approved prices change at the start of each financial year (1 July).
# 2026–27 prices apply from 1 July 2026; before that, 2025–26 applies.
PRICE_TRANSITION_DATE = datetime(2026, 7, 1, 0, 0, tzinfo=ZoneInfo('Australia/Adelaide'))


def _use_2026_prices(interval_time=None) -> bool:
    if interval_time is None:
        interval_time = datetime.now(tz=ZoneInfo(time_zone()))
    if interval_time.tzinfo is None:
        interval_time = interval_time.replace(tzinfo=ZoneInfo(time_zone()))
    return interval_time >= PRICE_TRANSITION_DATE


# Peak export credit for RESELE family applies November–March only (SA summer)
RESELE_SUMMER_MONTHS = frozenset({11, 12, 1, 2, 3})


def battery_tariffs(customer_type: str):
    """
    Get the battery tariff for a given customer type.

    Parameters:
    - customer_type (str): The customer type ('Residential' or 'Business').

    Returns:
    - str: The battery tariff code.
    """
    if customer_type == 'Residential':
        # RESELEX is export-only (it has no entry in tariffs_*), so it belongs on
        # the export side only — listing it under 'import' made get_periods() raise
        # ValueError for any caller iterating the import codes.
        return {'import': ['RELE2W', 'RESELE'], 'export': ['RESELE', 'RESELEX', 'RELE2W']}
    elif customer_type == 'Business':
        return {'import': ['SBELE'], 'export': ['SBELE']}
    else:
        raise ValueError("Invalid customer type. Must be 'Residential' or 'Business'.")


feed_in_tariffs_2025_26 = {
    'RESELE': {
        'name': 'Residential Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), 12.25),
            ('Off-peak', time(21, 0), time(10, 0), 0),
            ('Off-peak', time(16, 0), time(17, 0), 0),
            ('Solar Sponge', time(10, 0), time(16, 0), -1)
        ]
    },
    'RESELEX': {
        'name': 'Residential Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), 12.25),
            ('Off-peak', time(21, 0), time(10, 0), 0),
            ('Off-peak', time(16, 0), time(17, 0), 0),
            ('Solar Sponge', time(10, 0), time(16, 0), -1)
        ]
    },
    'RELE2W': {
        'name': 'Residential Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), 12.25),
            ('Off-peak', time(21, 0), time(10, 0), 0),
            ('Off-peak', time(16, 0), time(17, 0), 0),
            ('Solar Sponge', time(10, 0), time(16, 0), -1)
        ]
    },
    'SBELE': {
        'name': 'Small Business Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), 12.25),
            ('Off-peak', time(21, 0), time(10, 0), 0),
            ('Off-peak', time(16, 0), time(17, 0), 0),
            ('Solar Sponge', time(10, 0), time(16, 0), -1)
        ]
    },
    'SBELEX': {
        'name': 'Small Business Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), 12.25),
            ('Off-peak', time(21, 0), time(10, 0), 0),
            ('Off-peak', time(16, 0), time(17, 0), 0),
            ('Solar Sponge', time(10, 0), time(16, 0), -1)
        ]
    },
    'B2R': {
        'name': 'Business Two Rate',
        'periods': [
            ('Solar Sponge', time(10, 0), time(16, 0), -0.76)
        ]
    },
}

# AER 2026–27: Export Credit (col 22) for RESELE = -0.1322 $/kWh = -13.22 c/kWh
# applied during peak; values stored as positive c/kWh to be added to the
# spot price, matching the 2025–26 convention.
feed_in_tariffs_2026_27 = {
    'RESELE': {
        'name': 'Residential Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), 13.22),
            ('Off-peak', time(21, 0), time(10, 0), 0),
            ('Off-peak', time(16, 0), time(17, 0), 0),
            ('Solar Sponge', time(10, 0), time(16, 0), -1)
        ]
    },
    'RESELEX': {
        'name': 'Residential Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), 13.22),
            ('Off-peak', time(21, 0), time(10, 0), 0),
            ('Off-peak', time(16, 0), time(17, 0), 0),
            ('Solar Sponge', time(10, 0), time(16, 0), -1)
        ]
    },
    'RELE2W': {
        'name': 'Residential Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), 13.22),
            ('Off-peak', time(21, 0), time(10, 0), 0),
            ('Off-peak', time(16, 0), time(17, 0), 0),
            ('Solar Sponge', time(10, 0), time(16, 0), -1)
        ]
    },
    'SBELE': {
        'name': 'Small Business Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), 13.22),
            ('Off-peak', time(21, 0), time(10, 0), 0),
            ('Off-peak', time(16, 0), time(17, 0), 0),
            ('Solar Sponge', time(10, 0), time(16, 0), -1)
        ]
    },
    'SBELEX': {
        'name': 'Small Business Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), 13.22),
            ('Off-peak', time(21, 0), time(10, 0), 0),
            ('Off-peak', time(16, 0), time(17, 0), 0),
            ('Solar Sponge', time(10, 0), time(16, 0), -1)
        ]
    },
    'B2R': {
        'name': 'Business Two Rate',
        'periods': [
            ('Solar Sponge', time(10, 0), time(16, 0), -0.76)
        ]
    },
}


tariffs_2025_26 = {
    'RSR': {
        'name': 'Residential Single Rate',
        'periods': [
            ('Anytime', time(0, 0), time(23, 59), None, 14.51)
        ]
    },
    'RTOU': {
        'name': 'Residential Time of Use',
        'periods': [
            ('Peak', time(16, 0), time(0, 0), None, 18.95),
            ('Peak', time(6, 0), time(10, 0), None, 18.95),
            ('Off-peak', time(0, 0), time(6, 0), None, 9.47),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 4.74)
        ]
    },
    'RTOUNE': {
        'name': 'Residential Time of Use',
        'periods': [
            ('Peak', time(16, 0), time(0, 0), None, 18.95),
            ('Peak', time(6, 0), time(10, 0), None, 18.95),
            ('Off-peak', time(0, 0), time(6, 0), None, 9.47),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 4.74)
        ]
    },
    'RPRO': {
        'name': 'Residential Prosumer',
        'periods': [
            ('Peak', time(17, 0), time(20, 0), None, 18.95),
            ('Off-peak', time(16, 0), time(17, 0), None, 9.47),
            ('Off-peak', time(20, 0), time(10, 0), None, 9.47),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 4.74)
        ]
    },
    'RELE': {
        'name': 'Residential Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), None, 31.98),
            ('Shoulder', time(21, 0), time(10, 0), None, 9.49),
            ('Shoulder', time(16, 0), time(17, 0), None, 9.49),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 2.84)
        ]
    },
    'RESELE': {
        'name': 'Residential Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), None, 31.98),
            ('Shoulder', time(16, 0), time(17, 0), None, 9.49),
            ('Shoulder', time(21, 0), time(10, 0), None, 9.49),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 2.84)
        ]
    },
    'RELE2W': {
        'name': 'Residential Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), None, 31.98),
            ('Shoulder', time(16, 0), time(17, 0), None, 9.49),
            ('Shoulder', time(21, 0), time(10, 0), None, 9.49),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 2.84)
        ]
    },
    'SBELE': {
        'name': 'Small Business Electrify',
        # Shoulder is a weekday (business-day) window only; see
        # WEEKDAY_ONLY_PERIODS. The AER schedule has Peak/Shoulder/Off-Peak
        # usage columns for SBELE and no Solar Sponge rate, so 10:00-16:00,
        # 21:00-07:00 and weekend 07:00-10:00 & 16:00-17:00 are all Off-peak.
        'periods': [
            ('Peak', time(17, 0), time(21, 0), None, 34.83),
            ('Shoulder', time(7, 0), time(10, 0), None, 17.96),
            ('Shoulder', time(16, 0), time(17, 0), None, 17.96),
            # One wrapping row (after Peak and Shoulder, which match first) so
            # every period has a start and end for callers of get_periods().
            ('Off-peak', time(21, 0), time(17, 0), None, 10.26),
        ]
    },
    'B2R': {
        # Two-rate business tariff. Previously the periods only covered 16:00–
        # 10:00 next day, leaving 10:00–16:00 falling through to the slope/
        # intercept default. Added an explicit 'Solar Sponge' window at the
        # off-peak rate (AER 2026–27 lists no separate solar-sponge usage rate
        # for B2R, so it matches off-peak).
        'name': 'Business Two Rate',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), None, 20.65),
            ('Shoulder', time(16, 0), time(17, 0), None, 10.32),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 7.26),
            ('Off-peak', time(21, 0), time(10, 0), None, 7.26)
        ]
    },
    'SBTOU': {
        'name': 'Small Business Time of Use',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), [11, 12, 1, 2, 3], 27.50),
            ('Shoulder', time(7, 0), time(17, 0), [11, 12, 1, 2, 3], 19.14),
            ('Shoulder', time(7, 0), time(17, 0), [4, 5, 6, 7, 8, 9, 10], 19.14),
            ('Off-peak', None, None, None, 10.34)
        ]
    },
    'SBTOUNE': {
        'name': 'Small Business Time of Use',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), [11, 12, 1, 2, 3], 27.50),
            ('Shoulder', time(7, 0), time(17, 0), [11, 12, 1, 2, 3], 19.14),
            ('Shoulder', time(7, 0), time(17, 0), [4, 5, 6, 7, 8, 9, 10], 19.14),
            ('Off-peak', None, None, None, 10.34)
        ]
    }
}

# AER 2026–27: RSR anytime 16.34 c/kWh; RTOU peak 21.33, shoulder/off-peak
# 10.67, solar sponge 5.35; RESELE peak 36.01 + shoulder 10.68 + solar 3.21;
# SBTOU peak 28.72, shoulder 19.98, off-peak 10.79.
tariffs_2026_27 = {
    'RSR': {
        'name': 'Residential Single Rate',
        'periods': [
            ('Anytime', time(0, 0), time(23, 59), None, 16.34)
        ]
    },
    'RTOU': {
        'name': 'Residential Time of Use',
        'periods': [
            ('Peak', time(16, 0), time(0, 0), None, 21.33),
            ('Peak', time(6, 0), time(10, 0), None, 21.33),
            ('Off-peak', time(0, 0), time(6, 0), None, 10.67),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 5.35)
        ]
    },
    'RTOUNE': {
        'name': 'Residential Time of Use',
        'periods': [
            ('Peak', time(16, 0), time(0, 0), None, 21.33),
            ('Peak', time(6, 0), time(10, 0), None, 21.33),
            ('Off-peak', time(0, 0), time(6, 0), None, 10.67),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 5.35)
        ]
    },
    'RPRO': {
        'name': 'Residential Prosumer',
        'periods': [
            ('Peak', time(17, 0), time(20, 0), None, 21.33),
            ('Off-peak', time(16, 0), time(17, 0), None, 10.67),
            ('Off-peak', time(20, 0), time(10, 0), None, 10.67),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 5.35)
        ]
    },
    'RELE': {
        'name': 'Residential Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), None, 36.01),
            ('Shoulder', time(21, 0), time(10, 0), None, 10.68),
            ('Shoulder', time(16, 0), time(17, 0), None, 10.68),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 3.21)
        ]
    },
    'RESELE': {
        'name': 'Residential Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), None, 36.01),
            ('Shoulder', time(16, 0), time(17, 0), None, 10.68),
            ('Shoulder', time(21, 0), time(10, 0), None, 10.68),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 3.21)
        ]
    },
    'RELE2W': {
        'name': 'Residential Electrify',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), None, 36.01),
            ('Shoulder', time(16, 0), time(17, 0), None, 10.68),
            ('Shoulder', time(21, 0), time(10, 0), None, 10.68),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 3.21)
        ]
    },
    'SBELE': {
        'name': 'Small Business Electrify',
        # Shoulder is a weekday (business-day) window only; see
        # WEEKDAY_ONLY_PERIODS. The AER schedule has Peak/Shoulder/Off-Peak
        # usage columns for SBELE and no Solar Sponge rate, so 10:00-16:00,
        # 21:00-07:00 and weekend 07:00-10:00 & 16:00-17:00 are all Off-peak.
        'periods': [
            ('Peak', time(17, 0), time(21, 0), None, 36.36),
            ('Shoulder', time(7, 0), time(10, 0), None, 18.75),
            ('Shoulder', time(16, 0), time(17, 0), None, 18.75),
            # One wrapping row (after Peak and Shoulder, which match first) so
            # every period has a start and end for callers of get_periods().
            ('Off-peak', time(21, 0), time(17, 0), None, 10.72),
        ]
    },
    'B2R': {
        # See 2025–26 dict for the rationale on the Solar Sponge window.
        'name': 'Business Two Rate',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), None, 21.57),
            ('Shoulder', time(16, 0), time(17, 0), None, 10.78),
            ('Solar Sponge', time(10, 0), time(16, 0), None, 7.26),
            ('Off-peak', time(21, 0), time(10, 0), None, 7.26)
        ]
    },
    'SBTOU': {
        'name': 'Small Business Time of Use',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), [11, 12, 1, 2, 3], 28.72),
            ('Shoulder', time(7, 0), time(17, 0), [11, 12, 1, 2, 3], 19.98),
            ('Shoulder', time(7, 0), time(17, 0), [4, 5, 6, 7, 8, 9, 10], 19.98),
            ('Off-peak', None, None, None, 10.79)
        ]
    },
    'SBTOUNE': {
        'name': 'Small Business Time of Use',
        'periods': [
            ('Peak', time(17, 0), time(21, 0), [11, 12, 1, 2, 3], 28.72),
            ('Shoulder', time(7, 0), time(17, 0), [11, 12, 1, 2, 3], 19.98),
            ('Shoulder', time(7, 0), time(17, 0), [4, 5, 6, 7, 8, 9, 10], 19.98),
            ('Off-peak', None, None, None, 10.79)
        ]
    }
}


daily_fees_2025_26 = {
    'RSR': 64.40,
    'RTOU': 64.40,
    'RPRO': 64.40,
    'RELE': 64.40,
    'SBTOU': 72.59,
    'SBTOUE': 72.59
}

# AER 2026–27: RSR/RTOU/RESELE fixed $0.6553/day (65.53 c/day);
# BSR/B2R/SBTOU/SBELE fixed $0.6645/day (66.45 c/day).
daily_fees_2026_27 = {
    'RSR': 65.53,
    'RTOU': 65.53,
    'RTOUNE': 65.53,
    'RESELE': 65.53,
    'RPRO': 65.53,
    'RELE': 65.53,
    'B2R': 66.45,
    'SBTOU': 66.45,
    'SBTOUE': 66.45,
    'SBTOUNE': 66.45,
    'SBELE': 66.45,
}


demand_charges_2025_26 = {
    'RESELE': None,
    'RELE2W': None,
    'SBELE': None,
    'SBTOU': None,
    'RTOU': None,
    'SBTOUNE': None,
    'RPRO': 83.39,
    'SBTOUD': 8.42,
}

# AER 2026–27: MBTOUD annual kVA demand 0.0861 $/kVA = 8.61 c/kVA/day.
demand_charges_2026_27 = {
    'RESELE': None,
    'RELE2W': None,
    'SBELE': None,
    'SBTOU': None,
    'RTOU': None,
    'SBTOUNE': None,
    'RPRO': 83.39,
    'SBTOUD': 8.61,
    'MBTOUD': 8.61,
}


def get_tariffs(interval_time=None):
    return tariffs_2026_27 if _use_2026_prices(interval_time) else tariffs_2025_26


def get_feed_in_tariffs(interval_time=None):
    return feed_in_tariffs_2026_27 if _use_2026_prices(interval_time) else feed_in_tariffs_2025_26


def get_demand_charges(interval_time=None):
    return demand_charges_2026_27 if _use_2026_prices(interval_time) else demand_charges_2025_26


def get_daily_fees(interval_time=None):
    return daily_fees_2026_27 if _use_2026_prices(interval_time) else daily_fees_2025_26


def get_periods(tariff_code: str, interval_time=None):
    tariff = get_tariffs(interval_time).get(tariff_code)
    if not tariff:
        raise ValueError(f"Unknown tariff code: {tariff_code}")

    return tariff['periods']


# GEN2028: the South Australian Solar Feed-in Scheme's 44 c/kWh premium feed-in
# tariff, paid through SA Power Networks on every exported kWh at all hours until
# the scheme closes on 30 September 2028. Settled LocalVolts prices (Nov-Dec 2026)
# are spot x loss factor + 44.00 c in every interval.
PREMIUM_FEED_IN = {
    'GEN2028': (44.0, datetime(2028, 10, 1, tzinfo=ZoneInfo('Australia/Adelaide'))),
}


def convert_feed_in_tariff(interval_datetime: datetime, tariff_code: str, rrp: float):
    """
    Convert RRP from $/MWh to c/kWh for SA Power Networks.
    """
    interval_datetime = interval_datetime - timedelta(minutes=5)
    local_dt = interval_datetime.astimezone(ZoneInfo(time_zone()))
    interval_time = local_dt.time()
    rrp_c_kwh = rrp / 10

    premium = PREMIUM_FEED_IN.get(tariff_code)
    if premium is not None:
        credit, scheme_end = premium
        return rrp_c_kwh + credit if interval_datetime < scheme_end else rrp_c_kwh

    feed_in_tariffs = get_feed_in_tariffs(interval_datetime)

    feed_in_tariff = feed_in_tariffs.get(tariff_code)
    if not feed_in_tariff:
        return rrp_c_kwh

    for period_name, start, end, rate in feed_in_tariff['periods']:

        if start <= interval_time < end or (start > end and (interval_time >= start or interval_time < end)):
            # Gate Peak export credit to summer months for RESELE family
            if (period_name == 'Peak'
                    and tariff_code in ('RESELE', 'RESELEX', 'RELE2W', 'SBELE', 'SBELEX')
                    and local_dt.month not in RESELE_SUMMER_MONTHS):
                return rrp_c_kwh  # outside summer: no credit, no charge
            total_price = rrp_c_kwh + rate
            return total_price

    return rrp_c_kwh


# Import periods that apply Monday-Friday only (local date of the interval
# start). Settled LocalVolts SBELE prices (two meters, meter:3a5fb194eb03 and
# meter:7e0ad7fd9a44; Nov-Dec 2026; see test/SOURCES.md) charge
# the Shoulder rate on weekdays 07:00-10:00 and 16:00-17:00 only; on weekends
# those hours fall to Off-peak. Public holidays are not handled (no holiday in
# the evidence window), the same limitation as victoria/essential.
WEEKDAY_ONLY_PERIODS = {
    'SBELE': frozenset({'Shoulder'}),
}

# NEM time (AEST, no daylight saving). See _before_nem_midnight().
NEM_TIME_ZONE = ZoneInfo('Australia/Brisbane')


def _before_nem_midnight(local_dt: datetime) -> bool:
    """True when an interval starts after local midnight but before NEM midnight.

    Settled LocalVolts RTOU prices (one meter, meter:9a74152b72de, every day 22 Nov-5 Dec 2026, at
    5-minute resolution) keep the evening Peak (published 16:00-24:00) until
    00:30 ACDT, i.e. 00:00 AEST: intervals starting 00:00-00:25 ACDT settle at
    Peak and 00:30 onwards at Off-peak, while the 06:00, 10:00 and 16:00
    boundaries fall exactly on local wall-clock time. So a window that ends at
    midnight ends at the later of local and NEM midnight. Only true during
    daylight saving (ACDT is AEST + 30 min); in standard time (ACST is AEST - 30
    min) local midnight already comes later, so the published 24:00 end holds
    there -- no settled winter data has tested that half yet.
    """
    return local_dt.astimezone(NEM_TIME_ZONE).date() < local_dt.date()


def convert(interval_datetime: datetime, tariff_code: str, rrp: float):
    """
    Convert RRP from $/MWh to c/kWh for SA Power Networks.
    """
    interval_datetime = interval_datetime - timedelta(minutes=5)
    local_dt = interval_datetime.astimezone(ZoneInfo(time_zone()))
    interval_time = local_dt.time()
    weekday_only = WEEKDAY_ONLY_PERIODS.get(tariff_code, frozenset())
    is_weekend = local_dt.weekday() >= 5
    _logger.debug("Interval Time: %s -> %s Tariff Code: %s RRP: %s", interval_datetime, interval_time, tariff_code, rrp)
    rrp_c_kwh = rrp / 10

    tariff = get_tariffs(interval_datetime).get(tariff_code)

    # Handle unknown tariff codes
    slope = 1.037869032618134
    intercept = 5.586606750833143
    default_tariff = rrp_c_kwh * slope + intercept

    current_month = interval_datetime.month

    if tariff is None:
        return default_tariff

    # Find the applicable period and rate
    for period, start, end, months, rate in tariff['periods']:
        if start is None and end is None:
            if months and current_month not in months:
                continue
            default_tariff = rrp_c_kwh + rate * GST
        elif is_weekend and period in weekday_only:
            continue
        elif (start <= interval_time < end
              or (start > end and (interval_time >= start or interval_time < end))
              or (end == time(0, 0) and _before_nem_midnight(local_dt))):
            _logger.debug("Checking period: %s Start: %s End: %s Months: %s Rate: %s", period, start, end, months, rate)
            _logger.debug("Current month: %s Interval time: %s", current_month, interval_time)
            if months and current_month not in months:
                continue
            total_price = rrp_c_kwh + rate * GST
            _logger.debug("Found tariff match: %s in tariff code: %s %s Total Price: %s", period, tariff_code, rate, total_price)
            return total_price

    return default_tariff

def get_daily_fee(tariff_code: str, interval_time=None):
    """
    Get the daily fee in cents for a given tariff code.
    Fee tables are transcribed in c/day, matching the package contract (cents/day).
    """
    return get_daily_fees(interval_time).get(tariff_code, 0.0)

def calculate_demand_fee(tariff_code: str, demand_kw: float, days: int = 30, interval_time=None):
    """
    Calculate the demand fee for a given tariff code, demand amount, and time period.
    """
    demand_charges = get_demand_charges(interval_time)
    daily_charge = demand_charges.get(tariff_code, None)
    if daily_charge is None:
        return 0.0
    return daily_charge * demand_kw * days

def estimate_demand_fee(interval_time: datetime, tariff_code: str, demand_kw: float):
    """
    Estimate the demand fee for a given tariff code, demand amount, and time period.
    """
    time_of_day = interval_time.astimezone(ZoneInfo(time_zone())).time()
    demand_charges = get_demand_charges(interval_time)

    charge = demand_charges.get('RPRO')
    if tariff_code in demand_charges:
        charge = demand_charges[tariff_code]
    if charge is None:
        return 0.0
    if isinstance(charge, dict):
        if 'Peak' in charge and time(17, 0) <= time_of_day < time(20, 0):
            charge_per_kw_per_month = charge['Peak']
        elif 'Off-Peak' in charge and time(11, 0) <= time_of_day < time(13, 0):
            charge_per_kw_per_month = charge['Off-Peak']
        else:
            charge_per_kw_per_month = charge.get('Shoulder', 0.0)
    else:
        charge_per_kw_per_month = charge

    return charge_per_kw_per_month * demand_kw
