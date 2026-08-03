'use strict';

class CourseRepository {
  constructor(database) {
    this._db = database;
  }

  findActiveById(id, db = this._db) {
    return db.get(
      'SELECT id, title, price, active FROM courses WHERE id = ? AND active = 1',
      [id],
    );
  }

  findAll(db = this._db) {
    return db.all('SELECT id, title, price, active FROM courses ORDER BY id');
  }
}

module.exports = { CourseRepository };
