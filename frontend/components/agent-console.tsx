"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";

type Citation = { source_id: string; title: string; source_path: string; excerpt: string };
type ExternalSource = { source_id: string; title: string; url: string; domain: string };
type ReminderDraft = {
  customer_name: string;
  recipient: string;
  channel: string;
  invoice_number?: string;
  amount?: number;
  subject: string;
  body: string;
};
type ApprovalRequest = { action_id: string; summary: string; drafts: ReminderDraft[] };
type AgentResponse = {
  answer: string;
  citations: Citation[];
  external_sources: ExternalSource[];
  metadata?: { memory_saved?: boolean };
  approval?: ApprovalRequest;
  data?: { columns: string[]; rows: Record<string, unknown>[] };
};
type Company = { name: string; indexed: boolean };
type Preference = { key: string; value: string; created_at: string };
type HistoryTurn = { id: number; message: string; answer: string; created_at: string };

const CONVERSATION_STORAGE_KEY = "enterprise-ai:conversation:v1";
const COMPANY_SUGGESTIONS: Record<string, string> = {
  "ZX Bank": "How do I apply for a cheque book?",
  "Aventro Motors": "How do I connect my smartwatch with my car?",
  "Cendara University": "What is the academic calendar?",
  CloudWay: "What is the baggage allowance?",
  "Velvera Technologies": "Which audio models and prices does Velvera sell?",
};

export function AgentConsole() {
  const [message, setMessage] = useState("");
  const [response, setResponse] = useState<AgentResponse | null>(null);
  const [pendingQuestion, setPendingQuestion] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [company, setCompany] = useState("ZX Bank");
  const [decisionLoading, setDecisionLoading] = useState(false);
  const [actionMessage, setActionMessage] = useState("");
  const [conversationId] = useState(() => {
    if (typeof window === "undefined") return "";
    const savedId = window.localStorage.getItem(CONVERSATION_STORAGE_KEY);
    const id = savedId ?? window.crypto.randomUUID();
    window.localStorage.setItem(CONVERSATION_STORAGE_KEY, id);
    return id;
  });
  const [preferences, setPreferences] = useState<Preference[]>([]);
  const [memoryOpen, setMemoryOpen] = useState(false);
  const [preferenceInput, setPreferenceInput] = useState("");
  const [history, setHistory] = useState<HistoryTurn[]>([]);
  const orderedHistory = useMemo(() => [...history].reverse(), [history]);

  useEffect(() => {
    if (!conversationId) return;
    fetch(`/api/memory/${conversationId}`).then((result) => result.json())
      .then((payload: { preferences: Preference[] }) => setPreferences(payload.preferences)).catch(() => setPreferences([]));
    fetch(`/api/history/${conversationId}`).then((result) => result.json())
      .then((payload: { turns: HistoryTurn[] }) => setHistory(payload.turns)).catch(() => setHistory([]));
  }, [conversationId]);

  useEffect(() => {
    fetch("/api/companies").then((result) => {
      if (!result.ok) throw new Error("Company catalog request failed");
      return result.json();
    }).then((payload: { companies: Company[] }) => setCompanies(payload.companies.filter((item) => item.indexed)))
      .catch(() => setCompanies([{ name: "ZX Bank", indexed: true }]));
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const submittedMessage = message.trim();
    if (!submittedMessage || loading) return;
    setLoading(true);
    setPendingQuestion(submittedMessage);
    setError("");
    setMessage("");
    try {
      const result = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: submittedMessage, company, conversation_id: conversationId }),
      });
      const payload: AgentResponse & { detail?: string } = await result.json();
      if (!result.ok) throw new Error(payload.detail ?? "Request failed");
      setResponse(payload);
      setHistory((current) => [{ id: Date.now(), message: submittedMessage, answer: payload.answer, created_at: new Date().toISOString() }, ...current]);
      setActionMessage("");
      if (payload.metadata?.memory_saved) await refreshPreferences();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Request failed");
    } finally {
      setPendingQuestion("");
      setLoading(false);
    }
  }

  async function refreshPreferences() {
    if (!conversationId) return;
    const result = await fetch(`/api/memory/${conversationId}`);
    if (!result.ok) return;
    const payload: { preferences: Preference[] } = await result.json();
    setPreferences(payload.preferences);
  }

  async function addPreference() {
    const value = preferenceInput.trim();
    if (!value || !conversationId) return;
    const result = await fetch(`/api/memory/${conversationId}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ value }) });
    if (!result.ok) return setError("Could not save preference");
    setPreferenceInput("");
    await refreshPreferences();
  }

  async function removePreference(key: string) {
    const result = await fetch(`/api/memory/${conversationId}/${key}`, { method: "DELETE" });
    if (!result.ok) return setError("Could not delete preference");
    setPreferences((current) => current.filter((item) => item.key !== key));
  }

  async function clearMemory() {
    const result = await fetch(`/api/memory/${conversationId}`, { method: "DELETE" });
    if (!result.ok) return setError("Could not clear preferences");
    setPreferences([]);
  }

  function updateDraft(index: number, field: "subject" | "body", value: string) {
    setResponse((current) => {
      if (!current?.approval) return current;
      const drafts = current.approval.drafts.map((draft, draftIndex) => draftIndex === index ? { ...draft, [field]: value } : draft);
      return { ...current, approval: { ...current.approval, drafts } };
    });
  }

  async function decide(decision: "approve" | "reject") {
    if (!response?.approval || decisionLoading) return;
    setDecisionLoading(true);
    try {
      const result = await fetch(`/api/actions/${response.approval.action_id}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision, drafts: decision === "approve" ? response.approval.drafts : undefined }),
      });
      const payload = await result.json();
      if (!result.ok) throw new Error(payload.detail ?? "Decision failed");
      setActionMessage(payload.message);
      setResponse((current) => current ? { ...current, approval: undefined } : current);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Decision failed");
    } finally {
      setDecisionLoading(false);
    }
  }

  async function downloadReport() {
    if (!response) return;
    const sources = [...response.citations.map((source) => ({ label: source.source_id, title: source.title })), ...response.external_sources.map((source) => ({ label: source.source_id, title: source.title, url: source.url }))];
    const result = await fetch("/api/reports/pdf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title: `${company} Report`, content: response.answer, sources }) });
    if (!result.ok) return setError("Could not create PDF report");
    const url = URL.createObjectURL(await result.blob());
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "report.pdf";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  const hasConversation = orderedHistory.length > 0 || Boolean(pendingQuestion);

  return <section className="console">
    <div className="console-head">
      <div><h2>How can I help?</h2><p>Answers use the selected company&apos;s information.</p></div>
      <div className="console-controls">
        <button className="memory-button" type="button" onClick={() => setMemoryOpen((open) => !open)}>Preferences · {preferences.length}</button>
        <label className="workspace-select"><span>Company</span><select value={company} onChange={(event) => { setCompany(event.target.value); setResponse(null); }}>
          {(companies.length ? companies : [{ name: company, indexed: true }]).map((item) => <option key={item.name} value={item.name}>{item.name}</option>)}
        </select></label>
      </div>
    </div>

    {memoryOpen ? <section className="memory-panel" aria-label="Preferences">
      <div className="memory-head"><div><strong>Your preferences</strong><small>Saved for this conversation.</small></div><button type="button" onClick={clearMemory} disabled={!preferences.length}>Clear all</button></div>
      {preferences.length ? preferences.map((preference) => <div className="memory-item" key={preference.key}><span>{preference.value}</span><button type="button" aria-label={`Delete ${preference.value}`} onClick={() => removePreference(preference.key)}>×</button></div>) : <p>No saved preferences.</p>}
      <div className="memory-add"><input value={preferenceInput} onChange={(event) => setPreferenceInput(event.target.value)} placeholder="e.g. Keep answers brief" /><button type="button" onClick={addPreference}>Save</button></div>
    </section> : null}

    {!hasConversation && !error ? <div className="empty-state"><div className="orb"><span /></div><p>Ask anything about {company}.</p></div> : null}

    {hasConversation ? <div className="conversation" aria-live="polite">
      {orderedHistory.map((turn) => <article className="exchange" key={turn.id}>
        <p className="user-message">{turn.message}</p><div className="assistant-message">{turn.answer}</div>
      </article>)}
      {pendingQuestion ? <article className="exchange"><p className="user-message">{pendingQuestion}</p><div className="assistant-message typing">Thinking…</div></article> : null}
      {response ? <div className="response-extras">
        {(response.citations.length || response.external_sources.length) ? <div className="response-actions"><button className="report-button" type="button" onClick={downloadReport}>Download PDF</button></div> : null}
        {response.citations.length ? <details className="source-details"><summary>Sources ({response.citations.length})</summary>{response.citations.map((citation) => <article className="compact-source" key={citation.source_id}><strong>{citation.title}</strong><p>{citation.excerpt}</p><small>{citation.source_path}</small></article>)}</details> : null}
        {response.external_sources.length ? <details className="source-details"><summary>Web sources ({response.external_sources.length})</summary>{response.external_sources.map((source) => <a className="compact-source" href={source.url} target="_blank" rel="noreferrer" key={source.source_id}><strong>{source.title}</strong><small>{source.domain}</small></a>)}</details> : null}
        {response.data ? <section className="data-result"><div className="data-result-head"><h3>Results</h3><span>{response.data.rows.length} rows</span></div>{response.data.rows.length ? <div className="data-table-wrap"><table><thead><tr>{response.data.columns.map((column) => <th key={column}>{column.replaceAll("_", " ")}</th>)}</tr></thead><tbody>{response.data.rows.map((row, rowIndex) => <tr key={rowIndex}>{response.data?.columns.map((column) => <td key={column}>{String(row[column] ?? "—")}</td>)}</tr>)}</tbody></table></div> : <p>No matching records.</p>}</section> : null}
        {response.approval ? <section className="approval-panel"><div className="approval-head"><div><span>APPROVAL REQUIRED</span><strong>Review before sending</strong></div><small>{response.approval.drafts.length} drafts</small></div>{response.approval.drafts.map((draft, index) => <article className="draft-card" key={`${draft.recipient}-${index}`}><div><strong>{draft.customer_name}</strong><span>{draft.recipient}</span></div><label>Subject<input value={draft.subject} onChange={(event) => updateDraft(index, "subject", event.target.value)} /></label><label>Message<textarea rows={5} value={draft.body} onChange={(event) => updateDraft(index, "body", event.target.value)} /></label></article>)}<div className="approval-actions"><button className="reject-button" type="button" onClick={() => decide("reject")} disabled={decisionLoading}>Reject</button><button className="approve-button" type="button" onClick={() => decide("approve")} disabled={decisionLoading}>{decisionLoading ? "Please wait…" : "Approve"}</button></div></section> : null}
        {actionMessage ? <p className="action-success" role="status">{actionMessage}</p> : null}
      </div> : null}
    </div> : null}

    {error ? <div className="error" role="alert">{error}</div> : null}
    {!hasConversation ? <div className="suggestions">{[COMPANY_SUGGESTIONS[company] ?? "What information is available?", "Find customers with overdue invoices", "Compare our security practices with AWS recommendations"].map((suggestion) => <button type="button" key={suggestion} onClick={() => setMessage(suggestion)}>{suggestion}</button>)}</div> : null}
    <form onSubmit={submit}><textarea aria-label="Question" value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Ask a question…" rows={2} /><div className="composer-foot"><span>{company}</span><button type="submit" disabled={!message.trim() || loading}>{loading ? "Please wait…" : "Send"}</button></div></form>
  </section>;
}
