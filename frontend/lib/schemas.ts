import { z } from 'zod';

// Thinking level controls how much reasoning the model performs before answering.
export const ThinkingLevelSchema = z.enum(['off', 'low', 'high', 'xhigh']);

// Citation schema
export const CitationSchema = z.object({
  page: z.number(),
  text: z.string(),
});

export const MessageSchema = z.object({
  id: z.string(),
  role: z.enum(['user', 'assistant', 'system']),
  content: z.string(),
  timestamp: z.number(),
  citations: z.array(CitationSchema).optional(),
  // Reasoning text produced by the model before answering, kept as a separate
  // field so it can be rendered apart from the answer, live and in history.
  // A stored turn without reasoning carries `null`, so both are accepted.
  reasoning: z.string().nullable().optional(),
});

export const ConversationSchema = z.object({
  id: z.string(),
  message_list: z.array(MessageSchema),
  timestamp: z.number(),
  document_name: z.string().nullable().optional(),
  thinking_level: ThinkingLevelSchema.optional(),
});

// One entry of the conversation list: the metadata a list needs to tell conversations
// apart, without carrying every conversation's whole exchange.
export const ConversationSummarySchema = z.object({
  id: z.string(),
  document_name: z.string().nullable(),
  first_question: z.string(),
  updated_at: z.number(),
});

export const ConversationsResponseSchema = z.object({
  conversations: z.array(ConversationSummarySchema),
});

// One stored conversation as the read endpoint returns it: the whole record on disk,
// with its messages in order. Unlike the request shape above, the stored record carries
// `updated_at` and no thinking level.
export const ConversationRecordSchema = z.object({
  id: z.string(),
  document_name: z.string().nullable(),
  message_list: z.array(MessageSchema),
  updated_at: z.number(),
});

// Ask endpoint response
export const AskResponseSchema = z.object({
  message: z.string(),
  conversation_id: z.string(),
  timestamp: z.number(),
  citations: z.array(CitationSchema),
});

// Document status enum
export const DocumentStatusSchema = z.enum(['ready', 'processing', 'analyzing', 'error']);

// Document upload response
export const UploadResponseSchema = z.object({
  message: z.string(),
  document_name: z.string(),
  status: DocumentStatusSchema,
});

// Document info with status
export const DocumentInfoSchema = z.object({
  name: z.string(),
  status: DocumentStatusSchema,
  path: z.string(),
});

// Documents list response
export const DocumentsResponseSchema = z.object({
  documents: z.array(DocumentInfoSchema),
});

export type Message = z.infer<typeof MessageSchema>;
export type Conversation = z.infer<typeof ConversationSchema>;
export type ConversationSummary = z.infer<typeof ConversationSummarySchema>;
export type ConversationsResponse = z.infer<typeof ConversationsResponseSchema>;
export type ConversationRecord = z.infer<typeof ConversationRecordSchema>;
export type AskResponse = z.infer<typeof AskResponseSchema>;
export type Citation = z.infer<typeof CitationSchema>;
export type DocumentStatus = z.infer<typeof DocumentStatusSchema>;
export type UploadResponse = z.infer<typeof UploadResponseSchema>;
export type DocumentInfo = z.infer<typeof DocumentInfoSchema>;
export type DocumentsResponse = z.infer<typeof DocumentsResponseSchema>;

// Streaming event schemas
export const ThoughtEventSchema = z.object({
  delta: z.string(),
});

export const DoneEventSchema = z.object({
  message: z.string(),
  reasoning: z.string().optional(),
  conversation_id: z.string(),
  timestamp: z.number(),
  citations: z.array(CitationSchema),
});

export const ErrorEventSchema = z.object({
  message: z.string(),
});

export type ThoughtEvent = z.infer<typeof ThoughtEventSchema>;
export type DoneEvent = z.infer<typeof DoneEventSchema>;
export type ErrorEvent = z.infer<typeof ErrorEventSchema>;
export type ThinkingLevel = z.infer<typeof ThinkingLevelSchema>;
