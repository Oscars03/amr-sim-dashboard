import { describe, it, expect } from 'vitest';
import { viewShift } from '../utils/slidePanel';

describe('viewShift', () => {
  it('puts the middle of the view in the middle of the free part', () => {
    // 800 px page, 60 px tab bar, 300 px card: 440 px stay free, middle at 220
    expect(800 / 2 + viewShift(800, 60, 300)).toBe(220);
    expect(480 / 2 + viewShift(480, 60, 300)).toBe(60);
  });

  it('stays put when the card leaves too little room to see the robot', () => {
    expect(viewShift(479, 60, 300)).toBe(0);
    expect(viewShift(360, 60, 300)).toBe(0);
  });
});
