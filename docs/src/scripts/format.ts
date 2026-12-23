// How the pages write numbers from the data. null is a value that is not known yet.
export const UNKNOWN = 'Not known yet';

/** 1,235 EUR */
export function price(value: number | null, currency: string): string {
  if (value === null) return UNKNOWN;
  return `${value.toLocaleString('en', { minimumFractionDigits: Number.isInteger(value) ? 0 : 2 })} ${currency}`;
}

/** The sum of the known prices, always with the number of parts that it leaves out. */
export function cost({ eur, unpriced }: { eur: number; unpriced: number }, currency: string): string {
  const left = unpriced === 1 ? '1 part has no price yet' : `${unpriced} parts have no price yet`;
  return unpriced ? `${price(eur, currency)}, and ${left}` : price(eur, currency);
}

/** 39 parts */
export const count = (parts: number): string => `${parts} ${parts === 1 ? 'part' : 'parts'}`;

/** 34.5 kg: three digits, because no mass is measured yet. */
export function mass(kg: number | null): string {
  return kg === null ? UNKNOWN : `${kg.toLocaleString('en', { maximumSignificantDigits: 3 })} kg`;
}

/** A value of a `spec`, `specs` or `dimensions` entry, with its unit. A mass has the same three digits here as in a total. */
export function quantity({ value, unit }: { value: string | number | null; unit: string | null }): string {
  if (value === null) return UNKNOWN;
  if (unit === 'kg' && typeof value === 'number') return mass(value);
  return `${typeof value === 'number' ? value.toLocaleString('en') : value}${unit ? ` ${unit}` : ''}`;
}

/** A setting of the motor drivers, as text: 26.5 V. `none` is what stands there when it has no value. */
export const setting = (value: string | null, unit: string | undefined, none: string): string => (value === null ? none : unit ? `${value} ${unit}` : value);

/** The word for a status of robot.json. */
export const statusLabel = (status: string): string => (status === 'TBD' ? 'not known yet' : status);
