import { Component, input } from '@angular/core';

/**
 * Thin line icons in the style of the reference sheet (Instagram-style outline set):
 * 24x24 grid, 1.6 stroke, round ends, no fill. The colour is the text colour around the icon,
 * so the icons follow the site colours automatically (navy, orange or white).
 */
const PATHS: Record<string, string> = {
  home: 'M4 11.2 12 4l8 7.2V20H4Z M9.5 20v-5.2a2.5 2.5 0 0 1 5 0V20',
  chat: 'M12 4a8 8 0 1 0 0 16h8.2l-1.5-3.1A8 8 0 0 0 12 4Z',
  doc: 'M7 3.5h7l4 4V20.5H7Z M14 3.5V8h4 M9.5 12.5h6 M9.5 16h6',
  checklist: 'M5 4.5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1v-13a1 1 0 0 1 1-1Z M8 12.2l2.6 2.6L16 9.4',
  check: 'M5 12.5l4.5 4.5L19 7.5',
  'check-circle': 'M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17Z M8.2 12.3l2.7 2.7 4.9-5.3',
  pin: 'M12 21s6.5-5.7 6.5-11a6.5 6.5 0 0 0-13 0c0 5.3 6.5 11 6.5 11Z M12 7.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5Z',
  compass: 'M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17Z M15.8 8.2l-2 5.6-5.6 2 2-5.6Z',
  mic: 'M12 3.5a3 3 0 0 0-3 3V12a3 3 0 0 0 6 0V6.5a3 3 0 0 0-3-3Z M6 11.5a6 6 0 0 0 12 0 M12 17.5V21 M9 21h6',
  stop: 'M7 7h10v10H7Z',
  send: 'M20.5 3.5 3.5 10.8l6.7 2.7 2.7 6.7Z M10.2 13.5l10.3-10',
  user: 'M12 4.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z M5 20v-1.5a4 4 0 0 1 4-4h6a4 4 0 0 1 4 4V20',
  users: 'M9 5a3.2 3.2 0 1 0 0 6.4A3.2 3.2 0 0 0 9 5Z M3.5 19.5v-1a4.5 4.5 0 0 1 4.5-4.5h2a4.5 4.5 0 0 1 4.5 4.5v1 M16.5 5.4a3.2 3.2 0 0 1 0 6 M18 14.2a4.5 4.5 0 0 1 2.5 4.3v1',
  lock: 'M6.5 10.5h11a1 1 0 0 1 1 1V19a1 1 0 0 1-1 1h-11a1 1 0 0 1-1-1v-7.5a1 1 0 0 1 1-1Z M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5',
  building: 'M4 20.5h16 M6 20.5V8.5l6-4 6 4v12 M9.5 12h1 M13.5 12h1 M9.5 15.5h1 M13.5 15.5h1',
  mail: 'M4.5 5.5h15a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1h-15a1 1 0 0 1-1-1v-11a1 1 0 0 1 1-1Z M3.8 7l8.2 6 8.2-6',
  dashboard: 'M4 4h6.5v6.5H4Z M13.5 4H20v4.5h-6.5Z M13.5 11.5H20V20h-6.5Z M4 13.5h6.5V20H4Z',
  download: 'M12 4v11 M7.5 10.8 12 15.3l4.5-4.5 M5 20h14',
  link: 'M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1 M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1',
  edit: 'M4.5 19.5l1-4.2L16 4.8a1.8 1.8 0 0 1 2.6 0l.6.6a1.8 1.8 0 0 1 0 2.6L8.7 18.5Z M14.5 6.5l3 3',
  trash: 'M4.5 6.5h15 M9.5 6.5V4.5h5v2 M6.5 6.5l.8 13a1 1 0 0 0 1 .9h7.4a1 1 0 0 0 1-.9l.8-13 M10 10.5v6 M14 10.5v6',
  close: 'M6 6l12 12 M18 6 6 18',
  menu: 'M4.5 7h15 M4.5 12h15 M4.5 17h15',
  plus: 'M12 5v14 M5 12h14',
  'plus-circle': 'M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17Z M12 8v8 M8 12h8',
  undo: 'M4.5 5.5v4.2h4.2 M5.3 9.7A8 8 0 1 1 4 12',
  search: 'M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13Z M15.3 15.3 20 20',
  settings: 'M12 8.7a3.3 3.3 0 1 0 0 6.6 3.3 3.3 0 0 0 0-6.6Z M12 3.5l1.2 2.2 2.4-.7.8 2.4 2.4.8-.7 2.4L20.3 12l-2.2 1.2.7 2.4-2.4.8-.8 2.4-2.4-.7L12 20.5l-1.2-2.2-2.4.7-.8-2.4-2.4-.8.7-2.4L3.7 12l2.2-1.2-.7-2.4 2.4-.8.8-2.4 2.4.7Z',
  eye: 'M3 12s3.2-6 9-6 9 6 9 6-3.2 6-9 6-9-6-9-6Z M12 9.3a2.7 2.7 0 1 0 0 5.4 2.7 2.7 0 0 0 0-5.4Z',
  'arrow-left': 'M19 12H5 M10.5 6.5 5 12l5.5 5.5',
  star: 'M12 4l2.5 5.2 5.7.8-4.1 4 1 5.7L12 17l-5.1 2.7 1-5.7-4.1-4 5.7-.8Z',
  heart: 'M12 20s-7.5-4.6-7.5-10A4.3 4.3 0 0 1 12 7.4 4.3 4.3 0 0 1 19.5 10C19.5 15.4 12 20 12 20Z',
  external: 'M14 4.5h5.5V10 M19.5 4.5 11 13 M17.5 14v4.5a1 1 0 0 1-1 1h-10a1 1 0 0 1-1-1v-10a1 1 0 0 1 1-1H10',
  note: 'M5 4.5h14a1 1 0 0 1 1 1v10l-4.5 4.5H5a1 1 0 0 1-1-1v-13.5a1 1 0 0 1 1-1Z M15.5 20v-3.5a1 1 0 0 1 1-1H20 M8 9h8 M8 12.5h5',
  globe: 'M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17Z M3.7 12h16.6 M12 3.5c2.4 2.4 3.5 5.2 3.5 8.5s-1.1 6.1-3.5 8.5c-2.4-2.4-3.5-5.2-3.5-8.5S9.6 5.9 12 3.5Z',
};

@Component({
  selector: 'app-icon',
  standalone: true,
  template: `<svg viewBox="0 0 24 24" [attr.width]="size()" [attr.height]="size()" fill="none" stroke="currentColor"
    [attr.stroke-width]="stroke()" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
    <path [attr.d]="d()" />
  </svg>`,
  styles: [':host { display: inline-flex; vertical-align: -0.2em; line-height: 0; flex: none; } svg { display: block; }'],
})
export class Icon {
  readonly name = input.required<string>();
  readonly size = input<number>(20);
  readonly stroke = input<number>(1.6);
  protected d() {
    return PATHS[this.name()] ?? '';
  }
}
