// Admin: Q&A answers and contact messages
import { Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { ListResponse } from '../../core/models';
import { ToastService } from '../../core/toast.service';

interface Q { question_id: number; author_name: string; question: string; answer: string | null; is_visible: boolean; created_at: string }
interface Msg { contact_id: number; name: string; email: string; message: string; is_read: boolean; created_at: string }

@Component({
  selector: 'app-admin-inbox',
  imports: [FormsModule, DatePipe],
  styleUrl: './admin.scss',
  template: `
    <h2>Questions and answers</h2>
    <div class="bar">
      <label class="check"><input type="checkbox" [(ngModel)]="onlyOpen" (change)="loadQ()" /> Only unanswered</label>
    </div>
    @for (q of qs(); track q.question_id) {
      <div class="panel item">
        <div class="bar">
          <b class="grow">{{ q.author_name }}</b>
          <span class="muted small">{{ q.created_at | date: 'medium' }}</span>
          <span class="tag" [class.ok]="q.is_visible" [class.warn]="!q.is_visible">{{ q.is_visible ? 'Visible' : 'Hidden' }}</span>
        </div>
        <p>{{ q.question }}</p>
        <textarea rows="3" [(ngModel)]="drafts[q.question_id]" [placeholder]="'Write an answer...'" aria-label="Answer"></textarea>
        <div class="mini">
          <button class="btn btn-primary btn-sm" (click)="answer(q)">{{ q.answer ? 'Update answer' : 'Post answer' }}</button>
          <button class="btn btn-ghost btn-sm" (click)="visible(q)">{{ q.is_visible ? 'Hide' : 'Show' }}</button>
          <button class="btn btn-danger btn-sm" (click)="removeQ(q)">Delete</button>
        </div>
      </div>
    } @empty { <div class="panel empty">No questions.</div> }

    <h2 class="gap">Contact messages</h2>
    @for (m of msgs(); track m.contact_id) {
      <div class="panel item" [class.unread]="!m.is_read">
        <div class="bar">
          <b class="grow">{{ m.name }} <span class="muted small">&lt;{{ m.email }}&gt;</span></b>
          <span class="muted small">{{ m.created_at | date: 'medium' }}</span>
          @if (!m.is_read) { <span class="tag warn">New</span> }
        </div>
        <p class="pre">{{ m.message }}</p>
        <div class="mini">
          @if (!m.is_read) { <button class="btn btn-ghost btn-sm" (click)="read(m)">Mark as read</button> }
          <button class="btn btn-danger btn-sm" (click)="removeM(m)">Delete</button>
        </div>
      </div>
    } @empty { <div class="panel empty">No messages.</div> }
  `,
  styles: `
    .item { margin-bottom: 14px; }
    .item p { margin: 6px 0 10px; }
    .pre { white-space: pre-wrap; overflow-wrap: anywhere; }
    .unread { border-left: 4px solid var(--c-blue); }
    .gap { margin-top: 34px; }
    .check { display: flex; gap: 8px; align-items: center; }
    textarea { margin: 0 0 10px; }
  `,
})
export class AdminInbox implements OnInit {
  private api = inject(ApiService);
  private toast = inject(ToastService);
  protected qs = signal<Q[]>([]);
  protected msgs = signal<Msg[]>([]);
  protected onlyOpen = false;
  protected drafts: Record<number, string> = {};

  ngOnInit() {
    this.loadQ();
    this.loadM();
  }

  protected loadQ() {
    this.api.get<ListResponse<Q>>('/admin/qa', { unanswered: this.onlyOpen || null, limit: 100 }).subscribe((r) => {
      this.qs.set(r.items);
      for (const q of r.items) this.drafts[q.question_id] ??= q.answer ?? '';
    });
  }
  private loadM() {
    this.api.get<ListResponse<Msg>>('/admin/messages', { limit: 100 }).subscribe((r) => this.msgs.set(r.items));
  }

  protected answer(q: Q) {
    this.api.patch<Q>(`/admin/qa/${q.question_id}`, { answer: this.drafts[q.question_id] ?? '' }).subscribe({
      next: (u) => {
        this.qs.update((l) => l.map((x) => (x.question_id === u.question_id ? u : x)));
        this.toast.ok('Answer saved.');
      },
      error: (e) => this.toast.error(e.message),
    });
  }
  protected visible(q: Q) {
    this.api.patch<Q>(`/admin/qa/${q.question_id}`, { is_visible: !q.is_visible }).subscribe({
      next: (u) => this.qs.update((l) => l.map((x) => (x.question_id === u.question_id ? u : x))),
      error: (e) => this.toast.error(e.message),
    });
  }
  protected removeQ(q: Q) {
    this.api.delete(`/admin/qa/${q.question_id}`).subscribe({
      next: () => this.qs.update((l) => l.filter((x) => x.question_id !== q.question_id)),
      error: (e) => this.toast.error(e.message),
    });
  }
  protected read(m: Msg) {
    this.api.patch(`/admin/messages/${m.contact_id}/read`, {}).subscribe({
      next: () => this.msgs.update((l) => l.map((x) => (x.contact_id === m.contact_id ? { ...x, is_read: true } : x))),
      error: (e) => this.toast.error(e.message),
    });
  }
  protected removeM(m: Msg) {
    this.api.delete(`/admin/messages/${m.contact_id}`).subscribe({
      next: () => this.msgs.update((l) => l.filter((x) => x.contact_id !== m.contact_id)),
      error: (e) => this.toast.error(e.message),
    });
  }
}
