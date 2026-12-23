// Site header and menu
import { Component, HostListener, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { AuthService } from '../../core/auth.service';

import { Icon } from '../../shared/icon';
@Component({
  selector: 'app-header',
  imports: [Icon, RouterLink, RouterLinkActive],
  templateUrl: './header.html',
  styleUrl: './header.scss',
})
export class Header {
  protected auth = inject(AuthService);
  protected open = signal(false);
  protected scrolled = signal(false);

  @HostListener('window:scroll')
  onScroll() {
    this.scrolled.set(window.scrollY > 8);
  }

  close() {
    this.open.set(false);
  }

  signOut() {
    this.close();
    this.auth.logout();
  }
}
