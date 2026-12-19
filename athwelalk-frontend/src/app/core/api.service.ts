import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, catchError, throwError } from 'rxjs';
import { API_BASE } from './config';
import { ApiErrorBody } from './models';

/** A readable error. `code` is the machine word from the API (for example "feature_locked"). */
export class ApiProblem extends Error {
  constructor(
    public code: string,
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

function toProblem(err: HttpErrorResponse): ApiProblem {
  const body = err.error as ApiErrorBody | null;
  if (body?.error) {
    const first = body.error.details?.[0];
    const text = first ? `${body.error.message} (${first.field}: ${first.message})` : body.error.message;
    return new ApiProblem(body.error.code, text, err.status);
  }
  if (err.status === 0) {
    return new ApiProblem('offline', 'Cannot reach the server. Please check your connection and try again.', 0);
  }
  return new ApiProblem('error', 'Something went wrong. Please try again.', err.status);
}

/** Thin wrapper around HttpClient: adds the base address and turns errors into ApiProblem. */
@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);

  private wrap<T>(obs: Observable<T>): Observable<T> {
    return obs.pipe(catchError((e: HttpErrorResponse) => throwError(() => toProblem(e))));
  }

  get<T>(path: string, params: Record<string, string | number | boolean | null | undefined> = {}) {
    let p = new HttpParams();
    for (const [k, v] of Object.entries(params)) if (v !== null && v !== undefined && v !== '') p = p.set(k, String(v));
    return this.wrap(this.http.get<T>(API_BASE + path, { params: p }));
  }
  post<T>(path: string, body: unknown = {}) {
    return this.wrap(this.http.post<T>(API_BASE + path, body));
  }
  put<T>(path: string, body: unknown) {
    return this.wrap(this.http.put<T>(API_BASE + path, body));
  }
  patch<T>(path: string, body: unknown) {
    return this.wrap(this.http.patch<T>(API_BASE + path, body));
  }
  delete<T>(path: string) {
    return this.wrap(this.http.delete<T>(API_BASE + path));
  }
}
