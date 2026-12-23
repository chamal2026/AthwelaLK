// Admin: access page (plans, features, sources)
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { ListResponse } from '../../core/models';
import { ToastService } from '../../core/toast.service';

interface Plan {
  plan_id: number; name: string; description: string | null; monthly_credits: number; daily_message_limit: number;
  data_limit_mb: number; price_label: string; is_default: boolean; users: number;
}
interface Flag { key: string; label: string; description: string | null; is_enabled: boolean }

const BLANK = { name: '', description: '', monthly_credits: 100, daily_message_limit: 30, data_limit_mb: 50, price_label: 'Free', is_default: false };

@Component({
  selector: 'app-admin-access',
  imports: [FormsModule],
  styleUrl: './admin.scss',
  template: `
    <h2>Features</h2>
    <p class="muted">Lock a feature to switch it off for everyone. People see a polite "not available" message.</p>
    <div class="panel flags">
      @for (f of flags(); track f.key) {
        <div class="flag">
          <div><b>{{ f.label }}</b><br /><span class="muted small">{{ f.description }}</span></div>
          <label class="switch" [attr.aria-label]="f.label">
            <input type="checkbox" [checked]="f.is_enabled" (change)="toggle(f)" />
            <span></span>
          </label>
        </div>
      }
    </div>

    <h2 class="gap">Plans and limits</h2>
    <p class="muted">Each user is on a plan. Credits and data reset every month. You can also override limits for one user on the Users page.</p>
    <div class="table-wrap">
      <table class="data">
        <thead><tr><th>Plan</th><th>Credits / month</th><th>Messages / day</th><th>Data (MB)</th><th>Users</th><th></th></tr></thead>
        <tbody>
          @for (p of plans(); track p.plan_id) {
            <tr>
              <td><b>{{ p.name }}</b> @if (p.is_default) { <span class="tag ok">default</span> }<br /><span class="muted small">{{ p.price_label }}</span></td>
              <td>{{ p.monthly_credits }}</td><td>{{ p.daily_message_limit }}</td><td>{{ p.data_limit_mb }}</td><td>{{ p.users }}</td>
              <td class="mini"><button class="btn btn-ghost btn-sm" (click)="edit(p)">Edit</button>
                @if (!p.is_default) { <button class="btn btn-danger btn-sm" (click)="remove(p)">Delete</button> }</td>
            </tr>
          }
        </tbody>
      </table>
    </div>

    <form class="panel gap" (ngSubmit)="save()" #f="ngForm">
      <h3>{{ editingId() ? 'Edit plan' : 'Add a plan' }}</h3>
      <div class="grid2">
        <label class="field">Name<input name="n" [(ngModel)]="form.name" required maxlength="50" /></label>
        <label class="field">Price label<input name="pl" [(ngModel)]="form.price_label" maxlength="50" /></label>
      </div>
      <label class="field">Description<input name="d" [(ngModel)]="form.description" /></label>
      <div class="grid3">
        <label class="field">Credits / month<input type="number" min="0" name="c" [(ngModel)]="form.monthly_credits" required /></label>
        <label class="field">Messages / day<input type="number" min="0" name="m" [(ngModel)]="form.daily_message_limit" required /></label>
        <label class="field">Data MB / month<input type="number" min="0" name="mb" [(ngModel)]="form.data_limit_mb" required /></label>
      </div>
      <label class="check"><input type="checkbox" name="def" [(ngModel)]="form.is_default" /> New users start on this plan</label>
      <div class="mini">
        <button class="btn btn-primary" [disabled]="f.invalid">{{ editingId() ? 'Save plan' : 'Add plan' }}</button>
        @if (editingId()) { <button type="button" class="btn btn-ghost" (click)="reset()">Cancel</button> }
      </div>
    </form>
    <p class="muted small">Costs: a chat message uses 1 credit, a live look-up of an official page +2, a translation +1.</p>
  `,
  styles: `
    .flags { padding: 6px 20px; }
    .flag { display: flex; justify-content: space-between; align-items: center; gap: 16px; padding: 14px 0; border-top: 1px solid var(--c-line); }
    .flag:first-child { border-top: 0; }
    .gap { margin-top: 32px; }
    .check { display: flex; align-items: center; gap: 8px; margin-bottom: 14px; font-size: 0.92rem; }
  `,
})
export class AdminAccess implements OnInit {
  private api = inject(ApiService);
  private toast = inject(ToastService);
  protected flags = signal<Flag[]>([]);
  protected plans = signal<Plan[]>([]);
  protected editingId = signal<number | null>(null);
  protected form = { ...BLANK };

  ngOnInit() {
    this.load();
  }

  private load() {
    this.api.get<ListResponse<Flag>>('/admin/features').subscribe((r) => this.flags.set(r.items));
    this.api.get<ListResponse<Plan>>('/admin/plans').subscribe((r) => this.plans.set(r.items));
  }

  protected toggle(f: Flag) {
    this.api.patch<Flag>(`/admin/features/${f.key}`, { is_enabled: !f.is_enabled }).subscribe({
      next: (u) => {
        this.flags.update((l) => l.map((x) => (x.key === u.key ? u : x)));
        this.toast.ok(`${u.label} is now ${u.is_enabled ? 'on' : 'locked'}.`);
      },
      error: (e) => {
        this.toast.error(e.message);
        this.load();
      },
    });
  }

  protected edit(p: Plan) {
    this.editingId.set(p.plan_id);
    this.form = { name: p.name, description: p.description ?? '', monthly_credits: p.monthly_credits, daily_message_limit: p.daily_message_limit, data_limit_mb: p.data_limit_mb, price_label: p.price_label, is_default: p.is_default };
    window.scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' });
  }

  protected reset() {
    this.editingId.set(null);
    this.form = { ...BLANK };
  }

  protected save() {
    const id = this.editingId();
    const body = { ...this.form, description: this.form.description || null };
    const req = id ? this.api.put(`/admin/plans/${id}`, body) : this.api.post('/admin/plans', body);
    req.subscribe({
      next: () => {
        this.toast.ok('Plan saved.');
        this.reset();
        this.load();
      },
      error: (e) => this.toast.error(e.message),
    });
  }

  protected remove(p: Plan) {
    this.api.delete(`/admin/plans/${p.plan_id}`).subscribe({
      next: () => {
        this.toast.ok('Plan deleted.');
        this.load();
      },
      error: (e) => this.toast.error(e.message),
    });
  }
}
