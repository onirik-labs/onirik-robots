// What a configuration weighs, costs and measures, as text. The page is built with it, and the configurator uses it again after a change.
import { mass, price } from './format.ts';

export interface Measured {
  mass_kg: number;
  cost: { eur: number };
  dimensions_mm: { length: number; width: number; height: number };
}

export function totals(config: Measured, currency: string): { mass: string; price: string; size: string } {
  const { length, width, height } = config.dimensions_mm;
  return {
    mass: mass(config.mass_kg),
    price: price(config.cost.eur, currency),
    size: `${[length, width, height].map((n) => n.toLocaleString('en')).join(' × ')} mm`,
  };
}
