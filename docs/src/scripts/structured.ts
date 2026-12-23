// What search engines and AI agents read in the head of a page: schema.org data, and the picture that a chat shows with a link.
// The company, the site and the robot are described once, on the landing page. A page here only points to them by their @id.
export const HOME = 'https://oniriklabs.ai/';
export const SHARE = { url: `${HOME}media/og.jpg`, width: '1200', height: '630', alt: 'Onirik V0, a robot on four wheels with an open frame' };

/** The guides with a Markdown twin at their own address plus .md (pages/start-here/[guide].md.ts). */
const TWINS = ['build-v0', 'fit-battery', 'fit-parts', 'motor-test', 'table-tests', 'wire-v0'];
export const twin = (path: string) => TWINS.map((name) => `/start-here/${name}`).find((page) => path.replace(/\/$/, '').endsWith(page)) ? `${path.replace(/\/$/, '')}.md` : undefined;

interface Page { title: string; description?: string; url: string; article?: boolean; updated?: Date }
export function structured({ title, description, url, article = false, updated }: Page): string {
  const id = (name: string) => ({ '@id': `${HOME}#${name}` });
  const crumb = (position: number, name: string, item: string) => ({ '@type': 'ListItem', position, name, item });
  const robot = `${HOME}robot/`;
  const data = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': article ? 'TechArticle' : 'WebPage', '@id': `${url}#page`, url, [article ? 'headline' : 'name']: title, description, inLanguage: 'en',
        image: SHARE.url, isPartOf: id('website'), about: id('onirik-v0'), publisher: id('organization'), ...(article && { author: id('organization') }),
        ...(updated && { dateModified: updated.toISOString() }),
      },
      { '@type': 'BreadcrumbList', itemListElement: [crumb(1, 'Onirik Labs', HOME), crumb(2, 'Onirik V0', robot), ...(url === robot ? [] : [crumb(3, title, url)])] },
    ],
  };
  return JSON.stringify(data).replaceAll('<', '\\u003c'); // nothing in it can close the script element
}
