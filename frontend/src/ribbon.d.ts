export class Ribbon {
  constructor(rows: [string, string, 0 | 1][]);
  roll?: number;
  start(canvas: HTMLCanvasElement): void;
  stop(): void;
  lean(e: { clientX: number; clientY: number }): void;
}
