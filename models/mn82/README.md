# MN82 model

Low-poly model of the MN Model MN82, used for the renders on `/mn82/`. Modelled from scratch, with sizes measured from product photos.

- `mn82.blend`: Blender 5 scene with camera and lights
- `mn82.glb`: the truck in metres, for other programs
- `build.py`: builds everything above. `blender -b --python build.py -- render` also writes `chassis.png` and `truck.png`, and prints where the six pins sit in the uncropped picture
- `web.py`: makes the light version for the live 3D view, `web.glb` and `web.json`. `blender -b --python web.py -- <output folder>`, about 10 seconds
- `webp.py`: turns the PNGs into the page's WebP files, with the two main views and the part pictures cropped close. Pins on the page are worked out from the same crop box

`render` also writes the six part pictures (`part-*.png`, lined up with `chassis.png`) and the square-on `side.png` and `front.png` (8.5 pixels per mm). On an RTX card Cycles uses OptiX for both tracing and denoising. 64 samples look the same as 512 here and take about 14 seconds on an RTX 4070.

## Live 3D view

`viewer/` holds the code for the truck you can turn. The page shows the still picture first and keeps it if 3D can't start.

- `npm install`, then `npm run model -- <web.glb>` packs the model into `public/mn82/truck.glb`
- `npm run build` bundles `viewer.js` into `public/mn82/viewer.js`
- `scene.json`: camera, crop, ground shadow and pins. It must match the still pictures, or the truck jumps when 3D takes over
