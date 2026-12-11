import React from "react";
import { Activity, ArrowRight, ArrowUpRight, BarChart3, Bot, ShieldCheck, Sparkles, Users } from "lucide-react";
import "../landing.css";

const sections = [
  { id: "workforce", title: "A healthier balance for every team", eyebrow: "Workforce", icon: Users, description: "See team capacity, assigned work, and workload risks together. Make thoughtful allocation decisions with a clear view of the people behind every project.", points: ["Team capacity at a glance", "Workload and burnout risk signals", "Skills matched to upcoming work"] },
  { id: "analytics", title: "Turn workforce signals into insight", eyebrow: "Analytics", icon: BarChart3, description: "Understand delivery health and performance with practical analytics, clear reports, and signals that help managers decide what needs attention.", points: ["Workload and delivery reporting", "Task delay indicators", "Actionable team performance insights"] },
  { id: "ai-agent", title: "A helpful AI partner for better work", eyebrow: "AI Agent", icon: Bot, description: "WorkBalance brings recommendations and workforce analysis into one place, so teams can consider options and make informed decisions with confidence.", points: ["AI-assisted recommendations", "Skill and capacity matching", "Human-reviewed optimization decisions"] },
  { id: "security", title: "Protected access for your organization", eyebrow: "Security", icon: ShieldCheck, description: "Organization-managed accounts, role-based access, and protected workforce insights keep information available to the people who need it.", points: ["Role-based workspaces", "Administrator-managed accounts", "Protected workforce information"] },
];

export default function Landing({ onLogin }) {
  return (
    <main className="landing-page">
      <header className="landing-header">
        <a className="landing-brand" href="#top" aria-label="WorkBalance home"><span className="landing-brand-mark"><Activity size={23}/></span><span>WorkBalance</span><small>AI</small></a>
        <nav className="landing-nav" aria-label="WorkBalance sections">
          {sections.map(({ id, eyebrow }) => <a key={id} href={`#${id}`}>{eyebrow}</a>)}
        </nav>
        <button className="landing-login" onClick={onLogin}>Log In <ArrowUpRight size={16}/></button>
      </header>

      <section id="top" className="landing-hero">
        <div className="landing-hero-copy">
          <p className="landing-kicker"><Sparkles size={14}/> AI-powered workforce agent</p>
          <h1>Smarter workforce<br/>decisions start here.</h1>
          <p className="landing-intro">Bring team capacity, delivery health, and thoughtful AI recommendations together in one calm workspace.</p>
          <div className="landing-actions"><button className="landing-primary" onClick={onLogin}>Sign in to Workspace <ArrowRight size={16}/></button><a className="landing-secondary" href="#workforce"><Users size={16}/>Explore the platform</a></div>
        </div>
        <div className="landing-art"><img src="/Agent-image1-pic.png" alt="Glossy purple and white WorkBalance AI robot with glowing blue features and floating analytics panels"/></div>
        <div className="landing-hero-note"><span><Users size={15}/> People-first planning</span><span><Activity size={15}/> Clear workforce insights</span><span><ShieldCheck size={15}/> Protected access</span></div>
      </section>

      <div className="landing-sections">
        {sections.map(({ id, eyebrow, title, icon: Icon, description, points }, index) => (
          <section id={id} key={id} className={`landing-section ${index % 2 ? "landing-section-alt" : ""}`}>
            <div className="landing-section-icon"><Icon size={21}/></div>
            <p className="landing-section-eyebrow">{eyebrow}</p>
            <h2>{title}</h2>
            <p className="landing-section-description">{description}</p>
            <ul>{points.map((point) => <li key={point}><span><ShieldCheck size={14}/></span>{point}</li>)}</ul>
            <button className="landing-text-link" onClick={onLogin}>Sign in to explore <ArrowUpRight size={15}/></button>
          </section>
        ))}
      </div>
      <footer className="landing-footer"><a className="landing-brand" href="#top"><span className="landing-brand-mark"><Activity size={21}/></span><span>WorkBalance</span><small>AI</small></a><p>Smarter workforce decisions. Better team performance.</p><span>© 2026 WorkBalance</span></footer>
    </main>
  );
}
