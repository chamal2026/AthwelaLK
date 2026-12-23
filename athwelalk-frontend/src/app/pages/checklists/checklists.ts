// List of the user's checklists
import { Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { ChecklistSummary, ListResponse } from '../../core/models';
import { ToastService } from '../../core/toast.service';

@Component({
  selector: 'app-checklists',
  imports: [RouterLink, DatePipe],
  templateUrl: './checklists.html',
  styleUrl: './checklists.scss',
})
export class Checklists implements OnInit {
  private api = inject(ApiService);
  private toast = inject(ToastService);

  protected tab = signal<'todo' | 'done'>('todo');
  protected all = signal<ChecklistSummary[]>([]);
  protected loading = signal(true);
  protected error = signal('');
  protected confirmId = signal<number | null>(null);

  protected shown = () => this.all().filter((c) => c.status === this.tab());
  protected count = (s: 'todo' | 'done') => this.all().filter((c) => c.status === s).length;

  ngOnInit() {
    this.api.get<ListResponse<ChecklistSummary>>('/checklists').subscribe({
      next: (r) => {
        this.all.set(r.items);
        this.loading.set(false);
      },
      error: (e) => {
        this.loading.set(false);
        this.error.set(e.message);
      },
    });
  }

  protected remove(c: ChecklistSummary) {
    this.api.delete(`/checklists/${c.checklist_id}`).subscribe({
      next: () => {
        this.all.update((l) => l.filter((x) => x.checklist_id !== c.checklist_id));
        this.confirmId.set(null);
        this.toast.ok('Checklist deleted.');
      },
      error: (e) => this.toast.error(e.message),
    });
  }
}
