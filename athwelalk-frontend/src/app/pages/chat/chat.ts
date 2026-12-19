import { Component, ElementRef, OnDestroy, OnInit, ViewChild, computed, effect, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import { ApiProblem, ApiService } from '../../core/api.service';
import { absoluteUrl, API_BASE } from '../../core/config';
import { FeaturesService } from '../../core/features.service';
import {
  ChatMessage, ChecklistDetail, PlanInfo, ConversationDetail, ConversationSummary, ListResponse, SendResult, Source, Usage,
} from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { LANG_CODES, browserRecognition, recorderSupported } from './voice';

const STARTERS = [
  'What documents do I need for a passport?',
  'How do I replace a lost national identity card?',
  'I need a copy of my birth certificate',
  'Where is the nearest registrar office?',
];

import { Icon } from '../../shared/icon';
@Component({
  selector: 'app-chat',
  imports: [Icon, FormsModule, RouterLink],
  templateUrl: './chat.html',
  styleUrl: './chat.scss',
})
export class Chat implements OnInit, OnDestroy {
  private api = inject(ApiService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private toast = inject(ToastService);
  protected features = inject(FeaturesService);

  @ViewChild('scroller') scroller?: ElementRef<HTMLElement>;
  @ViewChild('box') box?: ElementRef<HTMLTextAreaElement>;

  protected history = signal<ConversationSummary[]>([]);
  protected current = signal<ConversationSummary | null>(null);
  protected messages = signal<ChatMessage[]>([]);
  protected usage = signal<Usage | null>(null);
  protected sidebarOpen = signal(false);
  protected plansOpen = signal(false);
  protected plans = signal<PlanInfo[]>([]);
  protected loadingChat = signal(false);
  protected sending = signal(false);
  protected error = signal('');
  protected errorCode = signal('');
  protected draft = '';
  protected renamingId = signal<number | null>(null);
  protected renameText = '';
  protected confirmDeleteId = signal<number | null>(null);
  protected creatingChecklist = signal(false);

  protected starters = STARTERS;
  protected suggestions = computed(() => {
    const last = [...this.messages()].reverse().find((m) => m.role === 'assistant');
    return last?.suggestions?.length ? last.suggestions : this.messages().length ? [] : this.starters;
  });

  // voice
  protected voiceLang = signal<'en' | 'si' | 'ta'>('en');
  protected listening = signal(false);
  protected recording = signal(false);
  protected voiceMode = signal<'browser' | 'server' | 'none'>('none');
  private recognition?: { stop(): void };
  private recorder?: MediaRecorder;
  private paramSub?: Subscription;
  private skipNextLoad: number | null = null;

  constructor() {
    effect(() => {
      this.messages();
      queueMicrotask(() => this.toBottom());
    });
  }

  ngOnInit() {
    this.refreshHistory();
    this.refreshUsage();
    this.detectVoice();
    this.paramSub = this.route.paramMap.subscribe((p) => {
      const id = Number(p.get('id'));
      if (!id) {
        this.current.set(null);
        this.messages.set([]);
        return;
      }
      if (this.skipNextLoad === id) {
        this.skipNextLoad = null;
        return;
      }
      this.openConversation(id);
    });
  }

  ngOnDestroy() {
    this.paramSub?.unsubscribe();
    this.stopVoice();
  }

  // ---------- history ----------
  private refreshHistory() {
    this.api.get<ListResponse<ConversationSummary>>('/chat/conversations').subscribe({
      next: (r) => this.history.set(r.items),
      error: (e) => this.fail(e),
    });
  }

  private refreshUsage() {
    this.api.get<Usage>('/me/usage').subscribe({ next: (u) => this.usage.set(u), error: () => undefined });
  }

  private openConversation(id: number) {
    this.loadingChat.set(true);
    this.error.set('');
    this.api.get<ConversationDetail>(`/chat/conversations/${id}`).subscribe({
      next: (c) => {
        this.current.set(c);
        this.messages.set(c.messages);
        this.loadingChat.set(false);
        this.sidebarOpen.set(false);
      },
      error: (e: ApiProblem) => {
        this.loadingChat.set(false);
        if (e.status === 404) this.router.navigateByUrl('/chat');
        else this.fail(e);
      },
    });
  }

  protected newChat() {
    this.sidebarOpen.set(false);
    this.error.set('');
    this.router.navigateByUrl('/chat');
    setTimeout(() => this.box?.nativeElement.focus());
  }

  protected startRename(c: ConversationSummary, ev: Event) {
    ev.stopPropagation();
    this.renamingId.set(c.conversation_id);
    this.renameText = c.title;
  }

  protected saveRename(c: ConversationSummary) {
    const title = this.renameText.trim();
    this.renamingId.set(null);
    if (!title || title === c.title) return;
    this.api.patch<ConversationSummary>(`/chat/conversations/${c.conversation_id}`, { title }).subscribe({
      next: (u) => {
        this.history.update((h) => h.map((x) => (x.conversation_id === u.conversation_id ? u : x)));
        if (this.current()?.conversation_id === u.conversation_id) this.current.set(u);
      },
      error: (e) => this.fail(e),
    });
  }

  protected askDelete(c: ConversationSummary, ev: Event) {
    ev.stopPropagation();
    this.confirmDeleteId.set(c.conversation_id);
  }

  protected doDelete(c: ConversationSummary, ev: Event) {
    ev.stopPropagation();
    this.api.delete(`/chat/conversations/${c.conversation_id}`).subscribe({
      next: () => {
        this.confirmDeleteId.set(null);
        this.history.update((h) => h.filter((x) => x.conversation_id !== c.conversation_id));
        if (this.current()?.conversation_id === c.conversation_id) this.newChat();
        this.toast.ok('Chat deleted.');
      },
      error: (e: ApiProblem) => {
        this.confirmDeleteId.set(null);
        this.toast.error(e.code === 'conflict' || e.status === 409 ? 'This chat has a checklist. Delete the checklist first.' : e.message);
      },
    });
  }

  // ---------- sending ----------
  protected send(text?: string, hint?: string) {
    const content = (text ?? this.draft).trim();
    if (!content || this.sending()) return;
    this.error.set('');
    this.errorCode.set('');
    this.draft = '';
    this.autoGrow();
    const temp: ChatMessage = {
      message_id: -Date.now(), role: 'user', content, sources: [], suggestions: [], ai_mode: null,
      created_at: new Date().toISOString(),
    };
    this.messages.update((m) => [...m, temp]);
    this.sending.set(true);

    const cur = this.current();
    const url = cur ? `/chat/conversations/${cur.conversation_id}/messages` : '/chat/messages';
    this.api.post<SendResult>(url, { content, language_hint: hint ?? this.hintFor(content) }).subscribe({
      next: (r) => {
        this.sending.set(false);
        this.messages.update((m) => [...m.filter((x) => x.message_id !== temp.message_id), r.user_message, r.assistant_message]);
        this.usage.set(r.usage);
        const isNew = !cur;
        this.current.set(r.conversation);
        this.history.update((h) => [r.conversation, ...h.filter((x) => x.conversation_id !== r.conversation.conversation_id)]);
        if (isNew) {
          this.skipNextLoad = r.conversation.conversation_id;
          this.router.navigate(['/chat', r.conversation.conversation_id], { replaceUrl: true });
        }
      },
      error: (e: ApiProblem) => {
        this.sending.set(false);
        this.messages.update((m) => m.filter((x) => x.message_id !== temp.message_id));
        this.draft = content;
        this.fail(e);
      },
    });
  }

  private hintFor(_text: string): string | undefined {
    return undefined;
  }

  protected onKey(e: KeyboardEvent) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      this.send();
    }
  }

  protected autoGrow() {
    const el = this.box?.nativeElement;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 180) + 'px';
  }

  private toBottom() {
    const el = this.scroller?.nativeElement;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
  }

  private fail(e: ApiProblem) {
    this.error.set(e.message);
    this.errorCode.set(e.code);
  }

  // ---------- checklist ----------
  protected createChecklist() {
    const c = this.current();
    if (!c) return;
    if (c.checklist_id) {
      this.router.navigate(['/checklist', c.checklist_id]);
      return;
    }
    this.creatingChecklist.set(true);
    this.api.post<ChecklistDetail>(`/chat/conversations/${c.conversation_id}/checklist`).subscribe({
      next: (cl) => {
        this.creatingChecklist.set(false);
        this.toast.ok('Checklist created.');
        this.router.navigate(['/checklist', cl.checklist_id]);
      },
      error: (e: ApiProblem) => {
        this.creatingChecklist.set(false);
        this.toast.error(e.message);
      },
    });
  }

  // ---------- voice ----------
  private detectVoice() {
    if (!this.features.on('voice_input')) return;
    if (browserRecognition()) {
      this.voiceMode.set('browser');
    } else if (recorderSupported()) {
      this.api.get<{ server_transcription: boolean }>('/voice/capabilities').subscribe({
        next: (c) => this.voiceMode.set(c.server_transcription ? 'server' : 'none'),
        error: () => undefined,
      });
    }
  }

  protected toggleVoice() {
    if (this.listening() || this.recording()) {
      this.stopVoice();
      return;
    }
    if (this.voiceMode() === 'browser') this.startBrowserVoice();
    else if (this.voiceMode() === 'server') this.startRecording();
  }

  private startBrowserVoice() {
    const Ctor = browserRecognition();
    if (!Ctor) return;
    const rec = new Ctor();
    rec.lang = LANG_CODES[this.voiceLang()];
    rec.interimResults = true;
    rec.continuous = false;
    const base = this.draft ? this.draft.trimEnd() + ' ' : '';
    rec.onresult = (e) => {
      let text = '';
      for (let i = 0; i < e.results.length; i++) text += e.results[i][0].transcript;
      this.draft = base + text;
      this.autoGrow();
    };
    rec.onerror = (e) => {
      this.listening.set(false);
      const msg =
        e.error === 'not-allowed' ? 'Microphone access was blocked. Allow it in your browser settings.'
          : e.error === 'no-speech' ? 'I did not hear anything. Please try again.'
          : e.error === 'language-not-supported' ? 'This browser cannot understand that language. Try typing instead.'
          : 'Voice input stopped. Please try again or type your question.';
      this.toast.error(msg);
    };
    rec.onend = () => this.listening.set(false);
    this.recognition = rec;
    this.listening.set(true);
    rec.start();
  }

  private async startRecording() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks: Blob[] = [];
      const rec = new MediaRecorder(stream);
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        this.recording.set(false);
        this.uploadClip(new Blob(chunks, { type: rec.mimeType || 'audio/webm' }));
      };
      this.recorder = rec;
      this.recording.set(true);
      rec.start();
      setTimeout(() => rec.state === 'recording' && rec.stop(), 30000);
    } catch {
      this.toast.error('Microphone access was blocked. Allow it in your browser settings.');
    }
  }

  private uploadClip(blob: Blob) {
    const form = new FormData();
    form.append('audio', blob, 'clip.webm');
    this.sending.set(true);
    fetch(`${API_BASE}/voice/transcribe`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${localStorage.getItem('athwela_token') ?? ''}` },
      body: form,
    })
      .then(async (r) => {
        const body = await r.json();
        if (!r.ok) throw new Error(body?.error?.message ?? 'Could not understand the recording.');
        this.sending.set(false);
        this.draft = (this.draft ? this.draft + ' ' : '') + body.text;
        this.autoGrow();
      })
      .catch((e: Error) => {
        this.sending.set(false);
        this.toast.error(e.message);
      });
  }

  protected stopVoice() {
    this.recognition?.stop();
    if (this.recorder?.state === 'recording') this.recorder.stop();
    this.listening.set(false);
  }

  // ---------- display helpers ----------
  /** Very small, safe formatter: escapes HTML, then turns **bold** into <strong>. */
  protected format(text: string): string {
    const esc = text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    return esc.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  }

  protected href(s: Source): string | null {
    return absoluteUrl(s.download_url) ?? s.url;
  }

  protected isDownload(s: Source): boolean {
    return !!s.download_url;
  }

  protected size(bytes: number | null): string {
    if (!bytes) return '';
    return bytes > 1048576 ? (bytes / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(bytes / 1024)) + ' KB';
  }

  protected openPlans() {
    this.plansOpen.set(true);
    if (!this.plans().length) {
      this.api.get<ListResponse<PlanInfo>>('/plans').subscribe({ next: (r) => this.plans.set(r.items), error: () => undefined });
    }
  }

  protected pct(used: number, limit: number) {
    return limit ? Math.min(100, Math.round((used / limit) * 100)) : 0;
  }

  protected download(s: Source, ev: Event) {
    // Downloads need the sign-in token only if the server asks; public documents open directly.
    ev.stopPropagation();
  }
}
