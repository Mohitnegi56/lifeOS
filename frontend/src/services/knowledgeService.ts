import api from "./api";

export interface KnowledgeDocument {
  id: number;
  title: string;
  file_name: string;
  file_type: string;
  file_size: number;
  status: string;
  created_at: string;
}

export interface KnowledgeSource {
  document_id: number;
  file_name: string;
  chunk_index: number;
  content: string;
  similarity: number;
}

export interface KnowledgeAnswer {
  answer: string;
  sources: KnowledgeSource[];
}

export const knowledgeService = {
  getDocuments: async (): Promise<KnowledgeDocument[]> =>
    (await api.get("/knowledge/documents")).data,

  uploadDocument: async (file: File): Promise<KnowledgeDocument> => {
    const formData = new FormData();
    formData.append("file", file);
    return (await api.post("/knowledge/documents", formData, {
      headers: { "Content-Type": "multipart/form-data" }
    })).data;
  },

  deleteDocument: async (id: number): Promise<void> => {
    await api.delete(`/knowledge/documents/${id}`);
  },

  ask: async (question: string): Promise<KnowledgeAnswer> =>
    (await api.post("/knowledge/ask", { question })).data
};
