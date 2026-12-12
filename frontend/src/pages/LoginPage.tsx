import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation } from "react-router";

import { errorMessage } from "../api";
import { useAuth, type FromState } from "../auth";
import { FormAlert, SubmitButton } from "../components/FormParts";
import TextField from "../components/TextField";

type FieldErrors = { email?: string; password?: string };

export default function LoginPage() {
  const { user, login } = useAuth();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [serverError, setServerError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (user) {
    const from = (location.state as FromState)?.from;
    return <Navigate to={from ? `${from.pathname}${from.search ?? ""}` : "/"} replace />;
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const errors: FieldErrors = {};
    if (!email.trim()) errors.email = "Enter your email";
    if (!password) errors.password = "Enter your password";
    setFieldErrors(errors);
    setServerError("");
    if (Object.keys(errors).length > 0) return;

    setSubmitting(true);
    try {
      await login(email.trim(), password);
    } catch (error) {
      setServerError(errorMessage(error));
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-sm">
      <h1 className="mb-6 text-2xl font-semibold">Log in</h1>
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <FormAlert>{serverError}</FormAlert>
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          error={fieldErrors.email}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={fieldErrors.password}
        />
        <SubmitButton submitting={submitting} busyLabel="Logging in…">
          Log in
        </SubmitButton>
      </form>
      <p className="mt-4 text-sm text-slate-600">
        New here?{" "}
        <Link to="/register" className="font-medium text-indigo-700 hover:underline">
          Create an account
        </Link>
      </p>
    </div>
  );
}
