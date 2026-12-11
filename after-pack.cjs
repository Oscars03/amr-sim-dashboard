// after-pack.cjs — electron-builder afterPack hook (package.json build.afterPack).
//
// colcon writes the build machine's install path into its plain-sh scripts
// (setup.sh, local_setup.sh, share/*/package.sh) as the fallback for when
// COLCON_CURRENT_PREFIX is unset, because sh, unlike bash, can't find its own
// path. Shipped as is, that names the build machine's home folder on every
// user's disk. The bash scripts the app sources set COLCON_CURRENT_PREFIX and
// never read it, so point the fallback at where the .deb puts the workspace
// (`. setup.sh` then works there) and fail the build if the build path is left
// anywhere in the bundle.
const fs = require('fs');
const path = require('path');

exports.default = async function afterPack({ appOutDir, packager }) {
  const ws = path.join(appOutDir, 'resources', 'app', 'simamr_ws', 'install');
  const buildPrefix = path.join(__dirname, 'simamr_ws', 'install');
  const debPrefix = `/opt/${packager.appInfo.sanitizedProductName}/resources/app/simamr_ws/install`;

  const files = fs.readdirSync(ws, { recursive: true })
    .map(f => path.join(ws, f))
    .filter(f => fs.lstatSync(f).isFile());

  for (const f of files.filter(f => f.endsWith('.sh'))) {
    const src = fs.readFileSync(f, 'utf8');
    const out = src.replace(/^(_colcon_\w+_COLCON_CURRENT_PREFIX=)"?\/[^"\n]*"?$/gm, `$1"${debPrefix}"`);
    if (out !== src) fs.writeFileSync(f, out);
  }

  const left = files.filter(f => fs.readFileSync(f).includes(buildPrefix));
  if (left.length) {
    throw new Error(`build path ${buildPrefix} is still in the bundled workspace:\n  ${left.join('\n  ')}`);
  }
};
