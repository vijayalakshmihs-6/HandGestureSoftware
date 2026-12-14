import { passwordScore } from '@/components/common/PasswordField';
import { describeDevice, formatClock, formatDuration, prettyLabel, timeAgo } from '@/lib/format';
import { outlineFromSamples } from '@/lib/hand';
import { chordFromKey } from '@/lib/keys';
import { LiveFrames } from '@/lib/liveFrames';
import type { RecognitionEvent } from '@/services/api';

const key = (value: string, modifiers: Partial<Record<'ctrlKey' | 'shiftKey' | 'altKey' | 'metaKey', boolean>> = {}) => ({
  key: value, ctrlKey: false, shiftKey: false, altKey: false, metaKey: false, ...modifiers,
});

describe('formatting', () => {
  it('names devices from their browser', () => {
    expect(describeDevice('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36')).toBe('Chrome on Windows');
    expect(describeDevice('Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 Version/17.5 Safari/605.1.15')).toBe('Safari on macOS');
    expect(describeDevice('Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0')).toBe('Firefox on Linux');
    expect(describeDevice('Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 Chrome/131.0 Safari/537.36 Edg/131.0')).toBe('Edge on Windows');
    expect(describeDevice('')).toBe('Unknown device');
  });

  it('writes durations and clocks people can read', () => {
    expect(formatDuration(42)).toBe('42 s');
    expect(formatDuration(600)).toBe('10 min');
    expect(formatDuration(7500)).toBe('2 h 5 min');
    expect(formatClock(65)).toBe('1:05');
    expect(formatClock(3725)).toBe('1:02:05');
    expect(timeAgo(new Date().toISOString())).toBe('just now');
  });

  it('turns recognizer labels into names', () => {
    expect(prettyLabel('OPEN_PALM')).toBe('Open palm');
    expect(prettyLabel('pose:thumbs_up')).toBe('Thumbs up');
  });
});

describe('recording shortcuts', () => {
  it('writes key presses in the desktop app’s notation', () => {
    expect(chordFromKey(key('S', { ctrlKey: true, shiftKey: true }))).toBe('ctrl+shift+s');
    expect(chordFromKey(key('ArrowRight', { altKey: true }))).toBe('alt+right');
    expect(chordFromKey(key('F5'))).toBe('f5');
    expect(chordFromKey(key('Tab', { metaKey: true }))).toBe('cmd+tab');
  });

  it('waits for a real key while only modifiers are held', () => {
    expect(chordFromKey(key('Control', { ctrlKey: true }))).toBeNull();
    expect(chordFromKey(key('Dead'))).toBeNull();
  });
});

describe('hand outlines', () => {
  it('fits the typical pose into a unit box', () => {
    const point = (i: number) => [0.4 + (i % 5) * 0.02, 0.3 + Math.floor(i / 5) * 0.05, 0];
    const sample = { image: Array.from({ length: 21 }, (_, i) => point(i)), world: [], aspect: 4 / 3 };
    const outline = outlineFromSamples([sample, sample, sample]);
    expect(outline).toHaveLength(21);
    const values = outline.flat();
    expect(Math.min(...values)).toBeGreaterThanOrEqual(0);
    expect(Math.max(...values)).toBeLessThanOrEqual(1);
    expect(Math.max(...outline.map((p) => p[1])) - Math.min(...outline.map((p) => p[1]))).toBeCloseTo(1);
  });
});

describe('password strength', () => {
  it('needs twelve characters and rewards length and variety', () => {
    expect(passwordScore('Sh0rt!')).toBe(0);
    expect(passwordScore('aaaaaaaaaaaa')).toBe(1);
    expect(passwordScore('password1234567890')).toBeLessThan(4);
    expect(passwordScore('correct horse Battery 9')).toBe(4);
  });
});

describe('live frames', () => {
  it('keeps the latest frame and tells listeners about every one', () => {
    const frames = new LiveFrames();
    const seen: number[] = [];
    let changes = 0;
    const stopFrames = frames.onFrame((event) => seen.push(event.sequence));
    const stopChanges = frames.subscribe(() => { changes += 1; });
    const event = (sequence: number): RecognitionEvent => ({ sequence, gesture_label: null, detected: true, timestamp: '' });
    frames.push(event(1));
    frames.push(event(2));
    frames.push(null);
    expect(seen).toEqual([1, 2]);
    expect(changes).toBe(3);
    expect(frames.get()).toBeNull();
    stopFrames();
    stopChanges();
    frames.push(event(3));
    expect(seen).toEqual([1, 2]);
  });
});
