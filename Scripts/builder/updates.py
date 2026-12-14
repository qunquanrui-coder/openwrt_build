"""Compare selected package sources with the last published 7299 firmware."""
from datetime import date, datetime, timedelta, timezone
import json
import re

from .common import ROOT, SHA, fingerprint
from .plugins import plugin_versions
from .sources import request

# Date arithmetic across month/year boundaries; */3 on day-of-month resets monthly.
def due(day):
    start = date(2026, 12, 17)
    return day >= start and (day - start).days % 3 == 0


PLUGINS = {
    'maofan': ['packages/' + n for n in ('luci-theme-maofan', 'luci-app-maofan', 'maofan-data', 'maofan-stun')],
    'passwall': ['luci-app-passwall'],
    'luci-app-adguardhome': ['Makefile', 'po', 'root'],
    'easytier': ['easytier', 'luci-app-easytier'],
}
FEEDS = {
    'packages': ['net/' + n for n in ('adguardhome', 'chinadns-ng', 'ddns-scripts', 'geoview', 'smartdns')],
    'luci': ['applications/luci-app-' + n for n in ('cpufreq', 'ddns', 'firewall', 'package-manager', 'ttyd', 'upnp')]
            + ['modules/luci-' + n for n in ('base', 'mod-status', 'mod-system', 'mod-network')],
}


def digest(repo, sha, paths):
    slug = repo.removesuffix('.git').removeprefix('https://github.com/')
    if not re.fullmatch(r'[\w.-]+/[\w.-]+', slug) or not SHA.fullmatch(sha):
        raise ValueError('Invalid plugin source')
    tree = json.loads(request(f'https://api.github.com/repos/{slug}/git/trees/{sha}?recursive=1'))
    files = {item['path']: item['sha'] for item in tree['tree'] if item['path'] in paths}
    if tree['truncated'] or set(files) != set(paths):
        raise ValueError(f'Review changed plugin paths for {slug}: {set(paths) - files.keys()}')
    return fingerprint(files)


def lock_updates(lock, resolved):
    commits = plugin_versions(lock, PLUGINS, resolved)['commits']
    feeds = {item['name']: item for item in lock['source']['feeds']}
    data = {}
    for name, paths in PLUGINS.items():
        pkg = lock['packages'][name]
        pkg['commit'] = commits[name]
        data[name] = digest(pkg['repository'], pkg['commit'], paths)
    for name, paths in FEEDS.items():
        data[name] = digest(feeds[name]['repository'], feeds[name]['commit'], paths)
    data['sing-box'] = lock['stable_cores']['sing-box']['sha256']
    data['openclash'] = lock['openclash']['sha256']
    return data


def changes(current, releases):
    old = json.loads((ROOT / 'Config/7299-initial-plugins.json').read_text())
    for release in releases:
        match = re.search(r'<!-- 7299-plugins:(\{[^\r\n]*\}) -->', release.get('body') or '')
        if match:
            old = json.loads(match[1])
            break
    if set(old) != set(current) or not all(re.fullmatch('[a-f0-9]{64}', v) for v in old.values()):
        raise ValueError('Invalid plugin release baseline')
    return sorted(name for name in current if current[name] != old[name])


if __name__ == '__main__':
    print('yes' if due(datetime.now(timezone(timedelta(hours=8))).date()) else 'no')
