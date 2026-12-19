import { Component, input, signal } from '@angular/core';

/**
 * A real photograph from public/images/photos/<name>.jpg.
 * If the file has not been added yet, a calm navy panel with the Athwela emblem is shown instead,
 * so the page never has a broken-image icon. See docs/PHOTOS_NEEDED.md for the list of photos.
 */
@Component({
  selector: 'app-photo',
  standalone: true,
  template: `
    @if (!failed()) {
      <img [src]="'images/photos/' + name() + '.jpg'" [alt]="alt()" loading="lazy" decoding="async" (error)="failed.set(true)" />
    } @else {
      <div class="fallback" role="img" [attr.aria-label]="alt()">
        <img src="images/logo-mark.png" alt="" class="mark" />
      </div>
    }
  `,
  styles: [
    `
      :host { display: block; width: 100%; height: 100%; }
      img { width: 100%; height: 100%; object-fit: cover; display: block; }
      .fallback {
        width: 100%; height: 100%; display: grid; place-items: center;
        background: radial-gradient(900px 500px at 70% 20%, #0b3270, #032458 70%);
      }
      .mark { width: min(38%, 240px); height: auto; object-fit: contain; opacity: 0.4; }
    `,
  ],
})
export class Photo {
  readonly name = input.required<string>();
  readonly alt = input<string>('');
  protected failed = signal(false);
}
