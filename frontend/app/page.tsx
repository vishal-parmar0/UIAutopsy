import styles from "./page.module.css";

export default function HomePage() {
  return (
    <main className={styles.main}>
      <section className={styles.card}>
        <h1 className={styles.title}>UIAutopsy</h1>
        <p className={styles.message}>
          Phase 1 foundation is running. Full UI design system, sample report,
          and audit workspace are scheduled for Phases 2 and 9.
        </p>
      </section>
    </main>
  );
}
