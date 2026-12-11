// Private synthetic-only renderer. No job props, source video, transcript, assets, or fonts.
import {bundle} from '@remotion/bundler';
import {renderMedia, selectComposition} from '@remotion/renderer';

const work = process.env.SCRATCH_DIR || '/work/scratch';
const output = process.env.OUTPUT_DIR || '/work/output';

const browserExecutable = '/usr/bin/chromium';
const serveUrl = await bundle({
  entryPoint: '/opt/worker/synthetic.jsx',
  outDir: `${work}/bundle`,
  publicDir: null,
  webpackOverride: (config) => ({...config, cache: false}),
});
const composition = await selectComposition({
  serveUrl, id: 'OfflineSmoke', browserExecutable, logLevel: 'error',
});
if (composition.width !== 1080 || composition.height !== 1920 ||
    composition.fps !== 30 || composition.durationInFrames !== 30) {
  throw new Error('E_RENDER');
}
await renderMedia({
  serveUrl, composition, browserExecutable,
  outputLocation: `${output}/synthetic.mp4`,
  codec: 'h264', pixelFormat: 'yuv420p', crf: 24,
  concurrency: 1, numberOfGifLoops: null, logLevel: 'error',
});
