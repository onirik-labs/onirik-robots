// What search engines, chats and AI agents read in the head of every page that the sitemap names (src/scripts/structured.ts).
import { expect, test } from '@playwright/test';

test('every page of the sitemap says what it is', async ({ request }) => {
  test.skip(test.info().project.name !== 'desktop', 'the head is the same at every size');
  const addresses = [...(await (await request.get('sitemap-0.xml')).text()).matchAll(/<loc>https:\/\/oniriklabs\.ai\/robot\/([^<]*)<\/loc>/g)].map((m) => m[1]);
  expect(addresses.length).toBeGreaterThan(30);
  const titles = new Map<string, string>();
  for (const address of addresses) {
    const html = await (await request.get(`./${address}`)).text();
    const head = html.slice(0, html.indexOf('</head>'));
    if (head.includes('http-equiv="refresh"')) continue; // the forwards of old addresses
    const url = `https://oniriklabs.ai/robot/${address}`;
    const say = (name: string) => `${address || 'the robot page'}: ${name}`;
    const meta = (key: string) => head.match(new RegExp(`<meta (?:name|property)="${key}" content="([^"]*)"`))?.[1] ?? '';
    const title = head.match(/<title>([^<]*)<\/title>/)![1];
    expect.soft(titles.get(title), say('a title that no other page has')).toBeUndefined();
    titles.set(title, address);
    expect.soft(meta('description').length, say('length of the description')).toBeGreaterThanOrEqual(50);
    expect.soft(meta('description').length, say('length of the description')).toBeLessThanOrEqual(170);
    expect.soft(head, say('canonical')).toContain(`<link rel="canonical" href="${url}"`);
    expect.soft(meta('og:url'), say('og:url')).toBe(url);
    expect.soft(meta('og:image'), say('og:image')).toBe('https://oniriklabs.ai/media/og.jpg');
    const data = JSON.parse(head.match(/<script type="application\/ld\+json">(.*?)<\/script>/s)![1]);
    expect.soft(data['@graph'][0].url, say('structured data')).toBe(url);
    expect.soft(html.match(/<h1\b/g), say('one main title')).toHaveLength(1);
    const text = head.match(/<link rel="alternate" type="text\/markdown" href="([^"]*)"/)?.[1];
    if (text) expect.soft((await request.get(text)).headers()['content-type'], say('its text version')).toContain('text/markdown');
  }
});
