import { AfterViewInit, Component, ElementRef, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { FeaturesService } from '../../core/features.service';
import { PublicStats } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { Photo } from '../../shared/photo';

type SceneName = 'building' | 'documents' | 'chat' | 'idcards' | 'checklist' | 'map';

import { Icon } from '../../shared/icon';
@Component({
  selector: 'app-home',
  imports: [Icon, RouterLink, FormsModule, Photo],
  templateUrl: './home.html',
  styleUrl: './home.scss',
})
export class Home implements OnInit, AfterViewInit, OnDestroy {
  private api = inject(ApiService);
  private host = inject(ElementRef<HTMLElement>);
  private toast = inject(ToastService);
  protected auth = inject(AuthService);
  protected features = inject(FeaturesService);

  // Background pictures that rotate behind the first screen (3 about government offices and documents).
  protected slides: { photo: string; label: string }[] = [
    { photo: 'hero-1', label: 'A government office in Sri Lanka' },
    { photo: 'hero-2', label: 'People filling in application forms' },
    { photo: 'hero-3', label: 'A citizen speaking with an officer at a counter' },
    { photo: 'hero-4', label: 'Sri Lankan identity card and passport' },
    { photo: 'hero-5', label: 'A family visiting a government office' },
    { photo: 'hero-6', label: 'Colombo city skyline' },
  ];
  protected current = signal(0);

  protected services = [
    { icon: 'chat', title: 'Ask Athwela AI', text: 'Tell the assistant what you need in English, Sinhala or Tamil and get clear steps.' },
    { icon: 'doc', title: 'Documents and forms', text: 'Find the documents each service asks for, and download official forms in one place.' },
    { icon: 'checklist', title: 'Smart checklists', text: 'Turn any answer into a checklist, tick items off and keep track of what is left.' },
    { icon: 'pin', title: 'Office information', text: 'See which office handles your request, with opening hours and contact details.' },
    { icon: 'compass', title: 'Step-by-step help', text: 'Learn what to do next, including how to fill each form correctly.' },
    { icon: 'mic', title: 'Speak your question', text: 'Use your voice instead of typing. Your chats are saved so you can come back later.' },
  ];

  protected stats = signal<PublicStats | null>(null);
  protected shown = signal({ members: 0, conversations: 0, checklists: 0, documents: 0 });
  private timer?: ReturnType<typeof setInterval>;
  private observer?: IntersectionObserver;
  private counted = false;

  protected contact = { name: '', email: '', message: '' };
  protected sending = signal(false);
  protected sent = signal(false);
  protected contactError = signal('');

  ngOnInit() {
    this.timer = setInterval(() => this.current.update((i) => (i + 1) % this.slides.length), 5500);
    this.api.get<PublicStats>('/stats/public').subscribe({
      next: (s) => {
        this.stats.set(s);
        if (this.counted) this.countUp();
      },
      error: () => this.stats.set({ members: 0, conversations: 0, checklists: 0, documents: 0, services: 0 }),
    });
  }

  ngAfterViewInit() {
    const root: HTMLElement = this.host.nativeElement;
    this.observer = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (!e.isIntersecting) continue;
          e.target.classList.add('shown');
          if (e.target.id === 'members') {
            this.counted = true;
            if (this.stats()) this.countUp();
          }
          this.observer?.unobserve(e.target);
        }
      },
      { threshold: 0.18 },
    );
    root.querySelectorAll('.reveal, #members').forEach((el) => this.observer?.observe(el));
  }

  ngOnDestroy() {
    clearInterval(this.timer);
    this.observer?.disconnect();
  }

  protected go(i: number) {
    this.current.set(i);
    clearInterval(this.timer);
    this.timer = setInterval(() => this.current.update((n) => (n + 1) % this.slides.length), 5500);
  }

  /** Counts the numbers up from 0 the first time the section is seen. */
  private countUp() {
    const target = this.stats();
    if (!target) return;
    const start = performance.now();
    const duration = 1600;
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      const ease = 1 - Math.pow(1 - t, 3);
      this.shown.set({
        members: Math.round(target.members * ease),
        conversations: Math.round(target.conversations * ease),
        checklists: Math.round(target.checklists * ease),
        documents: Math.round(target.documents * ease),
      });
      if (t < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  protected send() {
    this.contactError.set('');
    this.sending.set(true);
    this.api.post('/contact', this.contact).subscribe({
      next: () => {
        this.sending.set(false);
        this.sent.set(true);
        this.contact = { name: '', email: '', message: '' };
        this.toast.ok('Thank you! Your message was sent.');
      },
      error: (e) => {
        this.sending.set(false);
        this.contactError.set(e.message);
      },
    });
  }
}
