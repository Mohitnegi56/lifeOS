import { useEffect, useRef, useState, type FormEvent } from "react";
import { FileText, MessageCircle, RefreshCw, Trash2, Upload } from "lucide-react";
import {
  knowledgeService,
  type KnowledgeAnswer,
  type KnowledgeDocument
} from "../services/knowledgeService";

function Knowledge() {
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([]);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<KnowledgeAnswer | null>(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  const loadDocuments = async () => {
    try {
      setDocuments(await knowledgeService.getDocuments());
      setError("");
    } catch {
      setError("Unable to load documents. Check your login and backend.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadDocuments();
  }, []);

  const upload = async (file?: File) => {
    if (!file) return;
    setUploading(true);
    setError("");
    setAnswer(null);
    try {
      await knowledgeService.uploadDocument(file);
      await loadDocuments();
    } catch (requestError) {
      const detail = (
        requestError as { response?: { data?: { detail?: string } } }
      ).response?.data?.detail;
      setError(detail ?? "Unable to process this document.");
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  const ask = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!question.trim()) return;
    setAsking(true);
    setError("");
    try {
      setAnswer(await knowledgeService.ask(question.trim()));
    } catch (requestError) {
      const detail = (
        requestError as { response?: { data?: { detail?: string } } }
      ).response?.data?.detail;
      setError(detail ?? "Unable to search your documents.");
    } finally {
      setAsking(false);
    }
  };

  const remove = async (document: KnowledgeDocument) => {
    if (!window.confirm(`Delete "${document.file_name}" and its indexed chunks?`)) return;
    try {
      await knowledgeService.deleteDocument(document.id);
      setAnswer(null);
      await loadDocuments();
    } catch {
      setError("Unable to delete document.");
    }
  };

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-violet-600">Phase 5</p>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">Knowledge Hub</h1>
          <p className="mt-1 text-sm text-slate-500">Upload documents, search their meaning, and ask questions with sources.</p>
        </div>
        <button type="button" onClick={() => void loadDocuments()} className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"><RefreshCw size={16} /> Refresh</button>
      </header>

      {error && <div role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</div>}

      <section className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="flex flex-col items-center rounded-xl border-2 border-dashed border-slate-300 px-5 py-10 text-center">
          <Upload className="text-violet-600" size={28} />
          <h2 className="mt-3 font-semibold text-slate-900">Add a document</h2>
          <p className="mt-1 text-sm text-slate-500">PDF or UTF-8 TXT · up to 10 MB · text is extracted and embedded locally</p>
          <input ref={inputRef} type="file" accept=".pdf,.txt,application/pdf,text/plain" className="sr-only" aria-label="Upload a PDF or TXT document" onChange={(event) => void upload(event.target.files?.[0])} />
          <button type="button" disabled={uploading} onClick={() => inputRef.current?.click()} className="mt-4 rounded-lg bg-violet-600 px-4 py-2.5 font-medium text-white disabled:opacity-50">{uploading ? "Extracting and indexing..." : "Choose PDF or TXT"}</button>
          {uploading && <p className="mt-3 text-xs text-slate-500">The first upload downloads the local embedding model if needed.</p>}
        </div>
      </section>

      <section className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="font-semibold text-slate-900">Your documents</h2>
          {loading ? <p className="py-8 text-center text-sm text-slate-500">Loading documents...</p> : documents.length === 0 ? <p className="py-8 text-center text-sm text-slate-500">Upload a document to create your private knowledge base.</p> : <ul className="mt-3 space-y-2">
            {documents.map((document) => <li key={document.id} className="flex items-center gap-3 rounded-xl bg-slate-50 p-3">
              <FileText className="shrink-0 text-violet-600" size={19} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-slate-800">{document.file_name}</p>
                <p className="text-xs text-slate-500">{(document.file_size / 1024).toFixed(1)} KB · {document.status}</p>
              </div>
              <button type="button" onClick={() => void remove(document)} aria-label={`Delete ${document.file_name}`} className="rounded-lg p-2 text-red-500 hover:bg-red-50"><Trash2 size={17} /></button>
            </li>)}
          </ul>}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="flex items-center gap-2 font-semibold text-slate-900"><MessageCircle size={18} /> Ask your documents</h2>
          <p className="mt-1 text-xs text-slate-500">Answers are grounded in retrieved passages and include source references.</p>
          <form onSubmit={ask} className="mt-4 flex flex-col gap-2 sm:flex-row">
            <input required maxLength={4000} value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Ask a question about your uploaded documents..." className="min-w-0 flex-1 rounded-lg border border-slate-200 p-3" />
            <button disabled={asking || documents.length === 0} className="rounded-lg bg-violet-600 px-4 py-2.5 font-medium text-white disabled:opacity-50">{asking ? "Searching..." : "Ask"}</button>
          </form>
          {answer && <div className="mt-5 space-y-4">
            <div className="whitespace-pre-wrap rounded-xl bg-violet-50 p-4 text-sm leading-6 text-slate-800">{answer.answer}</div>
            {answer.sources.length > 0 && <div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Retrieved sources</h3>
              <div className="space-y-2">{answer.sources.map((source, index) => <details key={`${source.document_id}-${source.chunk_index}`} className="rounded-lg border border-slate-200 p-3">
                <summary className="cursor-pointer text-sm font-medium text-slate-700">[{index + 1}] {source.file_name} · passage {source.chunk_index + 1} · match {(source.similarity * 100).toFixed(0)}%</summary>
                <p className="mt-2 whitespace-pre-wrap text-xs leading-5 text-slate-600">{source.content}</p>
              </details>)}</div>
            </div>}
          </div>}
        </div>
      </section>
    </div>
  );
}

export default Knowledge;