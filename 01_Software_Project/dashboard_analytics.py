"""Read-only attendance analytics with one shared filtering/metric implementation."""
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta
import io
from pathlib import Path
import re
import sqlite3

from flask import Blueprint, jsonify, request, send_file
from auth import role_required

DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']


def read_records(db_path):
    # mode=ro protects against accidentally creating an empty database at a wrong path.
    uri = Path(db_path).resolve().as_uri() + '?mode=ro'
    with sqlite3.connect(uri, uri=True, timeout=10) as conn:
        rows = conn.execute('SELECT name,date,MIN(time) FROM attendance GROUP BY name,date ORDER BY date,MIN(time),name').fetchall()
    valid, skipped = [], 0
    for name, day, clock in rows:
        try:
            parsed = date.fromisoformat(day)
            if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d', clock): raise ValueError('Invalid time')
            if not isinstance(name, str) or not name.strip(): raise ValueError('Empty name')
        except (ValueError, TypeError):
            skipped += 1
            continue
        valid.append({'name': name, 'date': parsed.isoformat(), 'time': clock})
    return valid, skipped


def roster_names(dataset_dir):
    root = Path(dataset_dir)
    return sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []


def parse_filters(args, names, today=None):
    today = today or date.today()
    try:
        start = date.fromisoformat(args.get('start') or (today-timedelta(days=29)).isoformat())
        end = date.fromisoformat(args.get('end') or today.isoformat())
    except ValueError as exc:
        raise ValueError('Use valid start and end dates in YYYY-MM-DD format.') from exc
    if start > end: raise ValueError('The end date must be on or after the start date.')
    if (end-start).days > 3660: raise ValueError('Choose a date range of at most 3661 days.')
    if start.toordinal() <= (end-start).days+1: raise ValueError('Start date is too early for comparison.')
    selected = sorted(set(args.getlist('student')))
    if len(selected) > 1000: raise ValueError('Select at most 1000 students.')
    if selected and any(name not in names for name in selected): raise ValueError('A selected student is no longer available. Reset the selection.')
    selected = selected or sorted(names)
    try:
        weekdays = sorted(set(int(v) for v in args.getlist('weekday'))) if args.getlist('weekday') else list(range(7))
    except ValueError as exc:
        raise ValueError('Weekdays must be numbers from 0 to 6.') from exc
    if any(v not in range(7) for v in weekdays): raise ValueError('Weekdays must be numbers from 0 to 6.')
    group = args.get('group', 'day')
    if group not in ('day', 'week', 'month'): raise ValueError('Group by day, week or month.')
    time_from, time_to = args.get('time_from') or '00:00', args.get('time_to') or '23:59'
    if any(not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', v) for v in (time_from, time_to)):
        raise ValueError('Use check-in times in HH:MM format.')
    if time_from > time_to: raise ValueError('The end time must be on or after the start time on the same day.')
    try:
        threshold = float(args.get('threshold', 80))
        if not 0 <= threshold <= 100: raise ValueError()
    except (ValueError, TypeError) as exc:
        raise ValueError('Enter a coverage threshold between 0 and 100.') from exc
    return {'start': start, 'end': end, 'students': selected, 'weekdays': weekdays,
            'group': group, 'time_from': time_from, 'time_to': time_to, 'threshold': threshold}


def select_records(records, filters, start=None, end=None):
    start, end = start or filters['start'], end or filters['end']
    people = set(filters['students'])
    campus = [r for r in records if start.isoformat() <= r['date'] <= end.isoformat()
              and date.fromisoformat(r['date']).weekday() in filters['weekdays']]
    selected = [r for r in campus if r['name'] in people
                and filters['time_from'] <= r['time'][:5] <= filters['time_to']]
    return campus, selected


def metrics(campus, records, people_count):
    days = len({r['date'] for r in campus})
    active = len({r['name'] for r in records})
    return {'checkins': len(records), 'active_people': active, 'selected_people': people_count,
            'no_checkin_people': max(people_count-active, 0), 'recorded_dates': days,
            'mean_checkins_per_recorded_date': round(len(records)/days, 2) if days else None,
            'recorded_date_coverage_pct': round(100*len(records)/(people_count*days), 2) if people_count and days else None}


def bucket(day, group):
    if group == 'week': return (day-timedelta(days=day.weekday())).isoformat()
    if group == 'month': return day.strftime('%Y-%m')
    return day.isoformat()


def build_analysis(records, registered, filters, skipped=0):
    campus, selected = select_records(records, filters)
    current = metrics(campus, selected, len(filters['students']))
    previous_end = filters['start']-timedelta(days=1)
    previous_start = previous_end-timedelta(days=(filters['end']-filters['start']).days)
    prior_campus, prior_selected = select_records(records, filters, previous_start, previous_end)
    previous = metrics(prior_campus, prior_selected, len(filters['students']))
    baseline = previous['checkins']
    change = round(100*(current['checkins']-baseline)/baseline, 2) if baseline else (0.0 if current['checkins']==0 else None)
    by_bucket = defaultdict(list)
    for offset in range((filters['end']-filters['start']).days+1):
        day = filters['start']+timedelta(days=offset)
        if day.weekday() in filters['weekdays']: by_bucket[bucket(day, filters['group'])]
    for row in selected: by_bucket[bucket(date.fromisoformat(row['date']), filters['group'])].append(row)
    trend = [{'period': key, 'checkins': len(rows), 'active_people': len({r['name'] for r in rows})}
             for key, rows in sorted(by_bucket.items())]
    dates_by_person = defaultdict(set)
    last_by_person = {}
    for row in selected:
        dates_by_person[row['name']].add(row['date'])
        stamp = row['date']+' '+row['time']
        last_by_person[row['name']] = max(stamp, last_by_person.get(row['name'], ''))
    people = []
    for name in filters['students']:
        count = len(dates_by_person[name])
        coverage = round(100*count/current['recorded_dates'], 2) if current['recorded_dates'] else None
        people.append({'name': name, 'recorded_days': count, 'recorded_date_coverage_pct': coverage,
                       'meets_threshold': coverage >= filters['threshold'] if coverage is not None else None,
                       'last_checkin': last_by_person.get(name), 'registered': name in registered})
    people.sort(key=lambda r: (-r['recorded_days'], r['name'].casefold()))
    weekdays = []
    for i, label in enumerate(DAYS):
        dates = {r['date'] for r in campus if date.fromisoformat(r['date']).weekday()==i}
        count = sum(date.fromisoformat(r['date']).weekday()==i for r in selected)
        weekdays.append({'day': label, 'index': i, 'selected': i in filters['weekdays'],
                         'checkins': count, 'recorded_dates': len(dates),
                         'average': round(count/len(dates), 2) if dates else None})
    hours = [{'hour': f'{i:02d}:00', 'checkins': sum(int(r['time'][:2])==i for r in selected)} for i in range(24)]
    daily = Counter(r['date'] for r in selected)
    insights = []
    if daily:
        peak = sorted(daily.items(), key=lambda item:(-item[1], item[0]))[0]
        insights.append(f'Highest recorded check-ins: {peak[1]} on {peak[0]}. Ties use the earliest date.')
    else: insights.append('No check-ins match these filters. Try a wider date range or clear the time/student filters.')
    insights.append(f"{current['no_checkin_people']} of {current['selected_people']} selected people have no matching check-in in this window.")
    if baseline: insights.append(f"Matching check-ins changed by {change:+.2f}% against the preceding equal-length window ({previous_start} to {previous_end}).")
    elif current['checkins']: insights.append('The previous window has no matching check-ins, so a percentage change is not calculated.')
    return {'filters': {**filters, 'start': filters['start'].isoformat(), 'end': filters['end'].isoformat()},
            'summary': current, 'comparison': {'start': previous_start.isoformat(), 'end': previous_end.isoformat(),
                                               'summary': previous, 'checkin_change_pct': change},
            'trend': trend, 'people': people, 'weekdays': weekdays, 'hours': hours, 'insights': insights,
            'records': sorted(selected, key=lambda r:(r['date'],r['time'],r['name']), reverse=True)[:200],
            'records_total': len(selected), 'skipped_invalid_rows': skipped,
            'denominator_note': 'Coverage = matching check-in days / dates containing any campus record in the selected date/weekday window. It does not establish scheduled-class attendance or exam eligibility.',
            'generated_at': datetime.now().astimezone().isoformat()}


def register_dashboard(app, *, db_path=None, dataset_dir=None, provider=None):
    if provider is None:
        db_path, dataset_dir = Path(db_path).resolve(), Path(dataset_dir).resolve()
    blueprint = Blueprint('dashboard_analysis', __name__)

    def load():
        if provider is not None:
            records, registered = provider()
            return records, set(registered), set(registered) | {r["name"] for r in records}, 0
        records, skipped = read_records(db_path)
        registered = set(roster_names(dataset_dir))
        names = registered | {r['name'] for r in records}
        return records, registered, names, skipped

    @blueprint.route('/api/dashboard/options')
    @role_required('management')
    def options():
        try:
            records, registered, names, skipped = load()
            return jsonify({'students': [{'name': name, 'registered': name in registered} for name in sorted(names, key=str.casefold)],
                            'earliest_date': min((r['date'] for r in records), default=None),
                            'latest_date': max((r['date'] for r in records), default=None),
                            'today': date.today().isoformat(), 'skipped_invalid_rows': skipped})
        except sqlite3.Error:
            return jsonify(error='Attendance data could not be read. Check the database and retry.'), 503

    @blueprint.route('/api/dashboard/analysis')
    @role_required('management')
    def analysis():
        try:
            records, registered, names, skipped = load()
            filters = parse_filters(request.args, names)
            return jsonify(build_analysis(records, registered, filters, skipped))
        except ValueError as exc: return jsonify(error=str(exc)), 400
        except sqlite3.Error: return jsonify(error='Attendance data could not be read. Please retry.'), 503

    @blueprint.route('/api/dashboard/export')
    @role_required('management')
    def export():
        try:
            records, registered, names, skipped = load()
            filters = parse_filters(request.args, names)
            _, selected = select_records(records, filters)
        except ValueError as exc: return jsonify(error=str(exc)), 400
        except sqlite3.Error: return jsonify(error='Attendance data could not be read. Please retry.'), 503
        buf = io.StringIO(newline='')
        writer = csv.writer(buf)
        writer.writerow(['Name', 'Date', 'Time'])
        for row in sorted(selected, key=lambda r:(r['date'],r['time'],r['name']), reverse=True):
            name = row['name']
            if name.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')): name = "'"+name
            writer.writerow([name, row['date'], row['time']])
        return send_file(io.BytesIO(buf.getvalue().encode('utf-8-sig')), mimetype='text/csv', as_attachment=True,
                         download_name=f"filtered_attendance_{filters['start']}_{filters['end']}.csv")

    app.register_blueprint(blueprint)
