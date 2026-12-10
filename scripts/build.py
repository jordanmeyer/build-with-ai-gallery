"""Build the static course project gallery under dist/."""
import argparse
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
from string import Template
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def read_json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        raise ValueError(f'{os.path.relpath(path)}: not valid JSON ({error})') from None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inside(path, root):
    return path.resolve().is_relative_to(root.resolve())


def text(value):
    return isinstance(value, str) and value.strip()


def load_apps(root):
    """Curated browser apps are independent of installable plugin manifests."""
    apps = read_json(root / 'site/apps.json')
    require(isinstance(apps, list) and apps, 'site/apps.json: add at least one app')
    ids = set()
    for app in apps:
        require(all(text(app.get(k)) for k in ('id', 'name', 'description', 'category', 'libraries', 'url',
                                              'repository', 'preview', 'previewAlt', 'data')),
                'site/apps.json: incomplete app listing')
        require(re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', app['id']) and app['id'] not in ids,
                'site/apps.json: app IDs must be unique lowercase slugs')
        ids.add(app['id'])
        for key in ('url', 'repository', 'buildStory'):
            if key not in app:
                continue
            require(text(app[key]), f'site/apps.json: {key} must be a URL')
            url = urlsplit(app[key])
            require(url.scheme == 'https' and url.netloc and not url.username and not url.password,
                    f'site/apps.json: {key} must be an absolute HTTPS URL without credentials')
            if key == 'repository':
                require(url.netloc == 'github.com' and re.fullmatch(r'/[\w.-]+/[\w.-]+/?', url.path)
                        and not url.query and not url.fragment, 'site/apps.json: repository must identify a GitHub repository')
        preview = root / app['preview']
        require(inside(preview, root / 'site/assets/previews')
                and preview.is_file() and preview.suffix in ('.png', '.jpg'),
                'site/apps.json: preview must be an image inside site/assets/previews')
    return apps


def app_preview(app, base, root):
    version = hashlib.sha256((root / app['preview']).read_bytes()).hexdigest()[:8]
    return f'{base}{Path(app["preview"]).relative_to("site").as_posix()}?v={version}'


def app_card(app, base, root):
    words = ' '.join(app[k] for k in ('name', 'description', 'category', 'libraries', 'data')).lower()
    preview = app_preview(app, base, root)
    story = (f'<a class="text-link" href="{escape(app["buildStory"])}" aria-label="How it was built: {escape(app["name"])}">How it was built</a>'
             if 'buildStory' in app else '')
    return f'''<article class="card app-card" data-category="{escape(app['category'])}" data-search="{escape(words)}">
          <a class="card-shot" href="{escape(app['url'])}" tabindex="-1" aria-hidden="true"><img src="{preview}" alt="{escape(app['previewAlt'])}" loading="lazy" width="720" height="450"></a>
          <div class="card-body">
            <p class="label">{escape(app['category'])}</p>
            <h3>{escape(app['name'])}</h3>
            <p class="summary">{escape(app['description'])}</p>
            <p class="card-actions"><a class="button small" href="{escape(app['url'])}" aria-label="Open {escape(app['name'])}">Open app</a>
            <a class="text-link" href="{escape(app['repository'])}" aria-label="{escape(app['name'])} on GitHub">GitHub</a>
            {story}</p>
          </div>
        </article>'''


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids, self.urls = [], []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.ids += [attrs['id']] if 'id' in attrs else []
        self.urls += [attrs[k] for k in ('href', 'src') if k in attrs]


def validate(dist, base, files):
    """Every local link, asset and anchor in the generated pages must resolve under the project base path."""
    pages = {f: Page(f.read_text(encoding='utf-8')) for f in files if f.suffix == '.html'}
    for file in files:
        page = pages.get(file)
        urls = page.urls if page else re.findall(r'url\([\'"]?([^)\'"]+)', file.read_text(encoding='utf-8'))
        require(not page or len(page.ids) == len(set(page.ids)), f'{file}: duplicate id')
        for value in urls:
            url = urlsplit(value)
            if url.scheme or url.netloc:
                require(url.scheme == 'https', f'{file}: non-HTTPS link {value}')
                continue
            if url.path.startswith('/'):
                require(url.path.startswith(base), f'{file}: {value} is outside {base}')
                target = dist / unquote(url.path[len(base):])
            else:
                target = file.parent / unquote(url.path) if url.path else file
            target = target / 'index.html' if target.is_dir() else target
            require(inside(target, dist) and target.exists(), f'{file}: broken link {value}')
            if url.fragment:
                require(target in pages and unquote(url.fragment) in pages[target].ids, f'{file}: broken anchor {value}')


def build(base=None):
    source = ROOT / 'site'
    config = read_json(source / 'config.json')
    base = base or urlsplit(config['url']).path
    require(re.fullmatch(r'/(?:[\w.-]+/)*', base) and '..' not in base.split('/'), 'Invalid project base path')
    apps = load_apps(ROOT)
    dist = ROOT / 'dist'
    if dist.exists():
        shutil.rmtree(dist)
    shutil.copytree(source / 'assets', dist / 'assets')
    shared = {k: escape(config[k]) for k in ('name', 'repo', 'description')} | {'base': base}
    for name, key in [('style.css', 'css'), ('main.js', 'js')]:
        shutil.copy2(source / name, dist / name)
        shared[key] = hashlib.sha256((source / name).read_bytes()).hexdigest()[:8]

    layout = Template((source / 'layout.html').read_text())
    shared['featured'] = ''.join(f'<a href="{escape(a["url"])}">{escape(a["name"])}</a>' for a in apps[:2])
    def page(route, template, title, **values):
        target = dist / route / 'index.html'
        target.parent.mkdir(exist_ok=True)
        content = Template((source / template).read_text()).substitute(shared, **values)
        target.write_text(layout.substitute(shared, title=escape(title), content=content, url=config['url'] + route))
        return target

    first = apps[0]
    demo = f'<a href="{escape(first["url"])}"><img src="{app_preview(first, base, ROOT)}" alt="{escape(first["previewAlt"])}" width="720"></a>'
    home = page('', 'home.html', f"Project gallery · {config['name']}", count=len(apps), demo=demo,
                cards='\n'.join(app_card(a, base, ROOT) for a in apps[:2]))
    categories = sorted({a['category'] for a in apps})
    chips = [('', 'All', len(apps))] + [(c, c, sum(a['category'] == c for a in apps)) for c in categories]
    directory = page('apps/', 'apps.html', f"Apps · {config['name']}", count=f'{len(apps)} apps',
                     chips=''.join(f'<button type="button" data-category="{escape(c)}" aria-pressed="{str(not c).lower()}">{escape(label)} <span>{n}</span></button>' for c, label, n in chips),
                     cards='\n'.join(app_card(a, base, ROOT) for a in apps))
    validate(dist, base, [home, directory, dist / 'style.css'])
    print(f'Built {len(apps)} projects at {base}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', help='project path, defaults to the path in site/config.json')
    build(parser.parse_args().base)
