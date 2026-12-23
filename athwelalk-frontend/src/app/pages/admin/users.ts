// Admin: users and plans
import { Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { ChatMessage, ListResponse } from '../../core/models';
import { ToastService } from '../../core/toast.service';

interface UserRow {
  user_id: number; full_name: string; email: string; role: string; plan: string | null; is_blocked: boolean;
  credits_used: number; credits_limit: number; data_used_bytes: number; conversations: number;
  last_active_at: string | null; created_at: string;
}
interface Conv { conversation_id: number; title: string; messages: number; updated_at: string }
interface UserDetail extends UserRow {
  plan_id: number | null; credits_override: number | null; daily_limit_override: number | null;
  data_limit_mb_override: number | null; daily_limit: number; data_limit_bytes: number; messages_today: number;
  admin_note: string | null; checklists: number; conversation_list: Conv[];
}
interface Plan { plan_id: number; name: string }

@Component({
  selector: 'app-admin-users',
  imports: [FormsModule, DatePipe],
  styleUrls: ['./admin.scss', './users.scss'],
  templateUrl: './users.html',
})
export class AdminUsers implements OnInit {
  private api = inject(ApiService);
  private toast = inject(ToastService);

  protected rows = signal<UserRow[]>([]);
  protected total = signal(0);
  protected plans = signal<Plan[]>([]);
  protected q = '';
  protected sel = signal<UserDetail | null>(null);
  protected form = { plan_id: null as number | null, credits: '' as string | number, daily: '' as string | number, data: '' as string | number, note: '' };
  protected chat = signal<{ title: string; messages: ChatMessage[] } | null>(null);
  protected error = signal('');

  ngOnInit() {
    this.load();
    this.api.get<ListResponse<Plan>>('/admin/plans').subscribe((r) => this.plans.set(r.items));
  }

  protected load() {
    this.api.get<ListResponse<UserRow>>('/admin/users', { q: this.q.trim(), limit: 100 }).subscribe({
      next: (r) => {
        this.rows.set(r.items);
        this.total.set(r.total);
      },
      error: (e) => this.error.set(e.message),
    });
  }

  protected open(u: UserRow) {
    this.chat.set(null);
    this.api.get<UserDetail>(`/admin/users/${u.user_id}`).subscribe({
      next: (d) => this.fill(d),
      error: (e) => this.toast.error(e.message),
    });
  }

  private fill(d: UserDetail) {
    this.sel.set(d);
    this.form = {
      plan_id: d.plan_id,
      credits: d.credits_override ?? '',
      daily: d.daily_limit_override ?? '',
      data: d.data_limit_mb_override ?? '',
      note: d.admin_note ?? '',
    };
  }

  private num(v: string | number): number | null {
    return v === '' || v === null ? null : Number(v);
  }

  protected save() {
    const u = this.sel();
    if (!u) return;
    this.api
      .patch<UserDetail>(`/admin/users/${u.user_id}`, {
        plan_id: this.form.plan_id,
        credits_override: this.num(this.form.credits),
        daily_limit_override: this.num(this.form.daily),
        data_limit_mb_override: this.num(this.form.data),
        admin_note: this.form.note || null,
      })
      .subscribe({
        next: (d) => {
          this.fill(d);
          this.toast.ok('User updated.');
          this.load();
        },
        error: (e) => this.toast.error(e.message),
      });
  }

  protected patch(body: object, message: string) {
    const u = this.sel();
    if (!u) return;
    this.api.patch<UserDetail>(`/admin/users/${u.user_id}`, body).subscribe({
      next: (d) => {
        this.fill(d);
        this.toast.ok(message);
        this.load();
      },
      error: (e) => this.toast.error(e.message),
    });
  }

  protected readChat(c: Conv) {
    const u = this.sel();
    if (!u) return;
    this.api.get<{ title: string; messages: ChatMessage[] }>(`/admin/users/${u.user_id}/conversations/${c.conversation_id}`).subscribe({
      next: (d) => this.chat.set(d),
      error: (e) => this.toast.error(e.message),
    });
  }

  protected remove() {
    const u = this.sel();
    if (!u || !confirmedDelete(this.confirming)) return;
    this.api.delete(`/admin/users/${u.user_id}`).subscribe({
      next: () => {
        this.sel.set(null);
        this.confirming.set(false);
        this.toast.ok('User deleted.');
        this.load();
      },
      error: (e) => this.toast.error(e.message),
    });
  }
  protected confirming = signal(false);

  protected mb(b: number) {
    return (b / 1048576).toFixed(2);
  }
}

function confirmedDelete(flag: { (): boolean; set(v: boolean): void }): boolean {
  if (flag()) return true;
  flag.set(true);
  return false;
}
