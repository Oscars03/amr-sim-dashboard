/**
 * The map's starting zoom (pxPerMetre) and the robot outline it is based on,
 * checked on the three robots that ship with the app.
 */
import { readFileSync } from 'node:fs';
import { describe, it, expect } from 'vitest';
import { parseURDF, pxPerMetre } from '../utils/robot';

const load = (name) => parseURDF(readFileSync(`simamr_ws/src/amr_2dsim/urdf/${name}.urdf`, 'utf8'));
const MAP = { origin_x: -6, origin_y: -6, width: 12, height: 12 };

describe('starting zoom', () => {
  it.each(['tango', 'rhino', 'mecanum'])('%s is 1/8 of the canvas', (name) => {
    const urdf = load(name);
    expect(urdf.outline.size * pxPerMetre(urdf, true, MAP, 1100, 820)).toBeCloseTo(820 / 8);
  });

  it('fits the whole world while there is no robot on it', () => {
    const scale = pxPerMetre(load('tango'), false, MAP, 1100, 820);
    expect(MAP.width * scale).toBeLessThanOrEqual(820);
    expect(MAP.height * scale).toBeLessThanOrEqual(1100);
  });

  it('has a usable scale before the URDF is loaded', () => {
    expect(pxPerMetre(null, true, MAP, 1100, 820)).toBeGreaterThan(0);
    expect(pxPerMetre(parseURDF('not xml'), true, MAP, 1100, 820)).toBeGreaterThan(0);
  });
});

it('tango: 0.30 m body, four wheels outside it, centred behind base_link', () => {
  const { shapes, outline } = load('tango');
  expect(shapes.filter((s) => s.link.includes('wheel'))).toHaveLength(4);
  expect(outline.size).toBeCloseTo(0.35);
  expect(outline.cx).toBeCloseTo(-0.1);
  expect(outline.cy).toBeCloseTo(0);
  // the sim takes the footprint from the first box; the rest are drawn on it
  const body = shapes.filter((s) => s.link === 'base_link');
  expect(body[0]).toMatchObject({ w: 0.3, d: 0.3, detail: false, hasDetails: true });
  expect(body.slice(1).every((s) => s.detail)).toBe(true);
});
