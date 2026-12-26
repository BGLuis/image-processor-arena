import type { ImplementationSummary } from '../types';

export interface LogScale {
  max: number;
  ticks: number[];
  position: (value: number) => number;
}

/** Escala log2 de 1× até a potência de 2 que cobre o pior score (no mínimo 8×). Posições em %. */
export function buildLogScale(implementations: ImplementationSummary[]): LogScale {
  const worst = Math.max(8, ...implementations.map(i => i.score));
  const steps = Math.ceil(Math.log2(worst));
  const max = 2 ** steps;
  return {
    max,
    ticks: Array.from({ length: steps + 1 }, (_, i) => 2 ** i),
    position: value => (Math.log2(Math.min(Math.max(value, 1), max)) / steps) * 100,
  };
}
