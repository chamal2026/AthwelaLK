import { Component, inject } from '@angular/core';
import { NavigationEnd, Router, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs';
import { signal } from '@angular/core';
import { Footer } from './layout/footer/footer';
import { Header } from './layout/header/header';
import { ToastService } from './core/toast.service';

@Component({
  imports: [RouterOutlet, Header, Footer],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app.html',
})
export class App {
  protected toast = inject(ToastService);
  /** The chat page fills the screen, so the footer is hidden there. */
  protected showFooter = signal(true);
  /** The admin area has its own top bar, so the public header and footer are not shown there. */
  protected showHeader = signal(true);

  constructor() {
    inject(Router)
      .events.pipe(filter((e) => e instanceof NavigationEnd))
      .subscribe((e) => {
        const url = (e as NavigationEnd).urlAfterRedirects;
        const admin = url === '/admin' || url.startsWith('/admin/') || url.startsWith('/admin?');
        this.showHeader.set(!admin);
        this.showFooter.set(!admin && !url.startsWith('/chat'));
      });
  }
}
