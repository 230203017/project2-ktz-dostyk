"""Generate, clean and analyze a synthetic Dostyk freight scenario (Python 3.10+)."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median, stdev
from xml.sax.saxutils import escape
import argparse
import csv
import json
import math
import random
import re

SEED = 20261029
START, END = date(2024, 1, 1), date(2024, 12, 31)
ALPHA = 0.05 / 2
SLA = 72  # Illustrative monitoring threshold, not a KTZ service standard.
GOAL = 6  # Proposed minimum useful field-pilot benefit, hours.
PUBLIC_TFI_H = 61.0  # CAREC 2024 inbound rail crossing mean at Dostyk.
TRANSFER_H = 4.5  # ADB Ports and Logistics study, historical container transfer.
SHORTAGE_WAGON_H = 32.5  # CAREC 2018 shortage-delay proxy, not a 2024 estimate.
PILOT_REDUCTION = 0.30  # Assumed reduction in readiness time, not measured impact.
FIELDS = ['lot_id', 'arrival_date', 'cargo_flow', 'wagon_risk', 'booking',
          'containers', 'intake_docs_h', 'wagon_ready_h', 'crane_ready_h',
          'queue_h', 'transfer_h', 'dispatch_h', 'dwell_h']
BASE_TIME = ['intake_docs_h', 'wagon_ready_h', 'crane_ready_h', 'transfer_h', 'dispatch_h']
RAW_FIELDS = [f for f in FIELDS if f not in {'queue_h', 'dwell_h'}]


def save_csv(path, fields, rows):
    with Path(path).open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def generate(root, reduction=PILOT_REDUCTION):
    """Four fictional lots a day, balanced across shortage risk and booking policy."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    rng, rows = random.Random(SEED), []
    for i in range((END - START).days + 1):
        day = START + timedelta(days=i)
        pressure = rng.gammavariate(10, 0.1)
        cells = [(risk, arm) for risk in ('normal', 'shortage')
                 for arm in ('standard', 'prebooked')]
        rng.shuffle(cells)
        for j, (risk, arm) in enumerate(cells, 1):
            flow = 'import' if rng.random() < 0.6 else 'transit'
            containers = rng.randint(12, 55)
            gamma = lambda shape, avg: rng.gammavariate(shape, avg / shape)
            intake = gamma(3, 9) * pressure
            wagon = gamma(2.5, SHORTAGE_WAGON_H if risk == 'shortage' else 5) * pressure
            if risk == 'shortage' and arm == 'prebooked':
                wagon *= 1 - reduction
            crane = gamma(3, 11) * pressure
            transfer = gamma(9, TRANSFER_H)
            dispatch = gamma(4, 23) * pressure

            def raw_time(hours, k):
                return f'{round(hours * 60, 2)} min' if (i + j + k) % 7 == 0 else f'{hours:.4f} h'

            row = dict(lot_id=f'DST-{i+1:03d}-{j}',
                       arrival_date=day.strftime('%d.%m.%Y' if j % 3 == 0 else '%Y-%m-%d'),
                       cargo_flow=flow.upper() if j % 3 == 0 else flow,
                       wagon_risk=' ' + risk + ' ' if j % 2 == 0 else risk,
                       booking=arm,
                       containers='n/a' if (i * 4 + j) % 113 == 0 else str(containers))
            for k, (key, hours) in enumerate(zip(BASE_TIME, (intake, wagon, crane, transfer, dispatch))):
                row[key] = raw_time(hours, k)
            rows.append(row)
    # Fixed export defects for demonstrating a reproducible cleaning workflow.
    for index, key, value in [(26, 'crane_ready_h', 'n/a'), (254, 'wagon_ready_h', '-4 h'),
                              (810, 'dispatch_h', ''), (1219, 'intake_docs_h', '-25 min')]:
        rows[index][key] = value
    rows.extend(dict(rows[i]) for i in range(5, 120, 10))
    save_csv(root / 'data_raw.csv', RAW_FIELDS, rows)
    return len(rows)


def clean(root):
    """Standardize types and units; exclude unusable stage times; retain valid tails."""
    root = Path(root)
    output, seen, quality = [], set(), Counter()
    with (root / 'data_raw.csv').open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == RAW_FIELDS
        for row in reader:
            quality['raw_rows'] += 1
            row = {key: value.strip() for key, value in row.items()}
            fingerprint = tuple(row.values())
            if fingerprint in seen:
                quality['duplicates'] += 1
                continue
            seen.add(fingerprint)
            value = row['arrival_date']
            if '.' in value:
                dd, mm, yyyy = value.split('.')
                value = f'{yyyy}-{mm}-{dd}'
            row['arrival_date'] = date.fromisoformat(value).isoformat()
            for key in ('cargo_flow', 'wagon_risk', 'booking'):
                row[key] = row[key].lower()
            for key in BASE_TIME:
                match = re.fullmatch(r'(-?\d+(?:\.\d+)?) (h|min)', row[key])
                value = float(match[1]) if match else None
                if value is None or value < 0:
                    quality['missing_stage_time' if value is None else 'negative_stage_time'] += 1
                    break
                row[key] = round(value / (60 if match[2] == 'min' else 1), 3)
            else:
                row['containers'] = int(row['containers']) if row['containers'].isdigit() else ''
                quality['missing_optional_count'] += row['containers'] == ''
                # These waits run concurrently; summing them would double-count time.
                row['queue_h'] = max(row['wagon_ready_h'], row['crane_ready_h'])
                row['dwell_h'] = round(sum(row[k] for k in
                    ('intake_docs_h', 'queue_h', 'transfer_h', 'dispatch_h')), 3)
                quality['plausible_tail_over_150h'] += row['dwell_h'] > 150
                output.append(row)
    assert len({r['lot_id'] for r in output}) == len(output)
    assert all(START <= date.fromisoformat(r['arrival_date']) <= END and
        r['cargo_flow'] in {'import', 'transit'} and r['wagon_risk'] in {'normal', 'shortage'} and
        r['booking'] in {'standard', 'prebooked'} and
        (r['containers'] == '' or 12 <= r['containers'] <= 55) and
        all(math.isfinite(r[k]) and r[k] >= 0 for k in (*BASE_TIME, 'queue_h', 'dwell_h')) for r in output)
    output.sort(key=lambda r: (r['arrival_date'], r['lot_id']))
    save_csv(root / 'data_clean.csv', FIELDS, output)
    quality['clean_rows'] = len(output)
    assert quality['raw_rows'] == quality['clean_rows'] + quality['duplicates'] + quality['missing_stage_time'] + quality['negative_stage_time']
    return output, dict(quality)


def student_p(t, df):
    """Two-sided Student t probability by Simpson integration of its density."""
    a, b, steps = math.atan(abs(t) / math.sqrt(df)), math.pi / 2, 4096
    step = (b - a) / steps
    factor = 2 * math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(math.pi)
    f = lambda theta: math.cos(theta) ** (df - 1)
    value = factor * step / 3 * (f(a) + f(b) + sum(
        (4 if i % 2 else 2) * f(a + i * step) for i in range(1, steps)))
    return min(1.0, value)


def critical_t(df, p=ALPHA):
    low, high = 0.0, 32.0
    for _ in range(42):
        middle = (low + high) / 2
        if student_p(middle, df) > p:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def paired(rows, name, metric, first, second):
    by_day = defaultdict(dict)
    for row in rows:
        key = row['wagon_risk'], row['booking']
        day = by_day[row['arrival_date']]
        assert key not in day
        day[key] = float(row[metric])
    pairs = [(d[first], d[second]) for _, d in sorted(by_day.items()) if first in d and second in d]
    a, b = [p[0] for p in pairs], [p[1] for p in pairs]
    differences = [x - y for x, y in zip(a, b)]
    n, estimate = len(differences), mean(differences)
    error = stdev(differences) / math.sqrt(n)
    t = estimate / error
    p = student_p(t, n - 1)
    margin = critical_t(n - 1) * error
    return dict(name=name, n=n, missing_days=(END - START).days + 1 - n,
                mean_first=mean(a), mean_second=mean(b), median_diff=median(differences),
                delta=estimate, t=t, df=n - 1, p=p, lo=estimate - margin,
                hi=estimate + margin, reject=p < ALPHA)


def load_clean(root):
    with (Path(root) / 'data_clean.csv').open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def summarize(rows):
    test_a = paired(rows, 'A · Shortage risk vs normal (standard booking)', 'queue_h',
                    ('shortage', 'standard'), ('normal', 'standard'))
    test_b = paired(rows, 'B · Prebooked vs standard (shortage risk)', 'dwell_h',
                    ('shortage', 'prebooked'), ('shortage', 'standard'))
    standard = [r for r in rows if r['booking'] == 'standard']
    shortage = [r for r in standard if r['wagon_risk'] == 'shortage']
    pilot = [r for r in rows if r['booking'] == 'prebooked' and r['wagon_risk'] == 'shortage']
    average = lambda group, key: mean(float(r[key]) for r in group)
    exceed = lambda group: mean(float(r['dwell_h']) > SLA for r in group)
    stages = {k: average(shortage, k) for k in ('intake_docs_h', 'queue_h', 'transfer_h', 'dispatch_h')}
    return dict(tests=[test_a, test_b], standard_dwell=average(standard, 'dwell_h'), public_tfi=PUBLIC_TFI_H,
        shortage_standard_stage_means=stages, shortage_queue_share=stages['queue_h'] / sum(stages.values()),
        shortage_standard_over_72h=exceed(shortage), shortage_pilot_over_72h=exceed(pilot))


def effect_svg(tests):
    """Portable notebook figure; estimates and simultaneous confidence intervals."""
    left, right = 98, 680
    x = lambda value: left + (value + 30) / 65 * (right - left)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 252" role="img" aria-label="Simulated differences in hours with 97.5% confidence intervals">',
             '<rect width="760" height="252" fill="white"/>',
             '<g font-family="Arial,sans-serif" fill="#15273b">',
             '<text x="30" y="28" font-size="20" font-weight="700">Simulated differences in mean time</text>',
             '<text x="30" y="49" font-size="13">Paired by day · 97.5% intervals · hours</text>']
    for tick in range(-30, 31, 10):
        label = f'{tick:+d}' if tick else '0'
        parts += [f'<line x1="{x(tick)}" y1="65" x2="{x(tick)}" y2="218" stroke="{"#15273b" if tick == 0 else "#dbe5ed"}"/>',
                  f'<text x="{x(tick)}" y="237" text-anchor="middle" font-size="12">{label}</text>']
    for i, result in enumerate(tests):
        y = 85 + i * 74
        parts += [f'<text x="30" y="{y}" font-size="14" font-weight="700">{escape(result["name"])}</text>',
                  f'<line x1="{x(result["lo"])}" y1="{y+19}" x2="{x(result["hi"])}" y2="{y+19}" stroke="#136884" stroke-width="3"/>',
                  f'<circle cx="{x(result["delta"])}" cy="{y+19}" r="6" fill="#136884" stroke="white"/>',
                  f'<text x="723" y="{y+24}" text-anchor="end" font-size="13" font-weight="700">{result["delta"]:+.1f} h</text>']
    return ''.join(parts) + '</g></svg>'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--reduction', type=float, default=PILOT_REDUCTION)
    args = parser.parse_args()
    if not 0 <= args.reduction <= 1:
        parser.error('--reduction must be between zero and one')
    generate(args.root, args.reduction)
    rows, quality = clean(args.root)
    print(json.dumps({'quality': quality, **summarize(rows)}, indent=2))


if __name__ == '__main__':
    main()
