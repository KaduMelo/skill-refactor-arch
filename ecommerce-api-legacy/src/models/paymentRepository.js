'use strict';

class PaymentRepository {
  constructor(database) {
    this._db = database;
  }

  async insert({ enrollmentId, amount, status }, db = this._db) {
    const { lastID } = await db.run(
      'INSERT INTO payments (enrollment_id, amount, status) VALUES (?, ?, ?)',
      [enrollmentId, amount, status],
    );
    return lastID;
  }
}

module.exports = { PaymentRepository };
