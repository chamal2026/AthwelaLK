import { Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { ApiProblem, ApiService } from '../../core/api.service';
import { API_BASE } from '../../core/config';
import { ListResponse } from '../../core/models';
import { ToastService } from '../../core/toast.service';

interface Doc {
  document_id: number; title: string; description: string | null; category: string | null; source_name: string | null;
  source_url: string | null; file_name: string | null; has_file: boolean; mime_type: string | null; size_bytes: number;
  service_id: number | null; is_published: boolean; fetched_at: string | null; refresh_hours: number | null; text_length: number;
}
interface Source { source_id: number; name: string; domain: string; start_url: string | null; is_enabled: boolean; last_synced_at: string | null; last_sync_note: string | null }
interface SyncResult { source: string; page: boolean; added: number; skipped: number; errors: string[] }
interface Link { title: string; url: string; file_name: string }

@Component({
  selector: 'app-admin-documents',
  imports: [FormsModule, DatePipe],
  styleUrl: './admin.scss',
  template: `
    <h2>Documents</h2>
    <p class="muted">The local document store. The chat finds, quotes and offers these for download. Add files by hand (for example regional or village office documents) or fetch them from an allowed official website.</p>

    <div class="grid2">
      <form class="panel" (ngSubmit)="upload()" #uf="ngForm">
        <h3>Upload a file</h3>
        <label class="field">Title<input name="t" [(ngModel)]="up.title" required maxlength="200" /></label>
        <div class="grid2">
          <label class="field">Category<input name="c" [(ngModel)]="up.category" placeholder="form, guide, notice..." maxlength="60" /></label>
          <label class="field">Service ID <span class="hint">(optional)</span><input name="s" type="number" min="1" [(ngModel)]="up.service_id" /></label>
        </div>
        <label class="field">Description<input name="d" [(ngModel)]="up.description" /></label>
        <label class="field">File (PDF, Word, text)<input type="file" (change)="pick($event)" required /></label>
        <button class="btn btn-primary" [disabled]="uf.invalid || !file || busy()">Upload</button>
      </form>

      <form class="panel" (ngSubmit)="fetchUrl()" #ff="ngForm">
        <h3>Fetch from an official website</h3>
        <label class="field">Address (URL)<input name="u" [(ngModel)]="im.url" required placeholder="https://www.example.gov.lk/forms/application.pdf" /></label>
        <label class="field">Title <span class="hint">(optional)</span><input name="t" [(ngModel)]="im.title" /></label>
        <div class="grid2">
          <label class="field">Service ID <span class="hint">(optional)</span><input name="s" type="number" min="1" [(ngModel)]="im.service_id" /></label>
          <label class="field">Refresh every (hours) <span class="hint">(blank = never)</span><input name="r" type="number" min="1" [(ngModel)]="im.refresh_hours" /></label>
        </div>
        <div class="mini">
          <button class="btn btn-primary" [disabled]="ff.invalid || busy()">Download and save</button>
          <button type="button" class="btn btn-ghost" [disabled]="!im.url || busy()" (click)="discover()">List files on this page</button>
        </div>
        @if (links().length) {
          <div class="links">
            <b>Files found:</b>
            @for (l of links(); track l.url) {
              <button type="button" class="linkrow" (click)="im.url = l.url; im.title = l.title">{{ l.title }} <span class="muted small">{{ l.file_name }}</span></button>
            }
          </div>
        }
      </form>
    </div>

    <div class="table-wrap gap">
      <table class="data">
        <thead><tr><th>Title</th><th>Source</th><th>Size</th><th>Last fetched</th><th>Visible</th><th></th></tr></thead>
        <tbody>
          @for (d of docs(); track d.document_id) {
            <tr>
              <td><b>{{ d.title }}</b><br /><span class="muted small">{{ d.category }} @if (d.service_id) { · service {{ d.service_id }} } · searchable text: {{ d.text_length }} chars</span></td>
              <td class="small">{{ d.source_name }}<br />@if (d.source_url) { <a [href]="d.source_url" target="_blank" rel="noopener">open</a> }</td>
              <td>{{ d.has_file ? kb(d.size_bytes) : 'link only' }}</td>
              <td class="small">{{ d.fetched_at ? (d.fetched_at | date: 'short') : '-' }}</td>
              <td><label class="switch" [attr.aria-label]="'Publish ' + d.title"><input type="checkbox" [checked]="d.is_published" (change)="publish(d)" /><span></span></label></td>
              <td class="mini">
                @if (d.source_url) { <button class="btn btn-ghost btn-sm" (click)="refresh(d)">Refresh</button> }
                <button class="btn btn-danger btn-sm" (click)="remove(d)">Delete</button>
              </td>
            </tr>
          } @empty { <tr><td colspan="6" class="empty">No documents yet.</td></tr> }
        </tbody>
      </table>
    </div>

    <h2 class="gap">Allowed official websites</h2>
    <p class="muted">The system only downloads from these websites (and their sub-pages). This list is private and is not shown on the public site.</p>
    <div class="table-wrap">
      <table class="data">
        <thead><tr><th>Name</th><th>Start page</th><th>Last synced</th><th>Enabled</th><th></th></tr></thead>
        <tbody>
          @for (s of sources(); track s.source_id) {
            <tr>
              <td><b>{{ s.name }}</b><br /><code>{{ s.domain }}</code></td>
              <td class="small">@if (s.start_url) { <a [href]="s.start_url" target="_blank" rel="noopener">{{ s.start_url }}</a> }</td>
              <td class="small">{{ s.last_synced_at ? (s.last_synced_at | date: 'short') : 'never' }}<br /><span class="muted">{{ s.last_sync_note }}</span></td>
              <td><label class="switch" [attr.aria-label]="'Enable ' + s.domain"><input type="checkbox" [checked]="s.is_enabled" (change)="toggleSource(s)" /><span></span></label></td>
              <td class="mini">
                <button class="btn btn-primary btn-sm" [disabled]="!s.is_enabled || syncing() !== null" (click)="sync(s)">{{ syncing() === s.source_id ? 'Syncing...' : 'Sync now' }}</button>
                <button class="btn btn-danger btn-sm" (click)="removeSource(s)">Remove</button>
              </td>
            </tr>
          }
        </tbody>
      </table>
    </div>
    <div class="gap2"><button type="button" class="btn btn-ghost" [disabled]="syncing() !== null" (click)="syncAll()">Sync all enabled websites</button>
      <span class="muted small"> Reads each start page, saves a searchable copy and downloads the documents it links to.</span></div>
    <form class="bar gap2" (ngSubmit)="addSource()" #sf="ngForm">
      <input name="n" [(ngModel)]="src.name" required placeholder="Name" />
      <input name="d" [(ngModel)]="src.domain" required placeholder="domain, e.g. example.gov.lk" pattern="[a-z0-9.-]+\\.[a-z]{2,}" />
      <input name="u" [(ngModel)]="src.start_url" placeholder="start page (optional) https://..." />
      <button class="btn btn-ghost" [disabled]="sf.invalid">Add website</button>
    </form>
  `,
  styles: `
    .gap { margin-top: 28px; }
    .gap2 { margin-top: 14px; }
    .mini { display: flex; gap: 6px; flex-wrap: wrap; }
    .links { margin-top: 14px; display: grid; gap: 6px; max-height: 220px; overflow-y: auto; }
    .linkrow { text-align: left; background: var(--c-mist); border: 1px solid var(--c-line); border-radius: 10px; padding: 8px 12px; cursor: pointer; font: inherit; }
    .linkrow:hover { border-color: var(--c-blue); }
    code { background: var(--c-mist); padding: 2px 6px; border-radius: 6px; }
  `,
})
export class AdminDocuments implements OnInit {
  private api = inject(ApiService);
  private http = inject(HttpClient);
  private toast = inject(ToastService);

  protected docs = signal<Doc[]>([]);
  protected sources = signal<Source[]>([]);
  protected links = signal<Link[]>([]);
  protected busy = signal(false);
  protected file: File | null = null;
  protected up = { title: '', category: '', description: '', service_id: null as number | null };
  protected im = { url: '', title: '', service_id: null as number | null, refresh_hours: null as number | null };
  protected src = { name: '', domain: '', start_url: '' };
  protected syncing = signal<number | null>(null);

  ngOnInit() {
    this.load();
    this.loadSources();
  }
  private load() {
    this.api.get<ListResponse<Doc>>('/admin/documents', { limit: 100 }).subscribe((r) => this.docs.set(r.items));
  }
  private loadSources() {
    this.api.get<ListResponse<Source>>('/admin/sources').subscribe((r) => this.sources.set(r.items));
  }
  protected kb(b: number) {
    return b > 1048576 ? (b / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(b / 1024)) + ' KB';
  }
  protected pick(e: Event) {
    this.file = (e.target as HTMLInputElement).files?.[0] ?? null;
  }

  protected upload() {
    if (!this.file) return;
    const form = new FormData();
    form.append('file', this.file);
    form.append('title', this.up.title);
    if (this.up.category) form.append('category', this.up.category);
    if (this.up.description) form.append('description', this.up.description);
    if (this.up.service_id) form.append('service_id', String(this.up.service_id));
    this.busy.set(true);
    this.http.post(`${API_BASE}/admin/documents/upload`, form).subscribe({
      next: () => {
        this.busy.set(false);
        this.toast.ok('Document uploaded.');
        this.up = { title: '', category: '', description: '', service_id: null };
        this.file = null;
        this.load();
      },
      error: (e) => {
        this.busy.set(false);
        this.toast.error(e.error?.error?.message ?? 'Upload failed.');
      },
    });
  }

  protected fetchUrl() {
    this.busy.set(true);
    this.api
      .post('/admin/documents/import-url', { url: this.im.url.trim(), title: this.im.title || null, service_id: this.im.service_id, refresh_hours: this.im.refresh_hours })
      .subscribe({
        next: () => {
          this.busy.set(false);
          this.toast.ok('Document downloaded and saved.');
          this.im = { url: '', title: '', service_id: null, refresh_hours: null };
          this.load();
        },
        error: (e: ApiProblem) => {
          this.busy.set(false);
          this.toast.error(e.message);
        },
      });
  }

  protected discover() {
    this.busy.set(true);
    this.api.post<ListResponse<Link>>('/admin/documents/discover', { url: this.im.url.trim() }).subscribe({
      next: (r) => {
        this.busy.set(false);
        this.links.set(r.items);
        if (!r.items.length) this.toast.ok('No downloadable files were found on that page.');
      },
      error: (e: ApiProblem) => {
        this.busy.set(false);
        this.toast.error(e.message);
      },
    });
  }

  protected publish(d: Doc) {
    this.api.patch<Doc>(`/admin/documents/${d.document_id}`, { is_published: !d.is_published }).subscribe({
      next: (u) => this.docs.update((l) => l.map((x) => (x.document_id === u.document_id ? u : x))),
      error: (e) => this.toast.error(e.message),
    });
  }
  protected refresh(d: Doc) {
    this.api.post<{ message: string }>(`/admin/documents/${d.document_id}/refresh`).subscribe({
      next: (r) => {
        this.toast.ok(r.message);
        this.load();
      },
      error: (e) => this.toast.error(e.message),
    });
  }
  protected remove(d: Doc) {
    this.api.delete(`/admin/documents/${d.document_id}`).subscribe({
      next: () => this.docs.update((l) => l.filter((x) => x.document_id !== d.document_id)),
      error: (e) => this.toast.error(e.message),
    });
  }

  protected addSource() {
    this.api.post('/admin/sources', { name: this.src.name, domain: this.src.domain.trim().toLowerCase(), start_url: this.src.start_url.trim() || null, is_enabled: true }).subscribe({
      next: () => {
        this.src = { name: '', domain: '', start_url: '' };
        this.loadSources();
      },
      error: (e) => this.toast.error(e.message),
    });
  }
  protected toggleSource(s: Source) {
    this.api.put(`/admin/sources/${s.source_id}`, { name: s.name, domain: s.domain, start_url: s.start_url, is_enabled: !s.is_enabled }).subscribe({
      next: () => this.loadSources(),
      error: (e) => this.toast.error(e.message),
    });
  }
  private report(r: SyncResult) {
    const bad = r.errors.length ? `, ${r.errors.length} failed` : '';
    this.toast.ok(`${r.source}: ${r.added} new document(s), ${r.skipped} already saved${bad}.`);
  }
  protected sync(s: Source) {
    this.syncing.set(s.source_id);
    this.api.post<SyncResult>(`/admin/sources/${s.source_id}/sync`).subscribe({
      next: (r) => {
        this.syncing.set(null);
        r.errors.length && !r.added && !r.page ? this.toast.error(`${r.source}: ${r.errors[0]}`) : this.report(r);
        this.loadSources();
        this.load();
      },
      error: (e: ApiProblem) => {
        this.syncing.set(null);
        this.toast.error(e.message);
      },
    });
  }
  protected syncAll() {
    this.syncing.set(-1);
    this.api.post<ListResponse<SyncResult>>('/admin/sources-sync-all').subscribe({
      next: (r) => {
        this.syncing.set(null);
        r.items.forEach((x) => (x.errors.length && !x.added && !x.page ? this.toast.error(`${x.source}: ${x.errors[0]}`) : this.report(x)));
        this.loadSources();
        this.load();
      },
      error: (e: ApiProblem) => {
        this.syncing.set(null);
        this.toast.error(e.message);
      },
    });
  }
  protected removeSource(s: Source) {
    this.api.delete(`/admin/sources/${s.source_id}`).subscribe({ next: () => this.loadSources(), error: (e) => this.toast.error(e.message) });
  }
}
