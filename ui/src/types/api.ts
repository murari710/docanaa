export interface HealthStatus {
  status: string;
  app_name: string;
  app_version: string;
  gemini_configured: boolean;
  llm_model: string;
  embedding_model: string;
}

export interface DocumentRecord {
  document_id: string;
  filename: string;
  file_type: string;
  file_hash: string;
  file_size_bytes: number;
  total_pages: number | null;
  chunk_count: number;
  stored_path: string;
  upload_timestamp: string;
}

export interface FailedUpload {
  filename: string;
  reason: string;
  error_type: string;
}

export interface BatchUploadResponse {
  succeeded: DocumentRecord[];
  duplicates: FailedUpload[];
  failed: FailedUpload[];
}

export interface SourceCitation {
  chunk_id?: string;
  document_id?: string;
  filename: string;
  file_type?: string;
  page_number?: number | null;
  location: string;
  excerpt: string;
  similarity_score?: number;
}

export interface ConversationRecord {
  conversation_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count?: number;
  last_message_preview?: string;
}

export interface MessageRecord {
  message_id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  sources: SourceCitation[];
}

export type ProcessingStage =
  | "idle"
  | "query_received"
  | "searching_knowledge"
  | "retrieving_passages"
  | "generating_response"
  | "answer_ready"
  | "error";

export interface ChatStreamEvent {
  stage: ProcessingStage;
  conversation_id?: string;
  user_message?: MessageRecord | null;
  assistant_message?: MessageRecord;
  passage_count?: number;
  source_filenames?: string[];
  grounded?: boolean;
  answer_style?: string;
  message?: string;
}

export interface DocumentSummary {
  document_ids: string[];
  source_filenames: string[];
  summary_text: string;
  strategy_used: "single_pass" | "map_reduce";
  batches_processed: number;
}
