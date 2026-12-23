// Admin: dashboard numbers
import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';

interface Dash {
  users: number; new_users_7d: number; blocked_users: number; conversations: number; messages: number;
  checklists_todo: number; checklists_done: number; documents: number; questions_unanswered: number;
  contact_unread: number; credits_used_month: number; data_used_month_bytes: number;
  answers_by_ai: number; answers_by_fallback: number; ollama_online: boolean; translation_provider: string;
  top_services: { service: string; conversations: number }[];
}

@Component({
  selector: 'app-admin-dashboard',
  imports: [RouterLink],
  styleUrl: './admin.scss',
  template: `
    <h2>Dashboard</h2>
    @if (error()) { <div class="alert error">{{ error() }}</div> }
    @if (d(); as d) {
      <div class="cards">
        @for (c of cards(d); track c.label) {
          <a class="card lift stat" [routerLink]="c.link">
            <strong>{{ c.value }}</strong><span>{{ c.label }}</span>
          </a>
        }
      </div>
      <div class="grid2 gap">
        <div class="panel">
          <h3>System status</h3>
          <dl class="kv">
            <dt>AI model (Ollama)</dt><dd><span class="tag" [class.ok]="d.ollama_online" [class.bad]="!d.ollama_online">{{ d.ollama_online ? 'Online' : 'Offline (using built-in answers)' }}</span></dd>
            <dt>Translation</dt><dd>{{ d.translation_provider }}</dd>
            <dt>Answers written by AI</dt><dd>{{ d.answers_by_ai }}</dd>
            <dt>Answers from stored data</dt><dd>{{ d.answers_by_fallback }}</dd>
            <dt>Credits used this month</dt><dd>{{ d.credits_used_month }}</dd>
            <dt>Data used this month</dt><dd>{{ mb(d.data_used_month_bytes) }}</dd>
          </dl>
        </div>
        <div class="panel">
          <h3>Most asked services</h3>
          @for (s of d.top_services; track s.service) {
            <div class="top"><span>{{ s.service }}</span><b>{{ s.conversations }}</b></div>
          } @empty { <p class="muted">No chats about a service yet.</p> }
        </div>
      </div>
    }
  `,
  styles: `
    .cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 14px; margin: 16px 0 22px; }
    .stat { text-decoration: none !important; color: inherit; padding: 18px; }
    .stat strong { display: block; font-size: 2rem; color: var(--c-blue); font-variant-numeric: tabular-nums; }
    .stat span { color: var(--c-muted); font-size: 0.88rem; }
    .gap { gap: 18px; }
    .top { display: flex; justify-content: space-between; padding: 8px 0; border-top: 1px solid var(--c-line); }
  `,
})
export class AdminDashboard implements OnInit {
  private api = inject(ApiService);
  protected d = signal<Dash | null>(null);
  protected error = signal('');

  ngOnInit() {
    this.api.get<Dash>('/admin/dashboard').subscribe({ next: (d) => this.d.set(d), error: (e) => this.error.set(e.message) });
  }

  protected mb(b: number) {
    return (b / 1048576).toFixed(2) + ' MB';
  }

  protected cards(d: Dash) {
    return [
      { label: 'Members', value: d.users, link: '../users' },
      { label: 'New this week', value: d.new_users_7d, link: '../users' },
      { label: 'Blocked users', value: d.blocked_users, link: '../users' },
      { label: 'Conversations', value: d.conversations, link: '../users' },
      { label: 'Messages', value: d.messages, link: '../users' },
      { label: 'Checklists to do', value: d.checklists_todo, link: '../users' },
      { label: 'Checklists done', value: d.checklists_done, link: '../users' },
      { label: 'Documents stored', value: d.documents, link: '../documents' },
      { label: 'Unanswered questions', value: d.questions_unanswered, link: '../inbox' },
      { label: 'Unread messages', value: d.contact_unread, link: '../inbox' },
    ];
  }
}
