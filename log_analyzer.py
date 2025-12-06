#!/usr/bin/env python3
import re
import argparse
from datetime import datetime
from dateutil import parser as dparser
from collections import Counter, defaultdict
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from tqdm import tqdm

# Regex for common Apache combined log format
#LOG_RE = re.compile(r'(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "(?P<method>\S+) (?P<url>\S+) (?P<proto>[^"]+)" (?P<status>\d{3}) (?P<size>\S+) "(?P<referrer>[^"]*)" "(?P<ua>[^"]*)"')
LOG_PATTERN = re.compile(
    r'(?P<ip>\S+) - - \[(?P<time>[^\]]+)\] '
    r'"(?P<method>\S+) (?P<url>\S+) (?P<protocol>[^"]+)" '
    r'(?P<status>\d{3}) (?P<size>\S+) '
    r'"(?P<referrer>[^"]*)" "(?P<user_agent>[^"]*)"'
)

def parse_apache_time(t):
    return datetime.strptime(t, "%d/%b/%Y:%H:%M:%S %z")


def parse_line(line):
    m = LOG_PATTERN.search(line)
    if not m:
        return None
    gd = m.groupdict()

    # parse timestamp
    try:
        ts = dparser.parse(gd['time'].split()[0])
    except Exception:
        try:
            ts = datetime.strptime(gd['time'], '%d/%b/%Y:%H:%M:%S %z')
        except Exception:
            ts = None

    return {
        'ip': gd['ip'],
        'time': ts,
        'method': gd['method'],
        'url': gd['url'],
        'protocol': gd['protocol'],      # <-- FIX
        'status': int(gd['status']),
        'size': None if gd['size']=='-' else int(gd['size']),
        'referrer': gd['referrer'],
        'ua': gd['user_agent']           # <-- FIX
    }


def url_depth(url):
    # strip query
    path = url.split('?')[0]
    # remove leading/trailing /
    path = path.strip('/')
    if path == '':
        return 0
    return len(path.split('/'))

def is_archive(url):
    return ('/archive/' in url) or re.search(r'/[0-9]{4}/[0-9]{2}/', url)


def aggregate(df):
    # crawl counts per url
    agg = df.groupby('url').agg(
        crawl_count=('url','size'),
        unique_ips=('ip', 'nunique'),
        status_counts=('status', lambda s: dict(Counter(s))),
        avg_size=('size','mean')
    ).reset_index()
    # rename column created by lambda
    agg['crawl_count'] = df.groupby('url').size().values
    return agg

def build_dashboard(df, agg, out_html):
    # Ensure timestamp
    df['date'] = df['time'].dt.date
    crawls_per_day = df.groupby('date').size()
    status_counts = df['status'].value_counts().sort_index()
    agg_top = agg.sort_values('crawl_count', ascending=False).head(20)
    depth = df['url'].apply(url_depth).value_counts().sort_index()
    errors_pct = df[df['status']>=400].shape[0] / max(1, df.shape[0])


    # fig = make_subplots(rows=3, cols=2, subplot_titles=(
    #     'Crawls per day', 'Status code distribution',
    #     'Top 20 crawled URLs', 'URL depth distribution',
    #     'Errors over time','Archive / obsolete URL share'
    # ))

    fig = make_subplots(
        rows=3, cols=2,
        subplot_titles=[
            "Daily Crawl Volume",
            "User-Agent Breakdown",
            "Top Crawled URLs",
            "HTTP Status Distribution",
            "Archive vs Other",
            ""
        ],
        specs=[
            [{}, {}],
            [{}, {}],
            [{}, {"type": "domain"}]  # <-- nécessaire pour un Pie
        ]
    )


    fig.add_trace(go.Bar(x=crawls_per_day.index.astype(str), y=crawls_per_day.values), row=1, col=1)
    fig.add_trace(go.Bar(x=status_counts.index.astype(str), y=status_counts.values), row=1, col=2)
    #fig.add_trace(go.Barh(x=agg_top['crawl_count'][::-1], y=agg_top['url'][::-1]), row=2, col=1)
    # Top URLs — horizontal bar chart
    fig.add_trace(
        go.Bar(
            x=agg_top['crawl_count'][::-1],
            y=agg_top['url'][::-1],
            orientation='h'
        ),
        row=2, col=1
    )

    fig.add_trace(go.Bar(x=depth.index.astype(str), y=depth.values), row=2, col=2)


    # errors over time (daily)
    errors_daily = df[df['status']>=400].groupby(df['time'].dt.date).size()
    fig.add_trace(go.Scatter(x=errors_daily.index.astype(str), y=errors_daily.values, mode='lines+markers'), row=3, col=1)


    # archive share pie
    archive_count = df['url'].apply(is_archive).sum()
    fig.add_trace(go.Pie(labels=['archive/obsolete','other'], values=[archive_count, df.shape[0]-archive_count], hole=0.4), row=3, col=2)


    fig.update_layout(height=1200, showlegend=False, title_text='NewsHub Crawl Analysis Dashboard')
    fig.write_html(out_html)
    print(f'Dashboard saved -> {out_html}')

def detect_waste(df):
    total = df.shape[0]
    gb = df[df['ua'].str.contains('Googlebot', case=False, na=False)]
    gb_total = gb.shape[0]
    errors = gb[gb['status']>=400]
    error_pct = errors.shape[0] / max(1, gb_total)
    top_gb = gb['url'].value_counts().head(20)
    # pages with many 3xx
    redirects = gb[gb['status'].between(300,399)]
    redirect_urls = redirects['url'].value_counts().head(20)
    return {
        'total_requests': total,
        'googlebot_requests': gb_total,
        'googlebot_error_pct': error_pct,
        'top_gb_urls': top_gb.to_dict(),
        'top_redirected_urls': redirect_urls.to_dict()
    }

def main(args):
    parser = argparse.ArgumentParser()
    parser.add_argument('--log', required=True)
    parser.add_argument('--out_dir', default='output')
    parser.add_argument('--filter-googlebot', action='store_true')
    ns = parser.parse_args(args)


    infile = ns.log
    out_dir = ns.out_dir


    records = []
    with open(infile, 'r', encoding='utf-8', errors='ignore') as f:
        for line in tqdm(f, desc='Parsing log'):
            parsed = parse_line(line)
            if not parsed:
                continue
            records.append(parsed)


    df = pd.DataFrame(records)
    # drop rows with missing time
    #df = df[df['time'].notna()].copy()

    # convert Apache timestamp → datetime object
    df["datetime"] = pd.to_datetime(df["time"])
    df["date"] = df["datetime"].dt.date
    df["hour"] = df["datetime"].dt.hour


    # optional filter
    if ns.filter_googlebot:
        df = df[df['ua'].str.contains('Googlebot', case=False, na=False)].copy()


    # add url path (strip query) and depth
    df['url_path'] = df['url'].apply(lambda u: u.split('?')[0])
    df['depth'] = df['url_path'].apply(url_depth)


    # aggregate
    crawl_report = df.groupby('url_path').agg(
        crawl_count=('url_path','size'),
        unique_ips=('ip','nunique'),
        status_codes=('status', lambda s: dict(Counter(s))),
        avg_size=('size','mean')
    ).reset_index().rename(columns={'url_path':'url'})


    crawl_report.to_csv(f'{out_dir}/crawl_report.csv', index=False)
    print(f'CSV saved -> {out_dir}/crawl_report.csv')


    # dashboard
    build_dashboard(df, crawl_report, f'{out_dir}/dashboard.html')


    # recommendations stub
    waste = detect_waste(df)
    with open(f'{out_dir}/recommendations.md', 'w', encoding='utf-8') as f:
        f.write('# Recommendations — NewsHub crawl optimization\n\n')
        f.write(f"Total requests in sample: {waste['total_requests']}\\n")
        f.write(f"Googlebot requests: {waste['googlebot_requests']} (errors {waste['googlebot_error_pct']:.2%})\\n\n")
        f.write('## Quick wins\n')
        f.write('- Block /archive/ paths or low-value parameters via robots.txt (Disallow)\n')
        f.write('- Return 410 for intentionally removed content instead of 200\n')
        f.write('- Consolidate pagination with rel=\"next\"/rel=\"prev\" and use canonical tags\n')
        f.write('- Serve a clean sitemap with <priority> and <lastmod> for high-value pages\n')
        f.write('- Fix top URLs that generate 4xx/5xx (see crawl_report.csv top errors)\n')
    print(f'Recommendations saved -> {out_dir}/recommendations.md')


if __name__ == '__main__':
    import sys, os
    if not os.path.exists('output'):
        os.makedirs('output')
    main(sys.argv[1:])