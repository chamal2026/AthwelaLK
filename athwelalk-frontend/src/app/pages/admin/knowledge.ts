import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { ListResponse } from '../../core/models';
import { ToastService } from '../../core/toast.service';

interface Dept { department_id: number; department_name: string; website: string | null; phone: string | null; email: string | null }
interface Svc { service_id: number; department_id: number; department_name: string; service_name: string; description: string | null; processing_days: number | null; official_source_url: string | null; last_verified_date: string | null }
interface Req { service_requirement_id: number; title: string; how_to_obtain: string | null; scenario: string; is_mandatory: boolean }
interface FormRow { form_id: number; form_name: string; form_url: string; has_guide: boolean }
interface SvcDetail extends Svc { requirements: Req[]; forms: FormRow[] }
interface Office { office_id: number; department_id: number; office_name: string; address: string | null; district: string | null; latitude: number | null; longitude: number | null; opening_hours: string | null; phone: string | null; service_ids: number[] }

@Component({
  selector: 'app-admin-knowledge',
  imports: [FormsModule],
  styleUrls: ['./admin.scss', './knowledge.scss'],
  templateUrl: './knowledge.html',
})
export class AdminKnowledge implements OnInit {
  private api = inject(ApiService);
  private toast = inject(ToastService);

  protected tab = signal<'services' | 'departments' | 'offices'>('services');
  protected depts = signal<Dept[]>([]);
  protected svcs = signal<Svc[]>([]);
  protected offices = signal<Office[]>([]);
  protected detail = signal<SvcDetail | null>(null);
  protected q = '';

  protected dForm: Partial<Dept> & { department_name: string } = { department_name: '' };
  protected sForm = this.blankService();
  protected sEditing = signal<number | null>(null);
  protected rForm = { title: '', how_to_obtain: '', scenario: 'general', is_mandatory: true };
  protected fForm = { form_name: '', form_url: '' };
  protected guideFor = signal<FormRow | null>(null);
  protected gForm = { title: '', steps: '', tips: '' };
  protected oForm = this.blankOffice();
  protected oEditing = signal<number | null>(null);

  ngOnInit() {
    this.loadDepts();
    this.loadServices();
    this.loadOffices();
  }

  private blankService() {
    return { department_id: 0, service_name: '', description: '', processing_days: null as number | null, official_source_url: '', last_verified_date: '' };
  }
  private blankOffice() {
    return { department_id: 0, office_name: '', address: '', district: '', latitude: null as number | null, longitude: null as number | null, opening_hours: '', phone: '', service_ids_text: '' };
  }
  private blank<T extends object>(o: T): T {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(o)) out[k] = v === '' ? null : v;
    return out as T;
  }

  // departments
  private loadDepts() {
    this.api.get<ListResponse<Dept>>('/admin/departments').subscribe((r) => this.depts.set(r.items));
  }
  protected saveDept() {
    const id = this.dForm.department_id;
    const body = this.blank({ department_name: this.dForm.department_name, website: this.dForm.website ?? '', phone: this.dForm.phone ?? '', email: this.dForm.email ?? '' });
    (id ? this.api.put(`/admin/departments/${id}`, body) : this.api.post('/admin/departments', body)).subscribe({
      next: () => {
        this.dForm = { department_name: '' };
        this.loadDepts();
        this.toast.ok('Department saved.');
      },
      error: (e) => this.toast.error(e.message),
    });
  }
  protected editDept(d: Dept) {
    this.dForm = { ...d };
  }
  protected removeDept(d: Dept) {
    this.api.delete(`/admin/departments/${d.department_id}`).subscribe({
      next: () => this.loadDepts(),
      error: (e) => this.toast.error(e.message),
    });
  }

  // services
  protected loadServices() {
    this.api.get<ListResponse<Svc>>('/admin/services', { q: this.q.trim(), limit: 100 }).subscribe((r) => this.svcs.set(r.items));
  }
  protected openService(s: Svc) {
    this.api.get<SvcDetail>(`/admin/services/${s.service_id}`).subscribe((d) => {
      this.detail.set(d);
      this.guideFor.set(null);
    });
  }
  protected editService(d: Svc) {
    this.sEditing.set(d.service_id);
    this.sForm = { department_id: d.department_id, service_name: d.service_name, description: d.description ?? '', processing_days: d.processing_days, official_source_url: d.official_source_url ?? '', last_verified_date: d.last_verified_date ?? '' };
  }
  protected saveService() {
    const id = this.sEditing();
    const body = this.blank({ ...this.sForm, department_id: Number(this.sForm.department_id) });
    (id ? this.api.put<SvcDetail>(`/admin/services/${id}`, body) : this.api.post<SvcDetail>('/admin/services', body)).subscribe({
      next: (d) => {
        this.sForm = this.blankService();
        this.sEditing.set(null);
        this.loadServices();
        this.detail.set(d);
        this.toast.ok('Service saved.');
      },
      error: (e) => this.toast.error(e.message),
    });
  }
  protected removeService(d: Svc) {
    this.api.delete(`/admin/services/${d.service_id}`).subscribe({
      next: () => {
        if (this.detail()?.service_id === d.service_id) this.detail.set(null);
        this.loadServices();
        this.toast.ok('Service deleted.');
      },
      error: (e) => this.toast.error(e.message),
    });
  }
  private reload() {
    const d = this.detail();
    if (d) this.api.get<SvcDetail>(`/admin/services/${d.service_id}`).subscribe((x) => this.detail.set(x));
  }

  // requirements and forms
  protected addReq() {
    const d = this.detail();
    if (!d) return;
    this.api.post(`/admin/services/${d.service_id}/requirements`, this.blank(this.rForm)).subscribe({
      next: () => {
        this.rForm = { title: '', how_to_obtain: '', scenario: 'general', is_mandatory: true };
        this.reload();
      },
      error: (e) => this.toast.error(e.message),
    });
  }
  protected removeReq(r: Req) {
    this.api.delete(`/admin/service-requirements/${r.service_requirement_id}`).subscribe({ next: () => this.reload(), error: (e) => this.toast.error(e.message) });
  }
  protected addForm() {
    const d = this.detail();
    if (!d) return;
    this.api.post(`/admin/services/${d.service_id}/forms`, this.fForm).subscribe({
      next: () => {
        this.fForm = { form_name: '', form_url: '' };
        this.reload();
      },
      error: (e) => this.toast.error(e.message),
    });
  }
  protected removeForm(f: FormRow) {
    this.api.delete(`/admin/forms/${f.form_id}`).subscribe({ next: () => this.reload(), error: (e) => this.toast.error(e.message) });
  }
  protected openGuide(f: FormRow) {
    this.guideFor.set(f);
    this.gForm = { title: 'How to fill: ' + f.form_name, steps: '', tips: '' };
    if (f.has_guide) {
      this.api.get<{ title: string; steps: string; tips: string | null }>(`/admin/forms/${f.form_id}/guide`).subscribe((g) => (this.gForm = { title: g.title, steps: g.steps, tips: g.tips ?? '' }));
    }
  }
  protected saveGuide() {
    const f = this.guideFor();
    if (!f) return;
    this.api.put(`/admin/forms/${f.form_id}/guide`, { ...this.gForm, tips: this.gForm.tips || null }).subscribe({
      next: () => {
        this.toast.ok('Guide saved.');
        this.guideFor.set(null);
        this.reload();
      },
      error: (e) => this.toast.error(e.message),
    });
  }

  // offices
  private loadOffices() {
    this.api.get<ListResponse<Office>>('/admin/offices', { limit: 100 }).subscribe((r) => this.offices.set(r.items));
  }
  protected editOffice(o: Office) {
    this.oEditing.set(o.office_id);
    this.oForm = { department_id: o.department_id, office_name: o.office_name, address: o.address ?? '', district: o.district ?? '', latitude: o.latitude, longitude: o.longitude, opening_hours: o.opening_hours ?? '', phone: o.phone ?? '', service_ids_text: o.service_ids.join(', ') };
  }
  protected saveOffice() {
    const { service_ids_text, ...rest } = this.oForm;
    const ids = service_ids_text.split(',').map((s) => Number(s.trim())).filter((n) => n > 0);
    const body = { ...this.blank(rest), department_id: Number(rest.department_id), service_ids: ids };
    const id = this.oEditing();
    (id ? this.api.put(`/admin/offices/${id}`, body) : this.api.post('/admin/offices', body)).subscribe({
      next: () => {
        this.oForm = this.blankOffice();
        this.oEditing.set(null);
        this.loadOffices();
        this.toast.ok('Office saved.');
      },
      error: (e) => this.toast.error(e.message),
    });
  }
  protected removeOffice(o: Office) {
    this.api.delete(`/admin/offices/${o.office_id}`).subscribe({ next: () => this.loadOffices(), error: (e) => this.toast.error(e.message) });
  }
}
