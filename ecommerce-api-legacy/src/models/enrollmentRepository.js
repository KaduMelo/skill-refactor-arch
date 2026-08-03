'use strict';

class EnrollmentRepository {
  constructor(database) {
    this._db = database;
  }

  async insert({ userId, courseId }, db = this._db) {
    const { lastID } = await db.run(
      'INSERT INTO enrollments (user_id, course_id) VALUES (?, ?)',
      [userId, courseId],
    );
    return lastID;
  }

  /**
   * Todas as matrículas com o pagamento e o aluno já resolvidos, em uma única
   * query. Substitui o laço aninhado que fazia duas queries por matrícula e
   * controlava a conclusão com contadores manuais.
   */
  findAllWithPaymentAndUser(db = this._db) {
    return db.all(`
      SELECT e.id         AS enrollment_id,
             e.course_id  AS course_id,
             u.name       AS student_name,
             p.amount     AS payment_amount,
             p.status     AS payment_status
      FROM enrollments e
      LEFT JOIN users u    ON u.id = e.user_id
      LEFT JOIN payments p ON p.enrollment_id = e.id
      ORDER BY e.course_id, e.id
    `);
  }
}

module.exports = { EnrollmentRepository };
