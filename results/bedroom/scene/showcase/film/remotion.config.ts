import path from 'node:path';
import {Config} from '@remotion/cli/config';

// Run from this folder. prepare.py writes the generated tracks and staged media outside the source tree.
const build = path.resolve(process.env.SHOWCASE_BUILD ?? path.join(process.cwd(), '../../../../../build/bedroom-showcase'));

Config.setRspack(true);
Config.setDefaultPremountInSeconds(2);
Config.setPublicDir(path.join(build, 'public'));
Config.overrideBundlerConfig((config) => ({
  ...config,
  resolve: {...config.resolve, alias: {...(config.resolve?.alias as object), '@build': build}},
}));
