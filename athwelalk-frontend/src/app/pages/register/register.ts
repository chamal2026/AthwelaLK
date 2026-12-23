// Registration page
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { FeaturesService } from '../../core/features.service';

@Component({
  selector: 'app-register',
  imports: [FormsModule, RouterLink],
  templateUrl: './register.html',
  styleUrl: '../../shared/auth-card.scss',
})
export class Register {
  private auth = inject(AuthService);
  private router = inject(Router);
  protected features = inject(FeaturesService);

  protected name = '';
  protected email = '';
  protected password = '';
  protected language = 'en';
  protected error = signal('');
  protected busy = signal(false);

  submit() {
    this.error.set('');
    this.busy.set(true);
    this.auth.register(this.name.trim(), this.email.trim(), this.password, this.language).subscribe({
      next: () => this.router.navigateByUrl('/chat'),
      error: (e) => {
        this.busy.set(false);
        this.error.set(e.message);
      },
    });
  }
}
