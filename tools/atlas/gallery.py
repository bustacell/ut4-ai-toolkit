"""Make a portable local index from the rendered atlas folders."""
import json
from html import escape
from pathlib import Path
from PIL import Image

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>UT4 / Map atlas</title>
<style>
*{box-sizing:border-box}body{margin:4vw auto;max-width:1540px;padding:0 4vw;background:#0a0f19;color:#edf3fa;font:16px/1.5 system-ui}
header{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
h1{font-size:clamp(28px,4vw,48px);letter-spacing:-.04em;margin:0 auto 0 0}
span,a{color:#7bdfcf}p,small{color:#aab8ca}small{display:block;margin:4px 0 12px}
input,select{background:#121c2c;color:inherit;padding:12px;border:1px solid #40526a;border-radius:6px;font:inherit}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(370px,100%),1fr));gap:22px}
article{border:1px solid #273449;background:#101928;border-radius:10px;overflow:hidden}
img{display:block;width:100%;aspect-ratio:16/9;object-fit:contain;background:#090e18}
section{padding:18px}strong{font-size:22px}a{text-decoration:none}a:hover{text-decoration:underline;color:white}
nav{display:flex;flex-wrap:wrap;gap:8px 16px;font-size:14px}
</style><header><h1><span>UT4</span> / Map atlas</h1>
<input type="search" id="query" placeholder="Find a map" aria-label="Find a map">
<select id="mode" aria-label="Game mode"><option value="">All modes</option>
<option value="DM-">Deathmatch</option><option value="CTF-">Capture the Flag</option>
<option value="FR-">Flag Run</option></select></header>
<p>Bot navigation surfaces · Teal marks low ground, gold marks high ground. Open a plan to zoom. Level links open SVG files.</p>
<p id="count" aria-live="polite"></p><main>"""
END = """</main><script>
const q=document.querySelector('#query'), mode=document.querySelector('#mode');
function filter(){
 let n=0;
 for(const card of document.querySelectorAll('article')){
  const name=card.dataset.name;
  card.hidden=!name.startsWith(mode.value)||!name.toLowerCase().includes(q.value.toLowerCase());
  if(!card.hidden)n++;
 }
 document.querySelector('#count').textContent=n+' maps';
}
q.oninput=mode.onchange=filter;filter();
</script></html>"""


def gallery(root):
    cards = []
    viewer = Path(__file__).with_name('viewer.html').read_text(encoding='utf8')
    for path in sorted(root.glob('*/*.atlas.json')):
        a = json.loads(path.read_text(encoding='utf8'))
        name = escape(a['map'])
        n = len(a['levels'])
        base = f'{name}/{name}'
        sheet = base + ('_all' if n > 1 else '')
        with Image.open(root/(sheet+'.png')) as im:
            im.thumbnail((840, 480))
            im.convert('RGB').save(path.parent/'preview.jpg',quality=90)
        levels = ''.join(f'<a href="{base}_L{i}.svg">L{i}</a>' for i in range(1,n+1)) if n>1 else ''
        payload = {k:a[k] for k in ('levels','bounds','floors','things')}
        graph_path = path.with_name(name+'.paths.json')
        graph_link = ''
        if graph_path.exists():
            graph = json.loads(graph_path.read_text(encoding='utf8'))
            graph_link = f'<a href="{base}.paths.json">Bot paths</a>'
            centers = a['nav']['points']
            payload['moves'] = [[edge['spec'].removeprefix('UTReachSpec_'),
                                 centers[str(edge['a'])]['loc'], centers[str(edge['b'])]['loc']]
                                for edge in graph['links']
                                if edge['spec'] in ('UTReachSpec_Lift','UTReachSpec_Teleport',
                                                    'UTReachSpec_JumpPad','UTReachSpec_WallDodge')]
        data = json.dumps(payload).replace('<',r'\u003c')
        (path.parent/'view.html').write_text(viewer.replace('__NAME__',name).replace('__DATA__',data),encoding='utf8')
        cards.append(f"""<article data-name="{name}">
<a href="{sheet}.svg"><img src="{name}/preview.jpg" alt="{name} plan" loading="lazy"></a>
<section><strong>{name}</strong><small>{len(a['floors']):,} polygons · {len(a['things'])} markers</small>
<nav><a href="{name}/view.html">Explore 3D</a><a href="{sheet}.png">PNG</a><a href="{sheet}.svg">SVG</a>
<a href="{base}.atlas.json">JSON</a>{graph_link}{levels}</nav></section></article>""")
    (root/'index.html').write_text(PAGE+'\n'.join(cards)+END,encoding='utf8')
    print(len(cards),'maps indexed')


if __name__ == '__main__':
    gallery(Path('output/atlas'))
