// Feature switches read from the API
import { Injectable, inject, signal } from '@angular/core';
import { ApiService } from './api.service';
import { Feature, ListResponse } from './models';

// Feature switches; a missing key counts as "on"
@Injectable({ providedIn: 'root' })
export class FeaturesService {
  private api = inject(ApiService);
  private flags = signal<Record<string, boolean>>({});

  load(): Promise<void> {
    return new Promise((resolve) => {
      this.api.get<ListResponse<Feature>>('/features').subscribe({
        next: (r) => {
          this.flags.set(Object.fromEntries(r.items.map((f) => [f.key, f.is_enabled])));
          resolve();
        },
        error: () => resolve(),
      });
    });
  }

  on(key: string): boolean {
    return this.flags()[key] !== false;
  }
}
