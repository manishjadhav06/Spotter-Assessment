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

const registrationSchema = z
  .object({
    name: z.string().trim().min(2, "Enter your name."),
    email: z.string().email("Enter a valid email address."),
    password: z.string().min(8, "Use at least 8 characters."),
    confirmPassword: z.string().min(1, "Confirm your password."),
  })
  .refine((values) => values.password === values.confirmPassword, {
    message: "Passwords don't match.",
    path: ["confirmPassword"],
  });

type RegistrationValues = z.infer<typeof registrationSchema>;

export function RegisterPage() {
  const navigate = useNavigate();
  const setTokens = useAuthStore((state) => state.setTokens);
  const setUser = useAuthStore((state) => state.setUser);
  const [requestError, setRequestError] = useState("");
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegistrationValues>({
    resolver: zodResolver(registrationSchema),
    defaultValues: { name: "", email: "", password: "", confirmPassword: "" },
  });

  async function onSubmit(values: RegistrationValues) {
    setRequestError("");
    try {
      await apiPost<User>("/auth/register/", {
        name: values.name,
        email: values.email,
        password: values.password,
      });
      const tokens = await apiPost<AuthTokens>("/auth/login/", {
        email: values.email,
        password: values.password,
      });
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
      title="Build your workspace"
      description="Create an account and start planning trips with more clarity."
      footer={
        <span>
          Already have an account? <Link to="/login">Sign in</Link>
        </span>
      }
    >
      <form className="auth-form" onSubmit={handleSubmit(onSubmit)} noValidate>
        {requestError && <p className="form-alert" role="alert">{requestError}</p>}
        <label className="field">
          <span>Your name</span>
          <input
            autoComplete="name"
            placeholder="Jordan Morgan"
            {...register("name")}
            aria-invalid={Boolean(errors.name)}
          />
          {errors.name && <small className="field-error">{errors.name.message}</small>}
        </label>
        <label className="field">
          <span>Work email</span>
          <input
            autoComplete="email"
            type="email"
            placeholder="you@company.com"
            {...register("email")}
            aria-invalid={Boolean(errors.email)}
          />
          {errors.email && <small className="field-error">{errors.email.message}</small>}
        </label>
        <div className="form-grid-two">
          <label className="field">
            <span>Password</span>
            <input
              autoComplete="new-password"
              type="password"
              placeholder="8+ characters"
              {...register("password")}
              aria-invalid={Boolean(errors.password)}
            />
            {errors.password && <small className="field-error">{errors.password.message}</small>}
          </label>
          <label className="field">
            <span>Confirm</span>
            <input
              autoComplete="new-password"
              type="password"
              placeholder="Repeat password"
              {...register("confirmPassword")}
              aria-invalid={Boolean(errors.confirmPassword)}
            />
            {errors.confirmPassword && (
              <small className="field-error">{errors.confirmPassword.message}</small>
            )}
          </label>
        </div>
        <button className="button button-primary auth-submit" disabled={isSubmitting}>
          {isSubmitting ? (
            <><LoaderCircle size={17} className="spin-icon" /> Creating account</>
          ) : (
            <>Create account <ArrowRight size={17} /></>
          )}
        </button>
      </form>
    </AuthFrame>
  );
}
