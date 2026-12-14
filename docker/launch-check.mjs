// Launches the sim the way the app does (map-server.cjs) on a computer where
// something is wrong, and checks that the robot still comes up or that the app
// is told why not. Each case here once left the app on "Waiting Robot…" for ever.
//
//   node docker/launch-check.mjs     (needs ROS 2, rosbridge, a built simamr_ws,
//                                     and ports 3001 and 9090 free)
import { spawn, execSync } from 'node:child_process';
import { createServer } from 'node:net';
import { chmodSync, mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';

const root = path.join(import.meta.dirname, '..');
const distro = process.env.ROS_DISTRO || 'jazzy';
const tmp = mkdtempSync(path.join(tmpdir(), 'launch-check-'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const status = () => fetch('http://127.0.0.1:3001/status').then((r) => r.json());

async function until(check, seconds) {
  for (const end = Date.now() + seconds * 1000; Date.now() < end; await sleep(300)) {
    const value = await Promise.resolve().then(check).catch(() => null);
    if (value) return value;
  }
  return null;
}

// One /odom message over rosbridge, which is what the app waits for.
const odomOverBridge = () => new Promise((resolve) => {
  const ws = new WebSocket('ws://127.0.0.1:9090');
  const done = (ok) => { clearTimeout(timer); ws.close(); resolve(ok); };
  const timer = setTimeout(() => done(false), 5000);
  // No close() here: on Node 22 that fires this same event again, without end.
  ws.onerror = () => { clearTimeout(timer); resolve(false); };
  ws.onmessage = () => done(true);
  ws.onopen = () => ws.send(JSON.stringify({ op: 'subscribe', topic: '/odom', type: 'nav_msgs/msg/Odometry' }));
});

const failedWith = (text) => async () => {
  const s = await status();
  return s.status === 'error' && s.error?.includes(text);
};

let failures = 0;
async function check(name, env, test) {
  const server = spawn(process.execPath, [path.join(root, 'map-server.cjs')], {
    env: { ...process.env, HOME: tmp, ...env }, stdio: ['ignore', 'pipe', 'pipe'],
  });
  let log = '';
  server.stdout.on('data', (d) => { log += d; });
  server.stderr.on('data', (d) => { log += d; });
  await until(status, 20);
  await fetch('http://127.0.0.1:3001/switch', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ robot: 'tango.urdf', world: 'room.json' }),
  }).catch(() => {});
  const ok = await test();
  console.log(`${ok ? '✅' : '❌'} ${name}`);
  if (!ok) {
    failures += 1;
    console.log(JSON.stringify(await status().catch(String)), '\n', log.split('\n').slice(-40).join('\n'));
  }
  server.kill('SIGTERM');
  await new Promise((r) => server.once('exit', r));
  await sleep(1000);
}

// Python packages from `pip install --user` that break the ROS ones.
const pyVersion = execSync('/usr/bin/python3 -c "import sys; print(\'%d.%d\' % sys.version_info[:2])"', { encoding: 'utf8' }).trim();
const badHome = path.join(tmp, 'pip-user');
for (const pkg of ['numpy', 'bson']) {
  const dir = path.join(badHome, `.local/lib/python${pyVersion}/site-packages`, pkg);
  mkdirSync(dir, { recursive: true });
  writeFileSync(path.join(dir, '__init__.py'), `raise ImportError("wrong ${pkg} from pip")\n`);
}
// A python3 without the ROS packages, first in PATH: what conda or a venv does.
const badBin = path.join(tmp, 'conda');
mkdirSync(badBin);
writeFileSync(path.join(badBin, 'python3'), '#!/bin/sh\necho "this python3 has no ROS packages" >&2\nexit 1\n');
chmodSync(path.join(badBin, 'python3'), 0o755);

const robotUp = () => until(odomOverBridge, 60);

await check('the robot comes up, and a terminal with default settings sees /odom', {}, async () => {
  if (!(await robotUp())) return false;
  const { ROS_AUTOMATIC_DISCOVERY_RANGE: _, ...env } = process.env;
  execSync(`bash -c "source /opt/ros/${distro}/setup.bash && python3 '${path.join(root, 'docker/topic_probe.py')}' --timeout 20 /odom"`, { env, stdio: 'inherit' });
  return true;
});
await check('wrong numpy and bson in ~/.local: the robot still comes up', { HOME: badHome }, robotUp);
await check('conda or venv python3 first in PATH: the robot still comes up', { PATH: `${badBin}:${process.env.PATH}` }, robotUp);
await check('RMW_IMPLEMENTATION is not installed: the robot still comes up', { RMW_IMPLEMENTATION: 'rmw_missing_cpp' }, robotUp);
await check('ROS_DOMAIN_ID is too high: the app gets the error', { ROS_DOMAIN_ID: '300' }, () => until(failedWith('ROS_DOMAIN_ID'), 20));
await check('the sim dies: the app gets the error', {}, async () => {
  if (!(await robotUp())) return false;
  execSync("pkill -KILL -f '[l]ib/amr_2dsim/amr_sim_node'");
  return until(failedWith('amr_sim_node'), 20);
});
const other = createServer().listen(9090, '127.0.0.1');
await check('port 9090 is taken: the app gets the error', {}, () => until(failedWith('Port 9090'), 20));
other.close();

process.exit(failures ? 1 : 0);
