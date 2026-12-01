import { useState } from "react";

export default function Login({ onLogin, onRegister, notice }) {
  const [mode, setMode] = useState("signin");
  const [f, setF] = useState({ name: "", username: "", password: "", confirm: "" });
  const [err, setErr] = useState(notice || null);
  const [busy, setBusy] = useState(false);
  const register = mode === "register";
  const set = (k, v) => setF((p) => ({ ...p, [k]: v }));
  const switchTo = (m) => { setMode(m); setErr(null); };

  const submit = async (e) => {
    e.preventDefault();
    setErr(null);
    if (register && f.password !== f.confirm) return setErr("The two passwords do not match.");
    setBusy(true);
    try {
      if (register) await onRegister(f.username.trim(), f.name, f.password);
      else await onLogin(f.username.trim(), f.password);
    } catch (x) { setErr(x.message); }
    setBusy(false);
  };
  const ready = f.username && f.password && (!register || (f.name && f.confirm));

  return (
    <div className="login">
      <h2>{register ? "Create account" : "Sign in"}</h2>
      {register && <p className="lead" style={{ fontSize: 17 }}>This creates a customer account.</p>}
      <form className="form" onSubmit={submit}>
        {register && <>
          <label htmlFor="n">Full name</label>
          <input id="n" value={f.name} onChange={(e) => set("name", e.target.value)} autoComplete="name" autoFocus />
        </>}
        <label htmlFor="u">Username</label>
        <input id="u" value={f.username} onChange={(e) => set("username", e.target.value)} autoComplete="username" autoFocus={!register} />
        {register && <p className="mu" style={{ marginTop: 6, fontSize: 13 }}>3 to 32 characters: lowercase letters, digits, dots or underscores.</p>}
        <label htmlFor="p">Password</label>
        <input id="p" type="password" value={f.password} onChange={(e) => set("password", e.target.value)} autoComplete={register ? "new-password" : "current-password"} />
        {register && <>
          {<p className="mu" style={{ marginTop: 6, fontSize: 13 }}>At least 8 characters.</p>}
          <label htmlFor="c">Confirm password</label>
          <input id="c" type="password" value={f.confirm} onChange={(e) => set("confirm", e.target.value)} autoComplete="new-password" />
        </>}
        {err && <div className="lock" style={{ marginTop: 20 }}>{err}</div>}
        <button className="btn" type="submit" disabled={busy || !ready}>
          {busy ? (register ? "Creating account…" : "Signing in…") : (register ? "Create account" : "Sign in")}
        </button>
      </form>
      <p className="demo-hint">
        {register
          ? <>Already have an account? <button className="textbtn" type="button" onClick={() => switchTo("signin")}>Sign in</button></>
          : <>New customer? <button className="textbtn" type="button" onClick={() => switchTo("register")}>Create an account</button><br />
              Demo accounts: r.mehta (customer), analyst, risk, admin.<br />Password: finguard-demo</>}
      </p>
    </div>
  );
}