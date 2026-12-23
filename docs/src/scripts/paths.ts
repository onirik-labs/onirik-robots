/** Address of a page or file from its path in the site: at('drawings/') is /robot/drawings/. The paths in the data files go through it too. */
export const at = (path: string): string => `${import.meta.env.BASE_URL.replace(/\/$/, '')}/${path}`;
