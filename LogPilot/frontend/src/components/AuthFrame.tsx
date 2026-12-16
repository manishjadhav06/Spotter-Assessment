import { ArrowUpRight, Compass, ShieldCheck, Sparkles } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

export function AuthFrame({
  title,
  description,
  children,
  footer,
}: {
  title: string;
  description: string;
  children: ReactNode;
  footer: ReactNode;
}) {
  return (
    <main className="auth-page">
      <section className="auth-story">
        <Link className="brand-lockup auth-brand" to="/login">
          <span className="brand-mark">
            <span />
            <span />
            <span />
          </span>
          <span className="brand-word">Log<span>Pilot</span></span>
        </Link>
        <div className="auth-story-copy">
          <span className="auth-kicker"><Sparkles size={14} /> A clearer way forward</span>
          <h1>Every mile,<br />thought through.</h1>
          <p>
            Turn a route into a confident plan — with HOS-aware timing and
            driver logs, all in one calm workspace.
          </p>
          <div className="auth-trail">
            <span><Compass size={17} /> Route intelligence</span>
            <span><ShieldCheck size={17} /> Hours-of-service aware</span>
          </div>
        </div>
        <div className="auth-story-footer">
          <span>Built for the people who keep things moving.</span>
          <ArrowUpRight size={16} aria-hidden="true" />
        </div>
        <div className="auth-map-art" aria-hidden="true">
          <svg viewBox="0 0 640 420" fill="none">
            <path d="M56 344C150 300 130 222 238 208C342 194 337 112 444 122C518 129 537 68 607 47" />
            <path d="M24 276C129 244 186 280 269 247C367 207 365 165 473 178C535 185 573 146 629 133" />
            <path d="M95 401C170 326 207 334 282 320C393 299 406 235 504 248C557 256 584 223 636 204" />
            <path d="M107 67C160 126 197 99 250 137C302 174 325 159 376 186" />
            <circle cx="238" cy="208" r="7" />
            <circle cx="444" cy="122" r="7" />
            <circle cx="607" cy="47" r="7" />
          </svg>
        </div>
      </section>

      <section className="auth-form-side">
        <div className="auth-form-wrap">
          <div className="auth-mobile-brand">
            <span className="brand-mark">
              <span />
              <span />
              <span />
            </span>
            <span className="brand-word">Log<span>Pilot</span></span>
          </div>
          <div className="auth-heading">
            <p className="eyebrow">Plan Routes. Stay Compliant.</p>
            <h2>{title}</h2>
            <p>{description}</p>
          </div>
          {children}
          <div className="auth-footer">{footer}</div>
          <p className="auth-legal">
            By continuing, you agree to LogPilot's Terms of Service and Privacy Policy.
          </p>
        </div>
      </section>
    </main>
  );
}
