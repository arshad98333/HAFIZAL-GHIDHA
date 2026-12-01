import { Component, type ReactNode } from "react";

export class PageBoundary extends Component<{ children: ReactNode; ar: boolean }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return <section role="alert" className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-2xl font-semibold">{this.props.ar ? "تعذر تحميل الصفحة" : "This page could not load"}</h1>
      <p className="my-4">{this.props.ar ? "أعد التحميل للحصول على أحدث نسخة. ستبدأ زيارة تجريبية جديدة." : "Reload to get the current version. This starts a new demo visit."}</p>
      <button className="btn-primary" onClick={() => window.location.reload()}>{this.props.ar ? "إعادة تحميل الصفحة" : "Reload page"}</button>
    </section>;
  }
}
