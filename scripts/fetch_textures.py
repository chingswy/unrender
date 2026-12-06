#!/usr/bin/env python3
"""Download CC0 PBR textures from Poly Haven into a project (textures only, never models).

    python3 fetch_textures.py <project>/scene/textures.json --out <project>/assets/polyhaven [--check]

textures.json: [{"id": "walnut_veneer", "files": ["walnut_veneer_diff_2k.jpg", "walnut_veneer_rough_2k.jpg"]}, ...]
Browse ids at https://polyhaven.com/textures. File names are matched by URL basename in
https://api.polyhaven.com/files/<id>; downloads are md5-verified and skipped when present.
"""
import argparse, concurrent.futures, hashlib, json, urllib.request
from pathlib import Path

UA = 'unrender-skill/1.0'


def get(url, timeout=600):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=timeout) as r:
        return r.read()


def leaves(tree):
    if isinstance(tree, dict):
        if 'url' in tree and 'md5' in tree:
            yield tree
        for v in tree.values():
            yield from leaves(v)


def fetch(url, md5, dest, check):
    if dest.exists() and hashlib.md5(dest.read_bytes()).hexdigest() == md5:
        return 'ok'
    if check:
        return 'missing'
    data = get(url)
    if hashlib.md5(data).hexdigest() != md5:
        raise RuntimeError(f'md5 mismatch: {url}')
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + '.part'); tmp.write_bytes(data); tmp.replace(dest)
    return 'downloaded'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('spec', type=Path); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--check', action='store_true', help='only report missing files')
    a = p.parse_args()
    jobs = []
    for entry in json.loads(a.spec.read_text()):
        tree = json.loads(get('https://api.polyhaven.com/files/' + entry['id'], 60))
        by_name = {Path(l['url']).name: l for l in leaves(tree)}
        for name in entry['files']:
            if name not in by_name:
                raise SystemExit(f"{entry['id']}: {name} not offered; e.g. {sorted(by_name)[:6]}")
            jobs.append((by_name[name]['url'], by_name[name]['md5'], a.out / entry['id'] / name))
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for job, status in zip(jobs, pool.map(lambda j: fetch(*j, a.check), jobs)):
            print(status, job[2])


if __name__ == '__main__':
    main()
