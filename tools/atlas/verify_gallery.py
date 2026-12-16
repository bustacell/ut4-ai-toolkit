"""Validate generated links, data, and optional JavaScript syntax without a server."""
import json
from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        self.links.extend(value for key,value in attrs if key in ('href','src'))


def verify(root):
    count = 0
    pages = list(root.rglob('*.html'))
    if not (root/'index.html').is_file():
        raise ValueError('Run gallery.py first')
    node = shutil.which('node')
    for page in pages:
        html = page.read_text(encoding='utf8')
        links = Links()
        links.feed(html)
        for link in links.links:
            target = (page.parent/link).resolve()
            if not target.is_relative_to(root.resolve()) or not target.is_file():
                raise ValueError(f'Broken link in {page}: {link}')
            count += 1
        script = html.split('<script>')[1].split('</script>')[0]
        if node:
            subprocess.run([node,'--check'], input=script.encode(),check=True)
        if page.name == 'view.html':
            data = json.loads(script.split('const data=',1)[1].split(';\n',1)[0])
            assert data['floors'] and data['levels']
            for level in data['levels']:
                assert any(level['z0']<=f['z']<level['z1'] for f in data['floors'])
            for kind,start,end in data.get('moves',[]):
                assert kind and len(start)==len(end)==3
    print(len(pages),'pages,',count,'links, JS syntax', 'checked' if node else 'skipped')


if __name__ == '__main__':
    verify(Path('output/atlas'))
