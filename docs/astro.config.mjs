// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import starlightLlmsTxt from 'starlight-llms-txt';

// Docs for Onirik V0, the open robot by Onirik Labs.
// Structure follows Diátaxis: tutorials, how-to guides, reference, explanation.
export default defineConfig({
  site: 'https://oniriklabs.ai',
  base: '/robot', // links in content are relative, because an absolute one does not get this prefix
  // Scripts, styles and fonts stay in files: what is inline needs a hash in the Content-Security-Policy (public/_headers)
  build: { inlineStylesheets: 'never' },
  vite: { build: { assetsInlineLimit: 0 } },
  integrations: [
    starlight({
      title: 'Onirik V0',
      description: 'The open robot for indoor sites, by Onirik Labs.',
      customCss: ['./src/styles/starlight.css'],
      social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/onirik-labs/onirik-robots' }],
      editLink: { baseUrl: 'https://github.com/onirik-labs/onirik-robots/edit/main/docs/' },
      lastUpdated: true,
      routeMiddleware: './src/routeData.ts', // the share picture and the data for search engines and AI agents
      plugins: [starlightLlmsTxt({
        // The forwards of moved steps are only anchors for old links (components/tutorial/Tutorial.astro): no text for an assistant
        customSelectors: { all: ['[data-moved]'] },
        // The tutorials as plain Markdown (src/pages/tutorials), so that an assistant reads each step whole, with its numbers and sources
        optionalLinks: [
          { label: 'Build Onirik V0, as Markdown', url: 'https://oniriklabs.ai/robot/tutorials/build.md', description: 'Every step of the chassis and of fitting the parts: parts, actions, "Done when", warnings, what is not decided yet, and sources. Each step also at tutorials/build-<step>.md.' },
          { label: 'Wheels on the table, as Markdown', url: 'https://oniriklabs.ai/robot/tutorials/motor-test.md', description: 'The tests of the motor drivers and wheels on a table, step by step, with their commands.' },
          { label: 'Wire Onirik V0, as Markdown', url: 'https://oniriklabs.ai/robot/tutorials/wiring.md', description: 'One cable for each step, with both ends: terminal, wire, lug or ferrule.' },
          { label: 'Each guide as Markdown', url: 'https://oniriklabs.ai/robot/start-here/motor-test.md', description: 'Put .md behind the address of a guide with steps: build-v0, motor-test, table-tests, fit-parts, wire-v0, fit-battery.' },
        ],
      })],
      components: { Header: './src/components/DocsBar.astro', ThemeProvider: './src/components/LightFirst.astro' },
      sidebar: [
        // What runs today comes first: it is the page that "Docs" in the bar opens (components/SiteBar.astro)
        { label: 'What the robot is today', slug: 'start-here/today' },
        // The build in its three parts, with only the guides. Parts 1 and 2 have one guide each, so no group (audit C14). The checklists
        // (first-wheel, table-tests-checklist, connections) are links of their guide and of the start page
        { label: 'Build Onirik V0: start here', slug: 'start-here/build-robot' },
        { label: '1. Build the chassis', slug: 'start-here/build-v0' },
        { label: '2. Wheels on the table', slug: 'start-here/motor-test' },
        { label: 'Part 3: Electrics in the robot', items: [
          { label: '3.1 Last tests on the table', slug: 'start-here/table-tests' },
          { label: '3.2 Fit the parts', slug: 'start-here/fit-parts' },
          { label: '3.3 Wire Onirik V0', slug: 'start-here/wire-v0' },
          { label: '3.4 Fit the battery', slug: 'start-here/fit-battery' },
          { label: '3.5 First power', slug: 'start-here/first-power' },
        ] },
        { label: '4. Drive the robot', slug: 'start-here/drive-robot' },
        // Operating a built robot, for any team that builds one; the controls stay on Drive the robot, not copied here
        { label: 'Operate the robot', items: [
          { label: 'First run', slug: 'operate/first-run' },
          { label: 'Daily card', slug: 'operate/daily' },
          { label: 'The floor rule', slug: 'operate/floor-rule' },
          { label: 'Controller on a laptop', slug: 'operate/controller' },
          { label: 'After each update', slug: 'operate/after-update' },
          { label: 'Troubleshooting', slug: 'operate/troubleshooting' },
        ] },
        // Hardware and software apart, so that a builder does not search between the ROS 2 topics and the parts (audit C15)
        { label: 'Hardware reference', items: [
          { label: 'Bill of materials', slug: 'reference/bom' },
          { label: 'Hardware specs', slug: 'reference/specs' },
          { label: 'Build notes', slug: 'reference/build-notes' },
          { label: 'Wiring notes', slug: 'reference/wiring-notes' },
          { label: 'Sensors', slug: 'reference/sensors' },
        ] },
        { label: 'Software reference', items: [
          // reference/ros2 is a draft until the topic names are final: put it back here then
          { label: 'Simulation vs real', slug: 'reference/sim-vs-real' },
        ] },
        { label: 'Explanation', items: [
          { label: 'Architecture', slug: 'explanation/architecture' },
          { label: 'What is open and what is not', slug: 'explanation/open-and-closed' },
        ] },
        // The browser simulation in the docs; the page Simulate has it on its own. Try a change runs on your computer
        { label: 'Simulation', items: [
          { label: 'Try the robot in your browser', slug: 'start-here/try-in-browser' },
          { label: 'Try a change on your computer', slug: 'simulation/try-a-change' },
        ] },
        { label: 'What comes next', slug: 'roadmap' },
        { label: 'Changelog', slug: 'changelog' },
      ],
    }),
  ],
});
