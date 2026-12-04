"""Generate self-contained Matrix Pulse SVGs from public GitHub data (stdlib only)."""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets' / 'activity'
PALETTES = {
    'dark': dict(bg='#080f12', glass='#132822', fg='#f1f8f6', muted='#afc6c1', edge='#42665d', accent='#34d399', teal='#14b8a6', track='#27463c'),
    'light': dict(bg='#edf5f1', glass='#ffffff', fg='#102b24', muted='#45645b', edge='#9fbdb2', accent='#059669', teal='#0d9488', track='#d9e9e0'),
}


def request_json(url, token=None, payload=None):
    headers = {'User-Agent': 'Profile-Activity-Generator', 'Accept': 'application/vnd.github+json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    data = None
    if payload is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(payload).encode()
    with urlopen(Request(url, data=data, headers=headers), timeout=40) as response:
        return json.load(response)


class CalendarParser(HTMLParser):
    """Read public contribution dates/counts; reject incomplete HTML instead of guessing."""
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.tips = {}
        self.tip = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'td' and 'data-date' in attrs:
            self.cells[attrs['id']] = attrs['data-date']
        if tag == 'tool-tip':
            self.tip = attrs.get('for')
            if self.tip:
                self.tips[self.tip] = ''

    def handle_data(self, data):
        if self.tip:
            self.tips[self.tip] += data

    def handle_endtag(self, tag):
        if tag == 'tool-tip':
            self.tip = None

    def days(self):
        result = {}
        for cell, day in self.cells.items():
            text = self.tips.get(cell, '').strip()
            match = re.match(r'([\d,]+) contribution', text)
            if text.startswith('No contributions'):
                result[day] = 0
            elif match:
                result[day] = int(match[1].replace(',', ''))
            else:
                raise ValueError('Missing contribution tooltip for ' + day)
        if len(result) < 365:
            raise ValueError('Incomplete public contribution calendar')
        return result


def collect(username, token=None):
    user = request_json('https://api.github.com/users/' + username, token)
    repos = []
    page = 1
    while True:
        batch = request_json(f'https://api.github.com/users/{username}/repos?type=owner&per_page=100&page={page}', token)
        repos.extend(r for r in batch if not r['fork'])
        if len(batch) < 100:
            break
        page += 1
    languages = Counter()
    for repo in repos:
        languages.update(request_json(repo['languages_url'], token))
    if token:
        query = '''query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}'''
        data = request_json('https://api.github.com/graphql', token, {'query': query, 'variables': {'login': username}})
        if data.get('errors'):
            raise ValueError('GitHub rejected contribution query: ' + str(data['errors']))
        weeks = data['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
        days = {d['date']: d['contributionCount'] for w in weeks for d in w['contributionDays']}
    else:
        req = Request(f'https://github.com/users/{username}/contributions', headers={'User-Agent': 'Profile-Activity-Generator'})
        with urlopen(req, timeout=40) as response:
            parser = CalendarParser()
            parser.feed(response.read().decode())
        days = parser.days()
    return {'username': username, 'updated_at': datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
            'as_of': datetime.now(timezone.utc).date().isoformat(),
            'repositories': len(repos), 'stars': sum(r['stargazers_count'] for r in repos),
            'followers': user['followers'], 'languages': dict(languages), 'days': days}


def summarize(days, today):
    # Exact trailing 365 UTC dates; today's zero does not break yesterday's streak.
    start = today - timedelta(days=364)
    series = [(start + timedelta(days=i)).isoformat() for i in range(365)]
    if any(d not in days for d in series):
        raise ValueError('Calendar does not cover the trailing 365 days')
    values = [days[d] for d in series]
    best = run = 0
    for count in values:
        run = run + 1 if count > 0 else 0
        best = max(best, run)
    index = len(values) - 1 if values[-1] else len(values) - 2
    current = 0
    while index >= 0 and values[index] > 0:
        current += 1
        index -= 1
    return dict(total=sum(values), current=current, longest=best,
                active=sum(v > 0 for v in values), start=series[0], end=series[-1])


def text(x, y, value, size=14, kind='', anchor='start'):
    return f'<text x="{x}" y="{y}" font-size="{size}" class="{kind}" text-anchor="{anchor}">{escape(str(value))}</text>'


def icon(name, x, y, color, size=24):
    paths = {
        'repo': 'M5 4h13a1 1 0 0 1 1 1v15H6a3 3 0 0 1-3-3V6a2 2 0 0 1 2-2Zm1 0v11m-3 2a2 2 0 0 1 3-2h13M10 8h5m-5 3h3',
        'activity': 'M3 13h4l3-8 4 14 3-6h4',
        'code': 'm8 7-5 5 5 5m8-10 5 5-5 5m-3-13-2 16',
        'flame': 'M13 2c1 5 6 6 6 12a7 7 0 0 1-14 0c0-3 2-5 4-7 0 3 1 4 2 4 2-2 3-5 2-9Z',
        'trophy': 'M8 3h8v6a4 4 0 0 1-8 0V3Zm0 2H4v3a4 4 0 0 0 4 4m8-7h4v3a4 4 0 0 1-4 4m-4 1v6m-4 2h8',
        'grid': 'M4 4h6v6H4Zm10 0h6v6h-6ZM4 14h6v6H4Zm10 0h6v6h-6Z',
    }
    return f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="0 0 24 24" aria-hidden="true"><path d="{paths[name]}" fill="none" stroke="{color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'


def shell(width, height, title, subtitle, body, theme, stamp):
    p = PALETTES[theme]
    symbol = 'code' if title == 'Top Languages' else 'activity'
    matrix = ''.join(text(x, y, '01' if (x+y)%3 else '/{}', 9, 'code')
                     for x in range(8, width, 29) for y in range(14, height, 19))
    subtitle_markup = text(28, 81, subtitle, 11, 'muted') if subtitle else ''
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)} — Matrix Pulse</title>
<desc id="desc">{escape(subtitle)}. {escape(stamp)}. Decorative segmented rings are not progress gauges. Scanline and pulse are decorative; values do not animate.</desc>
<defs>
 <linearGradient id="glass" x2=".8" y2="1"><stop stop-color="{p['glass']}" stop-opacity=".98"/><stop offset="1" stop-color="{p['glass']}" stop-opacity=".88"/></linearGradient>
 <linearGradient id="rim" x2="1" y2="1"><stop stop-color="{p['accent']}" stop-opacity=".8"/><stop offset=".5" stop-color="{p['edge']}" stop-opacity=".4"/><stop offset="1" stop-color="{p['teal']}" stop-opacity=".8"/></linearGradient>
 <radialGradient id="glow"><stop stop-color="{p['accent']}" stop-opacity=".3"/><stop offset="1" stop-color="{p['teal']}" stop-opacity="0"/></radialGradient>
 <linearGradient id="scan"><stop stop-color="{p['accent']}" stop-opacity="0"/><stop offset=".5" stop-color="{p['accent']}" stop-opacity=".4"/><stop offset="1" stop-color="{p['teal']}" stop-opacity="0"/></linearGradient>
 <pattern id="grid" width="22" height="22" patternUnits="userSpaceOnUse"><path d="M22 0H0V22" fill="none" stroke="{p['edge']}" stroke-opacity=".12" stroke-width=".5"/></pattern>
 <clipPath id="clip"><rect x="1" y="1" width="{width-2}" height="{height-2}" rx="16"/></clipPath>
</defs>
<style>
 text{{font-family:'Segoe UI',Arial,sans-serif;fill:{p['fg']}}}
 .muted{{fill:{p['muted']}}}.heading{{font-family:'Cascadia Code',Consolas,monospace;font-weight:700;letter-spacing:-.5px}}.value{{font-weight:700}}
 .code{{font-family:'Cascadia Code',Consolas,monospace;fill:{p['accent']};opacity:.23}}
 .matrix{{animation:matrix 9s ease-in-out infinite}}.scan{{animation:scan 10s linear infinite;opacity:0}}
 .pulse{{transform-box:fill-box;transform-origin:center;animation:pulse 4s ease-in-out infinite}}
 .edge-flow{{animation:edge-flow 9s linear infinite;stroke-dasharray:65 1100;stroke-linecap:round}}
 .terminal-dot{{animation:terminal-dot 3.6s ease-in-out infinite}}.terminal-dot:nth-child(2){{animation-delay:.4s}}.terminal-dot:nth-child(3){{animation-delay:.8s}}
 .language-bar{{transform-box:fill-box;transform-origin:left center;animation:bar-enter 1.3s cubic-bezier(.2,.7,.3,1) both}}
 @keyframes edge-flow{{to{{stroke-dashoffset:-1165}}}}
 @keyframes terminal-dot{{0%,100%{{opacity:.3}}50%{{opacity:1}}}}
 @keyframes bar-enter{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
 @keyframes scan{{0%,12%{{transform:translateY(0);opacity:0}}20%{{opacity:.5}}75%{{opacity:.35}}90%,100%{{transform:translateY({height-4}px);opacity:0}}}}
 @keyframes pulse{{0%,100%{{opacity:.18;transform:scale(1)}}50%{{opacity:.4;transform:scale(1.05)}}}}
 @keyframes matrix{{0%,100%{{opacity:.55}}50%{{opacity:1}}}}
 @media(prefers-reduced-motion:reduce){{.scan,.pulse,.matrix,.edge-flow,.terminal-dot,.language-bar{{animation:none}}.scan{{display:none}}}}
</style>
<g clip-path="url(#clip)">
 <rect width="{width}" height="{height}" fill="{p['bg']}"/>
 <ellipse cx="{width*.7}" cy="40" rx="{width*.6}" ry="{height*.9}" fill="url(#glow)"/>
 <g class="matrix" aria-hidden="true">{matrix}</g>
 <rect x="12" y="12" width="{width-24}" height="{height-37}" rx="11" fill="url(#glass)" stroke="url(#rim)"/>
 <rect x="13" y="13" width="{width-26}" height="{height-39}" rx="10" fill="url(#grid)"/>
 <path d="M13 57H{width-13}" stroke="{p['edge']}" stroke-opacity=".6"/>
 {icon(symbol, 27, 27, p['accent'], 22)}{text(60, 43, title, 19, 'heading')}
 <g fill="{p['accent']}" aria-hidden="true"><circle class="terminal-dot" cx="{width-65}" cy="35" r="3" opacity=".3"/><circle class="terminal-dot" cx="{width-52}" cy="35" r="3" opacity=".55"/><circle class="terminal-dot" cx="{width-39}" cy="35" r="3"/></g>
{subtitle_markup}
 {body}
 <rect class="edge-flow" x="12" y="12" width="{width-24}" height="{height-37}" rx="11" fill="none" stroke="{p['accent']}" stroke-width="2" opacity=".8" aria-hidden="true"/>
 <path class="scan" d="M14 0H{width-14}" stroke="url(#scan)" stroke-width="2" aria-hidden="true"/>
 <path d="M12 77V65h12M{width-24} {height-25}h12v-12" fill="none" stroke="{p['accent']}" stroke-width="2" opacity=".8"/>
 <rect x="18" y="{height-17}" width="{width-30}" height="11" rx="2" fill="{p['fg']}" opacity=".35"/>
 <path d="M12 {height-23}H{width-35}l11 11H12Z" fill="{p['accent']}"/>
 <path d="M{width-29} {height-23}h8l11 11h-8Z" fill="{p['teal']}"/>
</g>
<rect x=".5" y=".5" width="{width-1}" height="{height-1}" rx="16" fill="none" stroke="{p['edge']}"/>
</svg>\n'''


def combine_overview(theme, mobile=False):
    """Embed vector panels, not remote images; keep each panel's definition IDs unique."""
    width, height = (422, 612) if mobile else (860, 298)
    ns = '{http://www.w3.org/2000/svg}'
    ET.register_namespace('', ns[1:-1])
    root = ET.Element(ns + 'svg', {'width': str(width), 'height': str(height),
        'viewBox': f'0 0 {width} {height}', 'role': 'img', 'aria-labelledby': 'overview-title'})
    ET.SubElement(root, ns + 'title', {'id': 'overview-title'}).text = 'GitHub Stats and Top Languages — Matrix Pulse'
    for i, name in enumerate(('stats', 'languages')):
        source = (OUT / f'{name}-{theme}.svg').read_text(encoding='utf-8')
        ids = re.findall(r'\bid="([^"]+)"', source)
        for old in ids:
            new = name + '-' + old
            source = source.replace(f'id="{old}"', f'id="{new}"').replace(f'url(#{old})', f'url(#{new})')
        source = source.replace('aria-labelledby="title desc"', f'aria-labelledby="{name}-title {name}-desc"')
        panel = ET.fromstring(source)
        panel.set('x', '0' if mobile else str(i * 438))
        panel.set('y', str(i * 314) if mobile else '0')
        root.append(panel)
    output = ET.tostring(root, encoding='unicode')
    (OUT / f'overview{"-mobile" if mobile else ""}-{theme}.svg').write_text(output + '\n', encoding='utf-8')


def render(data):
    summary = summarize(data['days'], date.fromisoformat(data['as_of']))
    stamp = 'Snapshot ' + data['updated_at']
    langs = sorted(data['languages'].items(), key=lambda x: (-x[1], x[0]))
    total_bytes = sum(v for _, v in langs)
    # Six direct-labeled ranked bars, one magnitude color; no categorical palette.
    rows = langs[:5]
    if len(langs) > 5:
        rows += [('Other', sum(v for _, v in langs[5:]))]
    for theme, p in PALETTES.items():
        # One focal metric, two supporting readings; no invented charts.
        body = f'<rect x="26" y="75" width="157" height="169" rx="9" fill="{p["bg"]}" fill-opacity=".65" stroke="{p["edge"]}" stroke-opacity=".55"/>'
        body += icon('repo', 42, 90, p['accent'], 28)
        body += text(42, 180, f'{data["repositories"]:,}', 56, 'value') + text(42, 216, 'Public repos', 14, 'muted')
        for y, value, label, glyph in [(75, summary['active'], 'Active days', 'activity'), (162, len(langs), 'Languages', 'code')]:
            body += f'<rect x="195" y="{y}" width="201" height="82" rx="9" fill="{p["bg"]}" fill-opacity=".4" stroke="{p["edge"]}" stroke-opacity=".45"/>'
            body += icon(glyph, 211, y+16, p['accent'], 23)
            body += text(246, y+38, f'{value:,}', 31, 'value') + text(246, y+60, label, 12, 'muted')
        body += text(28, 266, 'Active days: trailing 365 UTC days', 11, 'muted')
        (OUT / f'stats-{theme}.svg').write_text(shell(422, 298, 'GitHub Stats', '', body, theme, stamp), encoding='utf-8')
        body = ''
        for i, (name, value) in enumerate(rows):
            y = 107 + i * 26
            percent = value / total_bytes * 100 if total_bytes else 0
            body += f'<path d="M27 {y+9}H395" stroke="{p["edge"]}" stroke-opacity=".2"/>'
            body += text(28, y, name, 12) + text(394, y, f'{percent:.1f}%', 12, anchor='end')
            body += f'<rect x="157" y="{y-7}" width="176" height="6" rx="3" fill="{p["track"]}"/>'
            body += f'<rect class="language-bar" x="157" y="{y-7}" width="{percent*1.76:.3f}" height="6" rx="3" fill="{p["accent"]}"/>'
        if not rows:
            body = text(28, 150, 'No language bytes reported', 14, 'muted')
        (OUT / f'languages-{theme}.svg').write_text(shell(422, 298, 'Top Languages', 'Repository code share by bytes', body, theme, stamp), encoding='utf-8')
        combine_overview(theme)
        combine_overview(theme, mobile=True)
        for mobile in (False, True):
            w, h = (422, 474) if mobile else (860, 344)
            cx, cy = (211, 164) if mobile else (430, 157)
            body = f'<ellipse cx="{cx}" cy="{cy}" rx="155" ry="114" fill="url(#glow)"/>'
            body += f'<circle class="pulse" cx="{cx}" cy="{cy}" r="77" fill="none" stroke="{p["accent"]}" stroke-width="10" opacity=".18" aria-hidden="true"/>'
            body += f'<circle cx="{cx}" cy="{cy}" r="77" fill="none" stroke="{p["accent"]}" stroke-opacity=".55" stroke-width="2" stroke-dasharray="2 10" aria-hidden="true"/>'
            body += f'<circle cx="{cx}" cy="{cy}" r="64" fill="{p["bg"]}" fill-opacity=".65" stroke="url(#rim)" stroke-width="3"/>'
            body += icon('flame', cx-12, cy-47, p['accent'], 24)
            body += text(cx, cy+22, summary['current'], 54, 'value', 'middle')
            body += text(cx, cy+104, 'Current streak', 18, 'heading', 'middle')
            body += text(cx, cy+124, 'Consecutive days', 11, 'muted', 'middle')
            if mobile:
                positions = [(27, 316, 177), (218, 316, 177)]
            else:
                positions = [(28, 102, 245), (587, 102, 245)]
            for (x, y, bw), key, label, glyph, note in zip(positions, ('total', 'longest'), ('Contributions', 'Longest streak'), ('grid', 'trophy'), ('Trailing 365 days', 'Days within this window')):
                body += f'<rect x="{x}" y="{y}" width="{bw}" height="103" rx="9" fill="{p["bg"]}" fill-opacity=".55" stroke="{p["edge"]}" stroke-opacity=".6"/>'
                body += icon(glyph, x+14, y+15, p['accent'], 22)
                body += text(x+49, y+46, f'{summary[key]:,}', 38, 'value')
                body += text(x+14, y+72, label, 14) + text(x+14, y+90, note, 10, 'muted')
            if not mobile:
                body += f'<path d="M284 157h45m202 0h45" stroke="{p["accent"]}" stroke-opacity=".45"/>'
                body += f'<circle cx="329" cy="157" r="3" fill="{p["accent"]}"/><circle cx="531" cy="157" r="3" fill="{p["accent"]}"/>'
            body += text(w/2, h-36, f'{summary["start"]} to {summary["end"]} · UTC', 11, 'muted', 'middle')
            (OUT / f'streak{"-mobile" if mobile else ""}-{theme}.svg').write_text(shell(w, h, 'Contribution Pulse', '', body, theme, stamp), encoding='utf-8')
    table = ['# Activity snapshot', '', stamp, '', 'Public GitHub data. Contributions and streaks cover the trailing 365 UTC dates, not lifetime totals. A zero today keeps yesterday\'s streak until the UTC day ends. Longest streak is limited to this window.', '', '| Metric | Value |', '| --- | ---: |',
             f'| Owned public repositories (no forks) | {data["repositories"]} |', f'| Stars on these repositories | {data["stars"]} |', f'| Followers | {data["followers"]} |', f'| Contributions ({summary["start"]} to {summary["end"]}) | {summary["total"]} |', f'| Active days | {summary["active"]} |', f'| Current streak (days) | {summary["current"]} |', f'| Longest streak in window (days) | {summary["longest"]} |', '', '## Language bytes', '', 'Owned public repositories, excluding forks. Bytes describe repository code, not proficiency or time spent. Percentages may not sum to exactly 100 due to rounding.', '', '| Language | Bytes | Share |', '| --- | ---: | ---: |']
    for name, value in langs:
        table.append(f'| {name.replace("|", "&#124;")} | {value:,} | {value/total_bytes*100:.2f}% |')
    table += ['', '## Daily contributions', '', '| Date (UTC) | Contributions |', '| --- | ---: |']
    table.extend(f'| {day} | {count} |' for day, count in sorted(data['days'].items()) if summary['start'] <= day <= summary['end'])
    (OUT / 'data.md').write_text('\n'.join(table) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--username', required=True)
    parser.add_argument('--from-snapshot', action='store_true', help='Render checked-in data without network requests')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}', args.username):
        parser.error('Invalid GitHub username')
    snapshot = OUT / 'snapshot.json'
    data = json.loads(snapshot.read_text(encoding='utf-8')) if args.from_snapshot else collect(args.username, os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN'))
    # Validate coverage before modifying outputs. Network errors leave the last snapshot intact.
    summarize(data['days'], date.fromisoformat(data['as_of']))
    OUT.mkdir(parents=True, exist_ok=True)
    render(data)
    snapshot.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print('Generated 12 Matrix Pulse SVGs and accessible data table. ' + data['updated_at'])


if __name__ == '__main__':
    main()
