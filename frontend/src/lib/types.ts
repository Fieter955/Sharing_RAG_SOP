export type UserRole = "admin" | "user";

export interface User {
  id: number;
  name: string;
  email: string;
  role: UserRole;
  created_at?: string;
}

export interface DocumentItem {
  id: number;
  filename: string;
  file_type: string;
  file_size: number;
  chunk_count: number;
  headings: string[];
  uploaded_by: number;
  created_at: string;
}

export interface DocumentUploadResponse {
  message: string;
  document: DocumentItem;
}

export interface SourceChunk {
  document_id: number;
  filename: string;
  heading: string;
  heading_hierarchy: string;
  chunk_index: number;
  score: number;
  content: string;
}

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  sources: SourceChunk[];
  created_at: string;
}

export interface ChatSession {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatSessionDetail extends ChatSession {
  messages: ChatMessage[];
}

export interface ChatAskResponse {
  session_id: number;
  session_title: string;
  answer: string;
  sources: SourceChunk[];
  assistant_message_id: number;
}
