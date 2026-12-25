import { useEffect, useState, type FormEvent } from "react";
import {
  BookOpen,
  Check,
  Clock3,
  Pencil,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2
} from "lucide-react";
import {
  learningService,
  type LearningProgress,
  type LearningQuiz,
  type LearningSession,
  type LearningTopic,
  type LearningTopicInput,
  type QuizAttempt,
  type Revision
} from "../services/learningService";

const today = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
};
const emptyTopic: LearningTopicInput = {
  title: "",
  subject: "",
  description: "",
  resource_url: "",
  progress: 0
};

function Learning() {
  const [topics, setTopics] = useState<LearningTopic[]>([]);
  const [progress, setProgress] = useState<LearningProgress | null>(null);
  const [revisions, setRevisions] = useState<Revision[]>([]);
  const [sessions, setSessions] = useState<LearningSession[]>([]);
  const [quizzes, setQuizzes] = useState<LearningQuiz[]>([]);
  const [attempts, setAttempts] = useState<QuizAttempt[]>([]);
  const [activeQuiz, setActiveQuiz] = useState<LearningQuiz | null>(null);
  const [answers, setAnswers] = useState<number[]>([]);
  const [lastAttempt, setLastAttempt] = useState<QuizAttempt | null>(null);
  const [topicForm, setTopicForm] = useState<LearningTopicInput>(emptyTopic);
  const [sessionDate, setSessionDate] = useState(today());
  const [sessionMinutes, setSessionMinutes] = useState("30");
  const [sessionNotes, setSessionNotes] = useState("");
  const [revisionTopicId, setRevisionTopicId] = useState("");
  const [revisionDate, setRevisionDate] = useState(today());
  const [revisionNotes, setRevisionNotes] = useState("");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [expandedTopicId, setExpandedTopicId] = useState<number | null>(null);
  const [questionCount, setQuestionCount] = useState("5");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const loadOverview = async () => {
    try {
      const [nextTopics, nextProgress, nextRevisions] = await Promise.all([
        learningService.getTopics(),
        learningService.getProgress(),
        learningService.getRevisions()
      ]);
      setTopics(nextTopics);
      setProgress(nextProgress);
      setRevisions(nextRevisions);
      if (!revisionTopicId && nextTopics.length > 0) {
        setRevisionTopicId(String(nextTopics[0].id));
      }
      setError("");
    } catch {
      setError("Unable to load learning data. Check your login and backend.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadOverview();
  }, []);

  const openTopic = async (topicId: number) => {
    if (expandedTopicId === topicId) {
      setExpandedTopicId(null);
      setActiveQuiz(null);
      return;
    }
    setExpandedTopicId(topicId);
    setActiveQuiz(null);
    setLastAttempt(null);
    try {
      const [nextSessions, nextQuizzes, nextAttempts] = await Promise.all([
        learningService.getSessions(topicId),
        learningService.getQuizzes(topicId),
        learningService.getAttempts(topicId)
      ]);
      setSessions(nextSessions);
      setQuizzes(nextQuizzes);
      setAttempts(nextAttempts);
    } catch {
      setError("Unable to load this topic's sessions and quizzes.");
    }
  };

  const handleTopicEdit = (topic: LearningTopic) => {
    setEditingId(topic.id);
    setTopicForm({
      title: topic.title,
      subject: topic.subject,
      description: topic.description ?? "",
      resource_url: topic.resource_url ?? "",
      progress: topic.progress
    });
  };

  const handleTopicCancel = () => {
    setEditingId(null);
    setTopicForm({ ...emptyTopic });
  };

  const handleTopicSave = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    try {
      if (editingId !== null) {
        await learningService.updateTopic(editingId, topicForm);
      } else {
        await learningService.createTopic(topicForm);
      }
      handleTopicCancel();
      await loadOverview();
    } catch {
      setError(editingId !== null ? "Unable to update topic." : "Unable to add topic.");
    } finally {
      setBusy(false);
    }
  };

  const handleTopicDelete = async (topic: LearningTopic) => {
    if (!window.confirm(`Delete "${topic.title}" and its sessions, revisions, and quizzes?`)) {
      return;
    }
    try {
      await learningService.deleteTopic(topic.id);
      if (expandedTopicId === topic.id) setExpandedTopicId(null);
      await loadOverview();
    } catch {
      setError("Unable to delete topic.");
    }
  };

  const handleSessionSave = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (expandedTopicId === null) return;
    setBusy(true);
    try {
      await learningService.createSession(expandedTopicId, {
        session_date: sessionDate,
        duration_minutes: Number(sessionMinutes),
        notes: sessionNotes || undefined
      });
      setSessionNotes("");
      setSessions(await learningService.getSessions(expandedTopicId));
      await loadOverview();
    } catch {
      setError("Unable to record the learning session.");
    } finally {
      setBusy(false);
    }
  };

  const handleRevisionSave = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!revisionTopicId) return;
    setBusy(true);
    try {
      await learningService.createRevision(Number(revisionTopicId), {
        scheduled_for: revisionDate,
        notes: revisionNotes || undefined
      });
      setRevisionNotes("");
      await loadOverview();
    } catch {
      setError("Unable to schedule revision.");
    } finally {
      setBusy(false);
    }
  };

  const toggleRevision = async (revision: Revision) => {
    try {
      await learningService.updateRevision(
        revision.learning_id,
        revision.id,
        { status: revision.status === "completed" ? "scheduled" : "completed" }
      );
      await loadOverview();
    } catch {
      setError("Unable to update revision.");
    }
  };

  const deleteRevision = async (revision: Revision) => {
    try {
      await learningService.deleteRevision(revision.learning_id, revision.id);
      await loadOverview();
    } catch {
      setError("Unable to remove revision.");
    }
  };

  const generateQuiz = async () => {
    if (expandedTopicId === null) return;
    setBusy(true);
    setLastAttempt(null);
    try {
      const quiz = await learningService.generateQuiz(
        expandedTopicId,
        Number(questionCount)
      );
      setActiveQuiz(quiz);
      setAnswers(Array(quiz.questions.length).fill(-1));
      setQuizzes(await learningService.getQuizzes(expandedTopicId));
    } catch (requestError) {
      const detail = (
        requestError as { response?: { data?: { detail?: string } } }
      ).response?.data?.detail;
      setError(detail ?? "Unable to generate a quiz. Check the Groq configuration.");
    } finally {
      setBusy(false);
    }
  };

  const takeQuiz = async (quiz: LearningQuiz) => {
    setActiveQuiz(quiz);
    setAnswers(Array(quiz.questions.length).fill(-1));
    setLastAttempt(null);
  };

  const submitQuiz = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!activeQuiz || answers.some((answer) => answer < 0)) return;
    setBusy(true);
    try {
      const attempt = await learningService.submitQuiz(activeQuiz.id, answers);
      setLastAttempt(attempt);
      setAttempts(await learningService.getAttempts(activeQuiz.learning_id));
      setProgress(await learningService.getProgress());
    } catch {
      setError("Unable to save quiz score.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-7">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-600">Phase 3</p>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">Learning Hub</h1>
          <p className="mt-1 text-sm text-slate-500">Organize topics, study sessions, revisions, and quizzes.</p>
        </div>
        <button
          type="button"
          onClick={() => void loadOverview()}
          className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
        >
          <RefreshCw size={16} /> Refresh
        </button>
      </header>

      {error && <div role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</div>}

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Topics", progress?.topics_total ?? 0],
          ["Completed", progress?.topics_completed ?? 0],
          ["Study time", `${Math.floor((progress?.total_session_minutes ?? 0) / 60)}h ${(progress?.total_session_minutes ?? 0) % 60}m`],
          ["Average quiz", progress?.average_quiz_score == null ? "—" : `${Math.round(progress.average_quiz_score)}%`]
        ].map(([label, value]) => (
          <div key={label} className="rounded-2xl border border-slate-200 bg-white p-5">
            <p className="text-sm text-slate-500">{label}</p>
            <p className="mt-2 text-2xl font-bold text-slate-900">{loading ? "—" : value}</p>
          </div>
        ))}
      </section>

      <section className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(300px,1fr)]">
        <div className="space-y-4">
          <form onSubmit={handleTopicSave} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
            <div className="flex items-center gap-2 font-semibold text-slate-900">
              {editingId === null ? <Plus size={18} /> : <Pencil size={18} />}
              {editingId === null ? "Add a learning topic" : "Edit learning topic"}
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <input required maxLength={200} value={topicForm.title} onChange={(event) => setTopicForm({ ...topicForm, title: event.target.value })} placeholder="Topic title" className="rounded-lg border border-slate-200 p-3" />
              <input required maxLength={100} value={topicForm.subject} onChange={(event) => setTopicForm({ ...topicForm, subject: event.target.value })} placeholder="Subject" className="rounded-lg border border-slate-200 p-3" />
            </div>
            <textarea value={topicForm.description ?? ""} onChange={(event) => setTopicForm({ ...topicForm, description: event.target.value })} placeholder="What are you learning?" rows={2} className="w-full rounded-lg border border-slate-200 p-3" />
            <div className="grid gap-3 sm:grid-cols-[1fr_auto]">
              <input type="url" maxLength={500} value={topicForm.resource_url ?? ""} onChange={(event) => setTopicForm({ ...topicForm, resource_url: event.target.value })} placeholder="Resource link (optional)" className="rounded-lg border border-slate-200 p-3" />
              <label className="flex items-center gap-3 text-sm text-slate-600">
                Progress
                <input type="range" min="0" max="100" step="5" value={topicForm.progress ?? 0} onChange={(event) => setTopicForm({ ...topicForm, progress: Number(event.target.value) })} />
                <span className="w-10 text-right">{topicForm.progress ?? 0}%</span>
              </label>
            </div>
            <div className="flex gap-2">
              <button disabled={busy} className="rounded-lg bg-blue-600 px-4 py-2 font-medium text-white disabled:opacity-50">{editingId === null ? "Add topic" : "Save changes"}</button>
              {editingId !== null && <button type="button" onClick={handleTopicCancel} className="rounded-lg border px-4 py-2">Cancel</button>}
            </div>
          </form>

          <div className="space-y-3">
            {loading ? <p className="py-8 text-center text-slate-500">Loading topics...</p> : topics.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center">
                <BookOpen className="mx-auto text-slate-400" />
                <p className="mt-2 font-medium text-slate-700">No topics yet</p>
                <p className="mt-1 text-sm text-slate-500">Add a topic to start tracking your learning.</p>
              </div>
            ) : topics.map((topic) => (
              <article key={topic.id} className="rounded-2xl border border-slate-200 bg-white">
                <div className="flex flex-wrap items-start justify-between gap-4 p-5">
                  <button type="button" onClick={() => void openTopic(topic.id)} className="min-w-0 flex-1 text-left">
                    <p className="text-xs font-medium uppercase tracking-wide text-blue-600">{topic.subject}</p>
                    <h2 className="mt-1 text-lg font-semibold text-slate-900">{topic.title}</h2>
                    {topic.description && <p className="mt-1 text-sm text-slate-500">{topic.description}</p>}
                    <div className="mt-3 flex items-center gap-3">
                      <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
                        <div className="h-full rounded-full bg-blue-600" style={{ width: `${topic.progress}%` }} />
                      </div>
                      <span className="text-xs font-medium text-slate-600">{topic.progress}% · {topic.status.replace("_", " ")}</span>
                    </div>
                  </button>
                  <div className="flex items-center gap-1">
                    {topic.resource_url && <a href={topic.resource_url} target="_blank" rel="noreferrer" className="rounded-lg px-2 py-2 text-xs text-blue-700 hover:bg-blue-50">Resource</a>}
                    <button type="button" onClick={() => handleTopicEdit(topic)} aria-label={`Edit ${topic.title}`} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"><Pencil size={17} /></button>
                    <button type="button" onClick={() => void handleTopicDelete(topic)} aria-label={`Delete ${topic.title}`} className="rounded-lg p-2 text-red-500 hover:bg-red-50"><Trash2 size={17} /></button>
                  </div>
                </div>

                {expandedTopicId === topic.id && (
                  <div className="space-y-5 border-t border-slate-100 bg-slate-50/70 p-5">
                    <section>
                      <h3 className="mb-3 flex items-center gap-2 font-semibold text-slate-800"><Clock3 size={17} /> Log a learning session</h3>
                      <form onSubmit={handleSessionSave} className="grid gap-3 sm:grid-cols-[1fr_130px_1fr_auto]">
                        <input required type="date" value={sessionDate} onChange={(event) => setSessionDate(event.target.value)} className="rounded-lg border border-slate-200 bg-white p-2.5" />
                        <input required type="number" min="1" max="1440" value={sessionMinutes} onChange={(event) => setSessionMinutes(event.target.value)} aria-label="Session minutes" className="rounded-lg border border-slate-200 bg-white p-2.5" />
                        <input value={sessionNotes} onChange={(event) => setSessionNotes(event.target.value)} placeholder="Notes (optional)" className="rounded-lg border border-slate-200 bg-white p-2.5" />
                        <button disabled={busy} className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white">Log session</button>
                      </form>
                      {sessions.length > 0 && <ul className="mt-3 space-y-2 text-sm text-slate-600">
                        {sessions.slice(0, 5).map((session) => <li key={session.id} className="flex justify-between rounded-lg bg-white px-3 py-2">
                          <span>{session.session_date} {session.notes && `· ${session.notes}`}</span><span>{session.duration_minutes} min</span>
                        </li>)}
                      </ul>}
                    </section>

                    <section className="rounded-xl border border-slate-200 bg-white p-4">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div>
                          <h3 className="flex items-center gap-2 font-semibold text-slate-800"><Sparkles size={17} /> Practice quiz</h3>
                          <p className="mt-1 text-xs text-slate-500">Questions are generated with Groq. Configure GROQ_API_KEY in the root .env.</p>
                        </div>
                        <div className="flex gap-2">
                          <select aria-label="Quiz question count" value={questionCount} onChange={(event) => setQuestionCount(event.target.value)} className="rounded-lg border border-slate-200 px-2">
                            {[3, 5, 7, 10].map((count) => <option key={count} value={count}>{count} questions</option>)}
                          </select>
                          <button type="button" disabled={busy} onClick={() => void generateQuiz()} className="rounded-lg bg-purple-600 px-3 py-2 text-sm font-medium text-white disabled:opacity-50">Generate quiz</button>
                        </div>
                      </div>
                      {quizzes.length > 0 && <div className="mt-3 flex flex-wrap gap-2">
                        {quizzes.map((quiz) => <button key={quiz.id} type="button" onClick={() => void takeQuiz(quiz)} className="rounded-full bg-purple-50 px-3 py-1 text-xs text-purple-700">Quiz · {new Date(quiz.created_at).toLocaleDateString()}</button>)}
                      </div>}
                      {activeQuiz && (
                        <form onSubmit={submitQuiz} className="mt-4 space-y-4">
                          {activeQuiz.questions.map((question, questionIndex) => (
                            <fieldset key={`${activeQuiz.id}-${questionIndex}`} className="rounded-lg border border-slate-200 p-3">
                              <legend className="px-1 text-sm font-medium text-slate-800">{questionIndex + 1}. {question.prompt}</legend>
                              <div className="mt-2 grid gap-2 sm:grid-cols-2">
                                {question.choices.map((choice, choiceIndex) => <label key={choiceIndex} className="flex items-center gap-2 rounded-md p-2 text-sm hover:bg-slate-50">
                                  <input type="radio" name={`question-${questionIndex}`} checked={answers[questionIndex] === choiceIndex} onChange={() => setAnswers(answers.map((answer, index) => index === questionIndex ? choiceIndex : answer))} />
                                  {choice}
                                </label>)}
                              </div>
                            </fieldset>
                          ))}
                          <button disabled={busy || answers.some((answer) => answer < 0)} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50">Submit answers</button>
                          {lastAttempt && <p role="status" className="font-semibold text-emerald-700">Score saved: {lastAttempt.correct_count}/{lastAttempt.total_questions} ({lastAttempt.score_percent}%)</p>}
                        </form>
                      )}
                      {attempts.length > 0 && <p className="mt-3 text-xs text-slate-500">Previous scores: {attempts.slice(0, 5).map((attempt) => `${attempt.score_percent}%`).join(" · ")}</p>}
                    </section>
                  </div>
                )}
              </article>
            ))}
          </div>
        </div>

        <aside className="space-y-4">
          <form onSubmit={handleRevisionSave} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
            <div>
              <h2 className="font-semibold text-slate-900">Schedule a revision</h2>
              <p className="mt-1 text-xs text-slate-500">Plan a date to review a topic again.</p>
            </div>
            <select required value={revisionTopicId} onChange={(event) => setRevisionTopicId(event.target.value)} className="w-full rounded-lg border border-slate-200 p-2.5">
              <option value="">Choose a topic</option>
              {topics.map((topic) => <option key={topic.id} value={topic.id}>{topic.title}</option>)}
            </select>
            <input required type="date" value={revisionDate} onChange={(event) => setRevisionDate(event.target.value)} className="w-full rounded-lg border border-slate-200 p-2.5" />
            <input value={revisionNotes} onChange={(event) => setRevisionNotes(event.target.value)} placeholder="Revision notes (optional)" className="w-full rounded-lg border border-slate-200 p-2.5" />
            <button disabled={busy || !revisionTopicId} className="w-full rounded-lg bg-blue-600 px-4 py-2.5 font-medium text-white disabled:opacity-50">Add to schedule</button>
          </form>

          <section className="rounded-2xl border border-slate-200 bg-white p-5">
            <h2 className="font-semibold text-slate-900">Revision schedule</h2>
            <div className="mt-3 space-y-2">
              {revisions.length === 0 ? <p className="py-4 text-sm text-slate-500">No revisions scheduled.</p> : revisions.map((revision) => {
                const topic = topics.find((item) => item.id === revision.learning_id);
                return <div key={revision.id} className="flex items-start gap-2 rounded-xl bg-slate-50 p-3">
                  <button type="button" onClick={() => void toggleRevision(revision)} aria-label={revision.status === "completed" ? "Reopen revision" : "Complete revision"} className={`mt-0.5 rounded-full p-1 ${revision.status === "completed" ? "bg-emerald-100 text-emerald-700" : "bg-white text-slate-500"}`}><Check size={15} /></button>
                  <div className="min-w-0 flex-1">
                    <p className={`text-sm font-medium ${revision.status === "completed" ? "text-slate-400 line-through" : "text-slate-800"}`}>{topic?.title ?? "Topic"}</p>
                    <p className="text-xs text-slate-500">{revision.scheduled_for}{revision.notes && ` · ${revision.notes}`}</p>
                  </div>
                  <button type="button" onClick={() => void deleteRevision(revision)} aria-label="Delete revision" className="p-1 text-slate-400 hover:text-red-600"><Trash2 size={15} /></button>
                </div>;
              })}
            </div>
          </section>
        </aside>
      </section>
    </div>
  );
}

export default Learning;