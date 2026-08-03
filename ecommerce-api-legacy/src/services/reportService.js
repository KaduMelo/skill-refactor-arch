'use strict';

/**
 * Relatório financeiro.
 *
 * Antes: quatro níveis de callbacks com dois contadores manuais
 * (`coursesPending`, `enrPending`). Os `err` dos níveis internos eram
 * ignorados, então uma falha de leitura devolvia um relatório incompleto com
 * status 200; e como os contadores só eram decrementados nos caminhos de
 * sucesso, qualquer erro deixava a requisição pendurada até o timeout.
 *
 * Agora: duas queries (cursos + matrículas com join) e agrupamento em memória.
 * O contador desapareceu, e um erro vira rejeição tratada pelo middleware.
 */

const { PAYMENT_STATUS } = require('./paymentGateway');

class ReportService {
  constructor({ courses, enrollments }) {
    this._courses = courses;
    this._enrollments = enrollments;
  }

  async financialReport() {
    const [courses, enrollments] = await Promise.all([
      this._courses.findAll(),
      this._enrollments.findAllWithPaymentAndUser(),
    ]);

    const byCourse = new Map(
      courses.map((course) => [course.id, { course: course.title, revenue: 0, students: [] }]),
    );

    for (const enrollment of enrollments) {
      const entry = byCourse.get(enrollment.course_id);
      if (!entry) continue; // matrícula de curso removido — não entra no relatório

      if (enrollment.payment_status === PAYMENT_STATUS.PAID) {
        entry.revenue += enrollment.payment_amount;
      }
      entry.students.push({
        student: enrollment.student_name || 'Unknown',
        paid: enrollment.payment_amount ?? 0,
      });
    }

    return [...byCourse.values()];
  }
}

module.exports = { ReportService };
