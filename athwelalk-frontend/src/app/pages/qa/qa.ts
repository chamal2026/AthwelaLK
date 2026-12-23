// Public Q&A page
import { Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { FeaturesService } from '../../core/features.service';
import { ListResponse, Question } from '../../core/models';
import { ToastService } from '../../core/toast.service';

@Component({
  selector: 'app-qa',
  imports: [FormsModule, DatePipe, RouterLink],
  templateUrl: './qa.html',
  styleUrl: './qa.scss',
})
export class Qa implements OnInit {
  private api = inject(ApiService);
  private toast = inject(ToastService);
  protected auth = inject(AuthService);
  protected features = inject(FeaturesService);

  protected items = signal<Question[]>([]);
  protected total = signal(0);
  protected loading = signal(true);
  protected error = signal('');
  protected search = '';
  protected filter: '' | 'true' | 'false' = '';
  protected text = '';
  protected name = '';
  protected posting = signal(false);
  protected formError = signal('');
  private limit = 20;

  ngOnInit() {
    this.load(true);
  }

  protected load(reset = false) {
    if (reset) this.items.set([]);
    this.loading.set(true);
    this.api
      .get<ListResponse<Question>>('/qa', { q: this.search.trim(), answered: this.filter, limit: this.limit, offset: this.items().length })
      .subscribe({
        next: (r) => {
          this.items.update((cur) => [...cur, ...r.items]);
          this.total.set(r.total);
          this.loading.set(false);
          this.error.set('');
        },
        error: (e) => {
          this.loading.set(false);
          this.error.set(e.message);
        },
      });
  }

  protected post() {
    this.formError.set('');
    this.posting.set(true);
    this.api.post<Question>('/qa', { question: this.text.trim(), author_name: this.name.trim() || null }).subscribe({
      next: (q) => {
        this.posting.set(false);
        this.text = '';
        this.items.update((cur) => [q, ...cur]);
        this.total.update((n) => n + 1);
        this.toast.ok('Your question was posted. We will answer it soon.');
      },
      error: (e) => {
        this.posting.set(false);
        this.formError.set(e.message);
      },
    });
  }
}
