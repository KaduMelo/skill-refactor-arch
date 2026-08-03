'use strict';

/**
 * Regra de checkout.
 *
 * Antes: 50 linhas de callbacks aninhados dentro do handler HTTP, sem
 * transação — se o INSERT de `payments` falhasse, a matrícula já gravada
 * permanecia, e o aluno ficava com acesso ao curso sem pagamento registrado.
 *
 * Agora: fluxo linear com `await`, dentro de **uma** transação. Qualquer falha
 * (inclusive pagamento recusado) reverte tudo — nem usuário, nem matrícula,
 * nem pagamento sobram pela metade.
 *
 * A classe não conhece `req` nem `res`: pode ser chamada por um worker, por um
 * comando de CLI ou por um teste.
 */

const { NotFoundError, BusinessRuleError } = require('../errors/AppError');
const { PAYMENT_STATUS } = require('./paymentGateway');

class CheckoutService {
  constructor({
    database,
    users,
    courses,
    enrollments,
    payments,
    auditLogs,
    paymentGateway,
    passwordHasher,
    cache,
    logger,
  }) {
    this._database = database;
    this._users = users;
    this._courses = courses;
    this._enrollments = enrollments;
    this._payments = payments;
    this._auditLogs = auditLogs;
    this._gateway = paymentGateway;
    this._hasher = passwordHasher;
    this._cache = cache;
    this._logger = logger;
  }

  async execute({ nome, email, senha, cursoId, cartao }) {
    const curso = await this._courses.findActiveById(cursoId);
    if (!curso) throw new NotFoundError('Curso não encontrado');

    return this._database.transaction(async (tx) => {
      const userId = await this._findOrCreateUser({ nome, email, senha }, tx);

      // O pagamento acontece dentro da transação: recusa lança e o rollback
      // desfaz até a criação do usuário.
      const { status } = this._gateway.charge({
        card: cartao,
        amount: curso.price,
        reference: `curso:${curso.id}`,
      });
      if (status === PAYMENT_STATUS.DENIED) {
        throw new BusinessRuleError('Pagamento recusado');
      }

      const enrollmentId = await this._enrollments.insert(
        { userId, courseId: curso.id },
        tx,
      );
      await this._payments.insert(
        { enrollmentId, amount: curso.price, status },
        tx,
      );
      await this._auditLogs.record(`Checkout curso ${curso.id} por ${userId}`, tx);

      this._cache.set(`last_checkout_${userId}`, curso.title);
      this._logger.info('checkout concluído', {
        enrollmentId,
        userId,
        courseId: curso.id,
      });

      return { enrollmentId };
    });
  }

  async _findOrCreateUser({ nome, email, senha }, tx) {
    const existing = await this._users.findByEmail(email, tx);
    if (existing) return existing.id;

    return this._users.insert(
      { name: nome, email, passwordHash: this._hasher.hash(senha) },
      tx,
    );
  }
}

module.exports = { CheckoutService };
