// A 3DGS .ply into .spz with Spark's own encoder, the one whose reader the page uses: office.py splat runs it.
// node simulation/browser/spz.mjs <in.ply> <out.spz> <degree of the harmonics kept>
// Needs docs/node_modules (npm ci in docs/, as for the docs build).
import { readFileSync, writeFileSync } from 'node:fs';

const spark = new URL('../../docs/node_modules/@sparkjsdev/spark/dist/spark.module.js', import.meta.url);
const { transcodeSpz } = await import(spark.href).catch(() => {
  console.error('spz.mjs: Spark is not in docs/node_modules: run npm ci in docs/');
  process.exit(1);
});
const [, , input, output, degree] = process.argv;
const { fileBytes } = await transcodeSpz({
  inputs: [{ fileBytes: new Uint8Array(readFileSync(input)), fileType: 'ply', pathOrUrl: input }],
  maxSh: Number(degree),
});
writeFileSync(output, fileBytes);
