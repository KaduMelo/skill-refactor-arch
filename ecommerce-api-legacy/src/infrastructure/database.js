'use strict';

/**
 * Acesso ao SQLite.
 *
 * O driver `sqlite3` é baseado em callbacks. Promisificar aqui, uma única vez,
 * é o que permite eliminar a pirâmide de callbacks e os contadores manuais de
 * conclusão que existiam nos handlers — e é também o que torna possível uma
 * transação de verdade em volta do checkout.
 */

const sqlite3 = require('sqlite3');

class Database {
  constructor(connection) {
    this._db = connection;
  }

  static open(url = ':memory:') {
    return new Promise((resolve, reject) => {
      const connection = new sqlite3.Database(url, (err) =>
        err ? reject(err) : resolve(new Database(connection)),
      );
    });
  }

  run(sql, params = []) {
    return new Promise((resolve, reject) => {
      this._db.run(sql, params, function onRun(err) {
        if (err) return reject(err);
        return resolve({ lastID: this.lastID, changes: this.changes });
      });
    });
  }

  get(sql, params = []) {
    return new Promise((resolve, reject) => {
      this._db.get(sql, params, (err, row) => (err ? reject(err) : resolve(row)));
    });
  }

  all(sql, params = []) {
    return new Promise((resolve, reject) => {
      this._db.all(sql, params, (err, rows) => (err ? reject(err) : resolve(rows || [])));
    });
  }

  /**
   * Executa `work` dentro de uma transação: commit no sucesso, rollback em
   * qualquer exceção. Sem isto, uma falha entre a matrícula e o pagamento
   * deixava o aluno matriculado sem pagamento registrado.
   */
  async transaction(work) {
    await this.run('BEGIN');
    try {
      const result = await work(this);
      await this.run('COMMIT');
      return result;
    } catch (err) {
      await this.run('ROLLBACK').catch(() => {});
      throw err;
    }
  }

  close() {
    return new Promise((resolve, reject) => {
      this._db.close((err) => (err ? reject(err) : resolve()));
    });
  }
}

module.exports = { Database };
