import { Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { Icon } from '../../shared/icon';

/** The administrator area: its own top bar (logo + admin tabs), separate from the public site. */
@Component({
  selector: 'app-admin-shell',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, Icon],
  template: `
    <header class="top">
      <div class="bar">
        <a routerLink="/admin" class="brand" aria-label="Athwela LK admin home">
          <img src="images/logo-word.png" alt="Athwela LK" class="logo-img" width="150" height="30" />
          <span class="badge">Admin</span>
        </a>
        <nav class="tabs" aria-label="Admin sections">
          @for (l of links; track l.path) {
            <a [routerLink]="l.path" routerLinkActive="on"><app-icon [name]="l.icon" [size]="18" /><span>{{ l.label }}</span></a>
          }
        </nav>
        <div class="right">
          <a routerLink="/" class="site" title="Open the public website"><app-icon name="external" [size]="16" /> <span>View site</span></a>
          @if (auth.user(); as u) {
            <span class="who" [title]="u.email">{{ u.full_name }}</span>
          }
          <button class="btn btn-ghost btn-sm" type="button" (click)="auth.logout()">Sign out</button>
        </div>
      </div>
    </header>
    <div class="container wrap">
      <section class="content"><router-outlet /></section>
    </div>
  `,
  styles: `
    :host {
      display: block;
      min-height: 100vh;
    }
    .top {
      position: sticky;
      top: 0;
      z-index: 50;
      background: rgba(255, 255, 255, 0.96);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--c-line);
      box-shadow: var(--shadow-card);
    }
    .bar {
      max-width: 1320px;
      margin: 0 auto;
      padding: 0 20px;
      min-height: var(--header-h);
      display: flex;
      align-items: center;
      gap: 18px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
      flex: none;
    }
    .logo-img {
      height: 34px;
      width: auto;
    }
    .badge {
      background: var(--c-deep);
      color: #fff;
      font-size: 0.7rem;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      padding: 4px 9px;
      border-radius: 999px;
    }
    .tabs {
      display: flex;
      gap: 4px;
      flex: 1;
      min-width: 0;
      overflow-x: auto;
      scrollbar-width: none;
      &::-webkit-scrollbar {
        display: none;
      }
      a {
        display: inline-flex;
        align-items: center;
        gap: 7px;
        white-space: nowrap;
        padding: 9px 10px;
        border-radius: 12px;
        color: var(--c-deep);
        font-weight: 600;
        font-size: 0.88rem;
        text-decoration: none;
        transition: background 0.2s, color 0.2s;
        &:hover {
          background: #fff1e4;
        }
        &.on {
          background: #fff1e4;
          color: var(--c-blue);
          box-shadow: inset 0 -3px 0 var(--c-orange);
        }
      }
    }
    .right {
      display: flex;
      align-items: center;
      gap: 12px;
      flex: none;
      .who {
        color: var(--c-muted);
        font-weight: 600;
        font-size: 0.9rem;
        max-width: 150px;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .site {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-weight: 600;
        font-size: 0.9rem;
        color: var(--c-deep);
        text-decoration: none;
      }
    }
    .wrap {
      max-width: 1320px;
      padding-top: 28px;
      padding-bottom: 70px;
    }
    .content {
      min-width: 0;
      animation: slideUp 0.4s var(--ease) both;
    }
    @media (max-width: 1500px) {
      .bar {
        flex-wrap: wrap;
        padding: 8px 20px 0;
        gap: 4px 14px;
      }
      .right {
        margin-left: auto;
      }
      .tabs {
        order: 3;
        flex-basis: 100%;
        padding-bottom: 6px;
      }
      .right .who {
        display: none;
      }
    }
    @media (max-width: 980px) {
      .right {
        .who,
        .site span {
          display: none;
        }
      }
    }
  `,
})
export class AdminShell {
  protected auth = inject(AuthService);
  protected links = [
    { path: 'dashboard', label: 'Dashboard', icon: 'dashboard' },
    { path: 'users', label: 'Users and usage', icon: 'users' },
    { path: 'access', label: 'Plans and features', icon: 'lock' },
    { path: 'knowledge', label: 'Services and offices', icon: 'building' },
    { path: 'documents', label: 'Documents and sources', icon: 'doc' },
    { path: 'inbox', label: 'Q&A and messages', icon: 'mail' },
  ];
}
