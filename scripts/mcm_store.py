#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mcm_store.py — local search & data helper for the mcm-lit skill.

Pure Python standard library at its core. Optional libraries (openpyxl, pandas, xlrd, pypdf)
are used ONLY when already installed; this script never installs anything itself and never
downloads network files.
"""
import argparse
import csv
import datetime
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

STATE_DIR = Path.home() / '.mcm-lit'
CFG_FILE = STATE_DIR / 'config.json'
SCHEMA_VER = 2

PAN_FALLBACK = 'https://pan.baidu.com/s/1rVzpX7-6rR7IHIw3dmryJQ?pwd=2027'
PAN_CODE_FALLBACK = '2027'

# Curated topic aliases (small, high precision; only expand matched groups)
TOPIC_ALIASES = [
    ('碳排放', 'co2', '二氧化碳', '碳排放', '碳达峰', '碳中和', '温室气体'),
    ('碳达峰', '碳中和', '碳排放', '双碳'),
    ('gdp', '国内生产总值', '经济总量', 'gdp'),
    ('人口', '人口数量', '常住人口', 'population', '出生率', '死亡率'),
    ('气温', '温度', 'temperature', '平均气温', '气象'),
    ('降水', '降雨量', 'precipitation', '降雨量'),
    ('能源', '能耗', 'energy', '能源消费'),
    ('电力', '电量', '发电', 'electricity', '耗电'),
    ('粮食', '农业', '农作物', '产量', 'grain'),
    ('水质', '水污染', '水资源', 'wastewater', '污水'),
    ('空气质量', 'pm2.5', 'pm10', '空气污染', '雾霾'),
    ('交通', '出行', '客运', '货运', 'traffic', '运输'),
    ('房价', '房地产', '住宅', '住房', 'housing'),
    ('就业', '失业率', '失业', 'employment'),
    ('医疗', '卫生', '健康', '医保', 'hospital'),
    ('教育', '学校', '教育经费', '在校', 'education'),
    ('财政', '税收', '财政收入', '政府支出', 'finance'),
    ('贸易', '进出口', '出口', '进口', 'trade'),
    ('消费', '零售', '居民消费', '社会消费品', 'consumption'),
    ('疫情', '新冠', 'covid', '确诊', '感染'),
    ('遗传算法', '遗传', 'ga'),
    ('粒子群', 'pso'),
    ('神经网络', '深度学习', 'lstm', 'bp神经网络', 'cnn'),
    ('随机森林', '决策树', 'random forest'),
    ('层次分析', 'ahp'),
    ('topsis', '逼近理想解'),
    ('微分方程', 'ode', 'pde', '常微分'),
    ('线性规划', '整数规划', '优化', '规划'),
    ('灰色预测', '灰色模型', 'gm(1,1)', 'gm'),
    ('时间序列', 'arima', 'arma', '指数平滑'),
    ('回归', 'regression', '多元回归'),
    ('聚类', 'k-means', 'kmeans', '层次聚类'),
    ('主成分', 'pca', '因子分析'),
]

ASCII_SHORT_RE = re.compile(r'^[A-Za-z0-9.+-]{1,5}$')


def out(obj, code=0):
    sys.stdout.reconfigure(encoding='utf-8') if hasattr(sys.stdout, 'reconfigure') else None
    print(json.dumps(obj, ensure_ascii=False, indent=2))
    sys.exit(code)


def load_cfg():
    if CFG_FILE.is_file():
        try:
            return json.loads(CFG_FILE.read_text(encoding='utf-8'))
        except Exception:
            return {}
    return {}


def save_cfg(cfg):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    CFG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding='utf-8')


def norm_slash(s):
    return str(s).replace('\\', '/').strip('/')


def db_path_for(repo_path):
    rp = str(Path(repo_path).expanduser().resolve())
    h = hashlib.sha1(rp.encode('utf-8')).hexdigest()[:14]
    return STATE_DIR / 'cache' / f'index_{h}.sqlite3'


def find_seven_zip(cfg=None):
    cfg = cfg or load_cfg()
    if cfg.get('seven_zip') and Path(cfg['seven_zip']).is_file():
        return cfg['seven_zip']
    for name in ('7z', '7zz', '7za'):
        w = shutil.which(name)
        if w:
            return w
    pf = os.environ.get('ProgramFiles') or r'C:\Program Files'
    pfx = os.environ.get('ProgramFiles(x86)') or r'C:\Program Files (x86)'
    cands = [Path(pf) / '7-Zip' / '7z.exe', Path(pfx) / '7-Zip' / '7z.exe',
             Path(pf) / 'Bandizip' / 'bz.exe', Path.home() / 'scoop' / 'apps' / '7zip' / 'current' / '7z.exe']
    for c in cands:
        if c.is_file():
            return str(c)
    return None


def get_repo_path(args_repo=None, ask_ok=False):
    cfg = load_cfg()
    repo = args_repo or cfg.get('repo_path')
    if not repo:
        out({'ok': False, 'need_repo_path': True, 'message': '尚未配置本机 mcm-2027 仓库路径。请询问用户提供本机克隆路径后运行 config --repo <路径> 保存。'}, 2)
    repo_p = Path(repo).expanduser()
    if not (repo_p / 'index.md').is_file():
        out({'ok': False, 'repo_invalid': str(repo_p), 'message': f'未在该目录找到 index.md：{repo_p}'}, 2)
    return repo_p.resolve()


def pan_info(repo):
    url, code = PAN_FALLBACK, PAN_CODE_FALLBACK
    rp = repo / 'README.md'
    if rp.is_file():
        try:
            t = rp.read_text(encoding='utf-8', errors='replace')
            m = re.search(r'https://pan\.baidu\.com/s/[A-Za-z0-9_?=&-]+', t)
            if m:
                url = m.group(0).rstrip('>)。')
            mc = re.search(r'提取码[:：]?\s*`?([A-Za-z0-9]{4})`?', t)
            if mc:
                code = mc.group(1)
        except Exception:
            pass
    return {'url': url, 'code': code}


def expand_terms(query):
    """Return list of (kind, term_str, mult, is_phrase) with each distinct term_str appearing once."""
    q = query.strip()
    raw = [t.strip() for t in re.split(r'[\s,，、;；:：()（）\[\]【】/\\|+]+', q) if t.strip()]
    seen = {}

    def add(term, mult, is_phrase=False, kind='token'):
        term = term.strip()
        if not term:
            return
        key = term.lower()
        if key not in seen or mult > seen[key][2]:
            seen[key] = (kind, term, mult, is_phrase)

    if q and len(q) >= 2:
        add(q, 1.0, True, 'phrase')
    for tok in raw:
        if len(tok) >= 2:
            add(tok, 1.0, False, 'token')
    ql = q.lower()
    for g in TOPIC_ALIASES:
        members = list(g)
        if any(m.lower() in ql for m in members):
            for m in members:
                add(m, 0.65, False, 'alias')
    return [(v[0], v[1], v[2], v[3]) for v in seen.values()]


def term_match(text_l, term):
    tl = term.lower()
    if ASCII_SHORT_RE.match(term):
        pat = r'(?<![A-Za-z0-9])' + re.escape(tl) + r'(?![A-Za-z0-9])'
        return re.search(pat, text_l) is not None
    return tl in text_l


def open_db_read(repo):
    dbp = db_path_for(repo)
    if not dbp.is_file():
        out({'ok': False, 'need_build_index': True, 'message': '本地索引尚未建立，请先运行 build-index 子命令。'}, 2)
    conn = sqlite3.connect(str(dbp))
    conn.row_factory = sqlite3.Row
    meta = {r['k']: r['v'] for r in conn.execute('SELECT k, v FROM meta')}
    if int(meta.get('schema_version', 0)) != SCHEMA_VER:
        conn.close()
        out({'ok': False, 'need_build_index': True, 'message': '索引版本已过期，请重新运行 build-index。'}, 2)
    return conn


# ---------------------------------------------------------------------------
# Commands: config / build-index
# ---------------------------------------------------------------------------

def cmd_config(args):
    cfg = load_cfg()
    if args.repo:
        rp = Path(args.repo).expanduser().resolve()
        if not (rp / 'index.md').is_file():
            out({'ok': False, 'message': f'目录下不存在 index.md：{rp}'}, 2)
        cfg['repo_path'] = str(rp)
    if args.source_root:
        sr = Path(args.source_root).expanduser().resolve()
        if not sr.is_dir():
            out({'ok': False, 'message': f'source_root 目录不存在：{sr}'}, 2)
        cfg['source_root'] = str(sr)
    if args.seven_zip:
        cfg['seven_zip'] = str(args.seven_zip)
    cfg['updated_at'] = datetime.datetime.now().isoformat(timespec='seconds')
    save_cfg(cfg)
    seven = find_seven_zip(cfg)
    if seven and not cfg.get('seven_zip'):
        cfg['seven_zip'] = seven
        save_cfg(cfg)
    out({'ok': True, 'config_file': str(CFG_FILE), 'config': {k: v for k, v in cfg.items()}, 'seven_zip_found': seven})


def _read_local_tables(repo):
    files = sorted((repo / 'data_catalog').glob('local_tables_part*.csv')) if (repo / 'data_catalog').is_dir() else []
    rows = []
    for f in files:
        with open(f, encoding='utf-8-sig', newline='') as fh:
            for r in csv.DictReader(fh):
                rows.append({
                    'rel_path': norm_slash(r.get('rel_path', '')),
                    'name': r.get('name') or os.path.basename(r.get('rel_path', '')),
                    'source_archive': r.get('source_archive', ''),
                    'inner_path': r.get('inner_path', ''),
                    'size_bytes': int(float(r.get('size_bytes') or 0)),
                    'ext': r.get('ext') or os.path.splitext(r.get('name', ''))[1].lower(),
                    'year': r.get('year', ''),
                    'type': r.get('type', ''),
                    'topic_path': r.get('topic_path', ''),
                    'columns_preview': r.get('columns_preview', ''),
                    'origin_kind': 'local_table',
                })
    # merge any local papers/ csv/xlsx not in catalog
    known_rel = {r['rel_path'] for r in rows}
    papers_dir = repo / 'papers'
    if papers_dir.is_dir():
        for p in papers_dir.rglob('*'):
            if p.is_file() and p.suffix.lower() in ('.csv', '.xlsx'):
                rel = p.relative_to(repo).as_posix()
                if rel not in known_rel:
                    known_rel.add(rel)
                    rows.append({
                        'rel_path': rel, 'name': p.name, 'source_archive': '（本机已有，目录未列）',
                        'inner_path': rel, 'size_bytes': p.stat().st_size, 'ext': p.suffix.lower(),
                        'year': '', 'type': '', 'topic_path': norm_slash(str(p.parent.relative_to(repo))),
                        'columns_preview': '', 'origin_kind': 'local_table',
                    })
    return rows


def _read_archive_tables(repo):
    files = sorted((repo / 'data_catalog').glob('archive_tables_part*.csv')) if (repo / 'data_catalog').is_dir() else []
    rows, seen = [], set()
    for f in files:
        with open(f, encoding='utf-8-sig', newline='') as fh:
            for r in csv.DictReader(fh):
                k = (r.get('source_archive', ''), r.get('inner_path', ''))
                if k in seen:
                    continue
                seen.add(k)
                rows.append({
                    'rel_path': '', 'name': r.get('name', ''), 'source_archive': r.get('source_archive', ''),
                    'inner_path': r.get('inner_path', ''), 'size_bytes': int(float(r.get('size_bytes') or 0)),
                    'ext': r.get('ext', ''), 'year': '', 'type': '', 'topic_path': r.get('topic_path', ''),
                    'columns_preview': '', 'origin_kind': 'archive_table',
                })
    return rows


def _read_notes(repo):
    p = repo / '模板与思路清单.md'
    notes = []
    if p.is_file():
        for line in p.read_text(encoding='utf-8', errors='replace').splitlines():
            if line.startswith('| notes/'):
                cells = [c.strip() for c in line.strip().strip('|').split('|')]
                if len(cells) >= 2:
                    rel = cells[0]
                    summary = cells[1]
                    notes.append((rel, os.path.basename(rel), summary))
    return notes


def cmd_build_index(args):
    t0 = time.time()
    repo = get_repo_path(args.repo)
    dbp = db_path_for(repo)
    dbp.parent.mkdir(parents=True, exist_ok=True)
    tmp = dbp.with_suffix('.sqlite3.tmp')
    if tmp.exists():
        tmp.unlink()
    conn = sqlite3.connect(str(tmp))
    conn.executescript("""
    CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT);
    CREATE TABLE papers (rel_path TEXT, source_archive TEXT, inner_path TEXT, title TEXT, year TEXT, type TEXT, methods TEXT, highlight TEXT);
    CREATE TABLE data_files (rel_path TEXT, name TEXT, source_archive TEXT, inner_path TEXT, size_bytes INTEGER, ext TEXT, year TEXT, type TEXT, topic_path TEXT, columns_preview TEXT, origin_kind TEXT);
    CREATE TABLE notes (rel_path TEXT, name TEXT, summary TEXT);
    CREATE INDEX idx_data_name ON data_files(name);
    CREATE INDEX idx_data_ext ON data_files(ext);
    """)
    # papers
    papers = []
    for line in (repo / 'index.md').read_text(encoding='utf-8').splitlines():
        if line.startswith('| papers/'):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if len(cells) == 8:
                papers.append(tuple(cells))
    conn.executemany('INSERT INTO papers VALUES (?,?,?,?,?,?,?,?)', papers)
    lt = _read_local_tables(repo)
    at = _read_archive_tables(repo)
    all_data = lt + at
    conn.executemany('INSERT INTO data_files VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                     [(d['rel_path'], d['name'], d['source_archive'], d['inner_path'], d['size_bytes'], d['ext'], d['year'], d['type'], d['topic_path'], d['columns_preview'], d['origin_kind']) for d in all_data])
    notes = _read_notes(repo)
    conn.executemany('INSERT INTO notes VALUES (?,?,?)', notes)
    meta = {
        'schema_version': str(SCHEMA_VER), 'built_at': datetime.datetime.now().isoformat(timespec='seconds'),
        'repo_path': str(repo), 'papers_count': str(len(papers)), 'local_tables_count': str(len(lt)),
        'archive_tables_count': str(len(at)), 'notes_count': str(len(notes)),
    }
    conn.executemany('INSERT INTO meta VALUES (?,?)', list(meta.items()))
    conn.commit()
    conn.close()
    os.replace(str(tmp), str(dbp))
    # remember repo path in config too
    cfg = load_cfg()
    cfg['repo_path'] = str(repo)
    save_cfg(cfg)
    out({'ok': True, 'db_path': str(dbp), 'repo_path': str(repo), 'elapsed_sec': round(time.time() - t0, 2), **meta})


# ---------------------------------------------------------------------------
# Commands: search-papers / search-data / search-notes
# ---------------------------------------------------------------------------

def cmd_search_papers(args):
    repo = get_repo_path(args.repo)
    conn = open_db_read(repo)
    terms = expand_terms(args.query)
    type_filter = args.type or ''
    rows = conn.execute('SELECT * FROM papers').fetchall()
    scored = []
    for r in rows:
        title_l, m_l, h_l = r['title'].lower(), r['methods'].lower(), r['highlight'].lower()
        score, hits = 0.0, []
        for kind, t, mult, is_phrase in terms:
            best_w = 0.0
            if term_match(title_l, t):
                best_w = max(best_w, 9.0 * mult)
            if term_match(m_l, t):
                best_w = max(best_w, 4.0 * mult)
            if term_match(h_l, t):
                best_w = max(best_w, 1.5 * mult)
            if best_w > 0 and is_phrase:
                best_w += 2.0
                if term_match(title_l, t):
                    best_w += 3.0
            if best_w > 0:
                score += best_w
                if kind != 'alias':
                    hits.append(t)
        if score <= 0:
            continue
        if r['title'].startswith((',', '，', '.', '。', '、')) or '学报' in r['title'][:12]:
            score -= 4.0
        # slight penalty for degenerate generic titles (e.g. institution-only title from first page)
        if len(r['title']) <= 8 and (r['title'].endswith('大学') or r['title'].endswith('学院')):
            score -= 5.0
        if type_filter:
            score += 4.0 if r['type'] == type_filter else -2.0
        if args.year and args.year in r['year']:
            score += 3.0
        scored.append((score, r, sorted(set(hits))[:8]))
    conn.close()
    scored.sort(key=lambda x: (-x[0], -(int(x[1]['year']) if str(x[1]['year']).isdigit() else 0)))
    limit = max(1, min(int(args.limit), 20))
    items, seen_stems, seen_titles = [], set(), set()
    for score, r, hits in scored:
        if len(items) >= limit:
            break
        stem = os.path.splitext(os.path.basename(r['rel_path']))[0].strip().lower()
        stem_norm = re.sub(r'__\d+$', '', stem)
        t_norm = re.sub(r'\s+', '', r['title'])
        if stem_norm in seen_stems or (t_norm and t_norm in seen_titles):
            continue
        seen_stems.add(stem_norm)
        seen_titles.add(t_norm)
        local_full = (repo / Path(r['rel_path'])).resolve()
        items.append({
            'score': round(score, 1), 'title': r['title'], 'year': r['year'], 'type': r['type'],
            'methods': r['methods'], 'highlight': r['highlight'],
            'source_archive': r['source_archive'], 'inner_path': r['inner_path'],
            'rel_path': r['rel_path'], 'local_exists': local_full.is_file(), 'local_path': str(local_full) if local_full.is_file() else '',
            'matched': hits,
        })
    out({'ok': True, 'query': args.query, 'returned': len(items), 'items': items, 'pan': pan_info(repo)})


def cmd_search_data(args):
    repo = get_repo_path(args.repo)
    conn = open_db_read(repo)
    terms = expand_terms(args.query)
    ext_filter = {e.strip().lower().lstrip('.') for e in args.ext.split(',') if e.strip()} if args.ext else {'csv', 'xlsx', 'xls', 'dta', 'sav'}
    rows = conn.execute('SELECT * FROM data_files').fetchall()
    prefer_local = not args.all_sources
    scored = []
    for r in rows:
        if (r['ext'] or '').lower().lstrip('.') not in ext_filter:
            continue
        n_l, t_l, c_l = r['name'].lower(), r['topic_path'].lower(), r['columns_preview'].lower()
        score, matched = 0.0, set()
        for kind, t, mult, is_phrase in terms:
            w = 0.0
            if term_match(n_l, t):
                w = max(w, 7.0 * mult)
            if term_match(c_l, t):
                w = max(w, 5.5 * mult)
            if term_match(t_l, t):
                w = max(w, 3.5 * mult)
            if w > 0 and is_phrase:
                w += 2.0
            if w > 0:
                score += w
                if kind != 'alias':
                    matched.add(t)
        if score <= 0:
            continue
        if prefer_local and r['origin_kind'] == 'local_table':
            score += 2.5
        if r['size_bytes'] and r['size_bytes'] < 8192:
            score -= 2.0
        scored.append((score, r, sorted(matched)[:8]))
    conn.close()
    scored.sort(key=lambda x: (-x[0], -(int(x[1]['size_bytes']) if x[1]['size_bytes'] else 0)))
    limit = max(1, min(int(args.limit), 30))
    pan = pan_info(repo)
    items = []
    for score, r, hits in scored[:limit]:
        local_full = (repo / Path(r['rel_path'])).resolve() if r['rel_path'] else None
        on_disk = bool(local_full and local_full.is_file())
        item = {
            'score': round(score, 1), 'name': r['name'], 'ext': r['ext'], 'size_bytes': r['size_bytes'],
            'origin_kind': r['origin_kind'], 'on_local_disk': on_disk,
            'rel_path': r['rel_path'], 'local_path': str(local_full) if on_disk else '',
            'source_archive': r['source_archive'], 'inner_path': r['inner_path'],
            'columns_preview': r['columns_preview'], 'topic_path': r['topic_path'], 'matched': hits,
        }
        if not on_disk:
            item['pan_url'] = pan['url']
            item['pan_code'] = pan['code']
        items.append(item)
    out({'ok': True, 'query': args.query, 'returned': len(items), 'prefer_local': prefer_local, 'items': items, 'pan': pan})


def cmd_search_notes(args):
    repo = get_repo_path(args.repo)
    conn = open_db_read(repo)
    groups = expand_terms(args.query)
    rows = conn.execute('SELECT * FROM notes').fetchall()
    conn.close()
    scored = []
    for r in rows:
        n_l, s_l = r['name'].lower(), r['summary'].lower()
        score = 0.0
        for kind, t, mult, is_phrase in groups:
            if term_match(n_l, t):
                score += (6.0 if kind != 'phrase' else 8.0) * mult
            if term_match(s_l, t):
                score += (3.0 if kind != 'phrase' else 5.0) * mult
        if score > 0:
            full = (repo / Path(r['rel_path'])).resolve()
            scored.append((score, {'name': r['name'], 'rel_path': r['rel_path'], 'summary': r['summary'], 'on_local_disk': full.is_file(), 'local_path': str(full) if full.is_file() else ''}))
    scored.sort(key=lambda x: -x[0])
    items, seen_stems = [], set()
    for _, it in scored:
        if len(items) >= max(1, min(args.limit, 20)):
            break
        stem = os.path.splitext(it['rel_path'])[0]
        if stem in seen_stems:
            continue
        seen_stems.add(stem)
        items.append(it)
    out({'ok': True, 'query': args.query, 'returned': len(items), 'items': items})


# ---------------------------------------------------------------------------
# Data inspection (read-only, streaming/sampled)
# ---------------------------------------------------------------------------

def _col_index_from_ref(ref):
    m = re.match(r'([A-Z]+)', ref or '')
    if not m:
        return None
    n = 0
    for ch in m.group(1):
        n = n * 26 + (ord(ch) - ord('A') + 1)
    return n - 1


def _rows_stats(rows, sample_n, max_col_detail):
    rows = [r for r in rows if any(str(x).strip() != '' for x in r)]
    if not rows:
        return {'empty': True, 'rows_read': 0}
    # header row detection (yearbook banner title on row 0)
    header_idx = 0
    non_empty0 = sum(1 for x in rows[0] if str(x).strip() != '')
    if len(rows) > 1 and non_empty0 <= 2:
        non_empty1 = sum(1 for x in rows[1] if str(x).strip() != '')
        if non_empty1 > non_empty0:
            header_idx = 1
    header_raw = rows[header_idx]
    data_rows = rows[header_idx + 1:]
    width = max([len(header_raw)] + [len(r) for r in data_rows] + [1])
    headers = []
    for j in range(width):
        h = str(header_raw[j]).strip().replace('\n', ' ') if j < len(header_raw) else ''
        headers.append(h if h else f'col_{j+1}')
    col_stats = []
    for j in range(min(width, max_col_detail)):
        vals = []
        miss = 0
        for r in data_rows:
            v = r[j] if j < len(r) else ''
            s = str(v).strip() if v is not None else ''
            if s == '' or s.lower() in ('na', 'nan', 'null', 'none', '--', '—', '…'):
                miss += 1
            else:
                vals.append(s)
        nums = []
        for s in vals:
            try:
                t = s.replace(',', '').replace('%', '')
                nums.append(float(t))
            except ValueError:
                pass
        st = {
            'col': headers[j], 'missing_rate': round(miss / max(1, len(data_rows)), 3),
            'distinct_sample': len(set(vals[:500])),
            'kind': 'numeric' if len(nums) >= max(1, int(len(vals) * 0.8)) and vals else 'text',
        }
        if st['kind'] == 'numeric' and nums:
            st.update({'min': round(min(nums), 4), 'max': round(max(nums), 4), 'mean': round(sum(nums) / len(nums), 4)})
        else:
            st['examples'] = list(dict.fromkeys(vals))[:3]
        col_stats.append(st)
    return {
        'empty': False, 'header_row_index_zero_based': header_idx, 'data_rows_in_sample': len(data_rows),
        'total_columns': width, 'columns_reported': len(col_stats), 'headers_all': headers[:60],
        'columns': col_stats, 'sample_rows': [[str(x)[:60] if x is not None else '' for x in r[:20]] for r in data_rows[:sample_n]],
    }


def _read_csv_rows(path, max_rows):
    raw = open(path, 'rb').read(32768)
    txt = None
    for enc in ('utf-8-sig', 'gb18030', 'utf-8'):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeDecodeError:
            pass
    enc_used = 'utf-8-sig'
    if txt is None:
        enc_used = 'utf-8'
    first_line = (txt or '').splitlines()[0] if (txt or '').splitlines() else ''
    delim = max([',', '\t', ';', '|'], key=lambda d: first_line.count(d))
    if first_line.count(delim) == 0:
        delim = ','
    rows = []
    with open(path, 'r', encoding=enc_used, errors='replace', newline='') as f:
        rdr = csv.reader(f, delimiter=delim)
        for i, r in enumerate(rdr):
            rows.append(r)
            if i >= max_rows + 5:
                break
    return rows, {'encoding': enc_used, 'delimiter': repr(delim)}


def _read_xlsx_rows_stdlib(path, max_rows, sheet_idx=0):
    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    with zipfile.ZipFile(path, 'r') as zf:
        shared = []
        if 'xl/sharedStrings.xml' in zf.namelist():
            with zf.open('xl/sharedStrings.xml') as f:
                for event, elem in ET.iterparse(f, events=('end',)):
                    if elem.tag == ns + 'si':
                        shared.append(''.join(t.text or '' for t in elem.iter(ns + 't')))
                        elem.clear()
                        if len(shared) >= 80000:
                            break
        sheets = sorted(n for n in zf.namelist() if re.match(r'xl/worksheets/sheet\d+\.xml$', n))
        if not sheets:
            raise ValueError('xlsx 内没有 worksheet')
        target = sheets[min(sheet_idx, len(sheets) - 1)]
        rows = []
        with zf.open(target) as f:
            for event, elem in ET.iterparse(f, events=('end',)):
                if elem.tag == ns + 'row':
                    cells = {}
                    for c in elem.findall(ns + 'c'):
                        ci = _col_index_from_ref(c.get('r'))
                        if ci is None:
                            ci = len(cells)
                        t = c.get('t')
                        v = c.find(ns + 'v')
                        val = ''
                        if t == 's' and v is not None and v.text and v.text.isdigit():
                            idx = int(v.text)
                            val = shared[idx] if idx < len(shared) else ''
                        elif t == 'inlineStr':
                            is_el = c.find(ns + 'is')
                            if is_el is not None:
                                val = ''.join(x.text or '' for x in is_el.iter(ns + 't'))
                        elif v is not None and v.text is not None:
                            val = v.text
                        cells[ci] = val
                    if cells:
                        maxc = max(cells)
                        rows.append([cells.get(j, '') for j in range(min(maxc + 1, 200))])
                    elem.clear()
                    if len(rows) >= max_rows + 5:
                        break
        return rows, {'engine': 'stdlib-zipfile', 'sheet': target}


def cmd_inspect_data(args):
    repo = get_repo_path(args.repo) if (args.repo or load_cfg().get('repo_path')) else Path.cwd()
    p = Path(args.path).expanduser()
    if not p.is_absolute():
        cand1 = (Path.cwd() / p).resolve()
        cand2 = (repo / p).resolve()
        p = cand1 if cand1.is_file() else cand2
    else:
        p = p.resolve()
    if not p.is_file():
        out({'ok': False, 'message': f'文件不存在（若数据未下载到本地，请先用 search-data 查出处并按包内路径定点下载）：{p}'}, 2)
    max_rows = max(10, min(int(args.max_rows), 20000))
    sample_n = max(1, min(int(args.sample), 5))
    ext = p.suffix.lower()
    info = {'file_size_bytes': p.stat().st_size}
    rows = None
    def pick_sheet_index(names):
        if int(args.sheet) >= 0:
            return min(int(args.sheet), len(names) - 1)
        for pref in ('data', '数据', 'sheet1', 'sheet 1'):
            for i, nm in enumerate(names):
                if str(nm).strip().lower() == pref:
                    return i
        for i, nm in enumerate(names):
            if str(nm).strip().lower() not in ('info', 'legend', 'notes', 'readme', '说明', '附录'):
                return i
        return 0

    if ext in ('.csv', '.tsv'):
        rows, info['format'] = _read_csv_rows(p, max_rows)
        info['format']['engine'] = 'csv-stream'
    elif ext == '.xlsx':
        try:
            import openpyxl  # type: ignore
            wb = openpyxl.load_workbook(str(p), read_only=True, data_only=True)
            ws = wb.worksheets[pick_sheet_index(wb.sheetnames)]
            rows = []
            for i, r in enumerate(ws.iter_rows(values_only=True)):
                rows.append(list(r[:200]))
                if i >= max_rows + 5:
                    break
            info['format'] = {'engine': 'openpyxl-read-only', 'sheet': ws.title, 'sheets': wb.sheetnames[:20]}
            wb.close()
        except ImportError:
            _snames = []
            try:
                with zipfile.ZipFile(str(p)) as _z:
                    _wbxml = _z.read('xl/workbook.xml').decode('utf-8', errors='replace')
                    _snames = re.findall(r'<sheet[^>]+name="([^"]+)"', _wbxml)
            except Exception:
                _snames = []
            _si = pick_sheet_index(_snames) if _snames else max(0, int(args.sheet))
            rows, info['format'] = _read_xlsx_rows_stdlib(str(p), max_rows, _si)
            info['format']['sheet_name'] = _snames[_si] if _snames and _si < len(_snames) else str(_si)
        except Exception as e:
            out({'ok': False, 'message': f'xlsx 解析失败：{e}'}, 2)
    elif ext == '.xls':
        try:
            import xlrd  # type: ignore
            wb = xlrd.open_workbook(str(p), on_demand=True)
            sh = wb.sheet_by_index(pick_sheet_index(wb.sheet_names()))
            rows = [[sh.cell_value(r, c) for c in range(min(sh.ncols, 200))] for r in range(min(sh.nrows, max_rows + 5))]
            info['format'] = {'engine': 'xlrd', 'sheet': sh.name}
        except ImportError:
            try:
                import pandas as pd  # type: ignore
                df = pd.read_excel(str(p), nrows=max_rows + 5, header=None)
                rows = df.values.tolist()
                info['format'] = {'engine': 'pandas-read-excel'}
            except Exception:
                out({'ok': False, 'xls_unsupported_without_lib': True,
                     'message': '老式 .xls 需要本机已装 xlrd/pandas 才能直接读取（插件不会自动安装）。可先改用 CSV/XLSX 表，或请用户用 Excel/WPS 另存为 csv/xlsx。',
                     'local_path': str(p)}, 3)
    else:
        out({'ok': False, 'message': f'inspect-data 支持 csv/tsv/xlsx/xls，不支持：{ext}'}, 2)
    st = _rows_stats(rows or [], sample_n, 30)
    out({'ok': True, 'path': str(p), 'max_rows_sampled': max_rows, **info, **st})


# ---------------------------------------------------------------------------
# extract-one (explicit confirmation flag required; local archives only)
# ---------------------------------------------------------------------------

def _recover_zip_name(zi):
    if zi.flag_bits & 0x800:
        return norm_slash(zi.filename)
    try:
        raw = zi.filename.encode('cp437')
    except UnicodeEncodeError:
        return norm_slash(zi.filename)
    for enc in ('utf-8', 'gbk'):
        try:
            return norm_slash(raw.decode(enc))
        except UnicodeDecodeError:
            continue
    return norm_slash(raw.decode('gbk', errors='replace'))


def _safe_inner(inner):
    p = inner.replace('\\', '/')
    parts = [x for x in p.split('/') if x not in ('', '.')]
    if any(x == '..' for x in parts) or ':' in p:
        raise ValueError('不安全的包内路径')
    return '/'.join(parts)


def _extract_zip_member(archive, inner, out_dir, max_bytes):
    with zipfile.ZipFile(archive, 'r') as zf:
        matches = []
        for zi in zf.infolist():
            if zi.is_dir():
                continue
            nm = _recover_zip_name(zi)
            if nm == inner or nm.lower() == inner.lower() or nm.lower().endswith('/' + inner.lower()):
                matches.append((zi, nm))
        if not matches:
            # fallback basename unique match
            base = os.path.basename(inner).lower()
            for zi in zf.infolist():
                if not zi.is_dir():
                    nm = _recover_zip_name(zi)
                    if os.path.basename(nm).lower() == base:
                        matches.append((zi, nm))
        if not matches:
            out({'ok': False, 'found_in_archive': False, 'message': '压缩包内未找到该包内路径，请核对 inner_path 或检查是否嵌套压缩包。'}, 2)
        zi, real_inner = matches[0]
        if zi.file_size > max_bytes:
            out({'ok': False, 'too_large': True, 'size_bytes': zi.file_size, 'message': f'文件 {zi.file_size} 字节超过 max-mb 上限，已拒绝抽取。'}, 2)
        target = unique_file(out_dir, os.path.basename(real_inner))
        with zf.open(zi, 'r') as src, open(target, 'wb') as dst:
            shutil.copyfileobj(src, dst)
        return target, real_inner, zi.file_size


def unique_file(out_dir, filename):
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / filename
    if not target.exists():
        return target
    stem, ext = os.path.splitext(filename)
    for i in range(2, 10000):
        c = out_dir / f'{stem}__{i}{ext}'
        if not c.exists():
            return c
    raise RuntimeError('too many filename collisions')


def _extract_with_7z(archive, inner, out_dir, max_bytes):
    seven = find_seven_zip()
    if not seven:
        out({'ok': False, 'seven_zip_missing': True, 'message': '未找到 7z 可执行程序（非 zip 压缩包需要 7z）。可用 config --seven-zip <路径> 指定，或手工解压。'}, 3)
    # list to find exact match & size
    cp = subprocess.run([seven, 'l', '-slt', '-sccUTF-8', archive], capture_output=True, timeout=120)
    txt = (cp.stdout or b'').decode('utf-8', errors='replace')
    entries = []
    cur = {}
    for line in txt.splitlines():
        if line.startswith('Path = '):
            if 'Path' in cur:
                entries.append(cur)
            cur = {'path': line[7:].strip()}
        elif line.startswith('Size = ') and 'path' in cur:
            try:
                cur['size'] = int(line[7:].strip())
            except ValueError:
                pass
        elif line == '' and cur.get('path'):
            entries.append(cur)
            cur = {}
    if cur.get('path'):
        entries.append(cur)
    norm_entries = [(e['path'].replace('\\', '/'), e.get('size', 0)) for e in entries if e.get('path') not in (archive, '')]
    hit = [p for p, s in norm_entries if p == inner or p.lower() == inner.lower()]
    if not hit:
        base = os.path.basename(inner).lower()
        hit = [p for p, s in norm_entries if os.path.basename(p).lower() == base]
    if not hit:
        out({'ok': False, 'found_in_archive': False, 'message': '7z 列表中未匹配到包内路径，请核对 inner_path（可能位于嵌套压缩包内，插件不解嵌套包）。', 'archive': archive}, 2)
    real_inner = hit[0]
    for p, s in norm_entries:
        if p == real_inner and s and s > max_bytes:
            out({'ok': False, 'too_large': True, 'size_bytes': s, 'message': '文件超过 max-mb 上限，拒绝抽取。'}, 2)
    tmpd = Path(tempfile.mkdtemp(prefix='mcm_extract_'))
    try:
        cp2 = subprocess.run([seven, 'e', archive, real_inner, f'-o{tmpd}', '-y', '-bd', '-sccUTF-8'],
                             capture_output=True, timeout=600, stdin=subprocess.DEVNULL)
        if cp2.returncode != 0:
            out({'ok': False, 'message': '7z 解压失败（可能加密或分卷不完整）：' + (cp2.stderr or cp2.stdout)[-400:].decode('utf-8', errors='replace')}, 2)
        # find extracted file by basename
        base = os.path.basename(real_inner)
        cand = tmpd / base
        if not cand.is_file():
            found = list(tmpd.rglob(base))
            cand = found[0] if found else None
        if not cand or not cand.is_file():
            out({'ok': False, 'message': '7z 未产出目标文件（可能文件名编码差异）'}, 2)
        sz = cand.stat().st_size
        if sz > max_bytes:
            out({'ok': False, 'too_large': True, 'message': '抽取后大小超过上限'}, 2)
        target = unique_file(out_dir, base)
        shutil.move(str(cand), str(target))
        return target, real_inner, sz
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)


def cmd_extract_one(args):
    if not args.confirm:
        out({'ok': False, 'requires_confirmation': True,
             'message': '从本地压缩包抽取文件前必须先征得用户明确确认。确认后加 --confirm 重新运行。'}, 2)
    cfg = load_cfg()
    arch = Path(args.archive).expanduser()
    if not arch.is_absolute() and cfg.get('source_root'):
        arch = (Path(cfg['source_root']) / arch).resolve()
    arch = arch.resolve()
    if not arch.is_file():
        out({'ok': False, 'message': f'本地压缩包不存在（队友只有网盘时需先按网盘指引下载该包）：{arch}'}, 2)
    out_dir = Path(args.out_dir).expanduser().resolve()
    max_bytes = int(float(args.max_mb) * 1024 * 1024)
    inner = _safe_inner(args.inner)
    ext = arch.suffix.lower()
    try:
        if ext == '.zip':
            target, real_inner, sz = _extract_zip_member(arch, inner, out_dir, max_bytes)
        elif ext in ('.rar', '.7z') or ext.startswith('.part') and '.rar' in arch.name.lower():
            target, real_inner, sz = _extract_with_7z(arch, inner, out_dir, max_bytes)
        else:
            out({'ok': False, 'message': f'仅支持 .zip/.rar/.7z 主压缩包按需抽取，当前：{arch.name}'}, 2)
    except zipfile.BadZipFile as e:
        out({'ok': False, 'message': f'zip 文件损坏或无法读取：{e}'}, 2)
    out({'ok': True, 'extracted_path': str(target), 'inner_path': real_inner, 'size_bytes': sz,
         'source_archive_file': str(arch), 'note': '仅按需抽取了单个成员，未整包解压。'})


# ---------------------------------------------------------------------------
# Project state & consistency checks
# ---------------------------------------------------------------------------

def cmd_init_project(args):
    pd = Path(args.project_dir).expanduser().resolve()
    for sub in ('data', 'code', 'results', 'figures', 'paper'):
        (pd / sub).mkdir(parents=True, exist_ok=True)
    st_file = pd / 'project_state.json'
    if not st_file.exists() or args.overwrite:
        st = {
            'schema_version': 1, 'topic': args.topic or '', 'problem': args.problem or '',
            'created_at': datetime.datetime.now().isoformat(timespec='seconds'),
            'assumptions': [], 'data_sources': [], 'literature': [], 'models': [], 'ai_usage_log': [],
            'notes': '所有论文数值必须取自 results/metrics.json；引用必须来自 paper/citations.json 且 verified=true。',
        }
        st_file.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding='utf-8')
    mf = pd / 'results' / 'metrics.json'
    if not mf.exists():
        mf.write_text(json.dumps({'models': {}, 'datasets': {}, 'notes': []}, ensure_ascii=False, indent=2), encoding='utf-8')
    cf = pd / 'paper' / 'citations.json'
    if not cf.exists():
        cf.write_text(json.dumps({'references': [], 'ai_usage': []}, ensure_ascii=False, indent=2), encoding='utf-8')
    out({'ok': True, 'project_dir': str(pd), 'project_state': str(st_file), 'metrics_file': str(mf), 'citations_file': str(cf)})


def cmd_record_metric(args):
    pd = Path(args.project_dir).expanduser().resolve()
    mf = pd / 'results' / 'metrics.json'
    mf.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(mf.read_text(encoding='utf-8')) if mf.exists() else {'models': {}}
    try:
        kv = json.loads(args.metrics)
        assert isinstance(kv, dict)
    except Exception:
        out({'ok': False, 'message': '--metrics 必须是 JSON 对象字符串，如 {"rmse": 1.23, "r2": 0.86}'}, 2)
    data.setdefault('models', {})[args.model] = {**data.get('models', {}).get(args.model, {}), **kv,
                                                   'recorded_at': datetime.datetime.now().isoformat(timespec='seconds')}
    mf.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    out({'ok': True, 'model': args.model, 'saved': data['models'][args.model]})


def cmd_check_project(args):
    pd = Path(args.project_dir).expanduser().resolve()
    errors, warnings, stats = [], [], {}
    st_file = pd / 'project_state.json'
    mf_file = pd / 'results' / 'metrics.json'
    cf_file = pd / 'paper' / 'citations.json'
    if not st_file.is_file():
        errors.append('缺少 project_state.json（请先 init-project）')
    if not mf_file.is_file():
        errors.append('缺少 results/metrics.json')
    metrics = {}
    if mf_file.is_file():
        try:
            metrics = json.loads(mf_file.read_text(encoding='utf-8')).get('models', {})
            stats['models_with_metrics'] = len(metrics)
            if not metrics:
                warnings.append('results/metrics.json 中尚无模型指标记录')
        except Exception as e:
            errors.append(f'metrics.json 解析失败: {e}')
    cites = {}
    verified_cites = set()
    if cf_file.is_file():
        try:
            cj = json.loads(cf_file.read_text(encoding='utf-8'))
            for r in cj.get('references', []):
                k = r.get('key')
                if k:
                    cites[k] = r
                    if r.get('verified') is True:
                        verified_cites.add(k)
            if cj.get('references') and not verified_cites:
                warnings.append('citations.json 中的参考文献均未标记 verified=true（请核实作者/题名/出处后再提交）')
            stats['citations_total'] = len(cites)
            stats['citations_verified'] = len(verified_cites)
        except Exception as e:
            errors.append(f'citations.json 解析失败: {e}')
    paper_dir = pd / 'paper'
    drafts = [p for p in paper_dir.rglob('*') if p.is_file() and p.suffix.lower() in ('.tex', '.md')] if paper_dir.is_dir() else []
    ph_hits, missing_figs, unknown_cites = [], [], set()
    for d in drafts:
        txt = d.read_text(encoding='utf-8', errors='replace')
        for ln, line in enumerate(txt.splitlines(), 1):
            if re.search(r'TODO|待核对|待补|TBD|\[待', line, re.I):
                ph_hits.append(f'{d.name}:{ln}')
        for m in re.finditer(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}', txt):
            ref = m.group(1).strip()
            if ref.startswith('http'):
                continue
            cands = [d.parent / ref, pd / ref, pd / 'figures' / ref]
            exts = ['', '.png', '.pdf', '.jpg', '.jpeg', '.eps']
            found = False
            for base_c in cands:
                if base_c.is_file():
                    found = True
                    break
                if not base_c.suffix:
                    for ext in ('.png', '.pdf', '.jpg', '.jpeg', '.eps'):
                        if Path(str(base_c) + ext).is_file():
                            found = True
                            break
            if not found:
                missing_figs.append(f'{d.name}: {ref}')
        for m in re.finditer(r'\\cite\{([^}]+)\}', txt):
            for k in m.group(1).split(','):
                if cites and k.strip() not in cites:
                    unknown_cites.add(k.strip())
    stats['draft_files'] = len(drafts)
    if ph_hits:
        errors.append(f'草稿仍含占位/待核对标记 {len(ph_hits)} 处（示例：{ph_hits[:5]}）')
    if missing_figs:
        errors.append(f'引用了不存在的图表文件：{missing_figs[:8]}')
    if unknown_cites:
        warnings.append(f'引用了 citations.json 中不存在的 key：{sorted(unknown_cites)[:10]}')
    # PDF page check (COMAP 2027: 25-page limit applies to the entire submission)
    pdf_files = [Path(args.pdf)] if args.pdf else sorted(paper_dir.glob('*.pdf')) if paper_dir.is_dir() else []
    pdf_files = [p for p in pdf_files if p.is_file()]
    if pdf_files:
        try:
            import pypdf  # type: ignore
            pages = len(pypdf.PdfReader(str(pdf_files[0])).pages)
            stats['pdf_pages'] = pages
            if pages > 25:
                errors.append(f'PDF 页数为 {pages} 页，超过 2027 MCM/ICM 整份提交 25 页上限（含摘要页、参考文献、附录、代码等）')
        except ImportError:
            warnings.append('检测到 PDF 但未装 pypdf，未能自动统计页数；请人工确认不超过官方 2027 总页数上限（25 页，含全部组成）。')
    out({'ok': len(errors) == 0, 'project_dir': str(pd), 'errors': errors, 'warnings': warnings, 'stats': stats}, 0 if len(errors) == 0 else 1)


def main():
    p = argparse.ArgumentParser(description='mcm-lit local search & modeling data helper (stdlib core, no network downloads)')
    sub = p.add_subparsers(dest='cmd', required=True)

    sp = sub.add_parser('config')
    sp.add_argument('--repo'); sp.add_argument('--source-root', dest='source_root'); sp.add_argument('--seven-zip', dest='seven_zip')
    sp.set_defaults(fn=cmd_config)

    sp = sub.add_parser('build-index')
    sp.add_argument('--repo')
    sp.set_defaults(fn=cmd_build_index)

    sp = sub.add_parser('search-papers')
    sp.add_argument('query', nargs='?', default='')
    sp.add_argument('--query', dest='query_opt')
    sp.add_argument('--type', default=''); sp.add_argument('--year', default='')
    sp.add_argument('--limit', type=int, default=3); sp.add_argument('--repo')
    sp.set_defaults(fn=lambda a: (setattr(a, 'query', a.query_opt or a.query), cmd_search_papers(a))[1])

    sp = sub.add_parser('search-data')
    sp.add_argument('query', nargs='?', default='')
    sp.add_argument('--query', dest='query_opt')
    sp.add_argument('--ext', default=''); sp.add_argument('--limit', type=int, default=8)
    sp.add_argument('--all-sources', action='store_true')
    sp.add_argument('--repo')
    sp.set_defaults(fn=lambda a: (setattr(a, 'query', a.query_opt or a.query), cmd_search_data(a))[1])

    sp = sub.add_parser('search-notes')
    sp.add_argument('query', nargs='?', default='')
    sp.add_argument('--limit', type=int, default=6); sp.add_argument('--repo')
    sp.set_defaults(fn=cmd_search_notes)

    sp = sub.add_parser('inspect-data')
    sp.add_argument('path'); sp.add_argument('--max-rows', type=int, default=3000)
    sp.add_argument('--sample', type=int, default=3); sp.add_argument('--sheet', type=int, default=-1)
    sp.add_argument('--repo')
    sp.set_defaults(fn=cmd_inspect_data)

    sp = sub.add_parser('extract-one')
    sp.add_argument('--archive', required=True); sp.add_argument('--inner', required=True)
    sp.add_argument('--out-dir', required=True); sp.add_argument('--max-mb', type=float, default=200)
    sp.add_argument('--confirm', action='store_true')
    sp.set_defaults(fn=cmd_extract_one)

    sp = sub.add_parser('init-project')
    sp.add_argument('--project-dir', required=True); sp.add_argument('--topic', default='')
    sp.add_argument('--problem', default=''); sp.add_argument('--overwrite', action='store_true')
    sp.set_defaults(fn=cmd_init_project)

    sp = sub.add_parser('record-metric')
    sp.add_argument('--project-dir', required=True); sp.add_argument('--model', required=True)
    sp.add_argument('--metrics', required=True)
    sp.set_defaults(fn=cmd_record_metric)

    sp = sub.add_parser('check-project')
    sp.add_argument('--project-dir', required=True); sp.add_argument('--pdf', default='')
    sp.set_defaults(fn=cmd_check_project)

    args = p.parse_args()
    if hasattr(sys.stdin, 'reconfigure'):
        try:
            sys.stdin.reconfigure(encoding='utf-8')
        except Exception:
            pass
    args.fn(args)


if __name__ == '__main__':
    main()
