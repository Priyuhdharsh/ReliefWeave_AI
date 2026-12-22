export default function Panel({ title, icon: Icon, action, className = "", children }) {
  return (
    <section className={`panel ${className}`}>
      <header className="panel-head">
        <h2>
          {Icon && <Icon size={16} aria-hidden="true" />} {title}
        </h2>
        {action}
      </header>
      {children}
    </section>
  );
}
