#!/usr/bin/env python3
"""Mỗi ngày lấy giá unique và tablet từ API economy công khai của poe.ninja (https://poe.ninja/docs/api)
rồi ghi gia-ngay.json cho PoE2 Scout. Chỉ dùng thư viện có sẵn của Python."""
import datetime, json, os, sys, time, urllib.parse, urllib.request

LEAGUE = os.environ.get('LEAGUE') or json.load(open('bang-gia.json', encoding='utf8'))['league']
API = os.environ.get('NINJA', 'https://poe.ninja') + '/poe2/api/economy/stash/current/item/overview'
REPO = os.environ.get('GITHUB_REPOSITORY', 'loychoydz/poe2-scout-data')
UA = f'PoE2Scout-data/1.0 (+https://github.com/{REPO}; one run per day)'
UNIQUES = ['UniqueWeapons', 'UniqueArmours', 'UniqueAccessories', 'UniqueJewels', 'UniqueFlasks', 'UniqueCharms', 'UniqueTablets', 'UniqueSanctumRelics']

def get(kind):
    url = API + '?' + urllib.parse.urlencode({'league': LEAGUE, 'type': kind})
    for wait in (5, 30, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'}), timeout=60) as r:
                return json.load(r)
        except Exception as e:
            print(f'{kind}: {e}', file=sys.stderr)
            if not wait: raise
            time.sleep(wait)

def chaos_per(core):
    """primaryValue tính theo core.primary. Đổi ra chaos và divine."""
    rates = dict(core['rates']); rates[core['primary']] = 1.0
    return rates['chaos'], rates['divine'] if 'divine' in rates else 1.0

def price(v, core):
    c, d = chaos_per(core)
    chaos, div = v * c, v * d
    return (round(div, 2 if div < 10 else 1), 'div') if div >= 0.95 else (round(chaos, 2), 'chaos')

def main():
    unique, tablet = {}, {}
    for k in UNIQUES:
        data = get(k); time.sleep(1.5)
        for x in data.get('lines', []):
            name, base, v = x.get('name'), x.get('baseType'), x.get('primaryValue')
            if not name or not base or not isinstance(v, (int, float)) or v < 0: continue
            g, unit = price(v, data['core'])
            key = (name, base); old = unique.get(key)
            row = {'ten': name, 'base': base, 'gia': g, 'don_vi': unit, 'dang_treo': int(x.get('listingCount') or 0)}
            bad = bool(x.get('corrupted'))
            # Cùng tên cùng base: ưu tiên bản không Corrupted, rồi đến bản rẻ nhất (giá sàn).
            rank = (bad, v)
            if old is None or rank < old[0]: unique[key] = (rank, row)
    data = get('PrecursorTablets')
    for x in data.get('lines', []):
        kind, rarity, v = (x.get('baseType') or '').replace(' Tablet', ''), x.get('variant'), x.get('primaryValue')
        # Dưới 10 món treo thì giá chưa đáng tin.
        if kind and rarity in ('Normal', 'Magic', 'Rare') and isinstance(v, (int, float)) and (x.get('listingCount') or 0) >= 10:
            tablet.setdefault(kind, {})[rarity] = round(v * chaos_per(data['core'])[0], 1)
    rows = [r for _, r in unique.values()]
    if len(rows) < 50 or not tablet: sys.exit(f'Chỉ lấy được {len(rows)} unique, {len(tablet)} tablet: giữ file cũ.')
    rows.sort(key=lambda r: (r['ten'], r['base']))
    t = json.load(open('bang-gia.json', encoding='utf8'))
    vn = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))
    out = {'ngay': vn.strftime('%Y-%m-%d'), 'league': LEAGUE, 'nguon': 'poe.ninja', 'bang_gia': {'ngay': t['ngay'], 'ban': t.get('ban', 0)}, 'unique': rows, 'tablet': tablet}
    with open('gia-ngay.json.tmp', 'w', encoding='utf8') as f: json.dump(out, f, ensure_ascii=False, indent=0)
    os.replace('gia-ngay.json.tmp', 'gia-ngay.json')
    print(f"{out['ngay']}: {len(rows)} unique, {sum(map(len, tablet.values()))} giá tablet")

if __name__ == '__main__': main()
