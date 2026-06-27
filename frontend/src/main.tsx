
import React, { FormEvent, useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { BookOpen, CheckCircle2, Folder, KeyRound, Loader2, MessageSquareText, Play, Plus, RefreshCw, Search, Trash2 } from "lucide-react";
import "./styles.css";

type CollectionNode = { key: string; name: string; parent_key?: string | null; children: CollectionNode[] };
type JobStatus = { jobId: string; collectionKey: string; stage: string; status: string; percent: number; done: number; total: number; currentTitle?: string | null; warnings: string[]; error?: string | null };
type Citation = { itemKey: string; attachmentKey?: string | null; title: string; year?: number | null; page?: number | null; url: string; snippet?: string | null };
type ChatResponse = { answer: string; mode: string; citations: Citation[] };
type Message = { role: "user" | "assistant"; text: string; mode?: string; citations?: Citation[] };
type ProviderConfig = { providerName: string; baseUrl: string; model: string; hasApiKey: boolean };
type ModelProfile = { id: number; name: string; isDefault: boolean; embedding: ProviderConfig; chat: ProviderConfig };
type ConfigStatus = { hasApiKey: boolean; hasOpenaiKey: boolean; warning?: string; activeProfileId?: number | null; profiles: ModelProfile[]; providerName: string; apiBaseUrl: string; embeddingModel: string; chatModel: string; embedding: ProviderConfig; chat: ProviderConfig };
type IndexStatus = { built: boolean; inferred: boolean; chunkCount: number; itemCount: number; builtAt?: string | null; embeddingModel?: string; embeddingProviderName?: string };

function App() {
  const [collections, setCollections] = useState<CollectionNode[]>([]);
  const [selectedKey, setSelectedKey] = useState("");
  const [loadingCollections, setLoadingCollections] = useState(false);
  const [collectionError, setCollectionError] = useState("");
  const [job, setJob] = useState<JobStatus | null>(null);
  const [indexStatus, setIndexStatus] = useState<IndexStatus | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [config, setConfig] = useState<ConfigStatus | null>(null);
  const [activeProfileId, setActiveProfileId] = useState<number | "">("");
  const [profileNameInput, setProfileNameInput] = useState("");
  const [embeddingProviderNameInput, setEmbeddingProviderNameInput] = useState("Qwen / Aliyun");
  const [embeddingBaseUrlInput, setEmbeddingBaseUrlInput] = useState("");
  const [embeddingModelInput, setEmbeddingModelInput] = useState("");
  const [embeddingApiKeyInput, setEmbeddingApiKeyInput] = useState("");
  const [chatProviderNameInput, setChatProviderNameInput] = useState("DeepSeek");
  const [chatBaseUrlInput, setChatBaseUrlInput] = useState("https://api.deepseek.com/v1");
  const [chatModelInput, setChatModelInput] = useState("deepseek-chat");
  const [chatApiKeyInput, setChatApiKeyInput] = useState("");
  const [configMessage, setConfigMessage] = useState("");
  const [savingKey, setSavingKey] = useState(false);

  const selectedCollection = useMemo(() => findCollection(collections, selectedKey), [collections, selectedKey]);
  const builtForCurrentModel = Boolean(indexStatus?.built && config?.hasApiKey);
  const ready = job?.status === "complete" || builtForCurrentModel;

  useEffect(() => { void loadConfig(); void loadCollections(); }, []);
  useEffect(() => { void loadIndexStatus(); }, [selectedKey, config?.activeProfileId, config?.embedding?.model, config?.embedding?.baseUrl]);

  async function loadCollections() {
    setLoadingCollections(true);
    setCollectionError("");
    try {
      const response = await fetch("/api/zotero/collections");
      if (!response.ok) throw new Error(await readError(response));
      const data = (await response.json()) as CollectionNode[];
      setCollections(data);
      if (!selectedKey && data[0]) setSelectedKey(data[0].key);
    } catch (error) {
      setCollectionError(error instanceof Error ? error.message : String(error));
    } finally {
      setLoadingCollections(false);
    }
  }

  async function loadConfig() {
    try {
      const response = await fetch("/api/config");
      if (!response.ok) throw new Error(await readError(response));
      const data = (await response.json()) as ConfigStatus;
      applyConfigToForm(data);
    } catch (error) {
      setConfigMessage(error instanceof Error ? error.message : String(error));
    }
  }

  function applyConfigToForm(data: ConfigStatus) {
    setConfig(data);
    const active = data.profiles?.find((profile) => profile.id === data.activeProfileId) ?? data.profiles?.[0];
    setActiveProfileId(active?.id ?? "");
    setProfileNameInput(active?.name || `${data.embedding?.providerName || "Embedding"} / ${data.chat?.providerName || "Chat"}`);
    setEmbeddingProviderNameInput(active?.embedding.providerName || data.embedding?.providerName || "Qwen / Aliyun");
    setEmbeddingBaseUrlInput(active?.embedding.baseUrl || data.embedding?.baseUrl || "");
    setEmbeddingModelInput(active?.embedding.model || data.embeddingModel || "");
    setChatProviderNameInput(active?.chat.providerName || data.chat?.providerName || "DeepSeek");
    setChatBaseUrlInput(active?.chat.baseUrl || data.chat?.baseUrl || data.apiBaseUrl || "https://api.deepseek.com/v1");
    setChatModelInput(active?.chat.model || data.chatModel || "deepseek-chat");
  }

  async function loadIndexStatus() {
    if (!selectedKey || !config?.hasApiKey) {
      setIndexStatus(null);
      return;
    }
    try {
      const response = await fetch(`/api/index-status/${selectedKey}`);
      if (!response.ok) throw new Error(await readError(response));
      setIndexStatus((await response.json()) as IndexStatus);
    } catch {
      setIndexStatus(null);
    }
  }

  function selectedProfileChanged(value: string) {
    const id = Number(value);
    const profile = config?.profiles.find((item) => item.id === id);
    setActiveProfileId(Number.isFinite(id) ? id : "");
    if (profile) {
      setProfileNameInput(profile.name);
      setEmbeddingProviderNameInput(profile.embedding.providerName);
      setEmbeddingBaseUrlInput(profile.embedding.baseUrl);
      setEmbeddingModelInput(profile.embedding.model);
      setChatProviderNameInput(profile.chat.providerName);
      setChatBaseUrlInput(profile.chat.baseUrl);
      setChatModelInput(profile.chat.model);
      setEmbeddingApiKeyInput("");
      setChatApiKeyInput("");
      setConfigMessage("Profile loaded into the form. Click Apply to use it.");
    }
  }

  function requestBody() {
    return {
      profileId: typeof activeProfileId === "number" ? activeProfileId : null,
      profileName: profileNameInput,
      embeddingApiKey: embeddingApiKeyInput.trim(),
      embeddingProviderName: embeddingProviderNameInput,
      embeddingBaseUrl: embeddingBaseUrlInput,
      embeddingModel: embeddingModelInput,
      chatApiKey: chatApiKeyInput.trim(),
      chatProviderName: chatProviderNameInput,
      chatBaseUrl: chatBaseUrlInput,
      chatModel: chatModelInput
    };
  }

  function validateConfigInputs(requireSavedKeys: boolean) {
    const profile = typeof activeProfileId === "number" ? config?.profiles.find((item) => item.id === activeProfileId) : null;
    if (!profileNameInput.trim()) return "Fill a profile name.";
    if (!embeddingApiKeyInput.trim() && requireSavedKeys && !profile?.embedding.hasApiKey) return "Fill Embedding API Key.";
    if (!chatApiKeyInput.trim() && requireSavedKeys && !profile?.chat.hasApiKey) return "Fill Chat API Key.";
    if (!embeddingBaseUrlInput.trim()) return "Fill Embedding Base URL.";
    if (!embeddingModelInput.trim()) return "Fill Embedding model.";
    if (!chatBaseUrlInput.trim()) return "Fill Chat Base URL.";
    if (!chatModelInput.trim()) return "Fill Chat model.";
    return "";
  }

  async function saveModelConfig(event: FormEvent) {
    event.preventDefault();
    await saveProfile(false);
  }

  async function saveProfile(asNew: boolean) {
    const validationError = validateConfigInputs(true);
    if (validationError) return setConfigMessage(validationError);
    setSavingKey(true);
    setConfigMessage("");
    try {
      const method = asNew || !activeProfileId ? "POST" : "PUT";
      const url = method === "POST" ? "/api/model-profiles" : `/api/model-profiles/${activeProfileId}`;
      const response = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...requestBody(), profileId: asNew ? null : activeProfileId }) });
      if (!response.ok) throw new Error(await readError(response));
      setEmbeddingApiKeyInput("");
      setChatApiKeyInput("");
      setConfigMessage(asNew ? "New API profile saved and applied." : "API profile saved and applied.");
      await loadConfig();
    } catch (error) {
      setConfigMessage(error instanceof Error ? error.message : String(error));
    } finally {
      setSavingKey(false);
    }
  }

  async function applySelectedProfile() {
    if (!activeProfileId) return;
    setSavingKey(true);
    setConfigMessage("");
    try {
      const response = await fetch(`/api/model-profiles/${activeProfileId}/apply`, { method: "POST" });
      if (!response.ok) throw new Error(await readError(response));
      setConfigMessage("API profile applied.");
      await loadConfig();
    } catch (error) {
      setConfigMessage(error instanceof Error ? error.message : String(error));
    } finally {
      setSavingKey(false);
    }
  }

  async function deleteSelectedProfile() {
    if (!activeProfileId) return;
    setSavingKey(true);
    setConfigMessage("");
    try {
      const response = await fetch(`/api/model-profiles/${activeProfileId}`, { method: "DELETE" });
      if (!response.ok) throw new Error(await readError(response));
      setEmbeddingApiKeyInput("");
      setChatApiKeyInput("");
      setConfigMessage("API profile deleted.");
      await loadConfig();
    } catch (error) {
      setConfigMessage(error instanceof Error ? error.message : String(error));
    } finally {
      setSavingKey(false);
    }
  }

  async function startIngest(forceRebuild: boolean) {
    if (!selectedKey) return;
    if (!config?.hasApiKey) {
      setJob(failedJob(selectedKey, "Configure both Embedding API and Chat API before building the index."));
      return;
    }
    if (builtForCurrentModel && !forceRebuild) return;
    setJob(null);
    const response = await fetch("/api/ingest", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ collectionKey: selectedKey, forceRebuild }) });
    if (!response.ok) {
      setJob(failedJob(selectedKey, await readError(response)));
      return;
    }
    const { jobId } = (await response.json()) as { jobId: string };
    const scheme = window.location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(`${scheme}://${window.location.host}/api/jobs/${jobId}/events`);
    socket.onmessage = (event) => {
      const nextJob = JSON.parse(event.data) as JobStatus;
      setJob(nextJob);
      if (nextJob.status === "complete") void loadIndexStatus();
    };
    socket.onerror = () => setJob((previous) => previous ?? failedJob(selectedKey, "WebSocket progress connection failed."));
  }

  async function ask(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (!text || !selectedKey) return;
    setQuestion("");
    setAsking(true);
    setMessages((current) => [...current, { role: "user", text }]);
    try {
      const response = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ collectionKey: selectedKey, question: text }) });
      if (!response.ok) throw new Error(await readError(response));
      const data = (await response.json()) as ChatResponse;
      setMessages((current) => [...current, { role: "assistant", text: data.answer, mode: data.mode, citations: data.citations }]);
    } catch (error) {
      setMessages((current) => [...current, { role: "assistant", text: error instanceof Error ? error.message : String(error), mode: "error" }]);
    } finally {
      setAsking(false);
    }
  }

  return (
    <main className="shell">
      <section className="topbar">
        <div><h1>Zotero Local RAG</h1><p>Select a Zotero collection, build a local index, then query papers with page-level citations.</p></div>
        <button className="iconButton" type="button" onClick={loadCollections} title="Refresh Zotero collections">{loadingCollections ? <Loader2 className="spin" /> : <RefreshCw />}</button>
      </section>
      <section className="workspace">
        <aside className="sidebar">
          <div className="sectionHeader"><Folder size={18} /><span>Zotero Collections</span></div>
          {collectionError ? <div className="alert">{collectionError}</div> : null}
          <div className="tree">{collections.map((node) => <CollectionRow key={node.key} node={node} depth={0} selectedKey={selectedKey} onSelect={setSelectedKey} />)}</div>
        </aside>
        <section className="panel">
          <div className={`buildBand ${builtForCurrentModel ? "built" : ""}`}>
            <div>
              <div className="sectionHeader"><BookOpen size={18} /><span>{selectedCollection?.name ?? "No collection selected"}</span>{builtForCurrentModel ? <CheckCircle2 className="ok" size={18} /> : null}</div>
              <p className="muted">{builtForCurrentModel ? `Built with ${indexStatus?.embeddingModel || config?.embedding.model}; ${indexStatus?.chunkCount ?? 0} chunks indexed.` : "PDFs, metadata, page mapping, and vectors are stored under the local data directory."}</p>
            </div>
            <div className="actions">
              <button type="button" onClick={() => void startIngest(false)} disabled={!selectedKey || !config?.hasApiKey || builtForCurrentModel}><Play size={16} />{builtForCurrentModel ? "Built" : "Build Index"}</button>
              <button type="button" className="secondary" onClick={() => void startIngest(true)} disabled={!selectedKey || !config?.hasApiKey}><RefreshCw size={16} />Rebuild</button>
            </div>
          </div>
          <ConfigPanel config={config} activeProfileId={activeProfileId} profileNameInput={profileNameInput} embeddingProviderNameInput={embeddingProviderNameInput} embeddingBaseUrlInput={embeddingBaseUrlInput} embeddingModelInput={embeddingModelInput} embeddingApiKeyInput={embeddingApiKeyInput} chatProviderNameInput={chatProviderNameInput} chatBaseUrlInput={chatBaseUrlInput} chatModelInput={chatModelInput} chatApiKeyInput={chatApiKeyInput} configMessage={configMessage} savingKey={savingKey} onProfileSelect={selectedProfileChanged} onProfileNameInput={setProfileNameInput} onEmbeddingProviderNameInput={setEmbeddingProviderNameInput} onEmbeddingBaseUrlInput={setEmbeddingBaseUrlInput} onEmbeddingModelInput={setEmbeddingModelInput} onEmbeddingApiKeyInput={setEmbeddingApiKeyInput} onChatProviderNameInput={setChatProviderNameInput} onChatBaseUrlInput={setChatBaseUrlInput} onChatModelInput={setChatModelInput} onChatApiKeyInput={setChatApiKeyInput} onSubmit={saveModelConfig} onSaveNew={() => void saveProfile(true)} onApply={() => void applySelectedProfile()} onDelete={() => void deleteSelectedProfile()} />
          <Progress job={job} />
          <div className="chat">
            <div className="sectionHeader"><MessageSquareText size={18} /><span>Literature Q&A</span>{ready ? <CheckCircle2 className="ok" size={18} /> : null}</div>
            <div className="messages">{messages.length === 0 ? <div className="empty"><Search size={28} /><span>After indexing, ask full-text questions or metadata questions about authors, years, and journals.</span></div> : messages.map((message, index) => <MessageBubble key={index} message={message} />)}</div>
            <form className="composer" onSubmit={ask}><textarea value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Example: Which papers did this author publish after 2015?" rows={3} /><button type="submit" disabled={!selectedKey || asking}>{asking ? <Loader2 className="spin" size={16} /> : <Search size={16} />}Ask</button></form>
          </div>
        </section>
      </section>
    </main>
  );
}

function ConfigPanel(props: { config: ConfigStatus | null; activeProfileId: number | ""; profileNameInput: string; embeddingProviderNameInput: string; embeddingBaseUrlInput: string; embeddingModelInput: string; embeddingApiKeyInput: string; chatProviderNameInput: string; chatBaseUrlInput: string; chatModelInput: string; chatApiKeyInput: string; configMessage: string; savingKey: boolean; onProfileSelect: (value: string) => void; onProfileNameInput: (value: string) => void; onEmbeddingProviderNameInput: (value: string) => void; onEmbeddingBaseUrlInput: (value: string) => void; onEmbeddingModelInput: (value: string) => void; onEmbeddingApiKeyInput: (value: string) => void; onChatProviderNameInput: (value: string) => void; onChatBaseUrlInput: (value: string) => void; onChatModelInput: (value: string) => void; onChatApiKeyInput: (value: string) => void; onSubmit: (event: FormEvent) => void; onSaveNew: () => void; onApply: () => void; onDelete: () => void }) {
  const { config, activeProfileId, profileNameInput, embeddingProviderNameInput, embeddingBaseUrlInput, embeddingModelInput, embeddingApiKeyInput, chatProviderNameInput, chatBaseUrlInput, chatModelInput, chatApiKeyInput, configMessage, savingKey, onProfileSelect, onProfileNameInput, onEmbeddingProviderNameInput, onEmbeddingBaseUrlInput, onEmbeddingModelInput, onEmbeddingApiKeyInput, onChatProviderNameInput, onChatBaseUrlInput, onChatModelInput, onChatApiKeyInput, onSubmit, onSaveNew, onApply, onDelete } = props;
  const selectedProfile = config?.profiles.find((profile) => profile.id === activeProfileId);
  return <div className={`configPanel ${config?.hasApiKey ? "ready" : "missing"}`}>
    <div className="sectionHeader"><KeyRound size={18} /><span>Model API</span></div>
    <div className="profileToolbar">
      <select value={activeProfileId} onChange={(event) => onProfileSelect(event.target.value)}>{config?.profiles.length ? config.profiles.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}{profile.isDefault ? " (default)" : ""}</option>) : <option value="">No saved profiles</option>}</select>
      <button type="button" className="secondary" onClick={onApply} disabled={!activeProfileId || savingKey}><CheckCircle2 size={16} />Apply</button>
      <button type="button" className="secondary" onClick={onSaveNew} disabled={savingKey}><Plus size={16} />Save New</button>
      <button type="button" className="danger" onClick={onDelete} disabled={!activeProfileId || savingKey}><Trash2 size={16} />Delete</button>
    </div>
    <form className="splitProviderForm" onSubmit={onSubmit}>
      <input className="profileNameInput" value={profileNameInput} onChange={(event) => onProfileNameInput(event.target.value)} placeholder="Profile name" />
      <fieldset><legend>Embedding API</legend><input value={embeddingProviderNameInput} onChange={(event) => onEmbeddingProviderNameInput(event.target.value)} placeholder="Provider, e.g. Qwen / Aliyun" /><input value={embeddingBaseUrlInput} onChange={(event) => onEmbeddingBaseUrlInput(event.target.value)} placeholder="Embedding Base URL" /><input value={embeddingModelInput} onChange={(event) => onEmbeddingModelInput(event.target.value)} placeholder="Embedding model" /><input value={embeddingApiKeyInput} onChange={(event) => onEmbeddingApiKeyInput(event.target.value)} type="password" autoComplete="off" placeholder={selectedProfile?.embedding.hasApiKey ? "Embedding API Key saved; leave blank to keep it" : "Embedding API Key"} /></fieldset>
      <fieldset><legend>Chat API</legend><input value={chatProviderNameInput} onChange={(event) => onChatProviderNameInput(event.target.value)} placeholder="Provider, e.g. DeepSeek" /><input value={chatBaseUrlInput} onChange={(event) => onChatBaseUrlInput(event.target.value)} placeholder="Chat Base URL" /><input value={chatModelInput} onChange={(event) => onChatModelInput(event.target.value)} placeholder="Chat model" /><input value={chatApiKeyInput} onChange={(event) => onChatApiKeyInput(event.target.value)} type="password" autoComplete="off" placeholder={selectedProfile?.chat.hasApiKey ? "Chat API Key saved; leave blank to keep it" : "Chat API Key"} /></fieldset>
      <button type="submit" disabled={savingKey}>{savingKey ? <Loader2 className="spin" size={16} /> : <KeyRound size={16} />}Save Changes</button>
    </form>
    <p className="muted">Embedding: {config?.embedding?.model || embeddingModelInput || "not configured"} | Chat: {config?.chat?.model || chatModelInput || "not configured"}</p>
    {config?.warning ? <div className="alert">{config.warning}</div> : null}{configMessage ? <div className="configMessage">{configMessage}</div> : null}
  </div>;
}

function CollectionRow({ node, depth, selectedKey, onSelect }: { node: CollectionNode; depth: number; selectedKey: string; onSelect: (key: string) => void }) { return <><button type="button" className={`treeRow ${selectedKey === node.key ? "selected" : ""}`} style={{ paddingLeft: `${12 + depth * 18}px` }} onClick={() => onSelect(node.key)}><Folder size={15} /><span>{node.name}</span></button>{node.children.map((child) => <CollectionRow key={child.key} node={child} depth={depth + 1} selectedKey={selectedKey} onSelect={onSelect} />)}</>; }
function Progress({ job }: { job: JobStatus | null }) { const percent = job ? Math.round(job.percent) : 0; return <div className={`progressWrap ${job?.status ?? ""}`}><div className="progressMeta"><span>{job?.error ?? job?.currentTitle ?? stageLabel(job?.stage ?? "idle")}</span><span>{percent}%</span></div><div className="progressTrack"><div className="progressFill" style={{ width: `${Math.max(0, Math.min(100, percent))}%` }} /></div><div className="muted">{stageLabel(job?.stage ?? "idle")} | {job?.done ?? 0}/{job?.total ?? 0}</div>{job?.warnings.length ? <details className="warnings"><summary>{job.warnings.length} warnings</summary>{job.warnings.map((warning, index) => <div key={index}>{warning}</div>)}</details> : null}</div>; }
function MessageBubble({ message }: { message: Message }) { return <article className={`bubble ${message.role}`}><div className="bubbleText">{renderAnswer(message.text, message.citations ?? [])}</div>{message.citations?.length ? <details className="referenceDetails"><summary>References ({message.citations.length})</summary><ol>{message.citations.map((citation, index) => <li key={`${citation.itemKey}-${citation.page ?? index}`}><a href={citation.url}>[S{index + 1}] {citation.title}{citation.year ? `, ${citation.year}` : ""}{citation.page ? `, p.${citation.page}` : ""}</a></li>)}</ol></details> : null}{message.mode ? <div className="mode">{message.mode}</div> : null}</article>; }
function renderAnswer(text: string, citations: Citation[]) { const parts: React.ReactNode[] = []; const regex = /\[S(\d+)\]/g; let lastIndex = 0; let match: RegExpExecArray | null; while ((match = regex.exec(text)) !== null) { const sourceNumber = Number(match[1]); const citation = citations[sourceNumber - 1]; if (match.index > lastIndex) parts.push(text.slice(lastIndex, match.index)); parts.push(citation ? <a className="inlineCitation" href={citation.url} key={`${match.index}-${sourceNumber}`}>[{sourceNumber}]</a> : <span className="inlineCitation missing" key={`${match.index}-${sourceNumber}`}>[{sourceNumber}]</span>); lastIndex = match.index + match[0].length; } if (lastIndex < text.length) parts.push(text.slice(lastIndex)); return parts; }
function findCollection(nodes: CollectionNode[], key: string): CollectionNode | null { for (const node of nodes) { if (node.key === key) return node; const child = findCollection(node.children, key); if (child) return child; } return null; }
function stageLabel(stage: string) { return ({ idle: "Waiting", queued: "Queued", zotero: "Reading Zotero", pdf: "Copying and extracting PDFs", index: "Writing vector index", complete: "Complete", failed: "Failed" } as Record<string, string>)[stage] ?? stage; }
function failedJob(collectionKey: string, error: string): JobStatus { return { jobId: "", collectionKey, stage: "failed", status: "failed", percent: 100, done: 0, total: 0, warnings: [], error }; }
async function readError(response: Response) { const body = await response.text(); if (!body) return `${response.status} ${response.statusText}`; try { const data = JSON.parse(body) as { detail?: unknown }; if (typeof data.detail === "string") return data.detail; if (data.detail) return JSON.stringify(data.detail); return JSON.stringify(data); } catch { return body; } }

createRoot(document.getElementById("root")!).render(<React.StrictMode><App /></React.StrictMode>);
