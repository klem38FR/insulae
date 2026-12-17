# Assemble les rendus de blender/renders en une planche sprites.webp + la table SPR du jeu.
# Usage : python blender/pack_sprites.py   (nécessite Pillow)
# Ensuite, remplacez la ligne « const SPR=... » de index.html par le contenu de blender/sprites.json.
import json
import os
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REN = os.path.join(HERE, 'renders')
K = 0.75          # réduction : 80 px/unité au rendu -> 60 px/unité dans la planche
W = 1024          # largeur de la planche

meta = json.load(open(os.path.join(REN, 'meta.json')))
ax0, ay0 = meta['anchor']
items = []
for n in meta['names']:
    im = Image.open(os.path.join(REN, n + '.png')).convert('RGBA')
    bb = im.getchannel('A').point(lambda a: 255 if a > 6 else 0).getbbox()
    c = im.crop(bb)
    c = c.resize((max(1, round(c.width * K)), max(1, round(c.height * K))), Image.LANCZOS)
    items.append((n, c, (ax0 - bb[0]) * K, (ay0 - bb[1]) * K))
items.sort(key=lambda t: -t[1].height)

x = y = rowh = 0
pos = {}
for n, c, ax, ay in items:
    if x + c.width > W:
        x, y, rowh = 0, y + rowh + 2, 0
    pos[n] = (x, y)
    x += c.width + 2
    rowh = max(rowh, c.height)
H = y + rowh

atlas = Image.new('RGBA', (W, H), (0, 0, 0, 0))
frames = {}
for n, c, ax, ay in items:
    px, py = pos[n]
    atlas.alpha_composite(c, (px, py))
    frames[n] = [px, py, c.width, c.height, round(ax, 1), round(ay, 1)]

root = os.path.dirname(HERE)
atlas.save(os.path.join(root, 'sprites.webp'), 'WEBP', quality=90, method=6)
json.dump({'ppu': meta['ppu'] * K, 'w': W, 'h': H, 'f': frames},
          open(os.path.join(HERE, 'sprites.json'), 'w'), separators=(',', ':'))
print('sprites.webp', W, 'x', H, '-', len(frames), 'sprites')
