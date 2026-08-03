'use strict';

/**
 * Schema.
 *
 * As chaves estrangeiras agora são declaradas de verdade. `ON DELETE CASCADE`
 * em enrollments e payments é o que impede que apagar um usuário deixe
 * matrículas e pagamentos órfãos apontando para uma linha inexistente.
 *
 * `audit_logs` deliberadamente não tem cascade: uma trilha de auditoria que
 * some junto com o registro auditado não serve para nada.
 */

const STATEMENTS = [
  `CREATE TABLE IF NOT EXISTS users (
     id INTEGER PRIMARY KEY,
     name TEXT NOT NULL,
     email TEXT NOT NULL UNIQUE,
     pass TEXT NOT NULL
   )`,
  `CREATE TABLE IF NOT EXISTS courses (
     id INTEGER PRIMARY KEY,
     title TEXT NOT NULL,
     price REAL NOT NULL,
     active INTEGER NOT NULL DEFAULT 1
   )`,
  `CREATE TABLE IF NOT EXISTS enrollments (
     id INTEGER PRIMARY KEY,
     user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
     course_id INTEGER NOT NULL REFERENCES courses(id)
   )`,
  `CREATE TABLE IF NOT EXISTS payments (
     id INTEGER PRIMARY KEY,
     enrollment_id INTEGER NOT NULL REFERENCES enrollments(id) ON DELETE CASCADE,
     amount REAL NOT NULL,
     status TEXT NOT NULL
   )`,
  `CREATE TABLE IF NOT EXISTS audit_logs (
     id INTEGER PRIMARY KEY,
     action TEXT NOT NULL,
     created_at DATETIME NOT NULL
   )`,
  'CREATE INDEX IF NOT EXISTS idx_enrollments_course ON enrollments(course_id)',
  'CREATE INDEX IF NOT EXISTS idx_enrollments_user ON enrollments(user_id)',
  'CREATE INDEX IF NOT EXISTS idx_payments_enrollment ON payments(enrollment_id)',
];

async function migrate(database) {
  // Precisa ser ligado por conexão — o SQLite ignora as FKs sem isto.
  await database.run('PRAGMA foreign_keys = ON');
  for (const statement of STATEMENTS) {
    await database.run(statement);
  }
}

module.exports = { migrate };
