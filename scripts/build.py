"""Generate a static GitHub Pages artifact. The checkout is never modified."""
import csv
from html import escape
from urllib.parse import quote, urlsplit
import json
from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.paper-cache'
OUT = ROOT / '_site'
TOPICS = ('algorithms', 'learning theory', 'miscellaneous')
SIZES = {'full': (1121, 1450), 'thumb': (425, 550)}
LAST = 0.0


def manifest():
    papers = {}
    with (ROOT / 'papers.csv').open(encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f)
        if next(reader, None) != ['arxiv_id', 'topic']:
            raise ValueError('Keep arxiv_id,topic on line 1 of papers.csv')
        for row in reader:
            if not any(field.strip() for field in row):
                continue
            where = f'papers.csv line {reader.line_num}'
            if len(row) != 2:
                raise ValueError(f'{where}: expected arXiv ID, topic')
            key, topic = (field.strip().lower() for field in row)
            key = key.removeprefix('arxiv:').strip()
            if not re.fullmatch(r'[0-9]{2}(?:0[1-9]|1[0-2])\.[0-9]{4,5}(?:v[1-9][0-9]*)?', key):
                raise ValueError(f'{where}: invalid ID. Example: 2607.02444')
            if topic not in TOPICS:
                raise ValueError(f'{where}: choose one of {TOPICS}')
            base = key.split('v')[0]
            if base in papers:
                raise ValueError(f'{where}: duplicate paper {base}')
            papers[base] = (key, topic)
    if not papers:
        raise ValueError('No papers found. Check papers.csv')
    return sorted(papers.values(), reverse=True)


def publication_links():
    result = {}
    with (ROOT / 'publications.csv').open(encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f)
        if next(reader, None) != ['arxiv_id', 'venue', 'url']:
            raise ValueError('Keep arxiv_id,venue,url on line 1 of publications.csv')
        for row in reader:
            if not any(field.strip() for field in row):
                continue
            where = f'publications.csv line {reader.line_num}'
            if len(row) != 3:
                raise ValueError(f'{where}: expected arXiv ID, venue, URL')
            key, venue, url = (value.strip() for value in row)
            if not re.fullmatch(r'[0-9]{4}\.[0-9]{4,5}',key) or key in result:
                raise ValueError(f'{where}: invalid or duplicate arXiv ID')
            if urlsplit(url).scheme != 'https' or not urlsplit(url).hostname:
                raise ValueError(f'{where}: use an HTTPS publisher URL')
            result[key] = [venue, url]
    return result


class Abstract(HTMLParser):
    doi = ''
    title = ''
    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == 'meta' and fields.get('name') == 'citation_doi':
            value = (fields.get('content') or '').strip()
            if re.fullmatch(r'10\.[0-9]{4,9}/[^\s]+',value) and not value.startswith('10.48550/'):
                self.doi = value
        if tag == 'meta' and fields.get('name') == 'citation_title':
            self.title = ' '.join((fields.get('content') or '').split())


def fetch(path, limit):
    global LAST
    url = 'https://arxiv.org/' + path
    for attempt in range(4):
        time.sleep(max(0, LAST + 3.2 - time.monotonic()))
        try:
            req = Request(url, headers={'User-Agent': 'SchatzkiPaperWall/1.0 (+https://github.com/LSchatzki)'})
            with urlopen(req, timeout=75) as response:
                data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError(f'{url} exceeds the download limit')
            return data
        except (URLError, TimeoutError) as error:
            if isinstance(error, HTTPError) and error.code not in (408, 429, 500, 502, 503, 504):
                raise RuntimeError(f'Check {url}: {error}') from error
            if attempt == 3:
                raise RuntimeError(f'Could not load {url}. Retry the workflow later.') from error
            delay = error.headers.get('Retry-After', '') if isinstance(error, HTTPError) else ''
            time.sleep(max(5 * 2**attempt, int(delay) if delay.isdecimal() else 0))
        finally:
            LAST = time.monotonic()


def download(key, folder):
    print(f'Fetching {key} from arXiv', flush=True)
    meta = Abstract()
    meta.feed(fetch('abs/' + key, 5_000_000).decode('utf-8'))
    if not meta.title:
        raise ValueError(f'No citation title at https://arxiv.org/abs/{key}')
    with TemporaryDirectory() as temp:
        pdf = Path(temp) / 'paper.pdf'
        data = fetch('pdf/' + key, 120_000_000)
        if not data.startswith(b'%PDF-'):
            raise ValueError(f'arXiv did not return a PDF for {key}')
        pdf.write_bytes(data)
        subprocess.run(['pdftoppm', '-f', '1', '-l', '1', '-singlefile',
                        '-scale-to', '1700', str(pdf), str(pdf.with_suffix(''))],
                       timeout=90, check=True)
        folder.mkdir(parents=True, exist_ok=True)
        with Image.open(pdf.with_suffix('.ppm')) as page:
            for kind, size in SIZES.items():
                image = ImageOps.pad(page.convert('RGB'), size, Image.Resampling.LANCZOS, color='white')
                image.save(folder / (kind + '.jpg'), quality=90, optimize=True)
        (folder / 'doi.txt').write_text(meta.doi, encoding='utf-8')
        (folder / 'title.txt').write_text(meta.title, encoding='utf-8')


def js(value):
    # Never allow an arXiv title to close the surrounding HTML script element.
    return json.dumps(value, ensure_ascii=True).replace('<', r'\u003c')


def build_notes():
    source = ROOT / 'notes'
    target = OUT / 'notes'
    (target / 'files').mkdir(parents=True)
    shutil.copy2(source / 'kalam.woff2', target / 'kalam.woff2')
    links = []
    allowed = {'.pdf', '.docx', '.pptx', '.xlsx', '.odt', '.txt', '.md', '.tex',
               '.ipynb', '.png', '.jpg', '.jpeg'}
    for path in (source / 'files').glob('*'):
        if path.name.startswith(('.', '~$')) or path.name.lower() == 'readme.md':
            continue
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in allowed:
            print(f'Ignoring unsupported note: {path.name}')
            continue
        shutil.copy2(path, target / 'files' / path.name)
        links.append((path.stem.replace('_', ' '), 'files/' + quote(path.name, safe='')))
    with (ROOT / 'notes.csv').open(encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f)
        if next(reader, None) != ['title', 'url']:
            raise ValueError('Keep title,url on line 1 of notes.csv')
        for row in reader:
            if not any(field.strip() for field in row):
                continue
            if len(row) != 2:
                raise ValueError(f'notes.csv line {reader.line_num}: expected title,URL')
            title, url = (field.strip() for field in row)
            parsed = urlsplit(url)
            if not title or parsed.scheme != 'https' or not parsed.hostname:
                raise ValueError(f'notes.csv line {reader.line_num}: use a title and an HTTPS URL')
            links.append((title, url))
    links.sort(key=lambda pair: (pair[0].casefold(), pair[1]))
    items = chr(10).join(
        f'<li><a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(title)}</a></li>'
        for title, url in links)
    template = (source / 'index.html').read_text(encoding='utf-8')
    if template.count('<!-- NOTE LINKS -->') != 1:
        raise ValueError('Missing note insertion point in notes/index.html')
    (target / 'index.html').write_text(template.replace('<!-- NOTE LINKS -->', items), encoding='utf-8')
    print(f'Listed {len(links)} notes')


def build():
    entries = manifest()
    publications = publication_links()
    wall = ROOT / 'wall'
    html = (wall / 'index.html').read_text(encoding='utf-8')
    bundled = dict(json.JSONDecoder().raw_decode(html.split('const papers=', 1)[1].lstrip())[0])
    if OUT.exists():
        shutil.rmtree(OUT)
    dest = OUT / 'wall'
    (dest / 'thumbs').mkdir(parents=True)
    for item in ['index.html', 'app.js', 'transitions.css', 'louis.jpg',
                 'wall/fonts', 'wall/pushpin.svg', 'wall/cork.webp', 'wall/kalam.ttf', 'wall/Kalam-OFL.txt']:
        src = ROOT / item
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, OUT / item)
    build_notes()
    rows = []
    groups = {topic: [] for topic in TOPICS}
    for key, topic in entries:
        filename = key + '.jpg'
        if key in bundled:
            title = bundled[key]
            full, thumb = wall / filename, wall / 'thumbs' / filename
        else:
            folder = CACHE / key
            full, thumb = folder / 'full.jpg', folder / 'thumb.jpg'
            label = folder / 'title.txt'
            if not all(p.is_file() for p in (full, thumb, label)):
                download(key, folder)
            title = label.read_text(encoding='utf-8').strip()
            doi_path = folder / 'doi.txt'
            if doi_path.is_file():
                doi = doi_path.read_text(encoding='utf-8').strip()
                if doi:
                    publications.setdefault(key.split('v')[0], ['', 'https://doi.org/' + quote(doi, safe='/')])
        shutil.copyfile(full, dest / filename)
        shutil.copyfile(thumb, dest / 'thumbs' / filename)
        rows.append([key, title])
        groups[topic].append(key)
    start, end = '// BEGIN PUBLICATIONS', '// END PUBLICATIONS'
    before, rest = html.split(start)
    _, after = rest.split(end)
    html = before + start + '\nconst publications=' + js(publications) + ';\n' + end + after
    updates = {
        'PAPER': 'const papers=' + js(rows) + ';',
        'TOPIC': 'const algorithms=new Set(' + js(groups['algorithms']) + ');\n'
                 'const misc=new Set(' + js(groups['miscellaneous']) + ');'
    }
    for kind, code in updates.items():
        start, end = f'// BEGIN {kind} DATA', f'// END {kind} DATA'
        before, rest = html.split(start)
        _, after = rest.split(end)
        html = before + start + '\n' + code + '\n' + end + after
    (dest / 'index.html').write_text(html, encoding='utf-8')
    print(f'Built {len(rows)} papers in {OUT}')


if __name__ == '__main__':
    build()
