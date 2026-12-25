// Turns a grouped GLB into the small file the page loads: node model.mjs <in.glb>
import fs from 'node:fs';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, flatten, join, weld, prune, meshopt, transformMesh } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';

const OUT = '../../../public/mn82/truck.glb';
export const NAMES = ['body', 'frame', 'servo', 'front-axle', 'battery', 'gearbox', 'driveshafts', 'rear-axle', 'wheels'];
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const doc = await io.read(process.argv[2]), root = doc.getRoot(), found = new Set(root.listNodes().map(n => n.getName()));
const missing = NAMES.filter(n => !found.has(n) && !(n === 'wheels' && found.has('wheel-fl')));
if (missing.length) throw Error('The model has no ' + missing.join(', '));
await doc.transform(dedup(), weld(), prune({ keepAttributes: false }), meshopt({ encoder: MeshoptEncoder, level: 'high', quantizePosition: 14, quantizeNormal: 10 }));
await io.write(OUT, doc);
let tris = 0, calls = 0;
root.listNodes().forEach(n => n.getMesh()?.listPrimitives().forEach(p => { calls++; tris += p.getIndices().getCount() / 3; }));
console.log(`${fs.statSync(OUT).size >> 10} KB, ${tris} triangles, ${calls} draw calls`);
