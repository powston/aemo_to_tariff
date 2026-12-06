# aemo_to_tariff/tasnetworks.py
from datetime import time, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

def time_zone():
    return 'Australia/Hobart'


# TasNetworks defines every time-of-use window in Australian Eastern Standard
# Time ("Time periods (AEST)" in the 2024-2029 residential tariff fact sheet), so
# the windows do not move with daylight saving: a 07:00 AEST peak start is 08:00
# on the Hobart wall clock from October to April. Settled LocalVolts TAS94/TAS97
# prices (Dec 2026) sit exactly one hour later than the published windows, which
# confirms this. Windows are therefore evaluated on a fixed UTC+10 clock.
AEST = timezone(timedelta(hours=10), 'AEST')

# GST on the network component. The AER tariff schedule is ex-GST; settled
# LocalVolts prices carry the network rate GST-inclusive (TAS94 peak/shoulder/
# off-peak steps of 18.80/9.87 c/kWh = 1.1 x 17.096/8.973). Not applied to
# convert_feed_in_tariff -- export credits do not carry GST. Same convention as
# ausgrid/endeavour/energex/ergon/essential/sapower.
GST = 1.1


def _standard_time(interval_start: datetime) -> datetime:
    """Interval start on the AEST (no daylight saving) clock the tariff windows use."""
    return interval_start.astimezone(AEST)


# AER-approved prices change at the start of each financial year (1 July).
# 2026–27 prices apply from 1 July 2026; before that, 2025–26 applies.
PRICE_TRANSITION_DATE = datetime(2026, 7, 1, 0, 0, tzinfo=ZoneInfo('Australia/Hobart'))


def _use_2026_prices(interval_time=None) -> bool:
    if interval_time is None:
        interval_time = datetime.now(tz=ZoneInfo(time_zone()))
    if interval_time.tzinfo is None:
        interval_time = interval_time.replace(tzinfo=ZoneInfo(time_zone()))
    return interval_time >= PRICE_TRANSITION_DATE


def battery_tariffs(customer_type: str):
    """
    Get the battery tariff for a given customer type.

    Parameters:
    - customer_type (str): The customer type ('Residential' or 'Business').

    Returns:
    - str: The battery tariff code.
    """
    if customer_type == 'Residential':
        return {'import': ['TAS93']}
    elif customer_type == 'Business':
        return {'import': ['TAS94']}
    else:
        raise ValueError("Invalid customer type. Must be 'Residential' or 'Business'.")


# Windows (AEST, see above) from the TasNetworks 2024-2029 fact sheets:
#   TAS93/TAS87: Peak weekdays 07:00-10:00 & 16:00-21:00; Off-peak all other
#     times, including all weekend.
#   TAS97: Peak weekdays 07:00-10:00 & 16:00-22:00; Super off-peak 00:00-04:00
#     every day; Off-peak all other times.
#   TAS94 (from 1 July 2024): Peak weekdays 07:00-10:00 & 16:00-21:00; Shoulder
#     weekdays 10:00-16:00; Off-peak all other times, including all weekend.
# Periods are evaluated in order; names in 'weekday_only' are skipped on
# Saturday/Sunday. The last period is the catch-all (see convert()).
tariffs_2025_26 = {
    'TAS93': {
        'name': 'Residential time of use consumption',
        'weekday_only': ('Peak',),
        'periods': [
            ('Peak', time(7, 0), time(10, 0), 17.229),
            ('Peak', time(16, 0), time(21, 0), 17.229),
            ('Off-peak', time(0, 0), time(23, 59), 3.618),
        ]
    },
    'TAS87': {
        'name': 'Residential time of use demand',
        'weekday_only': ('Peak',),
        'periods': [
            ('Peak', time(7, 0), time(10, 0), 30.133),
            ('Peak', time(16, 0), time(21, 0), 30.133),
            ('Off-peak', time(0, 0), time(23, 59), 10.034),
        ]
    },
    'TAS97': {
        'name': 'Residential time of use CER',
        'weekday_only': ('Peak',),
        'periods': [
            ('Peak', time(7, 0), time(10, 0), 18.090),
            ('Peak', time(16, 0), time(22, 0), 18.090),
            ('Super off-peak', time(0, 0), time(4, 0), 0.090),
            ('Off-peak', time(0, 0), time(23, 59), 2.714),
        ]
    },
    'TAS94': {
        'name': 'Small business time of use consumption',
        'weekday_only': ('Peak', 'Shoulder'),
        'periods': [
            ('Peak', time(7, 0), time(10, 0), 16.784),
            ('Peak', time(16, 0), time(21, 0), 16.784),
            ('Shoulder', time(10, 0), time(16, 0), 9.886),
            ('Off-peak', time(0, 0), time(23, 59), 2.426),
        ]
    },
    'TAS88': {
        'name': 'Small business time of use demand',
        'periods': [
            ('Peak', time(7, 0), time(22, 0), 68.628),
            ('Off-peak', time(22, 0), time(7, 0), 22.853),
        ]
    },
}

# AER 2026–27 consolidated stakeholder report (8 May 2026).
# Rates: AER 2026-27 consolidated stakeholder report (20 May 2026), Tariff
# schedule rows TAS93/TAS87/TAS97/TAS94 (ex-GST). Windows as for 2025-26.
tariffs_2026_27 = {
    'TAS93': {
        'name': 'Residential time of use consumption',
        'weekday_only': ('Peak',),
        'periods': [
            ('Peak', time(7, 0), time(10, 0), 19.860),
            ('Peak', time(16, 0), time(21, 0), 19.860),
            ('Off-peak', time(0, 0), time(23, 59), 4.369),
        ]
    },
    'TAS87': {
        'name': 'Residential time of use demand',
        'weekday_only': ('Peak',),
        'periods': [
            ('Peak', time(7, 0), time(10, 0), 34.772),
            ('Peak', time(16, 0), time(21, 0), 34.772),
            ('Off-peak', time(0, 0), time(23, 59), 11.579),
        ]
    },
    'TAS97': {
        'name': 'Residential time of use CER',
        'weekday_only': ('Peak',),
        'periods': [
            ('Peak', time(7, 0), time(10, 0), 20.853),
            ('Peak', time(16, 0), time(22, 0), 20.853),
            ('Super off-peak', time(0, 0), time(4, 0), 0.104),
            ('Off-peak', time(0, 0), time(23, 59), 3.128),
        ]
    },
    'TAS94': {
        'name': 'Small business time of use consumption',
        'weekday_only': ('Peak', 'Shoulder'),
        'periods': [
            ('Peak', time(7, 0), time(10, 0), 19.766),
            ('Peak', time(16, 0), time(21, 0), 19.766),
            ('Shoulder', time(10, 0), time(16, 0), 11.643),
            ('Off-peak', time(0, 0), time(23, 59), 2.670),
        ]
    },
    'TAS88': {
        'name': 'Small business time of use demand',
        'periods': [
            ('Peak', time(7, 0), time(22, 0), 80.837),
            ('Off-peak', time(22, 0), time(7, 0), 26.919),
        ]
    },
    'TAS22': {
        'name': 'Low voltage small business general',
        'periods': [
            ('Anytime', time(0, 0), time(23, 59), 11.892),
        ]
    },
    'TAS31': {
        'name': 'Low voltage residential general light and power',
        'periods': [
            ('Anytime', time(0, 0), time(23, 59), 10.001),
        ]
    }
}


demand_charges_2025_26 = {
    'TAS87': {
        'peak': 30.133,
        'off_peak': 10.034
    },
    'TAS97': {
        'peak': 25.613
    },
    'TAS88': {
        'peak': 68.628,
        'off_peak': 22.853
    },
    'TAS98': {
        'peak': 68.628,
        'off_peak': 22.853
    },
    'TAS89': {
        'peak': 52.542,
        'off_peak': 17.496
    },
    'TAS82': {
        'all': 40.211
    }
}

# AER 2026–27 demand (cents/kVA/day).
demand_charges_2026_27 = {
    'TAS87': {
        'peak': 34.772,
        'off_peak': 11.579
    },
    'TAS97': {
        'peak': 29.556
    },
    'TAS88': {
        'peak': 80.837,
        'off_peak': 26.919
    },
    'TAS98': {
        'peak': 80.837,
        'off_peak': 26.919
    },
    'TAS89': {
        'peak': 60.490,
        'off_peak': 20.143
    },
    'TAS82': {
        'all': 46.616
    }
}


daily_fees_2025_26 = {
    'TAS93': 70.032,
    'TAS87': 71.258,
    'TAS97': 70.032,
    'TAS94': 83.780,
    'TAS88': 92.661,
    'TAS98': 92.661,
    'TAS89': 619.613,
    'TAS82': 439.841,
}

# AER 2026–27 standing charges (cents/day).
daily_fees_2026_27 = {
    'TAS93': 80.544,
    'TAS87': 81.954,
    'TAS97': 80.544,
    'TAS94': 96.355,
    'TAS88': 106.569,
    'TAS98': 106.569,
    'TAS89': 732.692,
    'TAS82': 520.112,
    'TAS22': 73.254,
    'TAS31': 73.674,
}


def get_tariffs(interval_time=None):
    return tariffs_2026_27 if _use_2026_prices(interval_time) else tariffs_2025_26


def get_demand_charges(interval_time=None):
    return demand_charges_2026_27 if _use_2026_prices(interval_time) else demand_charges_2025_26


def get_daily_fees(interval_time=None):
    return daily_fees_2026_27 if _use_2026_prices(interval_time) else daily_fees_2025_26


def get_periods(tariff_code: str, interval_time=None):
    tariff = get_tariffs(interval_time).get(tariff_code)
    if not tariff:
        raise ValueError(f"Unknown tariff code: {tariff_code}")

    return tariff['periods']

def convert_feed_in_tariff(interval_datetime: datetime, tariff_code: str, rrp: float):
    """
    Convert RRP from $/MWh to c/kWh.
    """
    rrp_c_kwh = rrp / 10

    return rrp_c_kwh

def convert(interval_datetime: datetime, tariff_code: str, rrp: float):
    """
    Convert RRP from $/MWh to c/kWh for TasNetworks.

    ``interval_datetime`` is the interval END (NEM convention); the interval is
    priced by its start, on the AEST clock the tariff windows are defined in.
    """
    interval_start = interval_datetime - timedelta(minutes=5)
    standard = _standard_time(interval_start)
    interval_time = standard.time()
    rrp_c_kwh = rrp / 10

    tariff = get_tariffs(interval_start).get(tariff_code)
    if not tariff:
        # Handle unknown tariff codes
        slope = 1.037869032618134
        intercept = 5.586606750833143
        return rrp_c_kwh * slope + intercept

    weekday_only = tariff.get('weekday_only', ())
    is_weekend = standard.weekday() >= 5

    for period, start, end, rate in tariff['periods']:
        if is_weekend and period in weekday_only:
            continue
        if start <= interval_time < end or (start > end and (interval_time >= start or interval_time < end)):
            return rrp_c_kwh + rate * GST

    # Nothing matched (only possible in the minute the 00:00-23:59 catch-all
    # leaves open): use the last period, which is the catch-all.
    return rrp_c_kwh + tariff['periods'][-1][3] * GST


def calculate_demand_fee(tariff_code: str, demand_kw: float, peak_demand_kw: float = None, days: int = 30, interval_time=None):
    """
    Calculate the demand fee for a given tariff code, demand amount, and time period.
    """
    demand_charges = get_demand_charges(interval_time)
    if tariff_code not in demand_charges:
        return 0.0

    charges = demand_charges[tariff_code]
    daily_rate = days / 30

    if 'peak' in charges and 'off_peak' in charges:
        if peak_demand_kw is None:
            raise ValueError("Peak demand is required for this tariff.")
        peak_charge = charges['peak'] * peak_demand_kw * daily_rate
        off_peak_charge = charges['off_peak'] * (demand_kw - peak_demand_kw) * daily_rate
        return peak_charge + off_peak_charge
    elif 'peak' in charges:
        return charges['peak'] * demand_kw * daily_rate
    elif 'all' in charges:
        return charges['all'] * demand_kw * daily_rate
    else:
        return 0.0

def get_daily_fee(tariff_code: str, interval_time=None):
    """
    Get the daily fee in cents for a given tariff code.
    Fee tables are transcribed in c/day, matching the package contract (cents/day).
    """
    return get_daily_fees(interval_time).get(tariff_code, 0.0)

def estimate_demand_fee(interval_time: datetime, tariff_code: str, demand_kw: float):
    """
    Estimate the demand fee for a given tariff code, demand amount, and time period.
    """
    time_of_day = interval_time.astimezone(ZoneInfo(time_zone())).time()
    demand_charges = get_demand_charges(interval_time)

    if tariff_code not in demand_charges:
        return 0.0

    charge = demand_charges[tariff_code]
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
