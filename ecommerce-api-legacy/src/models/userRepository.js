'use strict';

class UserRepository {
  constructor(database) {
    this._db = database;
  }

  findByEmail(email, db = this._db) {
    return db.get('SELECT id, name, email, pass FROM users WHERE email = ?', [email]);
  }

  findById(id, db = this._db) {
    return db.get('SELECT id, name, email FROM users WHERE id = ?', [id]);
  }

  /** Carrega vários usuários em uma query — evita o N+1 do relatório. */
  async findManyByIds(ids, db = this._db) {
    if (ids.length === 0) return new Map();
    const placeholders = ids.map(() => '?').join(',');
    const rows = await db.all(
      `SELECT id, name, email FROM users WHERE id IN (${placeholders})`,
      ids,
    );
    return new Map(rows.map((row) => [row.id, row]));
  }

  async insert({ name, email, passwordHash }, db = this._db) {
    const { lastID } = await db.run(
      'INSERT INTO users (name, email, pass) VALUES (?, ?, ?)',
      [name, email, passwordHash],
    );
    return lastID;
  }

  async deleteById(id, db = this._db) {
    const { changes } = await db.run('DELETE FROM users WHERE id = ?', [id]);
    return changes;
  }
}

module.exports = { UserRepository };
