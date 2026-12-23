// The one store of a page. A page script imports it, and gets the same one as the layout.
import configs from '../data/configs.json';
import parts from '../data/parts.json';
import { createStore } from './config-state.ts';

export const store = createStore({ configs, parts }, window);
