import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowRight, LoaderCircle } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";

import { apiGet, apiPost } from "../api/client";
import { AuthFrame } from "../components/AuthFrame";
import { useAuthStore } from "../stores/authStore";
import type { AuthTokens, User } from "../types/api";
import { errorMessage } from "../lib/format";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password."),
});

type LoginValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const navigate = useNavigate();
  const setTokens = useAuthStore((state) => state.setTokens);
  const setUser = useAuthStore((state) => state.setUser);
  const [requestError, setRequestError] = useState("");
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  async function onSubmit(values: LoginValues) {
    setRequestError("");
    try {
      const tokens = await apiPost<AuthTokens>("/auth/login/", values);
      setTokens(tokens.access, tokens.refresh);
      const user = await apiGet<User>("/auth/me/");
      setUser(user);
      navigate("/dashboard", { replace: true });
    } catch (error) {
      setRequestError(errorMessage(error));
    }
  }

  return (
    <AuthFrame
      title="Welcome back"
      description="Sign in to pick up where your next trip begins."
      footer={
        <span>
          New to LogPilot? <Link to="/register">Create an account</Link>
        </span>
      }
    >
      <form className="auth-form" onSubmit={handleSubmit(onSubmit)} noValidate>
        {requestError && <p className="form-alert" role="alert">{requestError}</p>}
        <label className="field">
          <span>Email address</span>
          <input
            autoComplete="email"
            type="email"
            placeholder="you@company.com"
            {...register("email")}
            aria-invalid={Boolean(errors.email)}
          />
          {errors.email && <small className="field-error">{errors.email.message}</small>}
        </label>
        <label className="field">
          <span>Password</span>
          <input
            autoComplete="current-password"
            type="password"
            placeholder="Enter your password"
            {...register("password")}
            aria-invalid={Boolean(errors.password)}
          />
          {errors.password && <small className="field-error">{errors.password.message}</small>}
        </label>
        <div className="auth-inline-row">
          <span className="muted-small">Having trouble? Contact your workspace administrator.</span>
        </div>
        <button className="button button-primary auth-submit" disabled={isSubmitting}>
          {isSubmitting ? (
            <><LoaderCircle size={17} className="spin-icon" /> Signing in</>
          ) : (
            <>Sign in <ArrowRight size={17} /></>
          )}
        </button>
      </form>
    </AuthFrame>
  );
}
