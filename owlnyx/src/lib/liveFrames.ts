import type { RecognitionEvent } from '@/services/api';

/** Frames arrive up to 30 times a second. They live outside React state so only the parts that draw them update. */
export class LiveFrames {
  private latest: RecognitionEvent | null = null;
  private readonly listeners = new Set<() => void>();
  private readonly frameListeners = new Set<(event: RecognitionEvent) => void>();

  get = (): RecognitionEvent | null => this.latest;

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  /** Every frame, in order, for work that must not skip any, such as recording samples. */
  onFrame = (listener: (event: RecognitionEvent) => void): (() => void) => {
    this.frameListeners.add(listener);
    return () => this.frameListeners.delete(listener);
  };

  push(event: RecognitionEvent | null): void {
    this.latest = event;
    if (event) this.frameListeners.forEach((listener) => listener(event));
    this.listeners.forEach((listener) => listener());
  }
}
