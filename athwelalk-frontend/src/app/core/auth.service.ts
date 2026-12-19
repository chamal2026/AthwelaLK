import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, tap } from 'rxjs';
import { ApiService } from './api.service';
import { TokenResponse, User } from './models';

const TOKEN_KEY = 'athwela_token';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private api = inject(ApiService);
  private router = inject(Router);

  readonly user = signal<User | null>(null);
  readonly isSignedIn = computed(() => this.user() !== null);
  readonly isAdmin = computed(() => this.user()?.role === 'admin');

  get token(): string | null {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  }

  /** Called once when the app starts: if a token is saved, load the user it belongs to. */
  restore(): Promise<void> {
    if (!this.token) return Promise.resolve();
    return new Promise((resolve) => {
      this.api.get<User>('/auth/me').subscribe({
        next: (u) => {
          this.user.set(u);
          resolve();
        },
        error: () => {
          this.clear();
          resolve();
        },
      });
    });
  }

  login(email: string, password: string): Observable<TokenResponse> {
    return this.api.post<TokenResponse>('/auth/login', { email, password }).pipe(tap((r) => this.accept(r)));
  }

  register(full_name: string, email: string, password: string, language: string): Observable<TokenResponse> {
    return this.api
      .post<TokenResponse>('/auth/register', { full_name, email, password, language })
      .pipe(tap((r) => this.accept(r)));
  }

  logout(): void {
    this.clear();
    this.router.navigateByUrl('/');
  }

  /** Used by the interceptor when the server says the saved sign-in is no longer valid. */
  expired(): void {
    if (this.user()) {
      this.clear();
      this.router.navigate(['/sign-in'], { queryParams: { expired: 1 } });
    }
  }

  private accept(r: TokenResponse): void {
    try {
      localStorage.setItem(TOKEN_KEY, r.access_token);
    } catch {
      /* private mode: the user just has to sign in again next time */
    }
    this.user.set(r.user);
  }

  private clear(): void {
    try {
      localStorage.removeItem(TOKEN_KEY);
    } catch {
      /* ignore */
    }
    this.user.set(null);
  }
}
