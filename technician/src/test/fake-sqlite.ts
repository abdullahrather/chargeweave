// The phone's database as Node's own SQLite in memory, so that the real SQL is tested.
import { DatabaseSync, type SQLInputValue } from 'node:sqlite';

export function openDatabaseSync() {
  const db = new DatabaseSync(':memory:');
  return {
    execSync: (sql: string) => db.exec(sql),
    runSync: (sql: string, ...values: SQLInputValue[]) => db.prepare(sql).run(...values),
    getFirstSync: (sql: string, ...values: SQLInputValue[]) => db.prepare(sql).get(...values) ?? null,
    getAllSync: (sql: string, ...values: SQLInputValue[]) => db.prepare(sql).all(...values),
    withTransactionSync(task: () => void) {
      db.exec('BEGIN');
      try {
        task();
        db.exec('COMMIT');
      } catch (problem) {
        db.exec('ROLLBACK');
        throw problem;
      }
    },
  };
}
