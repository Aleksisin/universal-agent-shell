#!/usr/bin/env python
"""Friction scan over finished AI sessions (Hermes state.db + Claude Code jsonl).

A session's friction score is NOT its volume: a long clean session scores 0.
Signals: E = failed tool calls, I = user interruptions ("Request interrupted"),
U = user course corrections (user messages beyond the first task message).
Adapted from Tencent teamai-cli's friction-based share-learnings concept.

Usage:
  python friction_scan.py [--top 10] [--days 14] [--project NAME] [--json]
Windows: pass C:/ style paths; MSYS /c/... paths are not translated.
"""
import argparse
import glob
import json
import os
import re
import sqlite3
import sys
import time

RE_URL = re.compile(r'https?://\S+')
NOISE_PREFIXES = ('<task-notification', '<task-id', 'Caveat:', '[Request interrupted',
                  '<system-reminder', '<local-command', '<command-message')


def hermes_dbs():
    local = os.environ.get('LOCALAPPDATA')
    if not local:
        return []
    home = os.environ.get('HERMES_HOME', os.path.join(local, 'hermes'))
    dbs = [os.path.join(home, 'state.db')]
    for prof in glob.glob(os.path.join(home, 'profiles', '*', 'state.db')):
        dbs.append(prof)
    return dbs


def scan_hermes(days, project_filter):
    out = []
    cutoff = time.time() - days * 86400
    for db_path in hermes_dbs():
        label = 'hermes'
        m = re.search(r'profiles[\\/](.+?)[\\/]state\.db', db_path)
        if m:
            label = 'hermes:' + m.group(1)
        try:
            db = sqlite3.connect('file:%s?mode=ro' % db_path.replace('\\', '/'), uri=True)
            db.row_factory = sqlite3.Row
        except sqlite3.Error as e:
            print('WARN skip %s: %s' % (db_path, e), file=sys.stderr)
            continue
        try:
            sessions = db.execute(
                'SELECT id, display_name, started_at FROM sessions').fetchall()
        except sqlite3.Error as e:
            print('WARN skip %s: %s' % (db_path, e), file=sys.stderr)
            continue
        for s in sessions:
            try:
                msgs = db.execute(
                    'SELECT role, content, tool_name, timestamp FROM messages '
                    'WHERE session_id=? ORDER BY id', (s['id'],)).fetchall()
            except sqlite3.Error:
                continue
            if not msgs:
                continue
            last_ts = max(m['timestamp'] or 0 for m in msgs)
            if last_ts < cutoff:
                continue
            errors = users = 0
            first_task = ''
            for m in msgs:
                if m['role'] == 'tool':
                    c = m['content'] or ''
                    if c.startswith('{'):
                        try:
                            j = json.loads(c)
                            err = j.get('error')
                            ec = j.get('exit_code')
                            if (err is not None and err != '' and err != 'null') or (isinstance(ec, int) and ec != 0):
                                errors += 1
                        except (ValueError, TypeError):
                            pass
                elif m['role'] == 'user':
                    c = (m['content'] or '').strip()
                    if not c or c.startswith(('[OUT-OF-BAND', '{"', '<')):
                        continue
                    users += 1
                    if not first_task:
                        first_task = c
            if users:
                users -= 1  # first user message is the task, not a correction
            if project_filter:
                hay = (s['display_name'] or '') + ' ' + first_task
                if project_filter.lower() not in hay.lower():
                    continue
            score = errors * 2 + users * 2
            if score <= 0:
                continue
            out.append({
                'source': label, 'id': s['id'],
                'title': s['display_name'] or (first_task[:70] or s['id']),
                'path': db_path, 'E': errors, 'I': 0, 'U': users,
                'score': score,
            })
        try:
            db.close()
        except sqlite3.Error:
            pass
    return out


def scan_claude(days, project_filter):
    out = []
    cutoff = time.time() - days * 86400
    projects_root = os.path.join(os.path.expanduser('~'), '.claude', 'projects')
    for pdir in sorted(glob.glob(os.path.join(projects_root, '*'))):
        if not os.path.isdir(pdir):
            continue
        pname = os.path.basename(pdir)
        if project_filter and project_filter.lower() not in pname.lower():
            continue
        for f in glob.glob(os.path.join(pdir, '*.jsonl')):
            errors = inter = users = 0
            first_task = ''
            title = ''
            last_ts = 0.0
            try:
                fh = open(f, encoding='utf-8', errors='replace')
            except OSError:
                continue
            with fh:
                for line in fh:
                    if 'Request interrupted' in line:
                        inter += 1
                    try:
                        o = json.loads(line)
                    except ValueError:
                        continue
                    ts = o.get('timestamp')
                    if isinstance(ts, str):
                        try:
                            last_ts = max(last_ts, time.mktime(time.strptime(ts[:19], '%Y-%m-%dT%H:%M:%S')))
                        except ValueError:
                            pass
                    t = o.get('type')
                    if t == 'ai-title' and o.get('aiTitle'):
                        title = o['aiTitle']
                    elif t == 'user':
                        msg = o.get('message') or {}
                        c = msg.get('content')
                        if isinstance(c, list):
                            for item in c:
                                if isinstance(item, dict) and item.get('type') == 'tool_result' and item.get('is_error'):
                                    errors += 1
                        elif isinstance(c, str):
                            cs = c.strip()
                            if cs and not cs.startswith(NOISE_PREFIXES):
                                users += 1
                                if not first_task:
                                    first_task = cs
            if last_ts and last_ts < cutoff:
                continue
            if users:
                users -= 1
            score = errors * 2 + inter * 3 + users * 2
            if score <= 0:
                continue
            out.append({
                'source': 'claude:' + pname, 'id': os.path.basename(f)[:-6],
                'title': title or (first_task[:70] or os.path.basename(f)),
                'path': f, 'E': errors, 'I': inter, 'U': users,
                'score': score,
            })
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--top', type=int, default=10)
    ap.add_argument('--days', type=int, default=14)
    ap.add_argument('--project', default=None,
                    help='filter: project name (claude project dir / task text)')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    rows = scan_hermes(args.days, args.project) + scan_claude(args.days, args.project)
    total = len(rows)
    rows.sort(key=lambda r: -r['score'])
    rows = rows[:args.top]

    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        if not rows:
            print('No friction found in the last %d days%s.' %
                  (args.days, ' for project %s' % args.project if args.project else ''))
        for r in rows:
            print('%4d  %-22s E=%-3d I=%-3d U=%-3d  %s' %
                  (r['score'], r['source'], r['E'], r['I'], r['U'], r['title'][:60]))
            print('      %s | %s' % (r['id'], r['path']))
        print('TOTAL: %d sessions with friction (window %d days, top %d shown)' %
              (total, args.days, len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
