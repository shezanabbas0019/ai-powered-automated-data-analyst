import React, { useState } from "react";
import { useAuth } from "./AuthContext";

import "./auth.css";

export default function AuthPage() {

  const { login, register } = useAuth();

  const [isRegister, setIsRegister] = useState(false);

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {

    event.preventDefault();

    setBusy(true);
    setError("");

    try {

      if (isRegister) {
        await register(name, email, password);
      } else {
        await login(email, password);
      }

    } catch (err) {

      setError(err.message);

    } finally {

      setBusy(false);

    }
  }

  return (

    <div className="auth-page">

      <div className="auth-intro">

        <div className="auth-logo">▥</div>

        <span className="auth-label">
          INTELLIGENT ANALYTICS PLATFORM
        </span>

        <h1>Data Analyst AI</h1>

        <h2>Transform data into decisions.</h2>

        <p>
          Analyze datasets, discover insights,
          generate SQL and build intelligent
          business reports.
        </p>

        <div className="auth-features">

          <span>✓ Automated Data Analysis</span>
          <span>✓ AI-Powered SQL Analyst</span>
          <span>✓ Predictive Analytics</span>
          <span>✓ Business Intelligence</span>

        </div>

      </div>

      <div className="auth-card">

        <h2>
          {isRegister
            ? "Create your account"
            : "Welcome back"}
        </h2>

        <p>
          {isRegister
            ? "Start your analytics journey."
            : "Sign in to your analytics platform."}
        </p>

        {error && (
          <div className="auth-error" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit}>

          {isRegister && (

            <label>
              Full Name

              <input
                value={name}
                onChange={e => setName(e.target.value)}
                placeholder="Enter your name"
                autoComplete="name"
                minLength={2}
                maxLength={80}
                required
              />

            </label>

          )}

          <label>
            Email Address

            <input
              type="email"
              value={email}
              onChange={e => setEmail(e.target.value)}
              placeholder="you@example.com"
              autoComplete="email"
              required
            />

          </label>

          <label>
            Password

            <div className="auth-password">

              <input
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="Enter your password"
                autoComplete={
                  isRegister
                    ? "new-password"
                    : "current-password"
                }
                minLength={isRegister ? 8 : 1}
                maxLength={128}
                required
              />

              <button
                type="button"
                onClick={() =>
                  setShowPassword(!showPassword)
                }
              >
                {showPassword ? "Hide" : "Show"}
              </button>

            </div>

          </label>

          <button
            type="submit"
            className="auth-submit"
            disabled={busy}
          >

            {busy
              ? "Please wait..."
              : isRegister
                ? "Create Account"
                : "Sign In"}

          </button>

        </form>

        <div className="auth-switch">

          {isRegister
            ? "Already have an account?"
            : "Don't have an account?"}

          <button
            disabled={busy}
            onClick={() => {
              setIsRegister(!isRegister);
              setError("");
              setPassword("");
            }}
          >

            {isRegister
              ? "Sign In"
              : "Create Account"}

          </button>

        </div>

      </div>

    </div>
  );
}