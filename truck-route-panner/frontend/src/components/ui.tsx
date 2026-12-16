import type { ReactNode } from "react";
import { ArrowUpRight, LoaderCircle, TriangleAlert } from "lucide-react";
import { motion } from "framer-motion";
import { Link } from "react-router-dom";

import type { Trip } from "../types/api";

export function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <motion.div
      className="page-heading"
      initial={{ opacity: 0, y: 7 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22, ease: "easeOut" }}
    >
      <div>
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1 className="page-title">{title}</h1>
        {description && <p className="page-description">{description}</p>}
      </div>
      {action && <div className="page-heading-action">{action}</div>}
    </motion.div>
  );
}

export function Card({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <section className={`panel ${className}`}>{children}</section>;
}

export function LoadingState({ label = "Loading your workspace" }: { label?: string }) {
  return (
    <div className="state-card" role="status">
      <LoaderCircle className="spin-icon" size={20} aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function ErrorNotice({
  title = "We couldn't complete that request",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="notice notice-danger" role="alert">
      <TriangleAlert size={18} aria-hidden="true" />
      <div className="notice-copy">
        <strong>{title}</strong>
        <span>{message}</span>
      </div>
      {onRetry && (
        <button type="button" className="button button-quiet button-small" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <div className="empty-orbit" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
      <h3>{title}</h3>
      <p>{description}</p>
      {action}
    </div>
  );
}

export function StatusPill({ status }: { status: Trip["status"] }) {
  const labels: Record<Trip["status"], string> = {
    draft: "Draft",
    planned: "Planned",
    in_progress: "In progress",
    completed: "Completed",
    cancelled: "Cancelled",
  };
  return (
    <span className={`status-pill status-${status}`}>
      <span className="status-dot" aria-hidden="true" />
      {labels[status]}
    </span>
  );
}

export function SectionTitle({
  title,
  detail,
  href,
}: {
  title: string;
  detail?: string;
  href?: string;
}) {
  return (
    <div className="section-title-row">
      <div>
        <h2 className="section-title">{title}</h2>
        {detail && <p className="section-detail">{detail}</p>}
      </div>
      {href && (
        <Link className="text-link" to={href}>
          View all <ArrowUpRight size={14} aria-hidden="true" />
        </Link>
      )}
    </div>
  );
}
