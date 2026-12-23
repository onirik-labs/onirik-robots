// The part of a sheet that the window shows. Pure arithmetic, so the unit tests run in plain Node. drawing-view.ts listens to the fingers.

export interface Size { width: number; height: number }
/** In the units of the sheet: the upper left corner and the width. The height follows from the window. */
export interface View { x: number; y: number; width: number }

const CLOSEST = 12; // how many times larger than the whole sheet

/** The whole sheet, in the middle of the window. */
export function whole(sheet: Size, window: Size): View {
  const width = Math.max(sheet.width, (sheet.height * window.width) / window.height);
  return { x: (sheet.width - width) / 2, y: (sheet.height - (width * window.height) / window.width) / 2, width };
}

/** 1 for the whole sheet, 2 for twice as large. */
export const scale = (view: View, sheet: Size, window: Size): number => whole(sheet, window).width / view.width;

/** Never smaller than the whole sheet, and no part of the sheet outside the window while there is empty space in it. */
export function keep(view: View, sheet: Size, window: Size): View {
  const all = whole(sheet, window), most = all.width;
  if (view.width >= most) return all;
  const width = Math.max(most / CLOSEST, view.width), height = (width * window.height) / window.width;
  const inside = (at: number, seen: number, size: number) => Math.min(Math.max(0, size - seen), Math.max(Math.min(0, size - seen), at));
  return { x: inside(view.x, width, sheet.width), y: inside(view.y, height, sheet.height), width };
}

/** Larger by a factor. The spot under (x, y), in pixels of the window, stays where it is. */
export function zoom(view: View, factor: number, x: number, y: number, sheet: Size, window: Size): View {
  const most = whole(sheet, window).width, width = Math.min(most, Math.max(most / CLOSEST, view.width / factor));
  const shrunk = (view.width - width) / window.width;
  return keep({ x: view.x + x * shrunk, y: view.y + y * shrunk, width }, sheet, window);
}

/** The sheet follows the finger by this many pixels. */
export function pan(view: View, dx: number, dy: number, sheet: Size, window: Size): View {
  const unit = view.width / window.width;
  return keep({ ...view, x: view.x - dx * unit, y: view.y - dy * unit }, sheet, window);
}

/** Moves the view only as far as needed to show this box, with some room around it. */
export function reveal(view: View, box: Size & { x: number; y: number }, sheet: Size, window: Size): View {
  const height = (view.width * window.height) / window.width, room = view.width * 0.05;
  const along = (at: number, seen: number, from: number, size: number) =>
    size + 2 * room > seen ? from + size / 2 - seen / 2 : Math.min(from - room, Math.max(from + size + room - seen, at));
  return keep({ ...view, x: along(view.x, view.width, box.x, box.width), y: along(view.y, height, box.y, box.height) }, sheet, window);
}
