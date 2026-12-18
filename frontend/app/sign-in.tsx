"use client";
import { useState } from "react";

export default function SignIn() {
  const [token, setToken] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return <main className="sign-in"><form onSubmit={async event => {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const res = await fetch("/api/session", {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({token})});
      if (!res.ok) throw new Error(res.status === 429 ? "Too many attempts. Try again in a minute." : "Sign-in failed. Check your access token.");
      setToken(""); window.location.replace("/");
    } catch (e) { setError(e instanceof Error ? e.message : "Sign-in unavailable"); }
    finally { setBusy(false); }
  }}>
    <div className="brand"><div className="brand-mark">D<span>.</span></div><strong>DocuMind AI</strong></div>
    <h1>Sign in to your workspace</h1>
    <p>Enter the access token provided by your administrator.</p>
    <label htmlFor="access-token">Workspace access token</label>
    <input id="access-token" type="password" autoComplete="current-password" value={token}
      onChange={e => setToken(e.target.value)} required maxLength={128}/>
    <button className="primary" disabled={busy || !token} type="submit">{busy ? "Signing in…" : "Sign in"}</button>
    {error && <p role="alert" className="error">{error}</p>}
  </form></main>;
}
