// Sign-in page
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';

@Component({
  selector: 'app-login',
  imports: [FormsModule, RouterLink],
  templateUrl: './login.html',
  styleUrl: '../../shared/auth-card.scss',
})
export class Login {
  private auth = inject(AuthService);
  private router = inject(Router);
  private route = inject(ActivatedRoute);

  protected email = '';
  protected password = '';
  protected error = signal('');
  protected busy = signal(false);
  protected expired = this.route.snapshot.queryParamMap.has('expired');

  submit() {
    this.error.set('');
    this.busy.set(true);
    this.auth.login(this.email.trim(), this.password).subscribe({
      next: (r) => {
        const next = this.route.snapshot.queryParamMap.get('next');
        this.router.navigateByUrl(next && next.startsWith('/') ? next : r.user.role === 'admin' ? '/admin' : '/chat');
      },
      error: (e) => {
        this.busy.set(false);
        this.error.set(e.message);
      },
    });
  }
}
