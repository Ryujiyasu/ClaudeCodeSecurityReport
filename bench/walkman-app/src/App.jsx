import { useState, useRef, useEffect } from "react";

const PHASE = { CHAT: "chat", CRYSTALLIZE: "crystallize", PUSH: "push", DONE: "done" };

export default function App() {
  const [phase, setPhase] = useState(PHASE.CHAT);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [apiKey, setApiKey] = useState(localStorage.getItem("anthropic_key") || "");
  const [ghToken, setGhToken] = useState(localStorage.getItem("gh_token") || "");
  const [loading, setLoading] = useState(false);
  const [crystal, setCrystal] = useState(null);
  const [repoUrl, setRepoUrl] = useState("");
  const [showSettings, setShowSettings] = useState(false);
  const chatEndRef = useRef(null);

  useEffect(() => { chatEndRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);
  useEffect(() => { if (apiKey) localStorage.setItem("anthropic_key", apiKey); }, [apiKey]);
  useEffect(() => { if (ghToken) localStorage.setItem("gh_token", ghToken); }, [ghToken]);

  const sendMessage = async () => {
    if (!input.trim() || !apiKey || loading) return;
    const userMsg = { role: "user", content: input.trim() };
    const newMessages = [...messages, userMsg];
    setMessages(newMessages);
    setInput("");
    setLoading(true);
    try {
      const res = await fetch("https://api.anthropic.com/v1/messages", {
        method: "POST",
        headers: { "Content-Type": "application/json", "x-api-key": apiKey, "anthropic-version": "2023-06-01", "anthropic-dangerous-direct-browser-access": "true" },
        body: JSON.stringify({
          model: "claude-sonnet-4-20250514", max_tokens: 4096,
          system: "あなたはソフトウェア設計のパートナーです。ユーザーと歩きながら議論し、アイデアを構造化します。日本語で簡潔に応答してください。ユーザーのアイデアを深掘りし、問題点を指摘し、設計を洗練させてください。",
          messages: newMessages.map(m => ({ role: m.role, content: m.content })),
        }),
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setMessages([...newMessages, { role: "assistant", content: data.content[0].text }]);
    } catch (e) {
      setMessages([...newMessages, { role: "assistant", content: `エラー: ${e.message}` }]);
    }
    setLoading(false);
  };

  const crystallize = async () => {
    if (!apiKey || loading) return;
    setLoading(true);
    setPhase(PHASE.CRYSTALLIZE);
    try {
      const conv = messages.map(m => `${m.role === "user" ? "User" : "Claude"}: ${m.content}`).join("\n\n");
      const res = await fetch("https://api.anthropic.com/v1/messages", {
        method: "POST",
        headers: { "Content-Type": "application/json", "x-api-key": apiKey, "anthropic-version": "2023-06-01", "anthropic-dangerous-direct-browser-access": "true" },
        body: JSON.stringify({
          model: "claude-sonnet-4-20250514", max_tokens: 8192,
          system: `会話からソフトウェアプロジェクトの設計を抽出してください。必ず以下のJSON形式のみを出力：
{"name":"リポジトリ名","description":"説明","readme":"README.md全文","files":[{"path":"パス","content":"内容"}],"next_steps":["次にやること"]}
会話にない内容を推測で追加しないでください。`,
          messages: [{ role: "user", content: `以下の会話からプロジェクト設計を抽出:\n\n${conv}` }],
        }),
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      const jsonMatch = data.content[0].text.match(/\{[\s\S]*\}/);
      if (!jsonMatch) throw new Error("JSON抽出失敗");
      setCrystal(JSON.parse(jsonMatch[0]));
    } catch (e) {
      setCrystal({ error: e.message });
    }
    setLoading(false);
  };

  const pushToGithub = async () => {
    if (!ghToken || !crystal || crystal.error) return;
    setLoading(true);
    setPhase(PHASE.PUSH);
    try {
      const userRes = await fetch("https://api.github.com/user", { headers: { Authorization: `token ${ghToken}` } });
      const { login } = await userRes.json();
      await fetch("https://api.github.com/user/repos", {
        method: "POST",
        headers: { Authorization: `token ${ghToken}`, "Content-Type": "application/json" },
        body: JSON.stringify({ name: crystal.name, description: crystal.description, auto_init: false }),
      });
      const files = [{ path: "README.md", content: crystal.readme }, ...(crystal.files || [])];
      for (const file of files) {
        await fetch(`https://api.github.com/repos/${login}/${crystal.name}/contents/${file.path}`, {
          method: "PUT",
          headers: { Authorization: `token ${ghToken}`, "Content-Type": "application/json" },
          body: JSON.stringify({ message: `init: ${file.path}`, content: btoa(unescape(encodeURIComponent(file.content))) }),
        });
      }
      setRepoUrl(`https://github.com/${login}/${crystal.name}`);
      setPhase(PHASE.DONE);
    } catch (e) { alert(`Push失敗: ${e.message}`); setPhase(PHASE.CRYSTALLIZE); }
    setLoading(false);
  };

  const reset = () => { setPhase(PHASE.CHAT); setMessages([]); setCrystal(null); setRepoUrl(""); };

  return (
    <div className="min-h-screen bg-slate-900 flex flex-col max-w-lg mx-auto">
      {/* ヘッダー */}
      <header className="bg-slate-800 border-b border-slate-700 px-4 py-3 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2">
          <span className="text-2xl">🚶</span>
          <h1 className="text-lg font-bold text-white">Walkman</h1>
          <span className="text-xs text-slate-500">歩きながら、作る</span>
        </div>
        <button onClick={() => setShowSettings(!showSettings)} className="text-slate-400 hover:text-white text-lg cursor-pointer">⚙️</button>
      </header>

      {showSettings && (
        <div className="bg-slate-800 border-b border-slate-700 px-4 py-3 space-y-2">
          <div>
            <label className="text-xs text-slate-400">Anthropic API Key</label>
            <input type="password" value={apiKey} onChange={e => setApiKey(e.target.value)}
              className="w-full bg-slate-700 text-white text-sm rounded-lg px-3 py-2 mt-1 outline-none focus:ring-1 focus:ring-blue-500" placeholder="sk-ant-..." />
          </div>
          <div>
            <label className="text-xs text-slate-400">GitHub Token</label>
            <input type="password" value={ghToken} onChange={e => setGhToken(e.target.value)}
              className="w-full bg-slate-700 text-white text-sm rounded-lg px-3 py-2 mt-1 outline-none focus:ring-1 focus:ring-blue-500" placeholder="ghp_..." />
          </div>
        </div>
      )}

      {/* APIキー未設定 */}
      {!apiKey && phase === PHASE.CHAT && (
        <div className="flex-1 flex items-center justify-center p-6">
          <div className="text-center">
            <div className="text-5xl mb-4">🚶</div>
            <h2 className="text-xl font-bold text-white mb-2">Walkman</h2>
            <p className="text-slate-400 text-sm mb-4">歩きながらClaudeと議論し、<br />アイデアをリポジトリに結晶化する。</p>
            <button onClick={() => setShowSettings(true)} className="px-5 py-2.5 bg-blue-600 text-white rounded-xl text-sm font-bold cursor-pointer">⚙️ APIキーを設定</button>
          </div>
        </div>
      )}

      {/* チャット */}
      {apiKey && phase === PHASE.CHAT && (
        <>
          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {messages.length === 0 && (
              <div className="text-center py-12">
                <div className="text-4xl mb-3">💡</div>
                <p className="text-slate-400 text-sm">アイデアを話してみよう。<br />議論が固まったら「結晶化」で<br />リポジトリが生まれる。</p>
              </div>
            )}
            {messages.map((msg, i) => (
              <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
                <div className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap ${
                  msg.role === "user" ? "bg-blue-600 text-white rounded-br-md" : "bg-slate-700 text-slate-200 rounded-bl-md"
                }`}>{msg.content}</div>
              </div>
            ))}
            {loading && <div className="flex justify-start"><div className="bg-slate-700 rounded-2xl px-4 py-2.5 text-sm text-slate-400 rounded-bl-md animate-pulse">考え中...</div></div>}
            <div ref={chatEndRef} />
          </div>

          <div className="shrink-0 border-t border-slate-700 bg-slate-800 p-3">
            {messages.length >= 4 && (
              <button onClick={crystallize} disabled={loading}
                className="w-full mb-2 py-2.5 bg-emerald-600 text-white rounded-xl text-sm font-bold hover:bg-emerald-500 disabled:opacity-50 cursor-pointer">
                💎 結晶化 — リポジトリに変換する
              </button>
            )}
            <div className="flex gap-2">
              <input value={input} onChange={e => setInput(e.target.value)}
                onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); } }}
                placeholder="歩きながら、話す..." disabled={loading}
                className="flex-1 bg-slate-700 text-white text-sm rounded-xl px-4 py-2.5 outline-none focus:ring-1 focus:ring-blue-500" />
              <button onClick={sendMessage} disabled={loading || !input.trim()}
                className="px-4 py-2.5 bg-blue-600 text-white rounded-xl text-sm font-bold disabled:opacity-50 cursor-pointer">送信</button>
            </div>
          </div>
        </>
      )}

      {/* 結晶化 */}
      {phase === PHASE.CRYSTALLIZE && (
        <div className="flex-1 overflow-y-auto p-4">
          {loading ? (
            <div className="text-center py-12"><div className="text-4xl mb-3 animate-pulse">💎</div><p className="text-slate-400">会話を結晶化中...</p></div>
          ) : crystal?.error ? (
            <div className="text-center py-12">
              <p className="text-red-400 text-sm mb-4">{crystal.error}</p>
              <button onClick={() => setPhase(PHASE.CHAT)} className="px-5 py-2 bg-slate-700 text-white rounded-xl text-sm cursor-pointer">← 戻る</button>
            </div>
          ) : crystal ? (
            <div className="space-y-4">
              <div className="bg-slate-800 rounded-2xl p-5 border border-slate-700">
                <div className="flex items-center gap-2 mb-3"><span className="text-xl">💎</span><h2 className="text-lg font-bold text-white">結晶化完了</h2></div>
                <div className="space-y-2 text-sm">
                  <div><span className="text-slate-400 text-xs">名前</span><div className="text-white font-mono">{crystal.name}</div></div>
                  <div><span className="text-slate-400 text-xs">説明</span><div className="text-slate-300">{crystal.description}</div></div>
                  <div>
                    <span className="text-slate-400 text-xs">ファイル</span>
                    <div className="mt-1 space-y-1">
                      <div className="text-slate-300 font-mono text-xs bg-slate-700 rounded px-2 py-1">README.md</div>
                      {crystal.files?.map((f, i) => <div key={i} className="text-slate-300 font-mono text-xs bg-slate-700 rounded px-2 py-1">{f.path}</div>)}
                    </div>
                  </div>
                  {crystal.next_steps?.length > 0 && (
                    <div>
                      <span className="text-slate-400 text-xs">次のステップ</span>
                      <ul className="mt-1 space-y-1">{crystal.next_steps.map((s, i) => <li key={i} className="text-slate-300 text-xs">• {s}</li>)}</ul>
                    </div>
                  )}
                </div>
              </div>
              <div className="bg-slate-800 rounded-2xl p-5 border border-slate-700">
                <span className="text-xs text-slate-400">README.md</span>
                <div className="text-xs text-slate-300 mt-2 whitespace-pre-wrap font-mono max-h-48 overflow-y-auto">{crystal.readme}</div>
              </div>
              <div className="flex gap-2">
                <button onClick={() => setPhase(PHASE.CHAT)} className="flex-1 py-2.5 bg-slate-700 text-white rounded-xl text-sm font-bold cursor-pointer">← 議論に戻る</button>
                <button onClick={() => { if (!ghToken) { setShowSettings(true); return; } pushToGithub(); }}
                  className="flex-1 py-2.5 bg-emerald-600 text-white rounded-xl text-sm font-bold cursor-pointer">🚀 GitHub Push</button>
              </div>
            </div>
          ) : null}
        </div>
      )}

      {/* Push中 */}
      {phase === PHASE.PUSH && (
        <div className="flex-1 flex items-center justify-center"><div className="text-center"><div className="text-4xl mb-3 animate-pulse">🚀</div><p className="text-slate-400">Push中...</p></div></div>
      )}

      {/* 完了 */}
      {phase === PHASE.DONE && (
        <div className="flex-1 flex items-center justify-center p-6">
          <div className="text-center">
            <div className="text-5xl mb-4">✅</div>
            <h2 className="text-xl font-bold text-white mb-2">完成</h2>
            <p className="text-slate-400 text-sm mb-4">歩きながらの議論が、リポジトリになった。</p>
            <a href={repoUrl} target="_blank" rel="noopener noreferrer" className="block px-5 py-2.5 bg-blue-600 text-white rounded-xl text-sm font-bold mb-3">🔗 {repoUrl}</a>
            <button onClick={reset} className="px-5 py-2 bg-slate-700 text-slate-300 rounded-xl text-sm cursor-pointer">新しい議論を始める</button>
          </div>
        </div>
      )}
    </div>
  );
}
