"""Turns the renders into the page's WebP files: python webp.py <folder with PNGs> <output folder>. The part, side and front views are read from its renders2 folder"""
import sys
import numpy as np
from PIL import Image

# Close crop of the 3800x2080 render. Page pin positions are worked out from this same box
BOX = (341, 131, 3381, 2031)

for name in ('chassis', 'truck'):
    im = Image.open(f'{sys.argv[1]}/{name}.png').convert('RGBA')
    im = im.convert('RGBa').resize((1920, 1200), Image.LANCZOS, box=BOX).convert('RGBA')
    a = np.array(im).astype(float); h, w = a.shape[:2]; y, x = np.mgrid[0:h, 0:w]
    # Fade the ground shadow so it is gone before the picture ends
    e = np.minimum(np.minimum(x, w - 1 - x) / (w * .14), np.minimum(y, h - 1 - y) / (h * .10)).clip(0, 1); e = e * e * (3 - 2 * e)
    shadow = a[..., :3].max(-1) < 2
    a[..., 3] = np.where(shadow, a[..., 3] * e, a[..., 3]); a[shadow, :3] = 0
    Image.fromarray(a.round().astype('uint8')).save(f'{sys.argv[2]}/{name}-3d.webp', quality=86, alpha_quality=85, method=6)

# Single parts, laid over the chassis picture when live 3D isn't available
for name in ('servo', 'front-axle', 'battery', 'gearbox', 'driveshafts', 'rear-axle'):
    im = Image.open(f'{sys.argv[1]}/renders2/part-{name}.png').convert('RGBA').convert('RGBa').resize((1920, 1200), Image.LANCZOS, box=BOX).convert('RGBA')
    im.save(f'{sys.argv[2]}/part-{name}.webp', quality=84, alpha_quality=85, method=6)
# Square-on views for the measurements, 8.5 pixels per mm
for name, w in (('side', 1600), ('front', 800)):
    im = Image.open(f'{sys.argv[1]}/renders2/{name}.png').convert('RGBA').convert('RGBa').resize((w, 720), Image.LANCZOS).convert('RGBA')
    im.save(f'{sys.argv[2]}/{name}.webp', quality=86, alpha_quality=85, method=6)
