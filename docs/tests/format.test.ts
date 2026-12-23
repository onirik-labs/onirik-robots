import assert from 'node:assert/strict';
import { test } from 'node:test';
import { cost, mass, price, quantity, statusLabel } from '../src/scripts/format.ts';

test('numbers are written one way, and an unknown one is never a zero', () => {
  assert.deepEqual([price(1234, 'EUR'), price(5.5, 'EUR'), price(0, 'EUR'), price(null, 'EUR')], ['1,234 EUR', '5.50 EUR', '0 EUR', 'Not known yet']);
  assert.deepEqual([mass(12.345), mass(0.0456), mass(null)], ['12.3 kg', '0.0456 kg', 'Not known yet']);
  assert.equal(quantity({ value: 1234.5, unit: 'mm' }), '1,234.5 mm');
  assert.equal(quantity({ value: 1.2345, unit: 'kg' }), mass(1.2345)); // a part and a total never round one mass in two ways
  assert.equal(quantity({ value: 'steel', unit: null }), 'steel');
  assert.equal(quantity({ value: null, unit: 'mm' }), 'Not known yet');
  assert.equal(statusLabel('TBD'), 'not known yet');
});

test('a cost says how many parts it leaves out', () => {
  assert.equal(cost({ eur: 1000, unpriced: 2 }, 'EUR'), '1,000 EUR, and 2 parts have no price yet');
  assert.equal(cost({ eur: 1000, unpriced: 1 }, 'EUR'), '1,000 EUR, and 1 part has no price yet');
  assert.equal(cost({ eur: 40, unpriced: 0 }, 'EUR'), '40 EUR');
});
