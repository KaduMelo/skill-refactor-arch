'use strict';

class AuditLogRepository {
  constructor(database) {
    this._db = database;
  }

  async record(action, db = this._db) {
    await db.run(
      "INSERT INTO audit_logs (action, created_at) VALUES (?, datetime('now'))",
      [action],
    );
  }
}

module.exports = { AuditLogRepository };
