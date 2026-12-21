// One checklist: tick items, progress, guides
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ApiProblem, ApiService } from '../../core/api.service';
import { absoluteUrl } from '../../core/config';
import { ChecklistDetail, ChecklistItem, Guide } from '../../core/models';
import { ToastService } from '../../core/toast.service';

import { Icon } from '../../shared/icon';
@Component({
  selector: 'app-checklist-detail',
  imports: [Icon, RouterLink, FormsModule],
  templateUrl: './checklist-detail.html',
  styleUrl: './checklist-detail.scss',
})
export class ChecklistDetailPage implements OnInit {
  private api = inject(ApiService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private toast = inject(ToastService);

  protected cl = signal<ChecklistDetail | null>(null);
  protected error = signal('');
  protected busy = signal(false);
  protected guide = signal<Guide | null>(null);
  protected guideLoading = signal(false);
  protected editing = signal(false);
  protected titleDraft = '';
  protected confirmDelete = signal(false);

  protected todo = computed(() => this.cl()?.items.filter((i) => !i.is_done) ?? []);
  protected done = computed(() => this.cl()?.items.filter((i) => i.is_done) ?? []);
  protected complete = computed(() => !!this.cl() && this.cl()!.progress.left === 0 && this.cl()!.progress.total > 0);

  private id = 0;

  ngOnInit() {
    this.id = Number(this.route.snapshot.paramMap.get('id'));
    this.api.get<ChecklistDetail>(`/checklists/${this.id}`).subscribe({
      next: (c) => this.cl.set(c),
      error: (e: ApiProblem) => {
        if (e.status === 404) this.router.navigateByUrl('/checklist');
        else this.error.set(e.message);
      },
    });
  }

  protected toggle(item: ChecklistItem, value: boolean) {
    this.api.patch<ChecklistDetail>(`/checklists/${this.id}/items/${item.item_id}`, { is_done: value }).subscribe({
      next: (c) => this.cl.set(c),
      error: (e) => this.toast.error(e.message),
    });
  }

  protected markDone() {
    this.busy.set(true);
    this.api.post<ChecklistDetail>(`/checklists/${this.id}/done`).subscribe({
      next: (c) => {
        this.busy.set(false);
        this.cl.set(c);
        this.toast.ok('Well done! The checklist is complete.');
      },
      error: (e) => {
        this.busy.set(false);
        this.toast.error(e.message);
      },
    });
  }

  protected reopen() {
    this.api.post<ChecklistDetail>(`/checklists/${this.id}/reopen`).subscribe({
      next: (c) => this.cl.set(c),
      error: (e) => this.toast.error(e.message),
    });
  }

  protected rename() {
    const title = this.titleDraft.trim();
    this.editing.set(false);
    if (!title || title === this.cl()?.title) return;
    this.api.patch<ChecklistDetail>(`/checklists/${this.id}`, { title }).subscribe({
      next: (c) => this.cl.set(c),
      error: (e) => this.toast.error(e.message),
    });
  }

  protected remove() {
    this.api.delete(`/checklists/${this.id}`).subscribe({
      next: () => {
        this.toast.ok('Checklist deleted.');
        this.router.navigateByUrl('/checklist');
      },
      error: (e) => this.toast.error(e.message),
    });
  }

  protected showGuide(item: ChecklistItem) {
    this.guide.set(null);
    this.guideLoading.set(true);
    this.api.get<Guide>(`/checklists/${this.id}/items/${item.item_id}/guide`).subscribe({
      next: (g) => {
        this.guide.set(g);
        this.guideLoading.set(false);
      },
      error: (e) => {
        this.guideLoading.set(false);
        this.toast.error(e.message);
      },
    });
  }

  protected link(item: ChecklistItem): string | null {
    return absoluteUrl(item.download_url) ?? item.form_url;
  }
}
