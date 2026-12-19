import { describe, expect, it } from 'vitest';
import { absoluteUrl } from './config';

describe('absoluteUrl', () => {
  it('returns null for empty values', () => {
    expect(absoluteUrl(null)).toBeNull();
    expect(absoluteUrl('')).toBeNull();
  });
  it('keeps full addresses as they are', () => {
    expect(absoluteUrl('https://www.gov.lk/a.pdf')).toBe('https://www.gov.lk/a.pdf');
  });
  it('adds the server address to backend paths', () => {
    expect(absoluteUrl('/api/v1/documents/3/download')).toMatch(/^https?:\/\/.+\/api\/v1\/documents\/3\/download$/);
  });
});
