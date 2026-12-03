export function App() {
  return (
    <>
      <header className="site-header">
        <div className="container site-header__inner">
          <span className="wordmark">DateGate</span>
          <span className="site-header__context">Demonstração</span>
        </div>
      </header>
      <main className="container content">
        <h1>Relatórios de validação</h1>
        <section className="panel" aria-labelledby="empty-title">
          <h2 id="empty-title">Nenhum lote disponível</h2>
          <p>Os relatórios desta demonstração serão gerados a partir de lotes sintéticos.</p>
        </section>
      </main>
    </>
  );
}
