// Shapes of the data the API sends. They match the Pydantic schemas in the backend (app/schemas).
export interface ListResponse<T> {
  items: T[];
  total: number;
}

export interface User {
  user_id: number;
  full_name: string;
  email: string;
  role: 'citizen' | 'admin';
  language: string;
  plan: string | null;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  user: User;
}

export interface Usage {
  plan: string;
  price_label: string;
  unlimited: boolean;
  credits_used: number;
  credits_limit: number;
  credits_left: number | null;
  data_used_bytes: number;
  data_limit_bytes: number;
  messages_today: number;
  daily_limit: number;
}

export interface Source {
  kind: string;
  title: string;
  url: string | null;
  document_id: number | null;
  download_url: string | null;
  size_bytes: number | null;
}

export interface ChatMessage {
  message_id: number;
  role: 'user' | 'assistant';
  content: string;
  sources: Source[];
  suggestions: string[];
  ai_mode: string | null;
  created_at: string;
}

export interface ConversationSummary {
  conversation_id: number;
  title: string;
  language: string;
  preview: string | null;
  checklist_id: number | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: ChatMessage[];
}

export interface SendResult {
  conversation: ConversationSummary;
  user_message: ChatMessage;
  assistant_message: ChatMessage;
  usage: Usage;
}

export interface Progress {
  total: number;
  done: number;
  left: number;
  percent: number;
}

export interface ChecklistSummary {
  checklist_id: number;
  title: string;
  status: 'todo' | 'done';
  conversation_id: number | null;
  progress: Progress;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface ChecklistItem {
  item_id: number;
  sort_order: number;
  text: string;
  where_to_get: string | null;
  form_url: string | null;
  document_id: number | null;
  download_url: string | null;
  has_guide: boolean;
  is_done: boolean;
}

export interface ChecklistDetail extends ChecklistSummary {
  summary: string | null;
  items: ChecklistItem[];
}

export interface Guide {
  title: string;
  steps: string[];
  note: string;
}

export interface Question {
  question_id: number;
  author_name: string;
  question: string;
  answer: string | null;
  answered_at: string | null;
  created_at: string;
}

export interface PublicStats {
  members: number;
  conversations: number;
  checklists: number;
  documents: number;
  services: number;
}

export interface Feature {
  key: string;
  label: string;
  is_enabled: boolean;
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: { field: string; message: string }[] };
}

export interface PlanInfo {
  name: string;
  description: string | null;
  monthly_credits: number;
  daily_message_limit: number;
  data_limit_mb: number;
  price_label: string;
}
