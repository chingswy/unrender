import { Composition, continueRender, delayRender, registerRoot, staticFile } from 'remotion';
import { loadFont } from '@remotion/fonts';
import { Film } from './Film';
import conform from '@build/data/conform.json';
import clock from '@build/data/clock.json';

const font = delayRender('Load Inter');
loadFont({ family: 'Inter', url: staticFile('brand/InterVariable.woff2'), weight: '100 900' }).then(() =>
  continueRender(font),
);
registerRoot(() => (
  <Composition
    id="UnrenderShowcaseV3"
    component={Film}
    width={1920}
    height={1080}
    fps={30}
    durationInFrames={clock.frames + conform.shift}
    defaultProps={{}}
  />
));
